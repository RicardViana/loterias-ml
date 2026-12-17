import pandas as pd

from loterias_ml.config import LoteriaConfig


def calcular_frequencias(df: pd.DataFrame, cfg: LoteriaConfig) -> pd.DataFrame:
    """Calcula total de aparições, frequência percentual e atraso atual por dezena."""
    todos_numeros = list(range(cfg.min_num, cfg.max_num + 1))
    contagem = {n: 0 for n in todos_numeros}
    ultimo_indice = {n: -1 for n in todos_numeros}

    for idx, row in df.iterrows():
        for d in row["dezenas"]:
            if d in contagem:
                contagem[d] += 1
                ultimo_indice[d] = idx

    total_concursos = len(df)
    freq_df = pd.DataFrame(
        [
            {
                "Dezena": f"{n:02d}",
                "Numero": n,
                "Vezes Sorteada": contagem[n],
                "Frequência (%)": round((contagem[n] / total_concursos) * 100, 2),
                "Atraso (concursos)": (
                    total_concursos - 1 - ultimo_indice[n]
                    if ultimo_indice[n] != -1
                    else total_concursos
                ),
            }
            for n in todos_numeros
        ]
    )
    return freq_df.sort_values("Vezes Sorteada", ascending=False).reset_index(drop=True)
