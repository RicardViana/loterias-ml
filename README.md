# 🍀 Loterias ML

![Python](https://img.shields.io/badge/Python-3.12%2B-3776AB?logo=python&logoColor=white)
[![Streamlit App](https://img.shields.io/badge/Streamlit-Acessar%20App-FF4B4B?logo=streamlit&logoColor=white)](https://loterias-ml.streamlit.app/)
![uv](https://img.shields.io/badge/Package%20Manager-uv-DE5FE9?logo=astral&logoColor=white)
![Ruff](https://img.shields.io/badge/Code%20Style-Ruff-D7FF64?logo=ruff&logoColor=black)
![CI](https://github.com/RicardViana/loterias-ml/actions/workflows/ci.yml/badge.svg)
![ETL](https://github.com/RicardViana/loterias-ml/actions/workflows/atualizar_dados.yml/badge.svg)

**🔗 Acesse a aplicação online:** [https://loterias-ml.streamlit.app/](https://loterias-ml.streamlit.app/)

Aplicação completa em **Python** e **Streamlit** para análise estatística, geração personalizada de apostas com **Machine Learning**, gestão de bolões, conferência de jogos (manual e via planilha) e validação temporal (*Backtesting Out-of-Time*) das principais loterias da CAIXA (**Mega-Sena, Lotofácil, Quina e Lotomania**).

> **Aviso importante:** sorteios de loteria são eventos aleatórios independentes. Este projeto tem caráter educacional e de portfólio, focado em Engenharia de Dados, Ciência de Dados, Automação (CI/CD), Segurança (DevSecOps) e Boas Práticas em Python.

---

## Principais Funcionalidades

### 1. Análise e Gerador (ML)
* **Regras e Simulador Oficial:** explicação de cada modalidade, tabela completa de valores e probabilidades, comparativo estratégico (mais jogos simples vs. menos jogos com mais dezenas) e link oficial da CAIXA.
* **Resumo Atualizado:** total de concursos na base, último sorteio registrado e dezenas sorteadas.
* **Análise das Dezenas:**
  * **Ranking de Frequência:** gráfico interativo das dezenas mais sorteadas com atraso atual.
  * **Quadrante Quentes × Frias:** gráfico de dispersão (*Frequência × Atraso Atual*) dividido pelas medianas, destacando dezenas *Quentes e Atrasadas*, *Quentes e Recentes*, *Frias e Atrasadas* e *Frias e Recentes*.
* **Gerador de Jogos (`RandomForestClassifier`):**
  * **Ranking Fixo + Amostragem Ponderada:** o modelo (150 árvores, `max_depth=6`, `class_weight="balanced"`, janela dinâmica) calcula um ranking determinístico por concurso (com destaque do **Top-N fixo do modelo** na tabela de scores) e sorteia novas combinações ponderadas por esse ranking a cada clique.
  * **Perfis de Aposta:** *Equilibrado (ML)*, *Foco nas Quentes* e *Foco nas Atrasadas*.
  * **Filtros de Equilíbrio Estatístico:** faixas automáticas e ajustáveis de pares/ímpares, soma das dezenas, máximo de consecutivos e repetidas do concurso anterior (Lotofácil), recalculadas dinamicamente conforme a quantidade de dezenas.
  * **Personalização:** dezenas **fixas** (obrigatórias em todos os jogos) e **excluídas**.
  * **Métricas do Lote e Exportação Integrada:** exibe `Pares/Ímpares` e `Soma` em cada jogo gerado, calcula a **cobertura percentual do volante** para lotes com múltiplos jogos, gera bloco pronto para **WhatsApp** com cópia em 1 clique e exporta tanto em **`.txt`** quanto em **`.xlsx` compatível com o Conferidor de Planilha**.
  * **Modo Bolão:** cálculo de valor unitário, total e por cota/pessoa, além de validação automática de compatibilidade com **Bolão Oficial CAIXA** vs. **Bolão Informal**.
* **Validação do Modelo (*Backtesting Out-of-Time*):**
  * Avalia os últimos 30 concursos sem *data leakage* (treinando apenas com sorteios anteriores ao corte) e compara o Top-N previsto pelo ML contra a média de 50 jogos aleatórios por concurso.

### 2. Conferidores de Jogos
* **Conferir Jogos (Manual):**
  * Seleção da loteria, concurso e dezenas jogadas.
  * Exibe faixa de premiação, dezenas acertadas em destaque, histórico completo de premiações daquela combinação, **Nota de Equilíbrio (0 a 100)**, score médio no ML e dicas estatísticas personalizadas.
* **Conferir Jogos (Planilha `.xlsx` / `.csv`):**
  * Leitura resiliente de planilhas de bolão (inclusive a planilha `.xlsx` gerada diretamente pelo próprio Gerador de Jogos), detectando cabeçalhos mesmo com linhas/colunas em branco e ignorando linhas vazias.
  * Valida erros de preenchimento (dezenas repetidas no mesmo jogo, fora do volante ou fora da faixa permitida) e detecta **jogos duplicados** entre participantes.
  * Gera **Análise Coletiva do Bolão** (cobertura percentual do volante, dezenas mais concentradas, nota média de equilíbrio e dicas para o grupo) e permite inspecionar cada jogo individualmente.

### 3. Performance, Automação e Segurança (DevSecOps)
* **Interface Fluida:** uso de `@st.fragment` nos blocos interativos, persistência do último lote gerado em `st.session_state` (evitando perda dos jogos ao baixar arquivos) e cache otimizado (`@st.cache_data` e `@st.cache_resource`).
* **Arquitetura *Read-Only*:** o dashboard lê diretamente arquivos `.parquet` versionados, sem depender da disponibilidade da API da CAIXA em tempo real.
* **ETL Incremental Diário + Alertas Inteligentes:** GitHub Actions atualiza os dados automaticamente todos os dias e envia notificações por e-mail (Gmail SMTP) separando claramente os **novos concursos salvos** do **resumo dos últimos resultados**, além de alertas imediatos em caso de falha.
* **Esteira de Segurança em 3 Camadas:**
  * **Código (SAST):** regras de segurança `S` (`flake8-bandit`) integradas ao **Ruff**.
  * **Dependências (SCA):** auditoria de vulnerabilidades (CVEs) com **`pip-audit`** no CI e monitoramento semanal via **Dependabot** (`uv` e `github-actions`).
  * **Segredos (Secrets):** bloqueio preventivo de senhas e tokens no commit com **Gitleaks** via `pre-commit`.

---

## Stack Tecnológica

| Camada | Ferramentas |
| :--- | :--- |
| **Linguagem & Ambiente** | Python 3.12+, `uv` (gerenciamento de pacotes e ambientes virtuais) |
| **Interface & Visualização** | Streamlit (`@st.fragment`, `session_state`, caching), Plotly Express |
| **Dados & Planilhas** | Pandas, PyArrow (Parquet), OpenPyXL (`.xlsx`) |
| **Machine Learning** | Scikit-learn (`RandomForestClassifier`), NumPy |
| **Qualidade & Automação** | Ruff, Pytest, Taskipy, Pre-commit, GitHub Actions, Dependabot |
| **Segurança (DevSecOps)** | Ruff (`S` / Bandit), `pip-audit`, Gitleaks, GitHub Secrets |
| **Notificações** | SMTP SSL (Gmail App Password) |

---

## Estrutura do Projeto

```text
loterias-ml/
├── .github/
│   ├── dependabot.yml              # Atualização semanal de GitHub Actions e pacotes Python (uv)
│   └── workflows/
│       ├── atualizar_dados.yml     # ETL incremental diário + alertas por e-mail
│       └── ci.yml                  # Pipeline de CI (Ruff + Pytest + pip-audit)
├── data/                           # Históricos em formato Parquet (Read-Only no app)
│   ├── lotofacil.parquet
│   ├── lotomania.parquet
│   ├── megasena.parquet
│   └── quina.parquet
├── docs/
│   └── GUIA_CRIACAO.md             # Guia técnico completo de arquitetura e reprodução
├── loterias_ml/
│   ├── analytics/
│   │   ├── checker.py              # Conferidor manual, leitor de planilhas e análise coletiva
│   │   └── statistics.py           # Cálculo de frequências e atrasos
│   ├── etl/
│   │   ├── notifier.py             # Notificações por e-mail (novos concursos vs. últimos resultados)
│   │   └── pipeline.py             # ETL incremental (carga Full ou Delta)
│   ├── ml/
│   │   ├── backtest.py             # Backtesting Out-of-Time (ML vs. Aleatório)
│   │   ├── filters.py              # Filtros estatísticos, perfis e geração de jogos
│   │   └── predictor.py            # Random Forest e cálculo de janela dinâmica
│   ├── services/
│   │   └── storage.py              # Leitura e persistência em Parquet
│   ├── ui/
│   │   └── components.py           # Componentes Streamlit em fragmentos, exportação .xlsx/.txt e cópia WhatsApp
│   └── config.py                   # Regras, preços, probabilidades e validação de bolão
├── tests/                          # Suíte de testes unitários (22 testes via Pytest)
│   ├── test_api_client.py
│   ├── test_backtest_notifier.py
│   ├── test_checker.py
│   ├── test_config.py
│   ├── test_etl.py
│   ├── test_predictor.py
│   ├── test_statistics.py
│   └── test_storage.py
├── .pre-commit-config.yaml         # Hooks: Ruff, Gitleaks, Pytest e export de requirements.txt
├── app.py                          # Ponto de entrada da aplicação Streamlit
├── pyproject.toml                  # Dependências, Ruff (com regras S) e tarefas Taskipy
├── requirements.txt                # Gerado automaticamente pelo uv para deploy
└── uv.lock                         # Lockfile determinístico das dependências
```

---

## Como Executar Localmente

### Pré-requisitos
* **Python 3.12+**
* **[uv](https://docs.astral.sh/uv/)** instalado

### Passo a passo

1. **Clone o repositório e instale as dependências:**
   ```bash
   git clone [https://github.com/RicardViana/loterias-ml.git](https://github.com/RicardViana/loterias-ml.git)
   cd loterias-ml
   uv sync
   ```

2. **(Recomendado) Ative os hooks do `pre-commit`:**
   ```bash
   uv run pre-commit install
   ```

3. **(Opcional) Execute o ETL localmente para atualizar os Parquets:**
   ```bash
   uv run task etl
   ```

4. **Inicie o dashboard:**
   ```bash
   uv run task app
   ```

---

## Comandos de Desenvolvimento (`taskipy`)

| Comando | Ação |
| :--- | :--- |
| `uv run task app` | Sobe o app Streamlit localmente |
| `uv run task etl` | Roda o ETL incremental (Full ou Delta) |
| `uv run task lint` | Corrige e formata o código com `ruff` (incluindo regras de segurança `S`) |
| `uv run task test` | Executa a suíte de testes unitários (`pytest`) |
| `uv run task check` | Valida lint, formatação e todos os testes unitários |
| `uv run task security` | Audita vulnerabilidades (CVEs) nas dependências via `pip-audit` |

---

## Automação e Alertas (GitHub Actions)

### Secrets necessários
Em **Settings → Secrets and variables → Actions**, cadastre:

| Secret | Descrição |
| :--- | :--- |
| `EMAIL_USER` | Endereço do Gmail remetente |
| `EMAIL_PASS` | Senha de app de 16 caracteres do Google (sem espaços) |
| `EMAIL_TO` | E-mail que receberá os avisos do ETL |

### Comportamento das notificações
* **Execução diária (cron) com novos concursos:** envia e-mail destacando no assunto e no topo apenas as loterias atualizadas, seguido pelo resumo geral dos últimos resultados e links do app e do log.
* **Execução diária sem novos concursos:** silencioso (evita ruído na caixa de entrada).
* **Falha no pipeline:** envia alerta imediato com o link direto para o log da execução no GitHub Actions.
* **Teste manual:** acesse **Actions → Atualizar Dados das Loterias (ETL Incremental) → Run workflow** e marque **Forçar envio de e-mail de teste**.

---

## Evolução do Projeto

* **v1:** Estrutura modular com `uv`, ETL incremental em Parquet via GitHub Actions, análise de frequências, gerador com `RandomForestClassifier`, simulador de bolão (Oficial CAIXA vs. Informal), CI com Ruff/Pytest e deploy no Streamlit Cloud.
* **v2:** Filtros estatísticos dinâmicos, dezenas fixas/excluídas, perfis de aposta (*Equilibrado*, *Quentes*, *Atrasadas*), destaque do Top-N fixo do modelo, métricas por jogo e cobertura do lote, cópia pronta para WhatsApp, exportação `.xlsx` integrada ao conferidor de planilhas, gráfico de quadrantes *Quentes × Frias*, Backtesting *Out-of-Time*, notificações por e-mail segmentando concursos novos vs. resumo geral, conferidor de jogos (manual e planilha com análise coletiva), fluidez com `@st.fragment`/`st.session_state` e esteira DevSecOps (`Ruff S`, `pip-audit`, `gitleaks` e Dependabot para `uv` e `github-actions`).