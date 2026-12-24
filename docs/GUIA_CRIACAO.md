# Guia Técnico de Arquitetura e Evolução — `loterias-ml`

Este documento registra as decisões de arquitetura, o fluxo de dados, a modelagem de Machine Learning, os módulos de conferência e a esteira de automação do projeto **Loterias ML (v2)**.

---

## 1. Visão Arquitetural

O projeto segue o princípio de **separação de responsabilidades** com modo **Read-Only** na camada de apresentação:

1. **Camada de Ingestão (`loterias_ml/etl/`):** consome os resultados oficiais, atualiza incrementalmente os arquivos `.parquet` em `data/` e dispara alertas por e-mail.
2. **Camada de Armazenamento (`loterias_ml/services/storage.py`):** centraliza leitura e escrita em Parquet (PyArrow), evitando chamadas externas durante o uso do dashboard.
3. **Camada Analítica (`loterias_ml/analytics/`):** calcula frequências, atrasos, conferência de jogos individuais, leitura de planilhas (`.xlsx` / `.csv`) e diagnóstico estatístico coletivo.
4. **Camada de Machine Learning (`loterias_ml/ml/`):** treina o `RandomForestClassifier`, aplica filtros estatísticos na geração de apostas e executa validação temporal (*Out-of-Time*).
5. **Camada de Interface (`loterias_ml/ui/components.py` e `app.py`):** renderiza o aplicativo Streamlit de forma modular e reativa.

---

## 2. Gerenciamento de Ambiente e Qualidade

* **Gerenciador de pacotes:** `uv` (`pyproject.toml` + `uv.lock`).
* **Exportação para deploy:** um hook do `pre-commit` (`export-requirements`) executa `uv export --no-hashes --no-dev --no-emit-project --format requirements-txt -o requirements.txt` sempre que há mudança de dependências (como a adição do `openpyxl`), mantendo o Streamlit Cloud sincronizado automaticamente.
* **Lint e Testes:** `ruff` (limite de 100 caracteres por linha) e `pytest` executados tanto localmente (`uv run task lint` / `uv run task check`) quanto no CI do GitHub.

---

## 3. ETL Incremental e Notificações

* **Workflow:** `.github/workflows/atualizar_dados.yml` roda diariamente às `06:00 UTC` (`cron: "0 6 * * *"`) e aceita disparo manual (`workflow_dispatch`).
* **Commit condicional:** só realiza commit e push em `data/*.parquet` quando `git diff --staged` detecta novos concursos.
* **Notificador (`loterias_ml/etl/notifier.py`):** envia e-mail via SMTP do Gmail (`smtp.gmail.com:465`) usando `EMAIL_USER`, `EMAIL_PASS` (Senha de App) e `EMAIL_TO` configurados nos *GitHub Secrets*.
  * Dispara automaticamente em caso de novos concursos (`--status sucesso`), falha no pipeline (`--status erro`) ou quando a opção manual `testar_email` é marcada no `workflow_dispatch`.
* **Manutenção de Actions:** `.github/dependabot.yml` verifica semanalmente (toda segunda-feira) atualizações nas GitHub Actions e abre PRs com prefixo `ci`.

---

## 4. Machine Learning, Filtros e Backtesting

### Modelo (`predictor.py`)
* **Algoritmo:** `RandomForestClassifier(n_estimators=150, max_depth=6, class_weight="balanced")`.
* **Janela dinâmica:** calculada proporcionalmente ao histórico da modalidade para equilibrar volume de treino e velocidade.
* **Features por dezena:** frequência histórica total, frequência nos últimos 10 e 50 concursos e atraso atual (concursos sem sair).

### Geração Personalizada (`filters.py`)
* Utiliza **amostragem ponderada** combinando o score do ML com o perfil selecionado (*Equilibrado*, *Foco nas Quentes* ou *Foco nas Atrasadas*).
* Suporta dezenas **fixas** (obrigatórias em todos os jogos) e **excluídas**.
* **Filtros estatísticos dinâmicos:** faixas padrão de pares/ímpares, soma total das dezenas, máximo de consecutivos e repetidas do concurso anterior (Lotofácil) são recalculadas conforme a quantidade de dezenas escolhida, com trava de segurança de tentativas para evitar loops infinitos em filtros muito restritivos.

### Validação *Out-of-Time* (`backtest.py`)
* Recua 30 concursos no histórico, treina exclusivamente com dados anteriores ao corte (evitando *data leakage*) e compara os acertos do Top-N previsto contra a média de 50 jogos aleatórios por concurso.
* Demonstra empiricamente o comportamento estatístico de eventos aleatórios independentes frente a uma linha de base (*baseline*) calibrada.

---

## 5. Conferidor de Jogos e Leitor de Planilhas (`checker.py`)

### Conferência Individual
* Confere as dezenas escolhidas contra qualquer concurso do histórico e varre toda a base para contar quantas vezes aquela combinação teria sido premiada.
* Calcula uma **Nota de Equilíbrio (0 a 100)** avaliando paridade, soma, sequências, distribuição baixas/altas, repetidas (Lotofácil) e mescla de dezenas quentes/atrasadas, gerando dicas práticas.

### Conferência via Planilha (`.xlsx` / `.csv`)
* **Leitura resiliente:** localiza automaticamente a linha de cabeçalho (mesmo com linhas ou colunas vazias no topo/esquerda), identifica a coluna de participante (`Nome`, `Participante`, etc.) e as colunas numeradas de dezenas (`1`, `2`, `3`...).
* **Saneamento:** ignora linhas ainda não preenchidas, sinaliza jogos inválidos (dezenas repetidas no mesmo jogo, fora do volante ou quantidade fora do limite) e detecta **jogos duplicados** entre participantes.
* **Análise Coletiva:** mede a cobertura percentual do volante, identifica concentração excessiva em dezenas específicas, calcula a nota média de equilíbrio do grupo e permite inspecionar cada jogo individualmente.

---

## 6. Performance e UX no Streamlit (`app.py` e `components.py`)

* **Sidebar recolhida por padrão:** `initial_sidebar_state="collapsed"`, com **Configurações** (escolha da loteria) no topo e **Navegação** logo abaixo.
* **Fragmentos (`@st.fragment`):** aplicados na Análise de Dezenas, Gerador de Jogos, Backtesting e Conferidores. Alterações em inputs (como quantidade de jogos, cotas do bolão ou sliders de filtro) reexecutam apenas o fragmento alterado, eliminando recarregamentos desnecessários da página inteira.
* **Cache sem warnings de hashing:** `calcular_frequencias_cached(_df, cfg, len(df))` ignora o hash da coluna de listas do DataFrame (`_df`) e usa `cfg` + `len(df)` como chaves leves de invalidação.