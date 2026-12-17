# Guia Passo a Passo — Criação e Deploy do Projeto `loterias-ml`

Este guia detalha todas as etapas para construir o projeto do zero até a publicação online no GitHub + Streamlit Community Cloud, usando `uv`, `taskipy`, `pre-commit`, `ruff`, `pytest` e ETL incremental em Parquet.

---

## Passo 1: Criar a estrutura de pastas e iniciar o Git

Abra o Prompt de Comando (`cmd`) na sua pasta de projetos e execute:

```bat
mkdir loterias-ml
cd loterias-ml

git init

mkdir .github\workflows
mkdir .streamlit
mkdir data
mkdir loterias_ml\services
mkdir loterias_ml\etl
mkdir loterias_ml\analytics
mkdir loterias_ml\ml
mkdir loterias_ml\ui
mkdir tests
```

Crie os arquivos vazios de pacote (`__init__.py`) e o marcador de `data/`:

```bat
type nul > data\.gitkeep
type nul > loterias_ml\__init__.py
type nul > loterias_ml\services\__init__.py
type nul > loterias_ml\etl\__init__.py
type nul > loterias_ml\analytics\__init__.py
type nul > loterias_ml\ml\__init__.py
type nul > loterias_ml\ui\__init__.py
```

Abra no VS Code:

```bat
code .
```

> Rodar `git init` neste primeiro passo permite que o `setup_ambiente.bat` instale automaticamente os hooks do `pre-commit` no Passo 3.

---

## Passo 2: Criar os arquivos de configuração e CI/CD

Crie os arquivos abaixo na raiz e subpastas indicadas:

1. `pyproject.toml` — dependências de produção (`pyarrow`, `scikit-learn`, `streamlit`, `plotly`, `pandas`, `numpy`, `requests`), grupo `dev` (`ruff`, `pytest`, `pre-commit`, `taskipy`) e atalhos em `[tool.taskipy.tasks]`.
2. `.pre-commit-config.yaml` — configura os hooks automáticos executados no `git commit`.
3. `.gitignore` — impede o versionamento de `.venv/`, caches, `.env`, `secrets.toml` e temporários `.tmp`.
4. `.streamlit/config.toml` — tema escuro, cor primária verde `#22C55E` e modo `headless`.
5. `setup_ambiente.bat` — script único no Windows para sincronizar `.venv`, gerar `requirements.txt` e instalar `pre-commit`.
6. `.github/workflows/atualizar_dados.yml` — ETL incremental agendado diariamente às 06:00 UTC (03:00 BRT).
7. `.github/workflows/ci.yml` — esteira de CI executando `uv run task check` em todo push/PR.

---

## Passo 3: Criar o ambiente virtual e ativar o `pre-commit`

Na raiz do projeto, execute:

```bat
setup_ambiente.bat
```

Confira se foram criados:
- Pasta `.venv/`
- Arquivo `uv.lock`
- Arquivo `requirements.txt` (sem `ruff`, `pytest`, `pre-commit` ou `taskipy`)
- Hook registrado em `.git\hooks\pre-commit`

> **Configuração recomendada no VS Code:**
> 1. Pressione `Ctrl + Shift + P` -> **Python: Select Interpreter** -> selecione `.venv\Scripts\python.exe`.
> 2. Instale a extensão **Ruff** (*Astral Software*) para ver avisos de lint em tempo real.

---

## Passo 4: Criar os módulos do código-fonte

Crie cada arquivo respeitando a separação de responsabilidades:

1. `loterias_ml/config.py` — allowlist de Mega-Sena e Lotofácil, tabela oficial de valores/probabilidades, avaliação não bloqueante de Bolão CAIXA e `formatar_brl`.
2. `loterias_ml/services/api_client.py` — consumo HTTP com validação de schema, faixa numérica e allowlist.
3. `loterias_ml/services/storage.py` — leitura e escrita atômica em Parquet.
4. `loterias_ml/etl/pipeline.py` — carga Full na primeira execução e Incremental nas seguintes.
5. `loterias_ml/analytics/statistics.py` — cálculo de frequências, percentuais e atrasos.
6. `loterias_ml/ml/predictor.py` — `calcular_janela_dinamica`, `RandomForestClassifier` e `gerar_multiplos_jogos`.
7. `loterias_ml/ui/components.py` — sidebar limpa com resumo do modelo, painel informativo do jogo, gráficos Plotly e gerador livre de jogos/bolão com exportação `.txt`.
8. `app.py` — ponto de entrada Streamlit 100% Read-Only com cache.

---

## Passo 5: Criar a suíte de testes unitários

Crie os 6 arquivos dentro de `tests/`:

1. `tests/test_config.py` — valida cálculos de valores, avaliação de Bolão Oficial vs. Informal e formatação em reais.
2. `tests/test_api_client.py` — valida bloqueio de slug inválido, filtro de dezenas fora da faixa e ordenação.
3. `tests/test_storage.py` — valida escrita atômica, deduplicação e leitura de Parquet em `tmp_path`.
4. `tests/test_etl.py` — valida carga Full e Incremental com mocks HTTP.
5. `tests/test_statistics.py` — valida contagem de dezenas, frequência percentual e atrasos.
6. `tests/test_predictor.py` — valida janela dinâmica, probabilidades do modelo e geração de múltiplos jogos sem repetição.

---

## Passo 6: Validar lint, formatação e testes com `taskipy`

No terminal, na raiz do projeto:

```bat
:: Corrige imports/lint e formata todos os arquivos no padrão do Ruff
uv run task lint

:: Roda a validação completa (mesmo comando usado no GitHub Actions)
uv run task check
```

Todos os testes devem passar sem depender de acesso à internet.

---

## Passo 7: Executar a carga inicial (Full) e testar o app localmente

Baixe o histórico completo de Mega-Sena e Lotofácil e salve os arquivos `.parquet` em `data/`:

```bat
uv run task etl
```

Execute novamente `uv run task etl` logo em seguida para confirmar nos logs que o modo incremental detectou a base atualizada e encerrou rapidamente.

Inicie a interface Streamlit para testar tudo localmente:

```bat
uv run task app
```

Teste na interface:
- Troca entre **Mega-Sena** e **Lotofácil** na sidebar (note a janela dinâmica mudando entre 200 e 480 concursos).
- Expanders no topo (**Mais jogos simples vs. Menos jogos com mais números** e **Tabela oficial**).
- Toggle **Fazer Bolão (dividir em cotas)** simulando cenários oficiais (ex.: 3 jogos de 7 números para 12 pessoas) e informais (ex.: 24 jogos de 6 números para 12 pessoas).
- Download do arquivo `.txt` com os jogos gerados.

---

## Passo 8: Primeiro commit (com `pre-commit`) e push para o GitHub

1. Crie um repositório vazio no GitHub chamado `loterias-ml` (sem marcar README ou `.gitignore` lá).
2. Faça o primeiro commit:

```bat
git add .
git commit -m "feat: projeto loterias-ml com ETL Parquet, ML dinamico, bolao e CI/CD"
```

> Se o `pre-commit` ajustar algum arquivo (Ruff ou `requirements.txt`), o commit será pausado para você revisar. Basta executar `git add .` e repetir o `git commit`.

3. Conecte o repositório remoto e envie:

```bat
git branch -M main
git remote add origin [https://github.com/SEU_USUARIO/loterias-ml.git](https://github.com/SEU_USUARIO/loterias-ml.git)
git push -u origin main
```

4. Habilite a permissão de escrita para o ETL agendado no GitHub:
   - Acesse **Settings -> Actions -> General -> Workflow permissions**
   - Marque **Read and write permissions** e clique em **Save**.
5. Na aba **Actions**, confira:
   - **CI — Lint e Testes** rodando automaticamente.
   - **Atualizar Dados das Loterias (ETL Incremental)** — clique em **Run workflow** para validar o pipeline na nuvem.

---

## Passo 9: Publicar online no Streamlit Community Cloud

1. Acesse [share.streamlit.io](https://share.streamlit.io) e conecte sua conta GitHub.
2. Clique em **Create app** -> **Yup, I have an app**.
3. Preencha:
   - **Repository:** `SEU_USUARIO/loterias-ml`
   - **Branch:** `main`
   - **Main file path:** `app.py`
4. Clique em **Deploy**.

---

## Passo 10: Rotina de manutenção no dia a dia

- **Adicionar/remover bibliotecas:** edite `pyproject.toml` -> execute `setup_ambiente.bat` -> faça `git add .` e `git commit`.
- **Evoluir o código:** use `uv run task lint` e `uv run task check` durante o desenvolvimento; no `git commit`, o `pre-commit` valida tudo automaticamente.
- **Adicionar uma nova loteria:** inclua a configuração em `LOTERIAS` (`loterias_ml/config.py`), rode `uv run task etl` e faça o push.