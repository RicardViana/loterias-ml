from collections import Counter
from dataclasses import dataclass
from typing import Any

import pandas as pd

from loterias_ml.config import LoteriaConfig
from loterias_ml.ml.filters import maior_sequencia_consecutiva, obter_filtro_padrao

FAIXAS_PREMIACAO: dict[str, dict[int, str]] = {
    "megasena": {
        6: "Sena (Prêmio Principal)",
        5: "Quina",
        4: "Quadra",
    },
    "lotofacil": {
        15: "15 Acertos (Prêmio Principal)",
        14: "14 Acertos",
        13: "13 Acertos",
        12: "12 Acertos",
        11: "11 Acertos",
    },
    "quina": {
        5: "Quina (Prêmio Principal)",
        4: "Quadra",
        3: "Terno",
        2: "Duque",
    },
    "lotomania": {
        20: "20 Acertos (Prêmio Principal)",
        19: "19 Acertos",
        18: "18 Acertos",
        17: "17 Acertos",
        16: "16 Acertos",
        15: "15 Acertos",
        0: "0 Acertos (Premiado)",
    },
}


@dataclass(frozen=True)
class AnaliseJogo:
    dezenas: list[int]
    qtd_dezenas: int
    acertos: int
    dezenas_acertadas: list[int]
    faixa_premiacao: str
    premiado: bool
    qtd_pares: int
    qtd_impares: int
    soma: int
    faixa_soma_ideal: tuple[int, int]
    faixa_pares_ideal: tuple[int, int]
    maior_sequencia: int
    max_sequencia_ideal: int
    repetidas_anterior: int | None
    qtd_baixas: int
    qtd_altas: int
    qtd_quentes: int
    qtd_atrasadas: int
    score_ml_medio: float | None
    pontuacao_equilibrio: int
    historico_premiacoes: dict[str, int]
    dicas: list[str]


@dataclass(frozen=True)
class JogoPlanilha:
    linha: int
    nome: str
    dezenas: list[int]
    valido: bool
    motivo_invalido: str | None
    duplicado_de: str | None


def classificar_premiacao(slug: str, acertos: int) -> tuple[str, bool]:
    """Retorna o nome da faixa de premiação e se o jogo foi premiado."""
    mapa = FAIXAS_PREMIACAO.get(slug, {})
    if acertos in mapa:
        return mapa[acertos], True
    return "Sem premiação", False


def _gerar_dicas_jogo(
    cfg: LoteriaConfig,
    qtd_pares: int,
    faixa_pares: tuple[int, int],
    soma: int,
    faixa_soma: tuple[int, int],
    maior_seq: int,
    max_seq: int,
    qtd_baixas: int,
    qtd_dezenas: int,
    qtd_quentes: int,
    qtd_atrasadas: int,
    repetidas_anterior: int | None,
) -> tuple[list[str], int]:
    """Gera dicas práticas e uma nota de equilíbrio estatístico (0 a 100)."""
    dicas: list[str] = []
    pontos = 100

    if faixa_pares[0] <= qtd_pares <= faixa_pares[1]:
        dicas.append(
            f"Equilíbrio Par/Ímpar adequado ({qtd_pares} pares e "
            f"{qtd_dezenas - qtd_pares} ímpares)."
        )
    else:
        pontos -= 25
        dicas.append(
            f"Desequilíbrio Par/Ímpar ({qtd_pares} pares). "
            f"O padrão mais frequente para {qtd_dezenas} dezenas fica entre "
            f"{faixa_pares[0]} e {faixa_pares[1]} pares."
        )

    if faixa_soma[0] <= soma <= faixa_soma[1]:
        dicas.append(f"Soma das dezenas ({soma}) dentro da zona central esperada.")
    elif soma < faixa_soma[0]:
        pontos -= 25
        dicas.append(
            f"Soma baixa ({soma}; ideal entre {faixa_soma[0]} e {faixa_soma[1]}). "
            "Jogos muito concentrados em números baixos (ex.: datas de 01 a 31) "
            "tendem a dividir o prêmio com mais apostadores."
        )
    else:
        pontos -= 25
        dicas.append(
            f"Soma alta ({soma}; ideal entre {faixa_soma[0]} e {faixa_soma[1]}). "
            "Considere distribuir melhor entre dezenas baixas e altas."
        )

    if maior_seq <= max_seq:
        dicas.append(f"Sem sequências excessivas (maior sequência: {maior_seq}).")
    else:
        pontos -= 20
        dicas.append(
            f"Sequência longa detectada ({maior_seq} números consecutivos). "
            f"Para {qtd_dezenas} dezenas, o recomendado é no máximo {max_seq}."
        )

    proporcao_baixas = qtd_baixas / qtd_dezenas
    if proporcao_baixas >= 0.8 or proporcao_baixas <= 0.2:
        pontos -= 15
        dicas.append(
            f"Concentração forte em uma metade do volante ({qtd_baixas} baixas × "
            f"{qtd_dezenas - qtd_baixas} altas). Tente espalhar mais as dezenas."
        )

    if cfg.slug == "lotofacil" and repetidas_anterior is not None:
        if 8 <= repetidas_anterior <= 10:
            dicas.append(
                f"Repetidas do concurso anterior ({repetidas_anterior}) dentro "
                "da faixa histórica mais comum da Lotofácil (8 a 10)."
            )
        else:
            pontos -= 15
            dicas.append(
                f"Você repetiu {repetidas_anterior} dezenas do concurso anterior "
                "(na Lotofácil, o mais comum é repetir entre 8 e 10)."
            )

    if qtd_quentes == 0:
        dicas.append("Nenhuma dezena 'Quente' (acima da mediana histórica) foi incluída.")
    elif qtd_atrasadas == 0:
        dicas.append("Nenhuma dezena 'Atrasada' foi incluída — jogo focado em saídas recentes.")
    else:
        dicas.append(
            f"Boa mescla de perfil histórico: {qtd_quentes} dezena(s) quente(s) e "
            f"{qtd_atrasadas} atrasada(s)."
        )

    return dicas, max(0, pontos)


def conferir_e_analisar_jogo(
    dezenas: list[int],
    df_historico: pd.DataFrame,
    concurso_alvo: int,
    cfg: LoteriaConfig,
    freq_df: pd.DataFrame | None = None,
    probs_df: pd.DataFrame | None = None,
) -> AnaliseJogo:
    """Confere um jogo no concurso escolhido, no histórico completo e gera análise + dicas."""
    dezenas_ord = sorted({int(d) for d in dezenas})
    qtd = len(dezenas_ord)
    set_jogo = set(dezenas_ord)

    df_ord = df_historico.sort_values("concurso").reset_index(drop=True)
    idx_lista = df_ord.index[df_ord["concurso"] == concurso_alvo].tolist()
    if not idx_lista:
        raise ValueError(f"Concurso #{concurso_alvo} não encontrado no histórico.")

    idx_alvo = idx_lista[0]
    sorteadas = {int(d) for d in df_ord.loc[idx_alvo, "dezenas"]}
    acertadas = sorted(set_jogo & sorteadas)
    acertos = len(acertadas)
    faixa_txt, premiado = classificar_premiacao(cfg.slug, acertos)

    repetidas_anterior: int | None = None
    if idx_alvo > 0:
        anteriores = {int(d) for d in df_ord.loc[idx_alvo - 1, "dezenas"]}
        repetidas_anterior = len(set_jogo & anteriores)

    contagem_hist: Counter[str] = Counter()
    for dez_conc in df_ord["dezenas"]:
        hits = len(set_jogo & {int(d) for d in dez_conc})
        nome_faixa, eh_prem = classificar_premiacao(cfg.slug, hits)
        if eh_prem:
            contagem_hist[nome_faixa] += 1

    filtro_ref = obter_filtro_padrao(cfg, qtd)
    qtd_pares = sum(1 for d in dezenas_ord if d % 2 == 0)
    qtd_impares = qtd - qtd_pares
    soma = sum(dezenas_ord)
    maior_seq = maior_sequencia_consecutiva(dezenas_ord)
    meio = (cfg.min_num + cfg.max_num) / 2
    qtd_baixas = sum(1 for d in dezenas_ord if d <= meio)
    qtd_altas = qtd - qtd_baixas

    qtd_quentes = 0
    qtd_atrasadas = 0
    if freq_df is not None and not freq_df.empty:
        med_freq = float(freq_df["Vezes Sorteada"].median())
        med_atraso = float(freq_df["Atraso (concursos)"].median())
        sub_freq = freq_df[freq_df["Numero"].isin(dezenas_ord)]
        qtd_quentes = int((sub_freq["Vezes Sorteada"] >= med_freq).sum())
        qtd_atrasadas = int((sub_freq["Atraso (concursos)"] >= med_atraso).sum())

    score_ml_medio: float | None = None
    if probs_df is not None and not probs_df.empty:
        dezenas_str = [f"{d:02d}" for d in dezenas_ord]
        sub_ml = probs_df[probs_df["Dezena"].isin(dezenas_str)]
        if not sub_ml.empty:
            score_ml_medio = round(float(sub_ml["Probabilidade_ML"].mean()) * 100, 2)

    dicas, pontuacao = _gerar_dicas_jogo(
        cfg=cfg,
        qtd_pares=qtd_pares,
        faixa_pares=(filtro_ref.min_pares, filtro_ref.max_pares),
        soma=soma,
        faixa_soma=(filtro_ref.min_soma, filtro_ref.max_soma),
        maior_seq=maior_seq,
        max_seq=filtro_ref.max_sequencia,
        qtd_baixas=qtd_baixas,
        qtd_dezenas=qtd,
        qtd_quentes=qtd_quentes,
        qtd_atrasadas=qtd_atrasadas,
        repetidas_anterior=repetidas_anterior,
    )

    return AnaliseJogo(
        dezenas=dezenas_ord,
        qtd_dezenas=qtd,
        acertos=acertos,
        dezenas_acertadas=acertadas,
        faixa_premiacao=faixa_txt,
        premiado=premiado,
        qtd_pares=qtd_pares,
        qtd_impares=qtd_impares,
        soma=soma,
        faixa_soma_ideal=(filtro_ref.min_soma, filtro_ref.max_soma),
        faixa_pares_ideal=(filtro_ref.min_pares, filtro_ref.max_pares),
        maior_sequencia=maior_seq,
        max_sequencia_ideal=filtro_ref.max_sequencia,
        repetidas_anterior=repetidas_anterior,
        qtd_baixas=qtd_baixas,
        qtd_altas=qtd_altas,
        qtd_quentes=qtd_quentes,
        qtd_atrasadas=qtd_atrasadas,
        score_ml_medio=score_ml_medio,
        pontuacao_equilibrio=pontuacao,
        historico_premiacoes=dict(contagem_hist),
        dicas=dicas,
    )


def ler_planilha_jogos(
    arquivo: Any,
    nome_arquivo: str,
    cfg: LoteriaConfig,
) -> tuple[list[JogoPlanilha], int]:
    """Lê planilha Excel (.xlsx) ou CSV de jogos, ignorando linhas vazias e validando regras."""
    if nome_arquivo.lower().endswith(".csv"):
        raw = pd.read_csv(arquivo, header=None)
    else:
        raw = pd.read_excel(arquivo, header=None)

    header_idx: int | None = None
    for idx, row in raw.iterrows():
        valores = [str(v).strip().lower() for v in row.dropna().tolist()]
        if (
            "nome" in valores
            or ("1" in valores and "2" in valores and "3" in valores)
            or ("1.0" in valores and "2.0" in valores and "3.0" in valores)
        ):
            header_idx = int(idx)
            break

    if header_idx is not None:
        headers = raw.iloc[header_idx].tolist()
        dados = raw.iloc[header_idx + 1 :].copy()
        dados.columns = [
            str(h).strip() if pd.notna(h) else f"col_{i}" for i, h in enumerate(headers)
        ]
    else:
        dados = raw.copy()
        dados.columns = [f"col_{i}" for i in range(dados.shape[1])]

    col_nome: str | None = None
    for col in dados.columns:
        if col.lower() in {"nome", "participante", "apostador", "jogo", "jogador"}:
            col_nome = col
            break

    cols_dezenas: list[str] = []
    for col in dados.columns:
        if col == col_nome:
            continue
        col_norm = (
            col.lower()
            .replace("dezena", "")
            .replace("num", "")
            .replace("nº", "")
            .replace("_", "")
            .strip()
        )
        try:
            num_h = float(col_norm)
            if num_h.is_integer() and 1 <= int(num_h) <= 50:
                cols_dezenas.append(col)
        except ValueError:
            continue

    if not cols_dezenas:
        raise ValueError(
            "Não foi possível identificar as colunas de dezenas (1, 2, 3...) na planilha."
        )

    jogos: list[JogoPlanilha] = []
    linhas_vazias = 0
    vistos: dict[tuple[int, ...], str] = {}

    for i, (_, row) in enumerate(dados.iterrows(), start=1):
        nome = (
            str(row[col_nome]).strip()
            if col_nome and pd.notna(row[col_nome]) and str(row[col_nome]).strip()
            else f"Jogo {i:02d}"
        )

        dezenas_brutas: list[int] = []
        for col in cols_dezenas:
            val = row[col]
            if pd.notna(val) and str(val).strip() != "":
                try:
                    num = float(val)
                    if num.is_integer():
                        dezenas_brutas.append(int(num))
                except (ValueError, TypeError):
                    continue

        if not dezenas_brutas:
            linhas_vazias += 1
            continue

        motivos: list[str] = []
        if len(dezenas_brutas) != len(set(dezenas_brutas)):
            motivos.append("Dezenas repetidas no mesmo jogo")

        fora_faixa = [d for d in dezenas_brutas if not (cfg.min_num <= d <= cfg.max_num)]
        if fora_faixa:
            motivos.append(f"Fora do volante ({cfg.min_num:02d}–{cfg.max_num:02d})")

        dezenas_unicas = sorted(set(dezenas_brutas))
        if len(dezenas_unicas) < cfg.min_dezenas_aposta:
            motivos.append(f"Menos de {cfg.min_dezenas_aposta} dezenas")
        elif len(dezenas_unicas) > cfg.max_dezenas_aposta:
            motivos.append(f"Mais de {cfg.max_dezenas_aposta} dezenas")

        chave = tuple(dezenas_unicas)
        duplicado_de = vistos.get(chave)
        if duplicado_de is None and not motivos:
            vistos[chave] = f"{nome} (Linha {i})"

        jogos.append(
            JogoPlanilha(
                linha=i,
                nome=nome,
                dezenas=dezenas_unicas,
                valido=len(motivos) == 0,
                motivo_invalido="; ".join(motivos) if motivos else None,
                duplicado_de=duplicado_de,
            )
        )

    return jogos, linhas_vazias


def analisar_coletivo_planilha(
    jogos_validos: list[tuple[JogoPlanilha, AnaliseJogo]],
    cfg: LoteriaConfig,
) -> dict[str, Any]:
    """Calcula métricas de cobertura, concentração e dicas coletivas do bolão."""
    total_volante = cfg.max_num - cfg.min_num + 1
    contador_dezenas: Counter[int] = Counter()
    for _, analise in jogos_validos:
        contador_dezenas.update(analise.dezenas)

    cobertas = len(contador_dezenas)
    pct_cobertura = round((cobertas / total_volante) * 100, 1)
    top_repetidas = contador_dezenas.most_common(6)
    media_equilibrio = round(
        sum(a.pontuacao_equilibrio for _, a in jogos_validos) / len(jogos_validos), 1
    )
    duplicados = [j for j, _ in jogos_validos if j.duplicado_de is not None]

    dicas_grupo: list[str] = []
    if duplicados:
        dicas_grupo.append(
            f"Atenção: foram encontrados {len(duplicados)} jogo(s) duplicado(s) na planilha. "
            "Troque-os antes de registrar para não desperdiçar dinheiro "
            "apostando a mesma combinação."
        )
    else:
        dicas_grupo.append("Nenhum jogo duplicado entre os participantes da planilha.")

    if pct_cobertura < 60:
        dicas_grupo.append(
            f"Cobertura baixa do volante ({cobertas}/{total_volante} dezenas — {pct_cobertura}%). "
            "O grupo deixou muitas dezenas de fora; vale espalhar mais as escolhas."
        )
    else:
        dicas_grupo.append(
            f"Boa cobertura do volante: {cobertas} de {total_volante} dezenas ({pct_cobertura}%)."
        )

    if top_repetidas:
        dez_top, qtd_top = top_repetidas[0]
        if qtd_top >= max(4, len(jogos_validos) * 0.35):
            dicas_grupo.append(
                f"Alta concentração na dezena {dez_top:02d} (presente em {qtd_top} de "
                f"{len(jogos_validos)} jogos). Se ela não sair, boa parte do bolão perde força."
            )

    if media_equilibrio >= 80:
        dicas_grupo.append(
            f"Qualidade estatística do grupo excelente (nota média de equilíbrio: "
            f"{media_equilibrio}/100)."
        )
    else:
        dicas_grupo.append(
            f"Nota média de equilíbrio do grupo em {media_equilibrio}/100 — "
            "há jogos com soma muito baixa/alta ou desequilíbrio de pares/ímpares."
        )

    return {
        "cobertas": cobertas,
        "total_volante": total_volante,
        "pct_cobertura": pct_cobertura,
        "top_repetidas": top_repetidas,
        "media_equilibrio": media_equilibrio,
        "qtd_duplicados": len(duplicados),
        "dicas_grupo": dicas_grupo,
    }
