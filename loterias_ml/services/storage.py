from pathlib import Path

import pandas as pd

from loterias_ml.config import DATA_DIR, obter_config_por_slug


def caminho_parquet(slug: str, base_dir: Path = DATA_DIR) -> Path:
    """Resolve o caminho do Parquet garantindo que o slug está na allowlist."""
    cfg = obter_config_por_slug(slug)
    destino = (base_dir / f"{cfg.slug}.parquet").resolve()
    if destino.parent != base_dir.resolve():
        raise ValueError("Caminho de arquivo fora do diretório de dados permitido.")
    return destino


def salvar_historico_parquet(df: pd.DataFrame, slug: str, base_dir: Path = DATA_DIR) -> Path:
    """Salva o histórico em Parquet de forma atômica, ordenada e sem duplicatas."""
    base_dir.mkdir(parents=True, exist_ok=True)
    destino = caminho_parquet(slug, base_dir)
    temporario = destino.with_suffix(".parquet.tmp")

    df_limpo = (
        df[["concurso", "data", "dezenas"]]
        .copy()
        .drop_duplicates(subset=["concurso"], keep="last")
        .sort_values("concurso")
        .reset_index(drop=True)
    )
    df_limpo["concurso"] = df_limpo["concurso"].astype("int64")
    df_limpo["data"] = df_limpo["data"].astype(str)
    df_limpo["dezenas"] = df_limpo["dezenas"].apply(lambda x: [int(d) for d in x])

    df_limpo.to_parquet(temporario, index=False, engine="pyarrow")
    temporario.replace(destino)
    return destino


def carregar_historico_parquet(slug: str, base_dir: Path = DATA_DIR) -> pd.DataFrame:
    """Lê o histórico local em Parquet (usado pelo Streamlit em modo Read-Only)."""
    caminho = caminho_parquet(slug, base_dir)
    if not caminho.exists():
        raise FileNotFoundError(
            f"Base local não encontrada para '{slug}' ({caminho}). "
            "Execute 'uv run task etl' primeiro."
        )

    df = pd.read_parquet(caminho, engine="pyarrow")
    df["dezenas"] = df["dezenas"].apply(lambda x: [int(d) for d in x])
    return df.sort_values("concurso").reset_index(drop=True)
