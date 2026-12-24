# Guia Técnico de Arquitetura, Criação e Manutenção — `loterias-ml`

Este guia documenta todas as decisões técnicas, a organização modular, os pipelines de dados e ML, os conferidores de jogos e a esteira de automação necessários para entender, reproduzir ou evoluir o projeto **Loterias ML (v2)**.

---

## 1. Princípios e Decisões Arquiteturais

1. **Separação de responsabilidades:** nenhuma regra de negócio, cálculo estatístico ou leitura de arquivo fica misturada à interface. O `app.py` atua apenas como orquestrador leve entre cache, dados, modelo e componentes visuais.
2. **Modo *Read-Only* no Dashboard:** o aplicativo nunca consulta APIs externas durante a navegação do usuário. Os resultados ficam armazenados em `data/*.parquet` (compactação colunar via PyArrow), garantindo carregamento rápido e imunidade a instabilidades externas.
3. **Reprodutibilidade com `uv`:** todo o ambiente é travado em `uv.lock`, enquanto o `requirements.txt` (exigido pelo Streamlit Community Cloud) é regenerado automaticamente via `pre-commit` usando `uv export`.
4. **Rigor estatístico transparente:** o projeto deixa explícito que sorteios são eventos aleatórios independentes e inclui validação *Out-of-Time* (OOT) contra *baseline* aleatório para demonstrar cientificamente o comportamento do modelo.

---

## 2. Setup Inicial do Ambiente (`uv` e `pyproject.toml`)

### Criação do projeto e dependências
```bash
uv init loterias-ml --python 3.12
cd loterias-ml

# Dependências de produção
uv add streamlit pandas pyarrow plotly scikit-learn numpy requests openpyxl

# Dependências de desenvolvimento
uv add --dev pytest ruff taskipy pre-commit
```

### Convenções configuradas no `pyproject.toml`
* **Ruff:** limite de `line-length = 100`, verificação de imports (`I`), erros de estilo (`E`, `F`, `W`) e modernização (`UP`).
* **Taskipy:** atalhos padronizados para o dia a dia:
  * `uv run task app` → `streamlit run app.py`
  * `uv run task lint` → `ruff format . && ruff check .`
  * `uv run task check` → `pytest -q`

---

## 3. Qualidade de Código e `pre-commit`

O arquivo `.pre-commit-config.yaml` executa quatro verificações automáticas antes de cada `git commit`:

1. **`ruff`:** bloqueia erros de lint.
2. **`ruff-format`:** garante formatação uniforme em todo o repositório.
3. **`pytest`:** executa a suíte de testes unitários.
4. **`export-requirements`:** executa:
   ```bash
   uv export --no-hashes --no-dev --no-emit-project --format requirements-txt -o requirements.txt
   ```

> **Comportamento esperado:** sempre que uma nova biblioteca é instalada com `uv add` (ex.: `openpyxl`), o hook `export-requirements` atualiza o `requirements.txt` e pausa o commit para que o arquivo atualizado seja incluído com `git add requirements.txt` antes de repetir o `git commit`.

---

## 4. Arquitetura Modular (`loterias_ml/`)

| Módulo | Responsabilidade |
| :--- | :--- |
| `config.py` | Define `LoteriaConfig`, faixas de dezenas, tabela oficial de preços/probabilidades, regras de bolão CAIXA (`avaliar_bolao_caixa`) e formatação BRL. |
| `services/storage.py` | Centraliza leitura e gravação dos arquivos `data/<slug>.parquet`. |
| `etl/pipeline.py` | Executa carga *Full* (se o Parquet não existir) ou *Delta* (apenas concursos novos), validando integridade e ordenação por número do concurso. |
| `etl/notifier.py` | Monta e envia e-mails via `smtplib.SMTP_SSL` (`smtp.gmail.com:465`) com o resumo dos concursos atualizados ou detalhes de erro. |
| `analytics/statistics.py` | Calcula contagem histórica, frequência percentual e atraso atual (concursos desde a última aparição) de cada dezena. |
| `analytics/checker.py` | Implementa conferência individual, histórico de premiações, Nota de Equilíbrio (0–100), dicas estatísticas, leitura de planilhas `.xlsx`/`.csv` e análise coletiva. |
| `ml/predictor.py` | Calcula janela dinâmica de treino, gera features temporais por dezena e treina o `RandomForestClassifier`. |
| `ml/filters.py` | Define `FiltroEstatistico`, perfis de geração (*Equilibrado*, *Quentes*, *Atrasadas*), faixas automáticas proporcionais ao tamanho da aposta e gerador com amostragem ponderada. |
| `ml/backtest.py` | Executa a validação *Out-of-Time* nos últimos 30 concursos comparando Top-N do ML contra média de 50 jogos aleatórios. |
| `ui/components.py` | Agrupa todos os blocos da interface Streamlit com `@st.fragment`. |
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

### 5.2 Geração Personalizada e Filtros (`ml/filters.py`)
* **Perfis de ponderação:**
  * *Equilibrado (ML):* 100% score do Random Forest.
  * *Foco nas Quentes:* mistura score do ML com frequência histórica.
  * *Foco nas Atrasadas:* mistura score do ML com atraso atual.
* **Amostragem ponderada:** o gerador sorteia combinações dando maior probabilidade às dezenas com peso mais alto, respeitando dezenas **fixas** (incluídas em todos os jogos) e **excluídas**.
* **Filtros estatísticos dinâmicos:** quando ativados, ajustam-se automaticamente à loteria e à quantidade de dezenas escolhida:
  * **Pares/Ímpares:** faixa central esperada;
  * **Soma das dezenas:** intervalo em torno da soma média teórica;
  * **Consecutivos:** limita sequências longas;
  * **Repetidas do último concurso:** ativado automaticamente na Lotofácil (faixa padrão de 8 a 10).
* **Trava de segurança:** cada jogo tem limite de tentativas (ex.: 1.500 iterações) para evitar travamento caso o usuário combine dezenas fixas com filtros muito restritivos.

### 5.3 Validação *Out-of-Time* (`ml/backtest.py`)
* Separa os últimos 30 concursos como conjunto de teste.
* Treina o modelo exclusivamente com concursos anteriores ao corte (zero *data leakage*).
* Compara os acertos do Top-N previsto contra a média de 50 jogos aleatórios por concurso (na Mega-Sena simples, a expectativa matemática é $6 \times \frac{6}{60} = 0,60$).
* Oscilações positivas ou negativas em janelas curtas (30 concursos) representam variância amostral esperada; em janelas maiores, a média tende à linha aleatória.

---

## 6. Conferidores de Jogos (`analytics/checker.py`)

### Conferência Individual
* Confere as dezenas escolhidas no concurso selecionado e percorre todo o histórico para listar quantas vezes aquela combinação já teria sido premiada.
* Calcula a **Nota de Equilíbrio (0 a 100)** penalizando desequilíbrio severo de pares/ímpares, soma fora da faixa central, sequências longas, concentração em apenas uma metade do volante e (na Lotofácil) repetidas fora da faixa de 8 a 10.
* Cruza as dezenas com `freq_df` (contagem de quentes/atrasadas) e `probs_df` (score médio do ML).

### Conferência via Planilha (`.xlsx` / `.csv`)
* **Detecção de cabeçalho:** percorre as linhas iniciais procurando por `"nome"` ou sequência numérica `"1", "2", "3"` — permitindo planilhas com linhas ou colunas em branco nas bordas.
* **Identificação de colunas:** reconhece colunas de participante (`Nome`, `Participante`, `Apostador`, `Jogo`, `Jogador`) e colunas de dezenas numeradas (`1`, `2`, ..., `1.0`, `dezena_1`, etc.).
* **Saneamento e integridade:**
  * Ignora linhas sem dezenas preenchidas (informando quantas foram ignoradas);
  * Separa jogos inválidos (repetição interna, número fora do volante ou quantidade fora do permitido);
  * Detecta **jogos duplicados** entre participantes comparando tuplas ordenadas das dezenas.
* **Análise Coletiva:** calcula cobertura percentual do volante, dezenas mais concentradas no grupo, nota média de equilíbrio e alertas acionáveis antes do registro na lotérica.

---

## 7. Performance e UX no Streamlit (`app.py` e `ui/components.py`)

* **Sidebar recolhida por padrão:** `st.set_page_config(..., initial_sidebar_state="collapsed")` prioriza a área útil dos gráficos e tabelas. Na sidebar, **Configurações** (loteria) fica no topo e **Navegação** logo abaixo.
* **Isolamento com `@st.fragment`:** aplicado em `render_secao_frequencias`, `render_secao_ml`, `render_secao_backtest`, `render_pagina_conferidor` e `render_pagina_conferidor_planilha`. Alterar números, cotas ou filtros reexecuta somente aquele fragmento, tornando o cálculo de resumo instantâneo.
* **Cache sem avisos de hashing:** como a coluna `dezenas` do DataFrame armazena listas Python (que não são *hashable* pelo padrão do Streamlit), a função de frequência utiliza `_df` (ignorado no hash) combinado com chaves leves:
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
Disparado em `push` e `pull_request` na `main`: instala o ambiente com `uv sync --frozen` e valida `ruff` + `pytest`.

### 8.2 ETL Incremental e E-mail (`.github/workflows/atualizar_dados.yml`)
* **Agenda:** `cron: "0 6 * * *"` (03h00 no horário de Brasília) + `workflow_dispatch` com input booleano `testar_email`.
* **Fluxo:**
  1. `uv sync --no-dev --frozen`
  2. `uv run --no-sync python -m loterias_ml.etl.pipeline`
  3. Verifica `git diff --staged --quiet` em `data/*.parquet`; só faz commit/push se houver concursos novos (`atualizado=true`).
  4. Dispara `notifier.py --status sucesso` se `atualizado == 'true'` ou `inputs.testar_email == true`.
  5. Dispara `notifier.py --status erro` em caso de `if: failure()`.

### 8.3 Configuração do Gmail (App Password + GitHub Secrets)
1. Ativar **Verificação em duas etapas** na conta Google.
2. Gerar uma **Senha de app** em `myaccount.google.com/apppasswords` (16 letras, remover espaços).
3. Em **GitHub → Settings → Secrets and variables → Actions**, criar os 3 *Repository secrets*: `EMAIL_USER`, `EMAIL_PASS` e `EMAIL_TO`.

### 8.4 Dependabot (`.github/dependabot.yml`)
Deve ficar na raiz de `.github/` (e **não** dentro de `.github/workflows/`):
```yaml
version: 2
updates:
  - package-ecosystem: "github-actions"
    directory: "/"
    schedule:
      interval: "weekly"
      day: "monday"
    commit-message:
      prefix: "ci"
    labels:
      - "dependencies"
      - "github-actions"
```

---

## 9. Testes Unitários (`tests/`)

A suíte em `tests/` cobre:
* Regras de negócio, faixas de preço e avaliação de Bolão Oficial CAIXA (`test_config.py`);
* Filtros estatísticos, limites de soma, sequências e geração com fixas/excluídas (`test_filters.py`);
* Validação temporal *Out-of-Time* (`test_backtest.py`);
* Conferência manual, leitura de planilhas `.xlsx` com linhas vazias, detecção de duplicados e análise coletiva (`test_checker.py`).

Execução local:
```bash
uv run task lint
uv run task check
```

---

## 10. Deploy e Fluxo Diário com Git

### Deploy no Streamlit Community Cloud
1. Conectar o repositório `RicardViana/loterias-ml`, branch `main`, arquivo principal `app.py`.
2. O Streamlit Cloud lê automaticamente o `requirements.txt` mantido atualizado pelo hook do `pre-commit`.
3. A cada commit automático do ETL na `main`, os novos resultados em `data/*.parquet` já ficam disponíveis no aplicativo em produção.

### Boas práticas ao fazer `push`
Como o `github-actions[bot]` realiza commits diários na branch `main` sempre que há novos sorteios, o histórico remoto frequentemente estará à frente do local. Antes de qualquer `git push`, sincronize com *rebase*:

```bash
git add .
git commit -m "tipo: descrição objetiva"
git pull --rebase
git push
```