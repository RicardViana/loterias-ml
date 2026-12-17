from unittest.mock import MagicMock, patch

import pytest

from loterias_ml.services.api_client import buscar_concurso_especifico, buscar_historico_full


def test_buscar_historico_rejeita_slug_fora_da_allowlist():
    with pytest.raises(ValueError, match="Loteria inválida"):
        buscar_historico_full("../etc/passwd")


@patch("loterias_ml.services.api_client.requests.get")
def test_buscar_historico_filtra_registros_invalidos_e_ordena(mock_get):
    mock_resp = MagicMock()
    mock_resp.json.return_value = [
        {"concurso": 2, "data": "02/01/2026", "dezenas": ["10", "05"]},
        {"concurso": 1, "data": "01/01/2026", "dezenas": ["01", "02"]},
        {"concurso": 3, "data": "03/01/2026", "dezenas": ["99"]},
        {"concurso": 4, "data": "04/01/2026", "dezenas": []},
    ]
    mock_get.return_value = mock_resp

    df = buscar_historico_full("megasena")

    assert df["concurso"].tolist() == [1, 2]
    assert df.iloc[1]["dezenas"] == [5, 10]


def test_buscar_concurso_especifico_rejeita_numero_invalido():
    with pytest.raises(ValueError, match="Número de concurso inválido"):
        buscar_concurso_especifico("megasena", 0)
