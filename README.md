# 🍀 Loterias ML — Mega-Sena & Lotofácil

[![Abrir no Streamlit](https://static.streamlit.io/badges/streamlit_badge_black_white.svg)](https://loterias-ml.streamlit.app/)
[![CI — Lint e Testes](https://github.com/RicardViana/loterias-ml/actions/workflows/ci.yml/badge.svg)](https://github.com/RicardViana/loterias-ml/actions/workflows/ci.yml)
[![ETL Incremental](https://github.com/RicardViana/loterias-ml/actions/workflows/atualizar_dados.yml/badge.svg)](https://github.com/RicardViana/loterias-ml/actions/workflows/atualizar_dados.yml)
![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)
[![Ruff](https://img.shields.io/endpoint?url=https://raw.githubusercontent.com/astral-sh/ruff/main/assets/badge/v2.json)](https://github.com/astral-sh/ruff)

Aplicação de análise estatística, geração de jogos com Machine Learning e cálculo de bolões para **Mega-Sena** e **Lotofácil**, construída com arquitetura *Read-Only* em **Parquet**, atualização diária automatizada via **GitHub Actions** e interface responsiva em **Streamlit**.

**Acesse a aplicação em produção:** [https://loterias-ml.streamlit.app/](https://loterias-ml.streamlit.app/)

---

## Principais Funcionalidades

* **ETL Incremental em Parquet:** coleta automática dos concursos oficiais (carga Full inicial + carga Delta diária), gravação atômica em `data/*.parquet` e versionamento automático no repositório.
* **Análise Estatística Interativa:** métricas do último concurso, ranking de frequências, cálculo de atraso atual por dezena e gráfico interativo em Plotly com eixo categórico ordenado.
* **Gerador de Jogos com Machine Learning:** `RandomForestClassifier` treinado sobre uma janela dinâmica proporcional ao histórico de cada loteria, utilizando frequência total, janelas móveis (10 e 50 concursos) e atraso atual como *features*.
* **Simulador de Bolão (Oficial CAIXA vs. Informal):** cálculo de valor total e valor por cota, validação automática das regras de recibo único da CAIXA e exportação dos jogos em `.txt`.
* **Qualidade e Automação:** ambiente gerenciado com `uv` (Python 3.12 fixado em `.python-version`), linting/formatação com `Ruff`, hooks de `pre-commit`, testes unitários com `Pytest` e esteira de CI no GitHub Actions.

> **Aviso estatístico:** sorteios de loteria são eventos independentes e aleatórios. O modelo de Machine Learning tem finalidade educacional, analítica e exploratória, não garantindo prêmios nem alterando a probabilidade matemática real de cada concurso.

---

## Arquitetura

```text
API Loterias ──► GitHub Actions (Cron diário 03h BRT) ──► data/*.parquet
                                                                │
                                                                ▼
Usuário (Web/Mobile) ◄── Streamlit Community Cloud (Read-Only) ◄┘
```

1. O workflow `.github/workflows/atualizar_dados.yml` executa o pipeline de ETL todos os dias às **03h00 (BRT)** (ou manualmente via *workflow_dispatch*).
2. Se houver novos concursos, os arquivos `data/megasena.parquet` e `data/lotofacil.parquet` são atualizados e commitados automaticamente na branch `main`.
3. O app no Streamlit consome apenas os arquivos Parquet locais do repositório, garantindo carregamento rápido e sem dependência da API externa durante o uso.

---

## Estrutura do Projeto

```text
loterias-ml/
├── .github/
│   └── workflows/
│       ├── atualizar_dados.yml   # ETL incremental agendado (cron diário)
│       └── ci.yml                # Lint, formatação e testes em push/PR
├── .streamlit/
│   └── config.toml               # Tema dark com destaque esmeralda (#22C55E)
├── data/
│   ├── lotofacil.parquet         # Base histórica da Lotofácil
│   └── megasena.parquet          # Base histórica da Mega-Sena
├── docs/
│   └── GUIA_CRIACAO.md           # Guia completo de setup, padrões e deploy
├── loterias_ml/
│   ├── analytics/                # Estatísticas de frequência e atraso
│   ├── etl/                      # Pipeline de carga Full e Incremental
│   ├── ml/                       # Feature engineering, treino e gerador
│   ├── services/                 # Cliente HTTP e leitura/escrita Parquet
│   ├── ui/                       # Componentes visuais Streamlit/Plotly
│   └── config.py                 # Regras, faixas de preço e bolão CAIXA
├── scripts/
│   └── setup_ambiente.bat        # Script de sincronização no Windows
├── tests/                        # Testes unitários (Pytest)
├── .pre-commit-config.yaml       # Hooks locais de qualidade
├── .python-version               # Versão fixada do Python (3.12)
├── app.py                        # Ponto de entrada do Streamlit
├── pyproject.toml                # Dependências, Ruff, Pytest e Taskipy
└── requirements.txt              # Exportado via uv para o Streamlit Cloud
```

---

## Como Rodar Localmente

### Pré-requisitos
* [Git](https://git-scm.com/)
* [uv](https://docs.astral.sh/uv/) instalado no `PATH`

### Passo a passo

```bash
# 1. Clonar o repositório
git clone [https://github.com/RicardViana/loterias-ml.git](https://github.com/RicardViana/loterias-ml.git)
cd loterias-ml

# 2. Sincronizar ambiente virtual (Python 3.12), requirements.txt e pre-commit
# No Windows:
scripts\setup_ambiente.bat

# Em Linux/macOS:
uv sync
uv run pre-commit install

# 3. (Opcional) Atualizar a base de dados localmente
uv run task etl

# 4. Executar o aplicativo
uv run task app
```

O app ficará disponível em `http://localhost:8501`.

---

## Comandos Úteis (`taskipy`)

| Comando | Descrição |
| :--- | :--- |
| `uv run task app` | Inicia o dashboard Streamlit localmente |
| `uv run task etl` | Executa o ETL (Full se não houver Parquet, Incremental se já existir) |
| `uv run task lint` | Formata e corrige problemas de lint com Ruff |
| `uv run task test` | Executa a suíte de testes unitários com Pytest |
| `uv run task check` | Roda validação completa de CI (Ruff check + format check + Pytest) |
| `uv run task export` | Regera o `requirements.txt` de produção a partir do `uv.lock` |

---

## Documentação Técnica

Para detalhes sobre a criação do ambiente, decisões de arquitetura, configuração do GitHub Actions e deploy no Streamlit Community Cloud, consulte [`docs/GUIA_CRIACAO.md`](docs/GUIA_CRIACAO.md).