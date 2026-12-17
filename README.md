# Loterias ML

Aplicação web em **Python + Streamlit** focada em **Mega-Sena** e **Lotofácil** (com arquitetura extensível para novas modalidades), oferecendo consulta às regras oficiais da CAIXA, análise estatística histórica e gerador de jogos com **Machine Learning** (`RandomForestClassifier`) e simulação de **Bolão e Cotas**.

> **Aviso:** Sorteios de loteria são eventos aleatórios e independentes. Nenhum modelo estatístico ou de Machine Learning prevê resultados futuros com confiabilidade. Este projeto tem finalidade educacional e de portfólio em engenharia de dados, segurança e ciência de dados.

## Funcionalidades

- **Painel informativo por modalidade:** resumo das regras oficiais da CAIXA, aposta mínima, probabilidades, explicação sobre Bolão e Cotas, comparativo entre jogos simples vs. jogos com mais dezenas e link direto para o portal oficial.
- **Análise histórica:** gráfico interativo das dezenas mais sorteadas, frequência percentual e atraso atual de cada número.
- **Machine Learning com janela dinâmica:** `RandomForestClassifier` (150 árvores, `max_depth=6`, `class_weight="balanced"`) com orçamento fixo de 12.000 amostras, adaptando automaticamente a janela de treino ao tamanho do volante e do histórico (200 concursos na Mega-Sena e 480 na Lotofácil).
- **Gerador de jogos + Bolão livre:** escolha livre da quantidade de dezenas, quantidade de jogos (1 a 100), estratégia (Amostragem Ponderada ou Top Probabilidades), opção de Bolão com divisão por pessoas/cotas, aviso não bloqueante das regras oficiais da CAIXA e exportação em `.txt`.

## Arquitetura, Segurança e CI/CD

- **Separação Leitura vs. Escrita (Menor Privilégio):**
  - O **GitHub Actions** (`atualizar_dados.yml`) roda diariamente o ETL: carga **Full** na primeira execução e **Incremental** nas demais, gravando arquivos otimizados em `data/{slug}.parquet`.
  - O **Streamlit** (`app.py`) opera **100% Read-Only**: lê apenas os arquivos Parquet locais, sem credenciais, sem escrita em disco e sem chamadas externas disparadas por clique de usuário.
- **Proteções implementadas:**
  - Allowlist estrita de modalidades (`config.py`) contra *SSRF* e *path traversal*.
  - Validação de schema e faixa numérica na ingestão (`api_client.py`).
  - Gravação atômica em Parquet (`storage.py`).
  - Permissões mínimas nos workflows (`contents: read` no CI e `contents: write` restrito ao job de ETL).
- **Qualidade Shift-Left:**
  - **`pre-commit`** roda Ruff, Pytest e exportação do `requirements.txt` automaticamente antes de cada `git commit`.
  - **`taskipy`** padroniza os comandos locais e na esteira de CI (`ci.yml`).

## Pré-requisitos

- Python 3.12+
- Git
- [`uv`](https://docs.astral.sh/uv/) instalado e disponível no `PATH`

## Instalação

### Windows (automatizado)

Execute na raiz do projeto (duplo clique ou terminal):

```bat
setup_ambiente.bat
```

O script cria/atualiza a `.venv` conforme o `pyproject.toml`, cria/atualiza o `requirements.txt` de produção (sem bibliotecas de dev) e registra os hooks do `pre-commit`.

### Linux / macOS / Terminal manual

```bash
uv sync
uv run task export
uv run pre-commit install
```

## Como usar (Atalhos `taskipy`)

| Comando | O que faz |
|---|---|
| `uv run task etl` | Executa o ETL (carga Full na 1ª vez, Incremental nas demais) |
| `uv run task app` | Inicia o Streamlit em `http://localhost:8501` |
| `uv run task lint` | Corrige lint e formata o código com Ruff |
| `uv run task test` | Executa todos os testes unitários com Pytest |
| `uv run task check` | Roda a validação completa de CI (`ruff check`, `ruff format --check` e `pytest`) |
| `uv run task export` | Regera o `requirements.txt` de produção para o Streamlit Cloud |

### Execução rápida local

```bash
uv run task etl
uv run task app
```

## Como adicionar novas modalidades no futuro

1. Inclua uma nova entrada no dicionário `LOTERIAS` em `loterias_ml/config.py` com as respectivas `FaixaAposta`.
2. Execute `uv run task etl` para gerar o Parquet inicial.
3. A nova loteria passa a aparecer automaticamente na sidebar, com regras, gráficos, janela dinâmica de ML e gerador de jogos.

## Deploy online (Streamlit Community Cloud)

1. Execute `setup_ambiente.bat` e `uv run task etl`.
2. Suba o repositório para o GitHub e habilite permissão de escrita para workflows em **Settings -> Actions -> General -> Workflow permissions -> Read and write permissions**.
3. Acesse [share.streamlit.io](https://share.streamlit.io), selecione o repositório e defina `app.py` como arquivo principal.