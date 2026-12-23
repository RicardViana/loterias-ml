import streamlit as st

from loterias_ml.analytics.statistics import calcular_frequencias
from loterias_ml.config import LoteriaConfig
from loterias_ml.ml.predictor import calcular_janela_dinamica, calcular_probabilidades_ml
from loterias_ml.services.storage import carregar_historico_parquet
from loterias_ml.ui.components import (
    render_info_jogo,
    render_pagina_conferidor,
    render_pagina_conferidor_planilha,
    render_resumo_concursos,
    render_secao_backtest,
    render_secao_frequencias,
    render_secao_ml,
    render_sidebar,
    render_sidebar_modelo,
)

st.set_page_config(
    page_title="Loterias ML",
    page_icon="🍀",
    layout="wide",
    initial_sidebar_state="collapsed",
)


@st.cache_data(ttl=3600)
def carregar_dados_cached(slug: str):
    return carregar_historico_parquet(slug)


@st.cache_data(ttl=3600)
def calcular_frequencias_cached(_df, cfg: LoteriaConfig, total_concursos: int):
    _ = total_concursos
    return calcular_frequencias(_df, cfg)


@st.cache_resource(show_spinner=False)
def treinar_modelo_cached(
    dezenas_tuple: tuple[tuple[int, ...], ...],
    cfg: LoteriaConfig,
    janela: int,
):
    return calcular_probabilidades_ml(dezenas_tuple, cfg, janela_treino=janela)


def main() -> None:
    st.title("Análise de Loterias com Machine Learning")
    st.caption(
        "Aviso: sorteios de loteria são eventos aleatórios independentes. "
        "Projeto voltado para estudo de engenharia de dados, segurança e ciência de dados."
    )

    pagina, cfg = render_sidebar()

    try:
        df = carregar_dados_cached(cfg.slug)
    except FileNotFoundError as exc:
        st.error(str(exc))
        st.stop()

    janela_dinamica = calcular_janela_dinamica(len(df), cfg)
    render_sidebar_modelo(janela_dinamica, len(df), cfg)

    freq_df = calcular_frequencias_cached(df, cfg, len(df))
    with st.spinner("Carregando modelo..."):
        dezenas_tuple = tuple(tuple(d) for d in df["dezenas"])
        probs_df = treinar_modelo_cached(dezenas_tuple, cfg, janela_dinamica)

    if pagina == "Conferir Jogos":
        render_pagina_conferidor(df, cfg, freq_df, probs_df)
        return

    if pagina == "Conferir Jogos (Planilha)":
        render_pagina_conferidor_planilha(df, cfg, freq_df, probs_df)
        return

    render_info_jogo(cfg)

    st.divider()
    render_resumo_concursos(df)

    st.divider()
    render_secao_frequencias(freq_df, cfg)

    st.divider()
    ultimas_dezenas = [int(d) for d in df.iloc[-1]["dezenas"]]
    render_secao_ml(
        probs_df,
        cfg,
        freq_df=freq_df,
        ultimas_dezenas=ultimas_dezenas,
    )

    st.divider()
    render_secao_backtest(df, cfg)


if __name__ == "__main__":
    main()
