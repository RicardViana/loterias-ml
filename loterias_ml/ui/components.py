import pandas as pd
import plotly.express as px
import streamlit as st

from loterias_ml.config import LOTERIAS, LoteriaConfig, formatar_brl
from loterias_ml.ml.backtest import executar_backtest_oot
from loterias_ml.ml.filters import (
    PERFIS_GERACAO,
    FiltroEstatistico,
    calcular_limites_soma,
    gerar_jogos_personalizados,
    obter_filtro_padrao,
)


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


def _classificar_quadrante(
    row: pd.Series,
    mediana_freq: float,
    mediana_atraso: float,
) -> str:
    quente = row["Vezes Sorteada"] >= mediana_freq
    atrasada = row["Atraso (concursos)"] >= mediana_atraso
    if quente and atrasada:
        return "Quente e Atrasada"
    if quente:
        return "Quente e Recente"
    if atrasada:
        return "Fria e Atrasada"
    return "Fria e Recente"


def render_secao_frequencias(freq_df: pd.DataFrame, cfg: LoteriaConfig) -> None:
    st.subheader("Análise das Dezenas")
    tab_freq, tab_quad = st.tabs(["Ranking de Frequência", "Quadrante Quentes × Frias"])

    with tab_freq:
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

    with tab_quad:
        df_quad = freq_df.copy()
        mediana_freq = float(df_quad["Vezes Sorteada"].median())
        mediana_atraso = float(df_quad["Atraso (concursos)"].median())
        df_quad["Perfil"] = df_quad.apply(
            _classificar_quadrante,
            axis=1,
            mediana_freq=mediana_freq,
            mediana_atraso=mediana_atraso,
        )

        fig_quad = px.scatter(
            df_quad,
            x="Vezes Sorteada",
            y="Atraso (concursos)",
            text="Dezena",
            color="Perfil",
            hover_data=["Frequência (%)"],
            title=f"Frequência × Atraso Atual — {cfg.nome}",
            color_discrete_map={
                "Quente e Atrasada": "#22C55E",
                "Quente e Recente": "#38BDF8",
                "Fria e Atrasada": "#F59E0B",
                "Fria e Recente": "#94A3B8",
            },
        )
        fig_quad.update_traces(textposition="top center", marker={"size": 10})
        fig_quad.add_vline(x=mediana_freq, line_dash="dash", line_color="#64748B")
        fig_quad.add_hline(y=mediana_atraso, line_dash="dash", line_color="#64748B")
        st.plotly_chart(fig_quad, width="stretch")

        st.caption(
            "**Como ler:** as linhas tracejadas marcam as medianas. O quadrante superior direito "
            "(**Quente e Atrasada**, em verde) reúne dezenas historicamente frequentes que estão "
            "há mais concursos sem sair."
        )

    with st.expander("Ver tabela completa de frequências e atrasos"):
        st.dataframe(freq_df.drop(columns=["Numero"]), width="stretch", hide_index=True)


def render_secao_ml(
    probs_df: pd.DataFrame,
    cfg: LoteriaConfig,
    freq_df: pd.DataFrame | None = None,
    ultimas_dezenas: list[int] | None = None,
) -> None:
    st.subheader("Gerador de Jogos (Random Forest)")

    tog1, tog2 = st.columns(2)
    with tog1:
        eh_bolao = st.toggle("Fazer Bolão (dividir em cotas)", value=False)
    with tog2:
        usar_filtros = st.toggle("Aplicar filtros de equilíbrio estatístico", value=True)

    col_n, col_q, col_cotas, col_perfil, col_modo = st.columns([1, 1, 1, 1.3, 1.7])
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

    with col_perfil:
        perfil = st.selectbox("Perfil da aposta", PERFIS_GERACAO)

    with col_modo:
        modo = st.radio(
            "Estratégia de geração",
            ["Amostragem Ponderada pelo ML", "Top Probabilidades (Determinístico)"],
            horizontal=False,
        )

    filtro_padrao = obter_filtro_padrao(cfg, qtd_dezenas)
    filtro_ativo: FiltroEstatistico | None = filtro_padrao if usar_filtros else None
    dezenas_opcoes = [f"{n:02d}" for n in range(cfg.min_num, cfg.max_num + 1)]

    with st.expander("Personalizar filtros estatísticos e dezenas (fixas / excluídas)"):
        c_fix, c_exc = st.columns(2)
        with c_fix:
            fixas_str = st.multiselect(
                "Fixar dezenas obrigatórias",
                options=dezenas_opcoes,
                max_selections=qtd_dezenas,
                help="Estas dezenas aparecerão em todos os jogos gerados.",
            )
        with c_exc:
            opcoes_exc = [d for d in dezenas_opcoes if d not in fixas_str]
            excluidas_str = st.multiselect(
                "Excluir dezenas",
                options=opcoes_exc,
                help="Estas dezenas nunca aparecerão nos jogos gerados.",
            )

        if usar_filtros:
            min_soma_lim, max_soma_lim = calcular_limites_soma(cfg, qtd_dezenas)
            f1, f2 = st.columns(2)
            with f1:
                min_pares, max_pares = st.slider(
                    "Quantidade de números pares",
                    min_value=0,
                    max_value=qtd_dezenas,
                    value=(filtro_padrao.min_pares, filtro_padrao.max_pares),
                    key=f"pares_{cfg.slug}_{qtd_dezenas}",
                )
                max_seq = st.slider(
                    "Máximo de números consecutivos",
                    min_value=1,
                    max_value=qtd_dezenas,
                    value=filtro_padrao.max_sequencia,
                    key=f"seq_{cfg.slug}_{qtd_dezenas}",
                )
            with f2:
                min_soma, max_soma = st.slider(
                    "Faixa de soma das dezenas",
                    min_value=min_soma_lim,
                    max_value=max_soma_lim,
                    value=(filtro_padrao.min_soma, filtro_padrao.max_soma),
                    key=f"soma_{cfg.slug}_{qtd_dezenas}",
                )
                min_rep: int | None = None
                max_rep: int | None = None
                if cfg.slug == "lotofacil" and ultimas_dezenas:
                    min_rep, max_rep = st.slider(
                        "Repetidas do último concurso",
                        min_value=0,
                        max_value=min(qtd_dezenas, len(ultimas_dezenas)),
                        value=(
                            filtro_padrao.min_repetidas or 8,
                            filtro_padrao.max_repetidas or 10,
                        ),
                        key=f"rep_{cfg.slug}_{qtd_dezenas}",
                    )

            filtro_ativo = FiltroEstatistico(
                min_pares=min_pares,
                max_pares=max_pares,
                min_soma=min_soma,
                max_soma=max_soma,
                max_sequencia=max_seq,
                min_repetidas=min_rep,
                max_repetidas=max_rep,
            )
        else:
            st.caption("Ative o botão **Aplicar filtros de equilíbrio estatístico** para ajustar.")

    fixas = [int(d) for d in fixas_str]
    excluidas = [int(d) for d in excluidas_str]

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
            "(se passar nos filtros) e os demais usam amostragem ponderada sem repetição."
        )

    if st.button("Gerar jogos", type="primary"):
        try:
            jogos, faltantes = gerar_jogos_personalizados(
                probs_df=probs_df,
                qtd_dezenas=qtd_dezenas,
                qtd_jogos=qtd_jogos,
                deterministico=deterministico,
                perfil=perfil,
                freq_df=freq_df,
                fixas=fixas,
                excluidas=excluidas,
                filtro=filtro_ativo,
                ultimas_dezenas=ultimas_dezenas,
            )
        except ValueError as err:
            st.error(str(err))
            return

        if not jogos:
            st.warning(
                "Nenhum jogo atendeu aos filtros escolhidos. Tente ampliar as faixas de "
                "pares, soma ou sequência no expander de personalização."
            )
            return

        if faltantes > 0:
            st.warning(
                f"Os filtros estão restritivos: foram encontrados **{len(jogos)}** de "
                f"**{qtd_jogos}** jogos solicitados."
            )

        if eh_bolao and qtd_cotas is not None:
            valor_cota = cfg.calcular_valor_por_pessoa(qtd_dezenas, len(jogos), qtd_cotas)
            valor_real = cfg.calcular_valor_total(qtd_dezenas, len(jogos))
            avaliacao = cfg.avaliar_bolao_caixa(qtd_dezenas, len(jogos), qtd_cotas)
            tipo_bolao = "Bolão Oficial CAIXA" if avaliacao.oficial_caixa else "Bolão Informal"
            resumo_custo = (
                f"{tipo_bolao} com **{qtd_cotas} pessoas** — "
                f"**Total: {formatar_brl(valor_real)}** "
                f"(**{formatar_brl(valor_cota)} por pessoa**)"
            )
            cabecalho_txt = (
                f"{cfg.nome} ({tipo_bolao} — {qtd_cotas} pessoas) — "
                f"{len(jogos)} jogo(s) de {qtd_dezenas} números | Perfil: {perfil}\n"
                f"Valor unitário: {formatar_brl(faixa.valor)} | "
                f"Valor total: {formatar_brl(valor_real)} | "
                f"Valor por pessoa: {formatar_brl(valor_cota)}\n\n"
            )
        else:
            valor_real = cfg.calcular_valor_total(qtd_dezenas, len(jogos))
            resumo_custo = f"**Valor final: {formatar_brl(valor_real)}**"
            cabecalho_txt = (
                f"{cfg.nome} — {len(jogos)} jogo(s) de {qtd_dezenas} números | Perfil: {perfil}\n"
                f"Valor unitário: {formatar_brl(faixa.valor)} | "
                f"Valor total: {formatar_brl(valor_real)}\n\n"
            )

        st.success(
            f"**{len(jogos)} jogo(s) de {qtd_dezenas} números** gerados para a {cfg.nome} "
            f"({perfil}) — {resumo_custo}"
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


def render_secao_backtest(df: pd.DataFrame, cfg: LoteriaConfig) -> None:
    st.subheader("Validação do Modelo (Backtesting Out-of-Time)")
    with st.expander("Comparar Random Forest vs. Sorteios Aleatórios (últimos 30 concursos)"):
        st.caption(
            "Treina o modelo exclusivamente com concursos anteriores ao período de teste "
            "(sem vazamento de dados) e compara o Top-N previsto contra a média de "
            "50 jogos aleatórios em cada concurso."
        )
        if st.button("Executar validação Out-of-Time", key=f"btn_bt_{cfg.slug}"):
            with st.spinner("Avaliando últimos 30 concursos..."):
                res = executar_backtest_oot(df, cfg, concursos_teste=30)

            diff = round(res.media_acertos_ml - res.media_acertos_aleatorio, 2)
            c1, c2, c3 = st.columns(3)
            c1.metric("Média de acertos (ML)", f"{res.media_acertos_ml:.2f}", delta=f"{diff:+.2f}")
            c2.metric("Média de acertos (Aleatório)", f"{res.media_acertos_aleatorio:.2f}")
            c3.metric("Melhor marca do ML", f"{res.melhor_acerto_ml} acertos")

            fig_bt = px.line(
                res.detalhes,
                x="Concurso",
                y=["Acertos ML", "Média Aleatório"],
                title=f"Backtest OOT — {cfg.nome} ({res.concursos_avaliados} concursos)",
                color_discrete_map={"Acertos ML": "#22C55E", "Média Aleatório": "#94A3B8"},
            )
            st.plotly_chart(fig_bt, width="stretch")
            st.dataframe(res.detalhes, width="stretch", hide_index=True)
