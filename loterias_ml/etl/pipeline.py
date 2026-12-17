import logging
import time
from pathlib import Path

import pandas as pd

from loterias_ml.config import DATA_DIR, LOTERIAS, obter_config_por_slug
from loterias_ml.services.api_client import (
    buscar_concurso_especifico,
    buscar_historico_full,
    buscar_ultimo_concurso,
)
from loterias_ml.services.storage import (
    caminho_parquet,
    carregar_historico_parquet,
    salvar_historico_parquet,
)

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)

LIMITE_INCREMENTAL = 50


def atualizar_loteria(
    slug: str,
    base_dir: Path = DATA_DIR,
    intervalo_segundos: float = 0.25,
) -> int:
    """
    Atualiza o Parquet de uma loteria:
    - Se o arquivo não existe: executa carga FULL.
    - Se já existe: busca apenas os concursos posteriores ao último salvo.
    Retorna a quantidade de novos concursos gravados.
    """
    cfg = obter_config_por_slug(slug)
    arquivo = caminho_parquet(cfg.slug, base_dir)

    if not arquivo.exists():
        logger.info("[%s] Base ausente. Executando carga FULL...", cfg.nome)
        df_full = buscar_historico_full(cfg.slug)
        salvar_historico_parquet(df_full, cfg.slug, base_dir)
        logger.info("[%s] Carga FULL concluída: %d concursos salvos.", cfg.nome, len(df_full))
        return len(df_full)

    df_atual = carregar_historico_parquet(cfg.slug, base_dir)
    max_concurso = int(df_atual["concurso"].max())
    ultimo = buscar_ultimo_concurso(cfg.slug)
    ultimo_concurso = int(ultimo["concurso"])

    if ultimo_concurso <= max_concurso:
        logger.info("[%s] Já atualizado no concurso #%d.", cfg.nome, max_concurso)
        return 0

    diferenca = ultimo_concurso - max_concurso
    if diferenca > LIMITE_INCREMENTAL:
        logger.info(
            "[%s] Defasagem de %d concursos (> %d). Refazendo carga FULL...",
            cfg.nome,
            diferenca,
            LIMITE_INCREMENTAL,
        )
        df_full = buscar_historico_full(cfg.slug)
        salvar_historico_parquet(df_full, cfg.slug, base_dir)
        return len(df_full) - len(df_atual)

    logger.info(
        "[%s] Carga incremental: buscando concursos #%d até #%d...",
        cfg.nome,
        max_concurso + 1,
        ultimo_concurso,
    )
    novos: list[dict] = []
    for numero in range(max_concurso + 1, ultimo_concurso):
        registro = buscar_concurso_especifico(cfg.slug, numero)
        if registro is not None:
            novos.append(registro)
        if intervalo_segundos > 0:
            time.sleep(intervalo_segundos)
    novos.append(ultimo)

    df_atualizado = pd.concat([df_atual, pd.DataFrame(novos)], ignore_index=True)
    salvar_historico_parquet(df_atualizado, cfg.slug, base_dir)
    logger.info("[%s] +%d concurso(s) adicionado(s).", cfg.nome, len(novos))
    return len(novos)


def executar_pipeline_completo(base_dir: Path = DATA_DIR) -> None:
    """Executa a atualização de todas as modalidades configuradas."""
    falhas: list[str] = []
    for cfg in LOTERIAS.values():
        try:
            atualizar_loteria(cfg.slug, base_dir=base_dir)
        except Exception as exc:
            logger.exception("[%s] Erro ao atualizar: %s", cfg.nome, exc)
            falhas.append(cfg.slug)

    if falhas:
        raise RuntimeError(f"Falha ao atualizar as loterias: {', '.join(falhas)}")


if __name__ == "__main__":
    executar_pipeline_completo()
