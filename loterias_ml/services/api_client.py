from typing import Any

import pandas as pd
import requests

from loterias_ml.config import API_GUIDI_BASE, API_GUTO_BASE, LoteriaConfig, obter_config_por_slug

HEADERS = {"User-Agent": "loterias-ml-etl/1.0"}


def _validar_e_normalizar_item(item: dict[str, Any], cfg: LoteriaConfig) -> dict[str, Any] | None:
    """Valida estrutura e limites das dezenas para impedir dados corrompidos."""
    if not isinstance(item, dict):
        return None

    bruto_concurso = item.get("concurso")
    bruto_dezenas = item.get("dezenas")
    if bruto_concurso is None or not isinstance(bruto_dezenas, list) or not bruto_dezenas:
        return None

    try:
        concurso = int(bruto_concurso)
        dezenas = [int(d) for d in bruto_dezenas]
    except (TypeError, ValueError):
        return None

    if concurso <= 0:
        return None

    if any(d < cfg.min_num or d > cfg.max_num for d in dezenas):
        return None

    return {
        "concurso": concurso,
        "data": str(item.get("data", "")),
        "dezenas": sorted(dezenas),
    }


def buscar_historico_full(slug: str, timeout: int = 30) -> pd.DataFrame:
    """Carga FULL: retorna todo o histórico validado via guto-alves/loterias-api."""
    cfg = obter_config_por_slug(slug)
    url = f"{API_GUTO_BASE}/{cfg.slug}"
    resp = requests.get(url, headers=HEADERS, timeout=timeout)
    resp.raise_for_status()
    dados = resp.json()

    if not isinstance(dados, list):
        raise ValueError("Resposta inesperada da API: esperado uma lista de concursos.")

    registros = [
        reg for item in dados if (reg := _validar_e_normalizar_item(item, cfg)) is not None
    ]
    if not registros:
        raise ValueError(f"Nenhum registro válido retornado para {cfg.slug}.")

    return (
        pd.DataFrame(registros)
        .drop_duplicates(subset=["concurso"], keep="last")
        .sort_values("concurso")
        .reset_index(drop=True)
    )


def buscar_ultimo_concurso(slug: str, timeout: int = 15) -> dict[str, Any]:
    """Busca apenas o concurso mais recente para checagem incremental."""
    cfg = obter_config_por_slug(slug)
    url = f"{API_GUTO_BASE}/{cfg.slug}/latest"
    resp = requests.get(url, headers=HEADERS, timeout=timeout)
    resp.raise_for_status()
    registro = _validar_e_normalizar_item(resp.json(), cfg)
    if registro is None:
        raise ValueError(f"Último concurso inválido retornado para {cfg.slug}.")
    return registro


def buscar_concurso_especifico(
    slug: str, concurso: int, timeout: int = 15
) -> dict[str, Any] | None:
    """Busca um concurso específico na carga incremental."""
    cfg = obter_config_por_slug(slug)
    if not isinstance(concurso, int) or concurso <= 0:
        raise ValueError(f"Número de concurso inválido: {concurso!r}")

    url = f"{API_GUTO_BASE}/{cfg.slug}/{concurso}"
    resp = requests.get(url, headers=HEADERS, timeout=timeout)
    if resp.status_code == 404:
        return None
    resp.raise_for_status()
    return _validar_e_normalizar_item(resp.json(), cfg)


def buscar_ultimo_guidi(slug: str, timeout: int = 10) -> dict[str, Any] | None:
    """Consulta auxiliar opcional na guidi/loteria_api (uso restrito ao ETL/auditoria)."""
    cfg = obter_config_por_slug(slug)
    url = f"{API_GUIDI_BASE}/{cfg.slug}/ultimo"
    try:
        resp = requests.get(url, headers=HEADERS, timeout=timeout)
        if resp.status_code == 200:
            return resp.json()
    except requests.RequestException:
        return None
    return None
