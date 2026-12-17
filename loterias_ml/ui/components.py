import pandas as pd
import plotly.express as px
import streamlit as st

from loterias_ml.config import LOTERIAS, LoteriaConfig, formatar_brl
from loterias_ml.ml.predictor import gerar_multiplos_jogos


def render_sidebar() -> LoteriaConfig:
    with st.sidebar:
        st.header("Configurações")
        loteria_nome = st.selectbox("Escolha a loteria", list(LOTERIAS.keys()))
        cfg = LOTERIAS[loteria_nome]

        st.divider()
        st.caption(
            "Modo **Read-Only**: leitura direta de arquivos Parquet "
            "atualizados automaticamente via GitHub Actions."
        )
    return cfg


def render_sidebar_modelo(janela_dinamica: int, total_concursos: int, cfg: LoteriaConfig) -> None:
    """Exibe na sidebar o resumo técnico do modelo e a janela dinâmica calculada."""
    n_dezenas = cfg.max_num - cfg.min_num + 1
    amostras = janela_dinamica * n_dezenas
    percentual = (janela_dinamica / total_concursos) * 100

    with st.sidebar:
        st.divider()
        st.caption(
            "**Modelo de ML:** `RandomForestClassifier` (150 árvores, `max_depth=6`, "
            "`class_weight='balanced'`).\n\n"
            f"**Janela dinâmica:** últimos **{janela_dinamica}** concursos "
            f"({percentual:.1f}% do histórico • {amostras:,} amostras).\n\n"
            "**Variáveis usadas:** frequência histórica total, frequência nos últimos 10 e 50 "
            "concursos e atraso atual de cada dezena."
        )


def render_info_jogo(cfg: LoteriaConfig) -> None:
    """Exibe explicação, regras principais, bolão, comparativo, tabela oficial e link CAIXA."""
    faixa_min = cfg.faixas[0]

    with st.container(border=True):
        topo_esq, topo_dir = st.columns([3, 1], vertical_alignment="center")
        with topo_esq:
            st.subheader(f"Sobre a {cfg.nome}")
            st.write(cfg.descricao)
        with topo_dir:
            st.link_button(
                "Regras completas (CAIXA)",
                cfg.url_oficial,
                width="stretch",
            )

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Volante", f"{cfg.min_num:02d} a {cfg.max_num:02d}")
        c2.metric("Dezenas por jogo", f"{cfg.min_dezenas_aposta} a {cfg.max_dezenas_aposta}")
        c3.metric("Aposta mínima", formatar_brl(cfg.valor_minimo))
        c4.metric("Probabilidade (mín.)", faixa_min.prob_principal)

        st.caption(f"**Sorteios:** {cfg.sorteios} | **Premiação:** {cfg.premiacao_resumo}")
        st.info(f"**Bolão e Cotas:** {cfg.bolao_resumo}")

        with st.expander("Mais jogos simples vs. Menos jogos com mais números: qual vale mais?"):
            st.markdown(cfg.comparativo_resumo)

        with st.expander("Ver tabela oficial de valores e probabilidades"):
            tabela_faixas = pd.DataFrame(
                [
                    {
                        "Dezenas": f.qtd_dezenas,
                        "Valor da Aposta": formatar_brl(f.valor),
                        "Probabilidade Principal": f.prob_principal,
                        "Demais Faixas": f.prob_secundarias,
                    }
                    for f in cfg.faixas
                ]
            )
            st.dataframe(tabela_faixas, width="stretch", hide_index=True)


def render_resumo_concursos(df: pd.DataFrame) -> None:
    ultimo = df.iloc[-1]
    col1, col2, col3 = st.columns(3)
    col1.metric("Total de Concursos", len(df))
    col2.metric("Último Concurso", f"#{ultimo['concurso']} ({ultimo['data']})")
    col3.metric("Últimas Dezenas", " - ".join(f"{d:02d}" for d in sorted(ultimo["dezenas"])))


def render_secao_frequencias(freq_df: pd.DataFrame, cfg: LoteriaConfig) -> None:
    st.subheader("Principais números sorteados")
    top_n = st.slider(
        "Quantas dezenas exibir no gráfico",
        10,
        len(freq_df),
        min(20, len(freq_df)),
    )

    df_top = freq_df.head(top_n)
    fig = px.bar(
        df_top,
        x="Dezena",
        y="Vezes Sorteada",
        hover_data=["Frequência (%)", "Atraso (concursos)"],
        title=f"Top {top_n} dezenas mais sorteadas — {cfg.nome}",
        color_discrete_sequence=["#22C55E"],
    )
    fig.update_xaxes(
        type="category",
        categoryorder="array",
        categoryarray=df_top["Dezena"].tolist(),
        dtick=1,
    )
    st.plotly_chart(fig, width="stretch")

    with st.expander("Ver tabela completa de frequências e atrasos"):
        st.dataframe(freq_df.drop(columns=["Numero"]), width="stretch", hide_index=True)


def render_secao_ml(probs_df: pd.DataFrame, cfg: LoteriaConfig) -> None:
    st.subheader("Gerador de Jogos (Random Forest)")

    eh_bolao = st.toggle("Fazer Bolão (dividir em cotas)", value=False)

    col_n, col_q, col_cotas, col_modo = st.columns([1, 1, 1, 2])
    with col_n:
        qtd_dezenas = int(
            st.number_input(
                "Números por jogo",
                min_value=cfg.min_dezenas_aposta,
                max_value=cfg.max_dezenas_aposta,
                value=cfg.min_dezenas_aposta,
                step=1,
            )
        )

    with col_q:
        qtd_jogos = int(
            st.number_input(
                "Quantidade de jogos",
                min_value=1,
                max_value=100,
                value=3,
                step=1,
                help="Livre de 1 a 100 jogos.",
            )
        )

    qtd_cotas: int | None = None
    with col_cotas:
        if eh_bolao:
            qtd_cotas = int(
                st.number_input(
                    "Quantidade de cotas / pessoas",
                    min_value=2,
                    max_value=100,
                    value=2,
                    step=1,
                    help="Livre de 2 a 100 pessoas/cotas (inicia no mínimo oficial: 2).",
                )
            )
        else:
            st.number_input("Quantidade de cotas / pessoas", value=1, disabled=True)

    with col_modo:
        modo = st.radio(
            "Estratégia de geração",
            ["Amostragem Ponderada pelo ML", "Top Probabilidades (Determinístico)"],
            horizontal=False,
        )

    faixa = cfg.obter_faixa(qtd_dezenas)
    valor_total = cfg.calcular_valor_total(qtd_dezenas, qtd_jogos)

    if eh_bolao and qtd_cotas is not None:
        valor_cota = cfg.calcular_valor_por_pessoa(qtd_dezenas, qtd_jogos, qtd_cotas)
        m1, m2, m3 = st.columns(3)
        m1.metric("Valor por jogo", formatar_brl(faixa.valor))
        m2.metric("Valor total do bolão", formatar_brl(valor_total))
        m3.metric(f"Valor por pessoa ({qtd_cotas}x)", formatar_brl(valor_cota))

        avaliacao = cfg.avaliar_bolao_caixa(qtd_dezenas, qtd_jogos, qtd_cotas)
        if avaliacao.oficial_caixa:
            st.success(
                "**Compatível com Bolão Oficial CAIXA:** cabe em 1 recibo oficial na lotérica "
                "com comprovante individual por cota (sem taxa se montado pelo grupo)."
            )
        else:
            motivos_txt = "; ".join(avaliacao.motivos)
            st.warning(
                f"**Bolão Informal:** fora da regra de 1 recibo oficial da CAIXA ({motivos_txt}). "
                "Você pode registrar os jogos normalmente e dividir o valor entre o grupo, ou "
                "aumentar a quantidade de números por jogo para liberar mais cotas oficiais."
            )
    else:
        m1, m2 = st.columns(2)
        m1.metric("Valor por jogo", formatar_brl(faixa.valor))
        m2.metric("Valor final estimado", formatar_brl(valor_total))

    deterministico = modo == "Top Probabilidades (Determinístico)"
    if deterministico and qtd_jogos > 1:
        st.caption(
            "No modo determinístico com múltiplos jogos, o Jogo 1 exibe o Top-N exato "
            "e os demais usam amostragem ponderada sem repetição."
        )

    if st.button("Gerar jogos", type="primary"):
        jogos = gerar_multiplos_jogos(
            probs_df,
            qtd_dezenas=qtd_dezenas,
            qtd_jogos=qtd_jogos,
            deterministico=deterministico,
        )

        if eh_bolao and qtd_cotas is not None:
            valor_cota = cfg.calcular_valor_por_pessoa(qtd_dezenas, qtd_jogos, qtd_cotas)
            avaliacao = cfg.avaliar_bolao_caixa(qtd_dezenas, qtd_jogos, qtd_cotas)
            tipo_bolao = "Bolão Oficial CAIXA" if avaliacao.oficial_caixa else "Bolão Informal"
            resumo_custo = (
                f"{tipo_bolao} com **{qtd_cotas} pessoas** — "
                f"**Total: {formatar_brl(valor_total)}** "
                f"(**{formatar_brl(valor_cota)} por pessoa**)"
            )
            cabecalho_txt = (
                f"{cfg.nome} ({tipo_bolao} — {qtd_cotas} pessoas) — "
                f"{len(jogos)} jogo(s) de {qtd_dezenas} números\n"
                f"Valor unitário: {formatar_brl(faixa.valor)} | "
                f"Valor total: {formatar_brl(valor_total)} | "
                f"Valor por pessoa: {formatar_brl(valor_cota)}\n\n"
            )
        else:
            resumo_custo = f"**Valor final: {formatar_brl(valor_total)}**"
            cabecalho_txt = (
                f"{cfg.nome} — {len(jogos)} jogo(s) de {qtd_dezenas} números\n"
                f"Valor unitário: {formatar_brl(faixa.valor)} | "
                f"Valor total: {formatar_brl(valor_total)}\n\n"
            )

        st.success(
            f"**{len(jogos)} jogo(s) de {qtd_dezenas} números** gerados para a {cfg.nome} — "
            f"{resumo_custo}"
        )

        linhas_export = []
        for idx, jogo in enumerate(jogos, start=1):
            dezenas_fmt = "  •  ".join(jogo)
            st.markdown(f"**Jogo {idx:02d}:** `{dezenas_fmt}`")
            linhas_export.append(f"Jogo {idx:02d}: {' - '.join(jogo)}")

        st.download_button(
            "Baixar jogos (.txt)",
            data=cabecalho_txt + "\n".join(linhas_export),
            file_name=f"jogos_{cfg.slug}.txt",
            mime="text/plain",
        )

    with st.expander("Ver ranking de probabilidades calculado pelo modelo"):
        tabela = probs_df[["Dezena", "Probabilidade_ML"]].copy()
        tabela["Probabilidade_ML"] = (tabela["Probabilidade_ML"] * 100).round(2)
        tabela.rename(columns={"Probabilidade_ML": "Score ML (%)"}, inplace=True)
        st.dataframe(tabela, width="stretch", hide_index=True)
