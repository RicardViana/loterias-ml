import math
from dataclasses import dataclass
from pathlib import Path

API_GUTO_BASE = "https://loteriascaixa-api.herokuapp.com/api"
API_GUIDI_BASE = "https://api.guidi.dev.br/loteria"

PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = PROJECT_ROOT / "data"

ALVO_AMOSTRAS_ML = 12_000
WARMUP_CONCURSOS = 50


@dataclass(frozen=True)
class FaixaAposta:
    qtd_dezenas: int
    valor: float
    prob_principal: str
    prob_secundarias: str
    min_cotas: int
    max_cotas: int
    valor_min_cota: float
    valor_min_bolao: float
    max_jogos_bolao: int

    @property
    def min_jogos_bolao(self) -> int:
        """Quantidade mínima de jogos para atingir o valor mínimo oficial do bolão."""
        return math.ceil(round(self.valor_min_bolao / self.valor, 6))


@dataclass(frozen=True)
class AvaliacaoBolao:
    oficial_caixa: bool
    motivos: tuple[str, ...]


@dataclass(frozen=True)
class LoteriaConfig:
    nome: str
    slug: str
    min_num: int
    max_num: int
    qtd_jogo: int
    descricao: str
    sorteios: str
    premiacao_resumo: str
    bolao_resumo: str
    comparativo_resumo: str
    url_oficial: str
    faixas: tuple[FaixaAposta, ...]

    @property
    def min_dezenas_aposta(self) -> int:
        return self.faixas[0].qtd_dezenas

    @property
    def max_dezenas_aposta(self) -> int:
        return self.faixas[-1].qtd_dezenas

    @property
    def valor_minimo(self) -> float:
        return self.faixas[0].valor

    def obter_faixa(self, qtd_dezenas: int) -> FaixaAposta:
        for faixa in self.faixas:
            if faixa.qtd_dezenas == qtd_dezenas:
                return faixa
        raise ValueError(
            f"Quantidade de dezenas inválida para {self.nome}: {qtd_dezenas}. "
            f"Permitido: {self.min_dezenas_aposta} a {self.max_dezenas_aposta}."
        )

    def calcular_valor_total(self, qtd_dezenas: int, qtd_jogos: int) -> float:
        if qtd_jogos <= 0:
            raise ValueError("A quantidade de jogos deve ser maior que zero.")
        return self.obter_faixa(qtd_dezenas).valor * qtd_jogos

    def calcular_valor_por_pessoa(
        self,
        qtd_dezenas: int,
        qtd_jogos: int,
        qtd_cotas: int,
    ) -> float:
        if qtd_cotas <= 0:
            raise ValueError("A quantidade de cotas/pessoas deve ser maior que zero.")
        return self.calcular_valor_total(qtd_dezenas, qtd_jogos) / qtd_cotas

    def avaliar_bolao_caixa(
        self,
        qtd_dezenas: int,
        qtd_jogos: int,
        qtd_cotas: int,
    ) -> AvaliacaoBolao:
        """Verifica (sem bloquear) se a configuração cabe em 1 recibo de Bolão Oficial CAIXA."""
        faixa = self.obter_faixa(qtd_dezenas)
        valor_total = self.calcular_valor_total(qtd_dezenas, qtd_jogos)
        valor_cota = valor_total / qtd_cotas
        motivos: list[str] = []

        if qtd_jogos < faixa.min_jogos_bolao:
            motivos.append(
                f"mínimo oficial de {faixa.min_jogos_bolao} jogo(s) para atingir "
                f"{formatar_brl(faixa.valor_min_bolao)}"
            )
        if qtd_jogos > faixa.max_jogos_bolao:
            motivos.append(f"máximo oficial de {faixa.max_jogos_bolao} jogo(s) por recibo de bolão")
        if qtd_cotas < faixa.min_cotas or qtd_cotas > faixa.max_cotas:
            motivos.append(
                f"limite oficial de {faixa.min_cotas} a {faixa.max_cotas} cotas "
                f"para jogos de {qtd_dezenas} dezenas"
            )
        if valor_cota + 1e-9 < faixa.valor_min_cota:
            motivos.append(
                f"valor por cota ({formatar_brl(valor_cota)}) abaixo do mínimo oficial "
                f"de {formatar_brl(faixa.valor_min_cota)}"
            )

        return AvaliacaoBolao(oficial_caixa=len(motivos) == 0, motivos=tuple(motivos))


LOTERIAS: dict[str, LoteriaConfig] = {
    "Mega-Sena": LoteriaConfig(
        nome="Mega-Sena",
        slug="megasena",
        min_num=1,
        max_num=60,
        qtd_jogo=6,
        descricao=(
            "Escolha de 6 a 20 números dentre os 60 disponíveis no volante. "
            "Ganha prêmios quem acertar 4 (Quadra), 5 (Quina) ou 6 (Sena) números sorteados."
        ),
        sorteios="Terças e quintas-feiras (a partir das 21h) e domingos (a partir das 11h).",
        premiacao_resumo=(
            "Prêmio bruto de 43,79% da arrecadação, distribuído entre Sena, Quina e Quadra."
        ),
        bolao_resumo=(
            "Aposte em grupo dividindo o custo e o prêmio em cotas individuais. "
            "Valor mínimo do bolão: R$ 18,00 | Cota mínima: R$ 7,00 (2 a 100 cotas, conforme as "
            "dezenas). Bolões montados pelo grupo na lotérica não têm taxa; bolões prontos de "
            "lotéricas/online podem cobrar tarifa de até 35%."
        ),
        comparativo_resumo=(
            "Comparando o mesmo investimento de **R$ 42,00** (**7 jogos de 6 números** vs. "
            "**1 jogo de 7 números**):\n\n"
            "- **Chance de Sena (6 acertos):** exatamente igual (1 em 7.151.980).\n"
            "- **Mais jogos de 6 números:** ~3× mais chance de Quadra e ~2× mais chance de Quina, "
            "pois espalha mais combinações. Limite de até 8 cotas no Bolão Oficial CAIXA.\n"
            "- **Menos jogos de 7 números:** menos chance de Quadra/Quina, mas multiplica os "
            "prêmios quando acerta (4 acertos pagam 3 Quadras; 5 acertos pagam 2 Quinas + 5 "
            "Quadras; 6 acertos pagam 1 Sena + 6 Quinas) e libera Bolão Oficial até 50 cotas."
        ),
        url_oficial="https://loterias.caixa.gov.br/Paginas/Mega-Sena.aspx",
        faixas=(
            FaixaAposta(
                6,
                6.00,
                "1 em 50.063.860",
                "Quina: 1 em 154.518 | Quadra: 1 em 2.332",
                2,
                8,
                7.00,
                18.00,
                10,
            ),
            FaixaAposta(
                7,
                42.00,
                "1 em 7.151.980",
                "Quina: 1 em 44.981 | Quadra: 1 em 1.038",
                2,
                50,
                8.00,
                42.00,
                10,
            ),
            FaixaAposta(
                8,
                168.00,
                "1 em 1.787.995",
                "Quina: 1 em 17.192 | Quadra: 1 em 539",
                2,
                100,
                8.00,
                168.00,
                10,
            ),
            FaixaAposta(
                9,
                504.00,
                "1 em 595.998",
                "Quina: 1 em 7.791 | Quadra: 1 em 312",
                2,
                100,
                8.00,
                504.00,
                10,
            ),
            FaixaAposta(
                10,
                1260.00,
                "1 em 238.399",
                "Quina: 1 em 3.973 | Quadra: 1 em 195",
                2,
                100,
                12.60,
                1260.00,
                10,
            ),
            FaixaAposta(
                11,
                2772.00,
                "1 em 108.363",
                "Quina: 1 em 2.211 | Quadra: 1 em 129",
                2,
                100,
                27.72,
                2772.00,
                10,
            ),
            FaixaAposta(
                12,
                5544.00,
                "1 em 54.182",
                "Quina: 1 em 1.317 | Quadra: 1 em 90",
                2,
                100,
                55.44,
                5544.00,
                10,
            ),
            FaixaAposta(
                13,
                10296.00,
                "1 em 29.175",
                "Quina: 1 em 828 | Quadra: 1 em 65",
                2,
                100,
                102.96,
                10296.00,
                10,
            ),
            FaixaAposta(
                14,
                18018.00,
                "1 em 16.671",
                "Quina: 1 em 544 | Quadra: 1 em 48",
                2,
                100,
                180.18,
                18018.00,
                10,
            ),
            FaixaAposta(
                15,
                30030.00,
                "1 em 10.003",
                "Quina: 1 em 370 | Quadra: 1 em 37",
                2,
                100,
                300.30,
                30030.00,
                7,
            ),
            FaixaAposta(
                16,
                48048.00,
                "1 em 6.252",
                "Quina: 1 em 260 | Quadra: 1 em 29",
                2,
                100,
                480.48,
                48048.00,
                4,
            ),
            FaixaAposta(
                17,
                74256.00,
                "1 em 4.045",
                "Quina: 1 em 188 | Quadra: 1 em 23",
                2,
                100,
                742.56,
                74256.00,
                3,
            ),
            FaixaAposta(
                18,
                111384.00,
                "1 em 2.697",
                "Quina: 1 em 139 | Quadra: 1 em 19",
                2,
                100,
                1113.84,
                111384.00,
                2,
            ),
            FaixaAposta(
                19,
                162792.00,
                "1 em 1.845",
                "Quina: 1 em 105 | Quadra: 1 em 16",
                2,
                100,
                1627.92,
                162792.00,
                1,
            ),
            FaixaAposta(
                20,
                232560.00,
                "1 em 1.292",
                "Quina: 1 em 81 | Quadra: 1 em 13",
                2,
                100,
                2325.60,
                232560.00,
                1,
            ),
        ),
    ),
    "Lotofácil": LoteriaConfig(
        nome="Lotofácil",
        slug="lotofacil",
        min_num=1,
        max_num=25,
        qtd_jogo=15,
        descricao=(
            "Marque entre 15 e 20 números dentre os 25 disponíveis no volante. "
            "Você ganha prêmios ao acertar 11, 12, 13, 14 ou 15 números."
        ),
        sorteios="Sorteios regulares de segunda a sábado (consulte o calendário oficial da CAIXA).",
        premiacao_resumo=(
            "Prêmios fixos de R$ 7,00 (11 acertos), R$ 14,00 (12 acertos) e R$ 35,00 (13 acertos), "
            "além do rateio principal para 14 e 15 acertos."
        ),
        bolao_resumo=(
            "Aposte em grupo dividindo o custo e o prêmio em cotas individuais. "
            "Valor mínimo do bolão: R$ 14,00 | Cota mínima: R$ 4,50 (2 a 7 cotas com 15 números, "
            "até 100 cotas com 20 números). Bolões montados pelo grupo na lotérica não têm taxa; "
            "bolões prontos de lotéricas/online podem cobrar tarifa de até 35%."
        ),
        comparativo_resumo=(
            "Comparando o mesmo investimento de **R$ 56,00** (**16 jogos de 15 números** vs. "
            "**1 jogo de 16 números**):\n\n"
            "- **Chance de 15 acertos:** exatamente igual (1 em 204.298).\n"
            "- **Mais jogos de 15 números:** maior chance de beliscar prêmios menores (11 a 14 "
            "acertos) por espalhar combinações. Limite de até 7 cotas no Bolão Oficial CAIXA.\n"
            "- **Menos jogos de 16 números:** multiplica os prêmios quando acerta (15 acertos "
            "pagam 1×15 + 15×14; 14 acertos pagam 2×14 + 14×13) e libera Bolão Oficial até 35 "
            "cotas."
        ),
        url_oficial="https://loterias.caixa.gov.br/Paginas/lotofacil.aspx",
        faixas=(
            FaixaAposta(
                15,
                3.50,
                "1 em 3.268.760",
                "14: 1 em 21.792 | 13: 1 em 692 | 11: 1 em 11",
                2,
                7,
                4.50,
                14.00,
                10,
            ),
            FaixaAposta(
                16,
                56.00,
                "1 em 204.298",
                "14: 1 em 3.027 | 13: 1 em 162 | 11: 1 em 6",
                2,
                35,
                4.50,
                56.00,
                10,
            ),
            FaixaAposta(
                17,
                476.00,
                "1 em 24.035",
                "14: 1 em 601 | 13: 1 em 49 | 11: 1 em 4",
                2,
                40,
                11.90,
                476.00,
                10,
            ),
            FaixaAposta(
                18,
                2856.00,
                "1 em 4.006",
                "14: 1 em 153 | 13: 1 em 18 | 11: 1 em 3",
                2,
                50,
                57.12,
                2856.00,
                10,
            ),
            FaixaAposta(
                19,
                13566.00,
                "1 em 843",
                "14: 1 em 47 | 13: 1 em 8 | 11: 1 em 2,9",
                2,
                85,
                159.60,
                13566.00,
                9,
            ),
            FaixaAposta(
                20,
                54264.00,
                "1 em 211",
                "14: 1 em 17 | 13: 1 em 4,2 | 11: 1 em 3,9",
                2,
                100,
                542.64,
                54264.00,
                4,
            ),
        ),
    ),
}

LOTERIAS_POR_SLUG: dict[str, LoteriaConfig] = {cfg.slug: cfg for cfg in LOTERIAS.values()}


def obter_config_por_slug(slug: str) -> LoteriaConfig:
    """Valida o slug contra a allowlist para evitar SSRF e path traversal."""
    if slug not in LOTERIAS_POR_SLUG:
        raise ValueError(f"Loteria inválida ou não permitida: {slug!r}")
    return LOTERIAS_POR_SLUG[slug]


def formatar_brl(valor: float) -> str:
    """Formata um valor float no padrão monetário brasileiro (R$ 1.234,56)."""
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
