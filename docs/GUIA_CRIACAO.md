# Guia de Criação, Padronização e Deploy — Loterias ML

Documentação de referência com o passo a passo adotado para estruturar, padronizar, testar e publicar o projeto `loterias-ml`.

---

## 1. Stack e Decisões Técnicas

* **Python 3.12:** versão fixada via `.python-version` (`uv python pin 3.12`) para manter 100% de paridade entre máquina local, GitHub Actions e Streamlit Community Cloud.
* **Gerenciamento de pacotes (`uv`):** substituição de `pip`/`venv` tradicionais, garantindo resolução rápida via `uv.lock` e exportação limpa para `requirements.txt`.
* **Armazenamento (`Parquet`):** formato colunar leve e rápido para leitura no Streamlit em modo *Read-Only*, sem necessidade de banco externo.
* **Qualidade de código:** `Ruff` (lint e formatação com limite de 100 colunas), `Pytest` para testes unitários, `Taskipy` para atalhos padronizados e `pre-commit` para validação antes de cada commit.
* **Interface:** Streamlit em tema escuro com destaque verde esmeralda (`#22C55E`), `width="stretch"` (substituindo o depreciado `use_container_width`), eixo X categórico no Plotly (`type="category"`, `dtick=1`) e ícone `🍀` na aba.

---

## 2. Setup do Ambiente Local (Windows)

Na raiz do projeto (`C:\Projetos\loterias-ml`):

```bat
:: 1. Inicializar repositório Git
git init

:: 2. Fixar Python 3.12 (gera o arquivo .python-version)
uv python pin 3.12

:: 3. Criar .venv, exportar requirements.txt e instalar hooks do pre-commit
scripts\setup_ambiente.bat

:: 4. Confirmar versão do interpretador
uv run python --version
```

No VS Code, selecione o interpretador em `Ctrl + Shift + P` → **Python: Select Interpreter** → `.venv\Scripts\python.exe`.

> **Atenção no `.gitignore`:** mantenha `*.code-workspace` e `criar_estrutura.py` listados no `.gitignore` para evitar versionar arquivos locais do VS Code e scripts auxiliares temporários, mantendo `scripts/setup_ambiente.bat` versionado.

---

## 3. Fluxo de Desenvolvimento e Qualidade

Atalhos definidos em `[tool.taskipy.tasks]` no `pyproject.toml`:

```toml
[tool.taskipy.tasks]
lint = "ruff format . && ruff check --fix . && ruff format ."
test = "pytest -v"
check = "ruff check . && ruff format --check . && pytest -v"
etl = "python -m loterias_ml.etl.pipeline"
app = "streamlit run app.py"
export = "uv export --no-hashes --no-dev --no-emit-project --format requirements-txt -o requirements.txt"
```

* A ordem `ruff format . && ruff check --fix . && ruff format .` no `task lint` garante que linhas longas (`E501`) sejam quebradas antes da checagem de lint.
* Sempre que adicionar ou remover dependências no `pyproject.toml`, execute `scripts\setup_ambiente.bat` (ou `uv sync` + `uv run task export`) para manter o `requirements.txt` sincronizado com o `uv.lock`.

### Validação antes de subir código

```bat
uv run task lint
uv run task check
uv run task etl
uv run task app
```

---

## 4. Automação no GitHub Actions

O repositório utiliza dois workflows configurados com `actions/checkout@v6` e `astral-sh/setup-uv@v7` (compatíveis nativamente com Node.js 24):

### 4.1 CI — Lint e Testes (`.github/workflows/ci.yml`)
* Dispara em `push` e `pull_request` para a branch `main`.
* Instala dependências completas (`uv sync --frozen`) e executa `uv run --no-sync task check`.

### 4.2 ETL Incremental (`.github/workflows/atualizar_dados.yml`)
* Dispara diariamente às **06:00 UTC (03:00 BRT)** via `cron: "0 6 * * *"` e também manualmente via `workflow_dispatch`.
* Instala apenas dependências de produção (`uv sync --no-dev --frozen`) e executa `uv run --no-sync python -m loterias_ml.etl.pipeline` (a flag `--no-sync` evita que o `uv run` baixe pacotes de desenvolvimento).
* Se houver concursos novos, faz commit e push automático de `data/*.parquet` com `github-actions[bot]`.

### Permissão obrigatória no GitHub
Para que o workflow de ETL consiga gravar os novos arquivos `.parquet` na `main`:
1. Acesse **Settings → Actions → General → Workflow permissions**.
2. Marque **Read and write permissions** e clique em **Save**.

---

## 5. Deploy no Streamlit Community Cloud

1. Acesse [share.streamlit.io](https://share.streamlit.io) e clique em **Create app**.
2. Informe o repositório `RicardViana/loterias-ml`, branch `main` e arquivo principal `app.py`.
3. Antes de publicar, abra **Advanced settings** e selecione **Python version: `3.12`** *(o padrão atual da plataforma é 3.14, e a versão não pode ser alterada depois do deploy sem recriar o app)*.
4. Deixe o campo **Secrets** em branco (o app é *Read-Only* e não utiliza credenciais).
5. Clique em **Deploy**.

**URL de produção:** [https://loterias-ml.streamlit.app/](https://loterias-ml.streamlit.app/)

---

## 6. Sincronização Local Após Execuções do ETL na Nuvem

Como o GitHub Actions faz commits automáticos em `data/*.parquet` na branch `main`, sempre que for enviar alterações locais execute antes:

```bat
git pull --rebase
git push
```