# 🍀 Loterias ML

Aplicação em Python e Streamlit para análise estatística, geração inteligente de jogos com Machine Learning, gestão de bolões, conferência (manual e via planilha) e validação temporal (*Backtesting Out-of-Time*) das principais loterias da Caixa (Mega-Sena, Lotofácil, Quina e Lotomania).

> **Aviso importante:** sorteios de loteria são eventos aleatórios independentes. Este projeto tem finalidade educacional e de portfólio, com foco em Engenharia de Dados, Ciência de Dados, CI/CD e boas práticas de software.

---

## Principais Funcionalidades

### Análise e Gerador (ML)
* **Resumo e Regras Oficiais:** tabela de valores, probabilidades, comparativo de estratégias e link oficial da CAIXA para cada modalidade.
* **Análise das Dezenas:** ranking de frequência histórica e gráfico de quadrantes **Quentes × Frias** (*Frequência × Atraso Atual* com medianas).
* **Gerador de Jogos (Random Forest):**
  * Amostragem ponderada baseada em `RandomForestClassifier` (150 árvores, `max_depth=6`, `class_weight="balanced"`) com janela dinâmica de treino.
  * **Perfis de aposta:** *Equilibrado (ML)*, *Foco nas Quentes* e *Foco nas Atrasadas*.
  * **Filtros de equilíbrio estatístico:** pares/ímpares, faixa de soma, máximo de consecutivos e repetidas do concurso anterior (Lotofácil), recalculados automaticamente conforme a quantidade de dezenas.
  * **Personalização:** dezenas fixas (obrigatórias) e excluídas.
  * **Modo Bolão:** cálculo automático por cota/pessoa, verificação de compatibilidade com **Bolão Oficial CAIXA** vs. Informal e exportação em `.txt`.
* **Validação do Modelo (*Backtesting Out-of-Time*):** avalia os últimos 30 concursos sem *data leakage*, comparando o Top-N previsto pelo modelo contra a média de 50 jogos aleatórios por sorteio.

### Conferidores de Jogos
* **Conferir Jogos (Manual):** seleção de concurso e dezenas com resultado de premiação, desempenho em todo o histórico, nota de equilíbrio (0 a 100), score médio do ML e dicas estatísticas.
* **Conferir Jogos (Planilha):** importação de arquivos `.xlsx` ou `.csv` com detecção automática de cabeçalho e colunas de dezenas, descarte de linhas em branco, alerta de erros e jogos duplicados, **análise coletiva do bolão** (cobertura do volante, concentração de dezenas e nota média) e inspeção individual.

### Automação, Performance e Qualidade
* **Performance no Streamlit:** uso de `@st.fragment` nas seções interativas e cache otimizado (`@st.cache_data` e `@st.cache_resource`) para respostas instantâneas.
* **ETL Incremental Diário:** pipeline via GitHub Actions que atualiza os arquivos Parquet em modo *Read-Only* para o app.
* **Alertas por E-mail:** notificação automática via Gmail SMTP quando há novos concursos, falhas no ETL ou disparo manual de teste.
* **Qualidade de Código:** `ruff` (lint e formatação), `pytest`, `pre-commit` (com exportação automática de `requirements.txt` via `uv`) e **Dependabot** para GitHub Actions.

---

## Estrutura do Projeto

```text
loterias-ml/
├── .github/
│   ├── dependabot.yml              # Atualização automática de GitHub Actions
│   └── workflows/
│       ├── atualizar_dados.yml     # ETL incremental diário + notificação por e-mail
│       └── ci.yml                  # Pipeline de CI (lint e testes)
├── data/                           # Históricos em formato Parquet
├── docs/
│   └── GUIA_CRIACAO.md             # Guia técnico de arquitetura e manutenção
├── loterias_ml/
│   ├── analytics/
│   │   ├── checker.py              # Conferidor manual, leitor de planilhas e análise coletiva
│   │   └── statistics.py           # Cálculo de frequências e atrasos
│   ├── etl/
│   │   ├── notifier.py             # Envio de alertas por e-mail (SMTP)
│   │   └── pipeline.py             # ETL incremental (Full ou Delta)
│   ├── ml/
│   │   ├── backtest.py             # Backtesting Out-of-Time
│   │   ├── filters.py              # Filtros estatísticos e geração personalizada
│   │   └── predictor.py            # Modelo Random Forest e janela dinâmica
│   ├── services/
│   │   └── storage.py              # Leitura/escrita de arquivos Parquet
│   ├── ui/
│   │   └── components.py           # Componentes Streamlit com @st.fragment
│   └── config.py                   # Configurações, faixas, preços e regras de bolão
├── tests/                          # Testes unitários (pytest)
├── app.py                          # Ponto de entrada da aplicação Streamlit
├── pyproject.toml                  # Dependências, tarefas (taskipy) e regras do Ruff
└── requirements.txt                # Gerado automaticamente via uv export (deploy)
```

---

## Como Executar Localmente

Pré-requisitos: **Python 3.12+** e **[uv](https://docs.astral.sh/uv/)**.

1. Clone o repositório e instale as dependências:
   ```bash
   git clone [https://github.com/RicardViana/loterias-ml.git](https://github.com/RicardViana/loterias-ml.git)
   cd loterias-ml
   uv sync
   ```

2. (Opcional) Execute o ETL localmente para garantir os dados mais recentes:
   ```bash
   uv run python -m loterias_ml.etl.pipeline
   ```

3. Inicie a aplicação:
   ```bash
   uv run task app
   ```

---

## Comandos Úteis (`taskipy`)

| Comando | Descrição |
| :--- | :--- |
| `uv run task app` | Inicia o dashboard Streamlit localmente |
| `uv run task lint` | Executa formatação e verificação com `ruff` |
| `uv run task check` | Executa a suíte de testes unitários (`pytest`) |
| `uv run python -m loterias_ml.etl.pipeline` | Roda o ETL incremental manualmente |
| `uv run python -m loterias_ml.etl.notifier --status sucesso` | Testa o envio de notificação por e-mail |

---

## Configuração dos Alertas no GitHub Actions

Em **Settings → Secrets and variables → Actions**, cadastre os 3 *Repository secrets*:

| Secret | Valor |
| :--- | :--- |
| `EMAIL_USER` | Endereço do Gmail remetente |
| `EMAIL_PASS` | Senha de app de 16 caracteres do Google (sem espaços) |
| `EMAIL_TO` | E-mail destinatário das notificações |

Para testar sem aguardar um novo sorteio, acesse **Actions → Atualizar Dados das Loterias (ETL Incremental) → Run workflow** e marque **Forçar envio de e-mail de teste**.