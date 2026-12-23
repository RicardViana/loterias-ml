import io

import pandas as pd

from loterias_ml.analytics.checker import (
    analisar_coletivo_planilha,
    conferir_e_analisar_jogo,
    ler_planilha_jogos,
)
from loterias_ml.config import LOTERIAS


def _df_exemplo_mega() -> pd.DataFrame:
    return pd.DataFrame(
        [
            {"concurso": 1, "data": "01/01/2026", "dezenas": [1, 2, 3, 4, 5, 6]},
            {"concurso": 2, "data": "04/01/2026", "dezenas": [10, 20, 30, 40, 50, 60]},
        ]
    )


def test_conferir_e_analisar_jogo_quadra():
    cfg = LOTERIAS["Mega-Sena"]
    df = _df_exemplo_mega()

    res = conferir_e_analisar_jogo([10, 20, 30, 40, 45, 55], df, 2, cfg)

    assert res.acertos == 4
    assert res.premiado is True
    assert res.faixa_premiacao == "Quadra"
    assert res.dezenas_acertadas == [10, 20, 30, 40]
    assert res.historico_premiacoes["Quadra"] == 1
    assert len(res.dicas) > 0


def test_ler_planilha_jogos_ignora_vazias_e_detecta_duplicado():
    cfg = LOTERIAS["Mega-Sena"]
    dados = pd.DataFrame(
        [
            [None, "Nome", 1, 2, 3, 4, 5, 6, 7],
            [None, "Matias", 9, 28, 30, 41, 44, 42, None],
            [None, "Jose", 9, 28, 30, 41, 44, 42, None],
            [None, "Ricardo", None, None, None, None, None, None, None],
        ]
    )
    buffer = io.BytesIO()
    dados.to_excel(buffer, index=False, header=False)
    buffer.seek(0)

    jogos, vazias = ler_planilha_jogos(buffer, "Jogo Mega.xlsx", cfg)

    assert len(jogos) == 2
    assert vazias == 1
    assert jogos[0].valido is True
    assert jogos[0].duplicado_de is None
    assert jogos[1].duplicado_de is not None

    df = _df_exemplo_mega()
    pares = [(j, conferir_e_analisar_jogo(j.dezenas, df, 2, cfg)) for j in jogos]
    coletivo = analisar_coletivo_planilha(pares, cfg)
    assert coletivo["qtd_duplicados"] == 1
