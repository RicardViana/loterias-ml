import argparse
import logging
import os
import smtplib
import ssl
from email.message import EmailMessage
from pathlib import Path

import pandas as pd

from loterias_ml.config import LOTERIAS

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
logger = logging.getLogger(__name__)


def montar_resumo_parquets(pasta_dados: Path = Path("data")) -> str:
    """Lê o último concurso salvo em cada Parquet para incluir no corpo do e-mail."""
    linhas = []
    for cfg in LOTERIAS.values():
        caminho = pasta_dados / f"{cfg.slug}.parquet"
        if not caminho.exists():
            continue
        df = pd.read_parquet(caminho).sort_values("concurso")
        ultimo = df.iloc[-1]
        dezenas = " - ".join(f"{int(d):02d}" for d in sorted(ultimo["dezenas"]))
        linhas.append(
            f"- {cfg.nome}: Concurso #{ultimo['concurso']} ({ultimo['data']}) | {dezenas}"
        )
    return "\n".join(linhas) if linhas else "Nenhum arquivo Parquet encontrado."


def montar_email(status: str, pasta_dados: Path = Path("data")) -> tuple[str, str]:
    """Gera assunto e corpo da mensagem de acordo com o status do ETL."""
    repo = os.getenv("GITHUB_REPOSITORY", "RicardViana/loterias-ml")
    server = os.getenv("GITHUB_SERVER_URL", "https://github.com")
    run_id = os.getenv("GITHUB_RUN_ID", "")
    url_run = f"{server}/{repo}/actions/runs/{run_id}" if run_id else f"{server}/{repo}/actions"

    if status == "sucesso":
        assunto = "[Loterias ML] Novos resultados atualizados"
        resumo = montar_resumo_parquets(pasta_dados)
        corpo = (
            "O ETL incremental encontrou e salvou novos concursos:\n\n"
            f"{resumo}\n\n"
            "App em produção: https://loterias-ml.streamlit.app/\n"
            f"Log da execução: {url_run}\n"
        )
    else:
        assunto = "[Loterias ML] Falha na execução do ETL"
        corpo = (
            "O workflow de atualização diária das loterias falhou.\n\n"
            f"Verifique o log completo em: {url_run}\n"
        )
    return assunto, corpo


def enviar_email(status: str) -> bool:
    """Envia e-mail via SMTP (Gmail por padrão) usando variáveis de ambiente."""
    user = os.getenv("EMAIL_USER", "").strip()
    password = os.getenv("EMAIL_PASS", "").strip()
    destinatario = os.getenv("EMAIL_TO", "").strip() or user
    smtp_host = os.getenv("SMTP_HOST", "smtp.gmail.com")
    smtp_port = int(os.getenv("SMTP_PORT", "465"))

    if not user or not password:
        logger.warning("Secrets EMAIL_USER/EMAIL_PASS não configurados. Notificação ignorada.")
        return False

    assunto, corpo = montar_email(status)

    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = user
    msg["To"] = destinatario
    msg.set_content(corpo)

    contexto = ssl.create_default_context()
    with smtplib.SMTP_SSL(smtp_host, smtp_port, context=contexto) as servidor:
        servidor.login(user, password)
        servidor.send_message(msg)

    logger.info("E-mail de notificação (%s) enviado para %s.", status, destinatario)
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Notificador por e-mail do ETL Loterias ML.")
    parser.add_argument("--status", choices=["sucesso", "erro"], required=True)
    args = parser.parse_args()
    enviar_email(args.status)


if __name__ == "__main__":
    main()
