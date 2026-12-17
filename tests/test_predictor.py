import numpy as np

from loterias_ml.config import LOTERIAS
from loterias_ml.ml.predictor import (
    calcular_janela_dinamica,
    calcular_probabilidades_ml,
    gerar_multiplos_jogos,
    gerar_sugestao,
)


def _gerar_historico_sintetico(qtd_concursos: int = 65) -> tuple[tuple[int, ...], ...]:
    rng = np.random.default_rng(42)
    return tuple(
        tuple(int(n) for n in sorted(rng.choice(range(1, 26), size=15, replace=False)))
        for _ in range(qtd_concursos)
    )


def test_calcular_janela_dinamica_adapta_por_volante_e_historico():
    mega = LOTERIAS["Mega-Sena"]
    loto = LOTERIAS["Lotofácil"]

    assert calcular_janela_dinamica(3099, mega) == 200
    assert calcular_janela_dinamica(3855, loto) == 480
    assert calcular_janela_dinamica(80, mega) == 30


def test_calcular_probabilidades_ml_estrutura_e_limites():
    cfg = LOTERIAS["Lotofácil"]
    historico = _gerar_historico_sintetico()

    probs_df = calcular_probabilidades_ml(historico, cfg, janela_treino=15)

    assert len(probs_df) == 25
    assert list(probs_df.columns) == ["Numero", "Dezena", "Probabilidade_ML"]
    assert probs_df["Probabilidade_ML"].between(0.0, 1.0).all()


def test_gerar_sugestao_deterministico_e_ponderado():
    cfg = LOTERIAS["Lotofácil"]
    historico = _gerar_historico_sintetico()
    probs_df = calcular_probabilidades_ml(historico, cfg, janela_treino=15)

    sug_det = gerar_sugestao(probs_df, qtd=15, deterministico=True)
    sug_pond = gerar_sugestao(probs_df, qtd=15, deterministico=False)

    assert len(sug_det) == 15
    assert len(set(sug_det)) == 15
    assert sug_det == sorted(sug_det)

    assert len(sug_pond) == 15
    assert len(set(sug_pond)) == 15
    assert sug_pond == sorted(sug_pond)


def test_gerar_multiplos_jogos_sem_repeticao():
    cfg = LOTERIAS["Lotofácil"]
    historico = _gerar_historico_sintetico()
    probs_df = calcular_probabilidades_ml(historico, cfg, janela_treino=15)

    jogos = gerar_multiplos_jogos(probs_df, qtd_dezenas=16, qtd_jogos=5, deterministico=True)

    assert len(jogos) == 5
    assert all(len(j) == 16 for j in jogos)
    assert len({tuple(j) for j in jogos}) == 5
