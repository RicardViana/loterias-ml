import pandas as pd
import pytest

from loterias_ml.services.storage import carregar_historico_parquet, salvar_historico_parquet


def test_salvar_e_carregar_parquet_sem_duplicatas(tmp_path):
    df_inicial = pd.DataFrame(
        {
            "concurso": [2, 1, 2],
            "data": ["02/01/2026", "01/01/2026", "02/01/2026"],
            "dezenas": [[4, 5, 6], [1, 2, 3], [7, 8, 9]],
        }
    )

    salvar_historico_parquet(df_inicial, "megasena", base_dir=tmp_path)
    df_lido = carregar_historico_parquet("megasena", base_dir=tmp_path)

    assert df_lido["concurso"].tolist() == [1, 2]
    assert df_lido.iloc[1]["dezenas"] == [7, 8, 9]


def test_carregar_parquet_inexistente_lanca_erro(tmp_path):
    with pytest.raises(FileNotFoundError):
        carregar_historico_parquet("megasena", base_dir=tmp_path)
