import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from loterias_ml.config import ALVO_AMOSTRAS_ML, WARMUP_CONCURSOS, LoteriaConfig


def calcular_janela_dinamica(
    total_concursos: int,
    cfg: LoteriaConfig,
    alvo_amostras: int = ALVO_AMOSTRAS_ML,
    min_janela: int = 50,
    max_janela: int = 500,
) -> int:
    """Calcula a janela ideal de treino conforme o tamanho do volante e histórico disponível."""
    disponiveis = max(1, total_concursos - WARMUP_CONCURSOS)
    n_dezenas = cfg.max_num - cfg.min_num + 1

    janela_por_orcamento = alvo_amostras // n_dezenas
    janela_alvo = max(min_janela, min(max_janela, janela_por_orcamento))
    return min(janela_alvo, disponiveis)


def _construir_matriz_binaria(
    dezenas_lista: tuple[tuple[int, ...], ...],
    cfg: LoteriaConfig,
) -> np.ndarray:
    n_concursos = len(dezenas_lista)
    n_dezenas = cfg.max_num - cfg.min_num + 1
    matriz = np.zeros((n_concursos, n_dezenas), dtype=int)

    for i, sorteio in enumerate(dezenas_lista):
        for d in sorteio:
            if cfg.min_num <= d <= cfg.max_num:
                matriz[i, d - cfg.min_num] = 1
    return matriz


def _calcular_atrasos(matriz_ate_t: np.ndarray) -> np.ndarray:
    t, n_cols = matriz_ate_t.shape
    atrasos = np.zeros(n_cols)
    for col in range(n_cols):
        aparicoes = np.where(matriz_ate_t[:, col] == 1)[0]
        atrasos[col] = (t - 1 - aparicoes[-1]) if len(aparicoes) > 0 else t
    return atrasos


def calcular_probabilidades_ml(
    dezenas_lista: tuple[tuple[int, ...], ...],
    cfg: LoteriaConfig,
    janela_treino: int | None = None,
) -> pd.DataFrame:
    """Treina um RandomForestClassifier com janelas móveis e retorna o score por dezena."""
    numeros = list(range(cfg.min_num, cfg.max_num + 1))
    matriz = _construir_matriz_binaria(dezenas_lista, cfg)
    n_concursos = len(dezenas_lista)

    if janela_treino is None:
        janela_treino = calcular_janela_dinamica(n_concursos, cfg)

    inicio = max(WARMUP_CONCURSOS, n_concursos - janela_treino)

    X_rows, y_rows = [], []
    for t in range(inicio, n_concursos):
        hist_total = matriz[:t]
        freq_total = hist_total.mean(axis=0)
        freq_10 = matriz[t - 10 : t].mean(axis=0)
        freq_50 = matriz[t - 50 : t].mean(axis=0)
        atrasos = _calcular_atrasos(hist_total)

        for col in range(len(numeros)):
            X_rows.append([freq_total[col], freq_10[col], freq_50[col], atrasos[col]])
            y_rows.append(matriz[t, col])

    modelo = RandomForestClassifier(
        n_estimators=150,
        max_depth=6,
        random_state=42,
        n_jobs=-1,
        class_weight="balanced",
    )
    modelo.fit(X_rows, y_rows)

    X_proximo = np.column_stack(
        [
            matriz.mean(axis=0),
            matriz[-10:].mean(axis=0),
            matriz[-50:].mean(axis=0),
            _calcular_atrasos(matriz),
        ]
    )
    probs = modelo.predict_proba(X_proximo)[:, 1]

    return (
        pd.DataFrame(
            {
                "Numero": numeros,
                "Dezena": [f"{n:02d}" for n in numeros],
                "Probabilidade_ML": probs,
            }
        )
        .sort_values("Probabilidade_ML", ascending=False)
        .reset_index(drop=True)
    )


def gerar_sugestao(probs_df: pd.DataFrame, qtd: int, deterministico: bool) -> list[str]:
    """Gera um único jogo pelos maiores scores ou por amostragem ponderada."""
    if deterministico:
        escolhidos = probs_df.head(qtd)["Numero"].tolist()
    else:
        rng = np.random.default_rng()
        pesos = probs_df["Probabilidade_ML"].to_numpy()
        pesos = pesos / pesos.sum()
        escolhidos = rng.choice(
            probs_df["Numero"].to_numpy(),
            size=qtd,
            replace=False,
            p=pesos,
        ).tolist()
    return [f"{n:02d}" for n in sorted(escolhidos)]


def gerar_multiplos_jogos(
    probs_df: pd.DataFrame,
    qtd_dezenas: int,
    qtd_jogos: int,
    deterministico: bool = False,
) -> list[list[str]]:
    """
    Gera múltiplos jogos distintos sem repetição de combinações.
    No modo determinístico, o 1º jogo é o Top-N exato e os seguintes usam amostragem ponderada.
    """
    if qtd_jogos <= 0:
        raise ValueError("A quantidade de jogos deve ser maior que zero.")

    jogos: list[list[str]] = []
    vistos: set[tuple[str, ...]] = set()

    if deterministico:
        primeiro = gerar_sugestao(probs_df, qtd_dezenas, deterministico=True)
        jogos.append(primeiro)
        vistos.add(tuple(primeiro))

    tentativas = 0
    max_tentativas = qtd_jogos * 50
    while len(jogos) < qtd_jogos and tentativas < max_tentativas:
        tentativas += 1
        candidato = gerar_sugestao(probs_df, qtd_dezenas, deterministico=False)
        chave = tuple(candidato)
        if chave not in vistos:
            vistos.add(chave)
            jogos.append(candidato)

    return jogos
