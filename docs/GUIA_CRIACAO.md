# Guia Técnico de Arquitetura, Criação e Manutenção — `loterias-ml`

Este guia documenta todas as decisões técnicas, a organização modular, os pipelines de dados e ML, os conferidores de jogos, a esteira de automação e a camada de segurança (DevSecOps) do projeto **Loterias ML (v2)**.

---

## 1. Princípios e Decisões Arquiteturais

1. **Separação de responsabilidades:** nenhuma regra de negócio, cálculo estatístico ou leitura de arquivo fica misturada à interface. O `app.py` atua apenas como orquestrador leve entre cache, dados, modelo e componentes visuais.
2. **Modo *Read-Only* no Dashboard:** o aplicativo nunca consulta APIs externas durante a navegação do usuário. Os resultados ficam armazenados em `data/*.parquet` (compactação colunar via PyArrow), garantindo carregamento rápido e imunidade a instabilidades externas.
3. **Reprodutibilidade com `uv`:** todo o ambiente é travado em `uv.lock`, enquanto o `requirements.txt` (exigido pelo Streamlit Community Cloud) é regenerado automaticamente via `pre-commit` usando `uv export`.
4. **Rigor estatístico transparente:** o projeto deixa explícito que sorteios são eventos aleatórios independentes e inclui validação *Out-of-Time* (OOT) contra *baseline* aleatório para demonstrar cientificamente o comportamento do modelo.
5. **Segurança desde o commit (DevSecOps):** análise estática de código, auditoria de vulnerabilidades de terceiros e detecção de segredos integradas ao fluxo local (`pre-commit`) e ao CI.

---

## 2. Setup Inicial do Ambiente (`uv` e `pyproject.toml`)

### Criação do projeto e dependências
```bash
uv init loterias-ml --python 3.12
cd loterias-ml

# Dependências de produção
uv add streamlit pandas pyarrow plotly scikit-learn numpy requests openpyxl

# Dependências de desenvolvimento e segurança
uv add --dev pytest ruff taskipy pre-commit pip-audit
```

### Convenções configuradas no `pyproject.toml`
* **Ruff:** limite de `line-length = 100`, verificação de estilo (`E`, `F`, `W`), imports (`I`), modernização (`UP`) e segurança (`S` / `flake8-bandit`).
  * Exceções pontuais (`per-file-ignores`): `S101` liberado em `tests/*` (uso de `assert` no `pytest`) e `S311` liberado em `loterias_ml/ml/*` (geração pseudoaleatória de apostas, sem uso criptográfico).
* **Taskipy:** atalhos padronizados para o dia a dia:
  * `uv run task app` → `streamlit run app.py`
  * `uv run task etl` → `python -m loterias_ml.etl.pipeline`
  * `uv run task lint` → `ruff check --fix . && ruff format .`
  * `uv run task test` → `pytest`
  * `uv run task security` → `pip-audit -r requirements.txt --ignore-vuln CVE-2026-137940`
  * `uv run task check` → `ruff check . && ruff format --check . && pytest`

---

## 3. Qualidade de Código, Segurança e `pre-commit`

### 3.1 Camadas de Segurança (DevSecOps)
1. **SAST (Análise Estática de Código):** regras `S` do **Ruff** verificam padrões inseguros no código Python (senhas *hardcoded*, `eval`, SSL inseguro, chamadas sem `timeout`, etc.).
2. **SCA (Análise de Dependências):** **`pip-audit`** consulta a base oficial de CVEs (PyPI / OSV) contra o `requirements.txt`. Quando um CVE afeta uma dependência transitiva ainda sem correção publicada (como `CVE-2026-137940` no `pillow` trazido pelo `streamlit`), aplica-se `--ignore-vuln` pontual e documentado para não travar o CI enquanto todas as demais vulnerabilidades seguem bloqueadas.
3. **Detecção de Segredos:** **Gitleaks** inspeciona os arquivos no `pre-commit` para impedir o vazamento acidental de senhas (`EMAIL_PASS`), chaves ou tokens no histórico do Git.

### 3.2 Hooks do `.pre-commit-config.yaml`
Executados automaticamente antes de cada `git commit`:
1. **`ruff`** (`--fix`) e **`ruff-format`**: estilo, imports e regras de segurança `S`.
2. **`gitleaks`**: bloqueio de segredos (*Detect hardcoded secrets*).
3. **`pytest`**: execução completa dos testes unitários.
4. **`export-requirements`**: executa `uv export --no-hashes --no-dev --no-emit-project --format requirements-txt -o requirements.txt` sempre que `pyproject.toml` ou `uv.lock` mudam.

> **Comportamento esperado:** sempre que uma nova biblioteca é instalada com `uv add`, o hook `export-requirements` atualiza o `requirements.txt` e pausa o commit para que o arquivo atualizado seja incluído com `git add requirements.txt` antes de repetir o `git commit`.

---

## 4. Arquitetura Modular (`loterias_ml/`)

| Módulo | Responsabilidade |
| :--- | :--- |
| `config.py` | Define `LoteriaConfig`, faixas de dezenas, tabela oficial de preços/probabilidades, regras de bolão CAIXA (`avaliar_bolao_caixa`) e formatação BRL. |
| `services/storage.py` | Centraliza leitura e gravação dos arquivos `data/<slug>.parquet`. |
| `etl/pipeline.py` | Executa carga *Full* (se o Parquet não existir) ou *Delta* (apenas concursos novos), validando integridade e ordenação por número do concurso. |
| `etl/notifier.py` | Monta (`montar_email`) e envia (`enviar_email`) notificações via `smtplib.SMTP_SSL` (`smtp.gmail.com:465`), diferenciando concursos recém-adicionados dos últimos resultados gerais. |
| `analytics/statistics.py` | Calcula contagem histórica, frequência percentual e atraso atual (concursos desde a última aparição) de cada dezena. |
| `analytics/checker.py` | Implementa conferência individual, histórico de premiações, Nota de Equilíbrio (0–100), dicas estatísticas, leitura de planilhas `.xlsx`/`.csv` e análise coletiva. |
| `ml/predictor.py` | Calcula janela dinâmica de treino, gera features temporais por dezena e treina o `RandomForestClassifier`. |
| `ml/filters.py` | Define `FiltroEstatistico`, perfis de geração (*Equilibrado*, *Quentes*, *Atrasadas*), faixas automáticas proporcionais ao tamanho da aposta e gerador com amostragem ponderada. |
| `ml/backtest.py` | Executa a validação *Out-of-Time* nos últimos 30 concursos comparando Top-N do ML contra média de 50 jogos aleatórios. |
| `ui/components.py` | Agrupa todos os blocos da interface Streamlit com `@st.fragment`, incluindo métricas por jogo, cobertura do lote, bloco de cópia para WhatsApp, Top-N fixo do modelo e exportação `.xlsx` (`_gerar_planilha_xlsx`) compatível com o conferidor. |
| `app.py` | Configura a página, gerencia os caches e roteia entre as seções da sidebar. |

---

## 5. Modelagem de ML, Filtros e Backtesting

### 5.1 Random Forest (`ml/predictor.py`)
* **Modelo:** `RandomForestClassifier(n_estimators=150, max_depth=6, class_weight="balanced", random_state=42)`.
* **Janela dinâmica (`calcular_janela_dinamica`):** limita o treino aos concursos mais recentes de forma proporcional ao histórico da modalidade, equilibrando tempo de treino e volume de amostras (`janela × dezenas_do_volante`).
* **Features por dezena em cada concurso:**
  1. Frequência histórica acumulada;
  2. Frequência nos últimos 10 concursos;
  3. Frequência nos últimos 50 concursos;
  4. Atraso atual (quantos concursos se passaram sem ser sorteada).
* **Interpretação do `Score ML (%)`:** devido ao parâmetro `class_weight="balanced"`, a linha neutra das probabilidades previstas fica calibrada em torno de **50%**. O valor representa um índice relativo para ordenação e ponderação das dezenas, não a probabilidade real de sorteio.

### 5.2 Geração Personalizada, Filtros e Exportação (`ml/filters.py` e `ui/components.py`)
* **Ranking determinístico vs. Amostragem ponderada:** o ranking do modelo é fixo para o concurso atual (exibido em destaque como **Top-N fixo do modelo** no expander de ranking), enquanto o botão **Gerar jogos** sorteia novas combinações usando os scores como pesos, permitindo gerar múltiplos jogos variados para bolões.
* **Perfis de ponderação:**
  * *Equilibrado (ML):* 100% score do Random Forest.
  * *Foco nas Quentes:* mistura score do ML com frequência histórica.
  * *Foco nas Atrasadas:* mistura score do ML com atraso atual.
* **Filtros estatísticos dinâmicos:** ajustam-se automaticamente à loteria e à quantidade de dezenas escolhida (pares/ímpares, faixa de soma, máximo de consecutivos e repetidas do concurso anterior na Lotofácil), com trava de segurança de tentativas para evitar loops infinitos em filtros muito restritivos.
* **Indicadores e ciclo fechado com o Conferidor:** cada jogo gerado exibe `Pares/Ímpares` e `Soma`; lotes com mais de 1 jogo mostram a **cobertura percentual do volante**; o resumo fica disponível em `st.code` para cópia em 1 clique no WhatsApp e para download em `.txt` ou `.xlsx` (colunas `Nome`, `1`, `2`, ..., `N`, pronto para importar diretamente em *Conferir Jogos (Planilha)*).

### 5.3 Validação *Out-of-Time* (`ml/backtest.py`)
* Separa os últimos 30 concursos como conjunto de teste e treina exclusivamente com concursos anteriores ao corte (zero *data leakage*).
* Compara os acertos do Top-N previsto contra a média de 50 jogos aleatórios por concurso (na Mega-Sena simples, a expectativa matemática é $6 \times \frac{6}{60} = 0,60$).

---

## 6. Conferidores de Jogos (`analytics/checker.py`)

### Conferência Individual
* Confere as dezenas escolhidas no concurso selecionado e percorre todo o histórico para contar quantas vezes aquela combinação já teria sido premiada.
* Calcula a **Nota de Equilíbrio (0 a 100)** avaliando paridade, soma, sequências, distribuição baixas/altas e repetidas (Lotofácil), cruzando com `freq_df` e `probs_df`.

### Conferência via Planilha (`.xlsx` / `.csv`)
* **Detecção de cabeçalho:** localiza automaticamente a linha de cabeçalho procurando por `"nome"` ou sequência numérica `"1", "2", "3"` — suportando tanto planilhas manuais com linhas/colunas em branco nas bordas quanto a planilha `.xlsx` exportada pelo Gerador de Jogos.
* **Saneamento e integridade:** ignora linhas sem dezenas preenchidas, separa jogos inválidos (repetição interna, número fora do volante ou quantidade fora do limite) e detecta **jogos duplicados** entre participantes.
* **Análise Coletiva:** calcula cobertura percentual do volante, dezenas mais concentradas no grupo, nota média de equilíbrio e alertas acionáveis antes do registro na lotérica.

---

## 7. Performance e UX no Streamlit (`app.py` e `ui/components.py`)

* **Sidebar recolhida por padrão:** `st.set_page_config(..., initial_sidebar_state="collapsed")`, com **Configurações** (loteria) no topo e **Navegação** logo abaixo.
* **Isolamento com `@st.fragment`:** aplicado em `render_secao_frequencias`, `render_secao_ml`, `render_secao_backtest`, `render_pagina_conferidor` e `render_pagina_conferidor_planilha`. Alterar números, cotas ou filtros reexecuta somente aquele fragmento, tornando o cálculo de resumo instantâneo.
* **Persistência de lote em `st.session_state`:** o último lote gerado é salvo em `st.session_state[f"ultimo_lote_{cfg.slug}"]`, garantindo que os jogos permaneçam visíveis na tela após o clique nos botões de download (`.txt` / `.xlsx`).
* **Cache sem warnings de hashing:** a coluna `dezenas` guarda listas Python (não *hashable* pelo padrão do Streamlit), por isso `calcular_frequencias_cached` usa `_df` combinado com chaves leves (`cfg` e `len(df)`):
  ```python
  @st.cache_data(ttl=3600)
  def calcular_frequencias_cached(_df, cfg: LoteriaConfig, total_concursos: int):
      _ = total_concursos
      return calcular_frequencias(_df, cfg)
  ```
* **Cache de modelo:** `treinar_modelo_cached` usa `@st.cache_resource` recebendo `dezenas_tuple` (tupla imutável), `cfg` e `janela_dinamica`.

---

## 8. CI/CD, ETL Automático, Alertas e Dependabot

### 8.1 Pipeline de CI (`.github/workflows/ci.yml`)
Disparado em `push` e `pull_request` na `main`:
1. `uv sync --frozen`
2. `uv run --no-sync task check` (Ruff com regras `S`, formatação e Pytest)
3. `uv run --no-sync task security` (auditoria de CVEs com `pip-audit`)

### 8.2 ETL Incremental e E-mail (`.github/workflows/atualizar_dados.yml`)
* **Agenda:** `cron: "0 6 * * *"` (03h00 no horário de Brasília) + `workflow_dispatch` com input booleano `testar_email`.
* **Fluxo:**
  1. Executa `loterias_ml.etl.pipeline`.
  2. Verifica `git diff --staged --quiet` em `data/*.parquet`; quando há novidades, captura a lista exata de arquivos alterados (`git diff --staged --name-only`) em `steps.commit.outputs.arquivos`, faz commit e push.
  3. Dispara `notifier.py --status sucesso --atualizadas "<arquivos>"` se `atualizado == 'true'` ou `inputs.testar_email == true`, separando os concursos novos do resumo geral dos últimos resultados (e destacando as loterias atualizadas no assunto).
  4. Dispara `notifier.py --status erro` em caso de `if: failure()`, com fallback automático para a URL `/actions` em execuções locais.

### 8.3 Configuração do Gmail (App Password + GitHub Secrets)
1. Ativar **Verificação em duas etapas** na conta Google.
2. Gerar uma **Senha de app** em `myaccount.google.com/apppasswords` (16 letras, remover espaços).
3. Em **GitHub → Settings → Secrets and variables → Actions**, criar os 3 *Repository secrets*: `EMAIL_USER`, `EMAIL_PASS` e `EMAIL_TO`.

### 8.4 Dependabot (`.github/dependabot.yml`)
Monitora semanalmente (toda segunda-feira) tanto `github-actions` (prefixo `ci`) quanto `uv` (prefixo `deps`), abrindo PRs automáticos para manter workflows e pacotes Python atualizados.

---

## 9. Testes Unitários (`tests/`)

A suíte conta com **22 testes unitários** cobrindo:
* Cliente da API e tratamento de respostas (`test_api_client.py`);
* Regras de negócio, faixas de preço e avaliação de Bolão Oficial CAIXA (`test_config.py`);
* Pipeline ETL e persistência em Parquet (`test_etl.py`, `test_storage.py`);
* Cálculo de frequências e atrasos (`test_statistics.py`);
* Modelo Random Forest, filtros e janela dinâmica (`test_predictor.py`);
* Backtesting *Out-of-Time* e montagem/envio de e-mails do notificador (`test_backtest_notifier.py`);
* Conferência manual, leitura de planilhas `.xlsx` com linhas vazias, detecção de duplicados e análise coletiva (`test_checker.py`).

Execução local:
```bash
uv run task check
uv run task security
```

---

## 10. Deploy e Fluxo Diário com Git

### Deploy no Streamlit Community Cloud
1. Conectar o repositório `RicardViana/loterias-ml`, branch `main`, arquivo principal `app.py`.
2. URL em produção: `https://loterias-ml.streamlit.app/`.
3. O Streamlit Cloud lê automaticamente o `requirements.txt` mantido sincronizado pelo `pre-commit`, e cada commit diário do ETL na `main` atualiza os Parquets em produção.

### Boas práticas ao fazer `push`
Como o `github-actions[bot]` realiza commits diários na branch `main` sempre que há novos sorteios, o histórico remoto frequentemente estará à frente do local. Antes de qualquer `git push`, sincronize com *rebase*:

```bash
git add .
git commit -m "tipo: descrição objetiva"
git pull --rebase
git push
```