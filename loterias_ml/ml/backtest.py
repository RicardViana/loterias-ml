from dataclasses import dataclass

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier

from loterias_ml.config import LoteriaConfig


@dataclass(frozen=True)
class ResultadoBacktest:
    concursos_avaliados: int
    media_acertos_ml: float
    media_acertos_aleatorio: float
    melhor_acerto_ml: int
    detalhes: pd.DataFrame


def _extrair_features_concurso(
    historico: list[set[int]],
    dezenas_possiveis: list[int],
) -> np.ndarray:
    """Calcula [freq_total, freq_10, freq_50, atraso] usando apenas concursos anteriores."""
    total = len(historico)
    ultimos_10 = historico[-10:]
    ultimos_50 = historico[-50:]
    n10 = max(len(ultimos_10), 1)
    n50 = max(len(ultimos_50), 1)

    linhas = []
    for d in dezenas_possiveis:
        freq_total = sum(1 for s in historico if d in s) / total
        freq_10 = sum(1 for s in ultimos_10 if d in s) / n10
        freq_50 = sum(1 for s in ultimos_50 if d in s) / n50

        atraso = total
        for idx in range(total - 1, -1, -1):
            if d in historico[idx]:
                atraso = total - 1 - idx
                break

        linhas.append([freq_total, freq_10, freq_50, atraso])

    return np.asarray(linhas, dtype=float)


def executar_backtest_oot(
    df: pd.DataFrame,
    cfg: LoteriaConfig,
    concursos_teste: int = 30,
    janela_treino: int = 180,
    simulacoes_aleatorias: int = 50,
    seed: int = 42,
) -> ResultadoBacktest:
    """Executa validação temporal Out-of-Time (ML vs. sorteios aleatórios)."""
    minimo_necessario = concursos_teste + 60
    if len(df) < minimo_necessario:
        raise ValueError(
            f"Histórico insuficiente para backtest (mínimo: {minimo_necessario} concursos)."
        )

    df_ord = df.sort_values("concurso").reset_index(drop=True)
    dezenas_possiveis = list(range(cfg.min_num, cfg.max_num + 1))
    todos_sets = [set(map(int, row)) for row in df_ord["dezenas"]]

    ponto_corte = len(df_ord) - concursos_teste
    inicio_treino = max(50, ponto_corte - janela_treino)

    x_treino_list: list[np.ndarray] = []
    y_treino_list: list[np.ndarray] = []

    for i in range(inicio_treino, ponto_corte):
        feats = _extrair_features_concurso(todos_sets[:i], dezenas_possiveis)
        sorteio_atual = todos_sets[i]
        alvo = np.asarray([1 if d in sorteio_atual else 0 for d in dezenas_possiveis], dtype=int)
        x_treino_list.append(feats)
        y_treino_list.append(alvo)

    x_treino = np.vstack(x_treino_list)
    y_treino = np.concatenate(y_treino_list)

    modelo = RandomForestClassifier(
        n_estimators=150,
        max_depth=6,
        class_weight="balanced",
        random_state=seed,
        n_jobs=-1,
    )
    modelo.fit(x_treino, y_treino)

    rng = np.random.default_rng(seed)
    qtd_escolher = cfg.min_dezenas_aposta
    registros = []

    for i in range(ponto_corte, len(df_ord)):
        feats_teste = _extrair_features_concurso(todos_sets[:i], dezenas_possiveis)
        probs = modelo.predict_proba(feats_teste)[:, 1]

        top_idx = np.argsort(probs)[::-1][:qtd_escolher]
        jogo_ml = {dezenas_possiveis[idx] for idx in top_idx}
        sorteio_real = todos_sets[i]
        acertos_ml = len(jogo_ml & sorteio_real)

        acertos_rand = [
            len(
                set(rng.choice(dezenas_possiveis, size=qtd_escolher, replace=False).tolist())
                & sorteio_real
            )
            for _ in range(simulacoes_aleatorias)
        ]
        media_rand = float(np.mean(acertos_rand))

        registros.append(
            {
                "Concurso": int(df_ord.loc[i, "concurso"]),
                "Data": str(df_ord.loc[i, "data"]),
                "Acertos ML": acertos_ml,
                "Média Aleatório": round(media_rand, 2),
                "Diferença": round(acertos_ml - media_rand, 2),
            }
        )

    detalhes = pd.DataFrame(registros)
    return ResultadoBacktest(
        concursos_avaliados=len(detalhes),
        media_acertos_ml=round(float(detalhes["Acertos ML"].mean()), 2),
        media_acertos_aleatorio=round(float(detalhes["Média Aleatório"].mean()), 2),
        melhor_acerto_ml=int(detalhes["Acertos ML"].max()),
        detalhes=detalhes,
    )
