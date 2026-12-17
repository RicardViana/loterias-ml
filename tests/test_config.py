import pytest

from loterias_ml.config import LOTERIAS, formatar_brl


def test_calculo_valor_total_megasena_e_lotofacil():
    mega = LOTERIAS["Mega-Sena"]
    loto = LOTERIAS["Lotofácil"]

    assert mega.calcular_valor_total(qtd_dezenas=6, qtd_jogos=3) == 18.0
    assert mega.calcular_valor_total(qtd_dezenas=7, qtd_jogos=2) == 84.0
    assert loto.calcular_valor_total(qtd_dezenas=15, qtd_jogos=4) == 14.0
    assert loto.calcular_valor_total(qtd_dezenas=16, qtd_jogos=2) == 112.0


def test_avaliacao_bolao_oficial_e_informal():
    mega = LOTERIAS["Mega-Sena"]

    # 3 jogos de 7 números para 12 pessoas -> R$ 126,00 (R$ 10,50/pessoa) = Oficial CAIXA
    av_oficial = mega.avaliar_bolao_caixa(qtd_dezenas=7, qtd_jogos=3, qtd_cotas=12)
    assert av_oficial.oficial_caixa is True
    assert av_oficial.motivos == ()

    # 24 jogos de 6 números para 12 pessoas -> R$ 144,00 (R$ 12,00/pessoa) = Informal
    av_informal = mega.avaliar_bolao_caixa(qtd_dezenas=6, qtd_jogos=24, qtd_cotas=12)
    assert av_informal.oficial_caixa is False
    assert len(av_informal.motivos) == 2
    assert mega.calcular_valor_por_pessoa(6, 24, 12) == 12.0


def test_faixa_ou_cotas_invalidas_lanca_erro():
    mega = LOTERIAS["Mega-Sena"]

    with pytest.raises(ValueError, match="Quantidade de dezenas inválida"):
        mega.obter_faixa(5)

    with pytest.raises(ValueError, match="maior que zero"):
        mega.calcular_valor_por_pessoa(6, 3, 0)


def test_formatar_brl():
    assert formatar_brl(3.5) == "R$ 3,50"
    assert formatar_brl(1260.0) == "R$ 1.260,00"
