import numpy as np
import pandas as pd
import pytest

from loterias_ml.config import LOTERIAS
from loterias_ml.etl.notifier import enviar_email, montar_email
from loterias_ml.ml.backtest import executar_backtest_oot


def _gerar_historico_sintetico(qtd: int = 90) -> pd.DataFrame:
    rng = np.random.default_rng(123)
    linhas = []
    for i in range(1, qtd + 1):
        dezenas = sorted(rng.choice(range(1, 26), size=15, replace=False).tolist())
        linhas.append({"concurso": i, "data": "01/01/2026", "dezenas": dezenas})
    return pd.DataFrame(linhas)


def test_backtest_oot_executa_e_retorna_metricas() -> None:
    cfg = LOTERIAS["Lotofácil"]
    df = _gerar_historico_sintetico(90)

    res = executar_backtest_oot(
        df,
        cfg,
        concursos_teste=10,
        janela_treino=20,
        simulacoes_aleatorias=10,
    )

    assert res.concursos_avaliados == 10
    assert len(res.detalhes) == 10
    assert 0 <= res.media_acertos_ml <= 15
    assert 0 <= res.media_acertos_aleatorio <= 15


def test_backtest_oot_erro_historico_curto() -> None:
    cfg = LOTERIAS["Lotofácil"]
    df = _gerar_historico_sintetico(20)
    with pytest.raises(ValueError, match="Histórico insuficiente"):
        executar_backtest_oot(df, cfg, concursos_teste=30)


def test_notifier_ignora_sem_credenciais(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("EMAIL_USER", raising=False)
    monkeypatch.delenv("EMAIL_PASS", raising=False)
    assert enviar_email("sucesso") is False


def test_notifier_monta_email_erro() -> None:
    assunto, corpo = montar_email("erro")
    assert "Falha" in assunto
    assert "actions" in corpo
