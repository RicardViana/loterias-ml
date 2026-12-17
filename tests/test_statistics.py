import pandas as pd

from loterias_ml.analytics.statistics import calcular_frequencias
from loterias_ml.config import LOTERIAS


def test_calcular_frequencias_retorna_todas_dezenas():
    cfg = LOTERIAS["Lotofácil"]
    df_fake = pd.DataFrame(
        {
            "concurso": [1, 2, 3],
            "data": ["01/01/2026", "02/01/2026", "03/01/2026"],
            "dezenas": [
                list(range(1, 16)),
                list(range(1, 16)),
                list(range(2, 17)),
            ],
        }
    )

    resultado = calcular_frequencias(df_fake, cfg)

    assert len(resultado) == 25

    dezena_02 = resultado.loc[resultado["Numero"] == 2].iloc[0]
    assert dezena_02["Vezes Sorteada"] == 3
    assert dezena_02["Frequência (%)"] == 100.0
    assert dezena_02["Atraso (concursos)"] == 0

    dezena_01 = resultado.loc[resultado["Numero"] == 1].iloc[0]
    assert dezena_01["Vezes Sorteada"] == 2
    assert dezena_01["Atraso (concursos)"] == 1

    dezena_25 = resultado.loc[resultado["Numero"] == 25].iloc[0]
    assert dezena_25["Vezes Sorteada"] == 0
    assert dezena_25["Atraso (concursos)"] == 3
