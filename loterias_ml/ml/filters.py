from dataclasses import dataclass

import numpy as np
import pandas as pd

from loterias_ml.config import LoteriaConfig

PERFIS_GERACAO = [
    "Equilibrado (ML)",
    "Foco nas Quentes",
    "Foco nas Atrasadas",
]


@dataclass(frozen=True)
class FiltroEstatistico:
    min_pares: int
    max_pares: int
    min_soma: int
    max_soma: int
    max_sequencia: int
    min_repetidas: int | None = None
    max_repetidas: int | None = None


def calcular_limites_soma(cfg: LoteriaConfig, qtd_dezenas: int) -> tuple[int, int]:
    """Retorna a soma mínima e máxima teoricamente possíveis para a aposta."""
    min_teorico = sum(range(cfg.min_num, cfg.min_num + qtd_dezenas))
    max_teorico = sum(range(cfg.max_num - qtd_dezenas + 1, cfg.max_num + 1))
    return min_teorico, max_teorico


def obter_filtro_padrao(cfg: LoteriaConfig, qtd_dezenas: int) -> FiltroEstatistico:
    """Calcula faixas equilibradas proporcionais à loteria e à quantidade de dezenas."""
    total_nums = cfg.max_num - cfg.min_num + 1
    total_pares = sum(1 for n in range(cfg.min_num, cfg.max_num + 1) if n % 2 == 0)
    pares_esperados = round(qtd_dezenas * (total_pares / total_nums))

    media_soma = qtd_dezenas * (cfg.min_num + cfg.max_num) / 2
    min_teorico, max_teorico = calcular_limites_soma(cfg, qtd_dezenas)

    if cfg.slug == "lotofacil":
        min_pares = max(0, pares_esperados - 1)
        max_pares = min(qtd_dezenas, total_pares, pares_esperados + 2)
        min_soma = max(min_teorico, round(media_soma * 0.87))
        max_soma = min(max_teorico, round(media_soma * 1.13))
        max_seq = 5 if qtd_dezenas <= 16 else 7
        min_rep = max(0, qtd_dezenas - 7)
        max_rep = min(qtd_dezenas, 15, qtd_dezenas - 5)
        if min_rep > max_rep:
            min_rep = max(0, qtd_dezenas - (total_nums - 15))
            max_rep = min(qtd_dezenas, 15)
        return FiltroEstatistico(
            min_pares=min_pares,
            max_pares=max_pares,
            min_soma=min_soma,
            max_soma=max_soma,
            max_sequencia=max_seq,
            min_repetidas=min_rep,
            max_repetidas=max_rep,
        )

    tol_pares = max(1, round(qtd_dezenas * 0.17))
    min_pares = max(0, pares_esperados - tol_pares)
    max_pares = min(qtd_dezenas, total_pares, pares_esperados + tol_pares)
    min_soma = max(min_teorico, round(media_soma * 0.72))
    max_soma = min(max_teorico, round(media_soma * 1.28))
    max_seq = 2 if qtd_dezenas <= 9 else 3

    return FiltroEstatistico(
        min_pares=min_pares,
        max_pares=max_pares,
        min_soma=min_soma,
        max_soma=max_soma,
        max_sequencia=max_seq,
    )


def maior_sequencia_consecutiva(dezenas: list[int]) -> int:
    """Retorna o tamanho da maior sequência de números consecutivos no jogo."""
    if not dezenas:
        return 0
    ordenadas = sorted(dezenas)
    maior = 1
    atual = 1
    for i in range(1, len(ordenadas)):
        if ordenadas[i] == ordenadas[i - 1] + 1:
            atual += 1
            maior = max(maior, atual)
        else:
            atual = 1
    return maior


def validar_jogo(
    dezenas: list[int],
    filtro: FiltroEstatistico,
    ultimas_dezenas: set[int] | None = None,
) -> bool:
    """Verifica se o conjunto de dezenas atende a todos os critérios do filtro."""
    qtd_pares = sum(1 for d in dezenas if d % 2 == 0)
    if not (filtro.min_pares <= qtd_pares <= filtro.max_pares):
        return False

    soma = sum(dezenas)
    if not (filtro.min_soma <= soma <= filtro.max_soma):
        return False

    if maior_sequencia_consecutiva(dezenas) > filtro.max_sequencia:
        return False

    if ultimas_dezenas and filtro.min_repetidas is not None and filtro.max_repetidas is not None:
        repetidas = len(set(dezenas) & ultimas_dezenas)
        if not (filtro.min_repetidas <= repetidas <= filtro.max_repetidas):
            return False

    return True


def _normalizar_serie(valores: np.ndarray) -> np.ndarray:
    """Normaliza um vetor para escala positiva [0.1, 1.0]."""
    min_v = float(np.min(valores))
    max_v = float(np.max(valores))
    if max_v == min_v:
        return np.ones_like(valores, dtype=float)
    return 0.1 + 0.9 * ((valores - min_v) / (max_v - min_v))


def calcular_pesos_perfil(
    probs_df: pd.DataFrame,
    freq_df: pd.DataFrame | None,
    perfil: str,
) -> pd.DataFrame:
    """Combina o score do ML com frequência ou atraso conforme o perfil escolhido."""
    base = probs_df[["Dezena", "Probabilidade_ML"]].copy()
    base["Numero"] = base["Dezena"].astype(int)
    peso_ml = _normalizar_serie(base["Probabilidade_ML"].to_numpy(dtype=float))

    if freq_df is not None and perfil in ("Foco nas Quentes", "Foco nas Atrasadas"):
        col_alvo = "Vezes Sorteada" if perfil == "Foco nas Quentes" else "Atraso (concursos)"
        mapa = freq_df.set_index("Dezena")[col_alvo]
        valores_extras = base["Dezena"].map(mapa).fillna(0).to_numpy(dtype=float)
        peso_extra = _normalizar_serie(valores_extras)
        pesos = 0.5 * peso_ml + 0.5 * peso_extra
    else:
        pesos = np.maximum(base["Probabilidade_ML"].to_numpy(dtype=float), 1e-6)

    base["Peso"] = pesos / pesos.sum()
    return base.sort_values("Peso", ascending=False).reset_index(drop=True)


def gerar_jogos_personalizados(
    probs_df: pd.DataFrame,
    qtd_dezenas: int,
    qtd_jogos: int,
    deterministico: bool = False,
    perfil: str = "Equilibrado (ML)",
    freq_df: pd.DataFrame | None = None,
    fixas: list[int] | None = None,
    excluidas: list[int] | None = None,
    filtro: FiltroEstatistico | None = None,
    ultimas_dezenas: list[int] | None = None,
    max_tentativas_por_jogo: int = 1500,
) -> tuple[list[list[str]], int]:
    """Gera jogos respeitando perfil, dezenas fixas/excluídas e filtros estatísticos.

    Retorna uma tupla (jogos_gerados, jogos_nao_encontrados).
    """
    set_fixas = set(fixas or [])
    set_excluidas = set(excluidas or [])
    set_ultimas = set(ultimas_dezenas or [])

    if set_fixas & set_excluidas:
        raise ValueError("Uma dezena não pode ser fixa e excluída ao mesmo tempo.")
    if len(set_fixas) > qtd_dezenas:
        raise ValueError("A quantidade de dezenas fixas excede o tamanho do jogo.")

    tabela = calcular_pesos_perfil(probs_df, freq_df, perfil)
    pool = tabela[~tabela["Numero"].isin(set_fixas | set_excluidas)].copy()

    faltam_por_jogo = qtd_dezenas - len(set_fixas)
    if len(pool) < faltam_por_jogo:
        raise ValueError("Não há dezenas disponíveis suficientes após excluir as selecionadas.")

    rng = np.random.default_rng()
    numeros_pool = pool["Numero"].to_numpy(dtype=int)
    pesos_pool = pool["Peso"].to_numpy(dtype=float)
    pesos_pool = pesos_pool / pesos_pool.sum()

    jogos_unicos: set[tuple[int, ...]] = set()
    jogos_resultado: list[list[str]] = []

    if deterministico:
        candidato = sorted(set_fixas | set(numeros_pool[:faltam_por_jogo].tolist()))
        if filtro is None or validar_jogo(candidato, filtro, set_ultimas):
            chave = tuple(candidato)
            jogos_unicos.add(chave)
            jogos_resultado.append([f"{d:02d}" for d in candidato])

    limite_total = max_tentativas_por_jogo * qtd_jogos
    tentativas = 0

    while len(jogos_resultado) < qtd_jogos and tentativas < limite_total:
        tentativas += 1
        if faltam_por_jogo > 0:
            sorteadas = rng.choice(
                numeros_pool,
                size=faltam_por_jogo,
                replace=False,
                p=pesos_pool,
            ).tolist()
            candidato = sorted(set_fixas | set(sorteadas))
        else:
            candidato = sorted(set_fixas)

        chave = tuple(candidato)
        if chave in jogos_unicos:
            continue
        if filtro is not None and not validar_jogo(candidato, filtro, set_ultimas):
            continue

        jogos_unicos.add(chave)
        jogos_resultado.append([f"{d:02d}" for d in candidato])

    nao_encontrados = qtd_jogos - len(jogos_resultado)
    return jogos_resultado, nao_encontrados
