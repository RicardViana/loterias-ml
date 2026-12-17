from unittest.mock import patch

import pandas as pd

from loterias_ml.etl.pipeline import atualizar_loteria
from loterias_ml.services.storage import carregar_historico_parquet, salvar_historico_parquet


@patch("loterias_ml.etl.pipeline.buscar_historico_full")
def test_atualizar_loteria_faz_carga_full_quando_arquivo_nao_existe(mock_full, tmp_path):
    mock_full.return_value = pd.DataFrame(
        {
            "concurso": [1, 2],
            "data": ["01/01/2026", "02/01/2026"],
            "dezenas": [[1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12]],
        }
    )

    inseridos = atualizar_loteria("megasena", base_dir=tmp_path, intervalo_segundos=0)

    assert inseridos == 2
    df_salvo = carregar_historico_parquet("megasena", base_dir=tmp_path)
    assert df_salvo["concurso"].tolist() == [1, 2]


@patch("loterias_ml.etl.pipeline.buscar_concurso_especifico")
@patch("loterias_ml.etl.pipeline.buscar_ultimo_concurso")
def test_atualizar_loteria_faz_carga_incremental(mock_ultimo, mock_especifico, tmp_path):
    df_base = pd.DataFrame(
        {
            "concurso": [1, 2],
            "data": ["01/01/2026", "02/01/2026"],
            "dezenas": [[1, 2, 3, 4, 5, 6], [7, 8, 9, 10, 11, 12]],
        }
    )
    salvar_historico_parquet(df_base, "megasena", base_dir=tmp_path)

    mock_ultimo.return_value = {
        "concurso": 4,
        "data": "04/01/2026",
        "dezenas": [19, 20, 21, 22, 23, 24],
    }
    mock_especifico.return_value = {
        "concurso": 3,
        "data": "03/01/2026",
        "dezenas": [13, 14, 15, 16, 17, 18],
    }

    inseridos = atualizar_loteria("megasena", base_dir=tmp_path, intervalo_segundos=0)

    assert inseridos == 2
    mock_especifico.assert_called_once_with("megasena", 3)
    df_final = carregar_historico_parquet("megasena", base_dir=tmp_path)
    assert df_final["concurso"].tolist() == [1, 2, 3, 4]
