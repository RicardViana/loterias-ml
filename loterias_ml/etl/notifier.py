import argparse
import os
import smtplib
from email.message import EmailMessage
from pathlib import Path

from loterias_ml.config import LOTERIAS
from loterias_ml.services.storage import carregar_historico_parquet

APP_URL = "https://loterias-ml.streamlit.app/"
ACTIONS_URL_PADRAO = "https://github.com/RicardViana/loterias-ml/actions"
SMTP_HOST = "smtp.gmail.com"
SMTP_PORT = 465


def extrair_slugs_atualizados(atualizadas_raw: str) -> set[str]:
    """Converte lista separada por vírgula (caminhos ou slugs) em conjunto de slugs."""
    if not atualizadas_raw:
        return set()
    return {Path(item.strip()).stem.lower() for item in atualizadas_raw.split(",") if item.strip()}


def _obter_url_execucao() -> str:
    repo = os.getenv("GITHUB_REPOSITORY")
    run_id = os.getenv("GITHUB_RUN_ID")
    if repo and run_id:
        return f"https://github.com/{repo}/actions/runs/{run_id}"
    return ACTIONS_URL_PADRAO


def _coletar_resumo_loterias(
    slugs_atualizados: set[str],
) -> tuple[list[str], list[str], list[str]]:
    """Retorna linhas de novos concursos, nomes atualizados e todos os últimos resultados."""
    linhas_novos: list[str] = []
    nomes_novos: list[str] = []
    linhas_ultimos: list[str] = []

    for cfg in LOTERIAS.values():
        try:
            df = carregar_historico_parquet(cfg.slug)
        except FileNotFoundError:
            continue

        if df.empty:
            continue

        ultimo = df.sort_values("concurso").iloc[-1]
        concurso = int(ultimo["concurso"])
        data_str = str(ultimo["data"])
        dezenas_fmt = " - ".join(f"{int(d):02d}" for d in sorted(ultimo["dezenas"]))

        linhas_ultimos.append(f"- {cfg.nome}: Concurso #{concurso} ({data_str}) | {dezenas_fmt}")

        if cfg.slug.lower() in slugs_atualizados:
            linhas_novos.append(f"- {cfg.nome}: Concurso #{concurso} ({data_str})")
            nomes_novos.append(cfg.nome)

    return linhas_novos, nomes_novos, linhas_ultimos


def montar_email(
    status: str,
    slugs_atualizados: set[str] | None = None,
) -> tuple[str, str]:
    """Monta assunto e corpo do e-mail de notificação do ETL."""
    url_log = _obter_url_execucao()
    bloco_rodape = f"App em produção: {APP_URL}\nLog da execução: {url_log}"

    if status != "sucesso":
        assunto = "[Loterias ML] Falha na execução do ETL"
        corpo = (
            "O pipeline de ETL incremental falhou durante a execução.\n\n"
            "Verifique os detalhes no log do GitHub Actions:\n"
            f"{bloco_rodape}\n"
        )
        return assunto, corpo

    slugs = slugs_atualizados or set()
    linhas_novos, nomes_novos, linhas_ultimos = _coletar_resumo_loterias(slugs)

    if linhas_novos:
        nomes_str = ", ".join(nomes_novos)
        assunto = f"[Loterias ML] Novos resultados atualizados ({nomes_str})"
        bloco_novos = "O ETL incremental encontrou e salvou novos concursos:\n\n" + "\n".join(
            linhas_novos
        )
    else:
        assunto = "[Loterias ML] Resumo do ETL (nenhum concurso novo)"
        bloco_novos = "Execução concluída sem novos concursos (disparo de teste)."

    bloco_ultimos = "Últimos resultados:\n\n" + (
        "\n".join(linhas_ultimos) if linhas_ultimos else "- Nenhum histórico disponível."
    )

    corpo = f"{bloco_novos}\n\n{bloco_ultimos}\n\n{bloco_rodape}\n"
    return assunto, corpo


def enviar_email(status: str, atualizadas_raw: str = "") -> bool:
    email_user = os.getenv("EMAIL_USER")
    email_pass = os.getenv("EMAIL_PASS")
    email_to = os.getenv("EMAIL_TO")

    if not all([email_user, email_pass, email_to]):
        print("Variáveis EMAIL_USER, EMAIL_PASS ou EMAIL_TO não configuradas. Envio ignorado.")
        return False

    slugs = extrair_slugs_atualizados(atualizadas_raw)
    assunto, corpo = montar_email(status=status, slugs_atualizados=slugs)

    msg = EmailMessage()
    msg["Subject"] = assunto
    msg["From"] = str(email_user)
    msg["To"] = str(email_to)
    msg.set_content(corpo)

    with smtplib.SMTP_SSL(SMTP_HOST, SMTP_PORT) as smtp:
        smtp.login(str(email_user), str(email_pass))
        smtp.send_message(msg)

    print(f"E-mail de notificação ({status}) enviado para {email_to}.")
    return True


def main() -> None:
    parser = argparse.ArgumentParser(description="Envia notificação por e-mail do ETL.")
    parser.add_argument(
        "--status",
        choices=["sucesso", "erro"],
        required=True,
        help="Status final da execução do ETL.",
    )
    parser.add_argument(
        "--atualizadas",
        default="",
        help="Arquivos ou slugs atualizados separados por vírgula.",
    )
    args = parser.parse_args()
    enviar_email(status=args.status, atualizadas_raw=args.atualizadas)


if __name__ == "__main__":
    main()
