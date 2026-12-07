"""Transactional e-mail delivery (account verification, password recovery, reports).

Delivery only happens when SMTP is configured (`MAIL_SERVER`). The system never
sends marketing e-mail. Sending a report always requires an explicit action of
the user (the address is typed by him and the message text is generated on
request). In development the reset token may also be returned by the API when
`EXPOSE_RESET_TOKEN=true`; that flag is always false in production.
"""
from __future__ import annotations

import smtplib
import ssl
from email.message import EmailMessage
from email.utils import formataddr

from flask import current_app


def mail_is_configured() -> bool:
    return bool(current_app.config.get("MAIL_SERVER"))


def build_reset_email(to_email: str, name: str, reset_url: str) -> EmailMessage:
    minutes = current_app.config.get("RESET_TOKEN_MINUTES", 30)
    message = EmailMessage()
    message["Subject"] = "FACTOR PRO — recuperação de senha"
    message["From"] = current_app.config.get(
        "MAIL_DEFAULT_SENDER", "FACTOR PRO <no-reply@factorpro.com.br>"
    )
    message["To"] = formataddr((name or to_email, to_email))
    message.set_content(
        "\n".join(
            [
                f"Olá, {name or 'tudo bem'}.",
                "",
                "Recebemos um pedido de recuperação de senha do FACTOR PRO.",
                f"Para definir uma nova senha, acesse o link abaixo (válido por {minutes} minutos):",
                "",
                reset_url,
                "",
                "Se você não fez este pedido, ignore esta mensagem: sua senha atual continua válida.",
                "",
                "Este é um e-mail automático e não recebe respostas.",
                "FACTOR PRO — Gestão Financeira Inteligente",
            ]
        )
    )
    return message


def send_text_email(to_email: str, subject: str, body: str, name: str | None = None) -> bool:
    """Send a plain-text message. Returns False when SMTP is not configured."""
    if not mail_is_configured():
        return False

    message = EmailMessage()
    message["Subject"] = subject
    message["From"] = current_app.config.get(
        "MAIL_DEFAULT_SENDER", "FACTOR PRO <no-reply@factorpro.com.br>"
    )
    message["To"] = formataddr((name or to_email, to_email))
    message.set_content(body)

    _deliver_smtp_message(message)
    return True


def send_backup_email(to_email: str, filename: str, payload: bytes) -> bool:
    """Send the complete backup archive as an off-site copy."""
    if not mail_is_configured():
        return False
    message = EmailMessage()
    message["Subject"] = "FACTOR PRO — cópia de segurança"
    message["From"] = current_app.config.get(
        "MAIL_DEFAULT_SENDER", "FACTOR PRO <no-reply@factorpro.com.br>"
    )
    message["To"] = to_email
    message.set_content(
        "Segue em anexo a cópia de segurança do FACTOR PRO. "
        "O arquivo ZIP contém os dados em JSON, uma planilha XLSX com as tabelas "
        "do aplicativo e, se configurado, os anexos e fotos. Guarde-o em local seguro."
    )
    message.add_attachment(
        payload,
        maintype="application",
        subtype="zip",
        filename=filename,
    )

    _deliver_smtp_message(message)
    return True


def send_password_reset_email(to_email: str, name: str, reset_url: str) -> bool:
    """Try to deliver the reset link. Returns False when SMTP is not configured."""
    if not mail_is_configured():
        return False
    message = build_reset_email(to_email, name, reset_url)
    return send_text_email(
        to_email,
        message["Subject"],
        message.get_content(),
        name,
    )


def send_email_verification_email(to_email: str, name: str, verification_url: str) -> bool:
    """Send the one-time link required to activate a self-registered account."""
    if not mail_is_configured():
        return False
    hours = current_app.config.get("EMAIL_VERIFICATION_TOKEN_HOURS", 24)
    body = "\n".join(
        [
            f"Olá, {name or 'tudo bem'}.",
            "",
            "Recebemos um cadastro no FACTOR PRO usando este endereço de e-mail.",
            f"Para confirmar seu endereço e ativar a conta, acesse o link abaixo (válido por {hours} horas):",
            "",
            verification_url,
            "",
            "Se você não fez este cadastro, ignore esta mensagem.",
            "",
            "Este é um e-mail automático e não recebe respostas.",
            "FACTOR PRO — Gestão Financeira Inteligente",
        ]
    )
    return send_text_email(
        to_email,
        "FACTOR PRO — confirme seu e-mail",
        body,
        name,
    )


def _authenticate(server: smtplib.SMTP) -> None:
    username = (current_app.config.get("MAIL_USERNAME") or "").strip()
    if username:
        password = (current_app.config.get("MAIL_PASSWORD") or "").strip()
        host = (current_app.config.get("MAIL_SERVER") or "").lower()
        if host in {"smtp.gmail.com", "smtp.googlemail.com"}:
            # Google displays app passwords in groups; SMTP expects the 16 characters only.
            password = "".join(password.split())
        if not password:
            raise RuntimeError("MAIL_USERNAME foi configurado, mas MAIL_PASSWORD está vazio.")
        server.login(username, password)


def _deliver_smtp_message(message: EmailMessage) -> None:
    """Send via STARTTLS (587) or implicit TLS (normally 465), with one safe auth retry."""
    host = current_app.config["MAIL_SERVER"]
    port = int(current_app.config.get("MAIL_PORT", 587))
    timeout = max(10, int(current_app.config.get("MAIL_TIMEOUT_SECONDS", 30)))
    gmail_host = host.lower().rstrip(".") in {"smtp.gmail.com", "smtp.googlemail.com"}
    if gmail_host and port in {465, 587}:
        # Gmail requires implicit SSL on 465 and STARTTLS on 587. Do not let a
        # stale or mistyped environment flag cause AUTH to run before TLS.
        use_ssl = port == 465
        use_tls = port == 587
    else:
        use_ssl = bool(current_app.config.get("MAIL_USE_SSL")) or port == 465
        use_tls = bool(current_app.config.get("MAIL_USE_TLS", True)) and not use_ssl
    tls_mode = "SSL implícito" if use_ssl else "STARTTLS" if use_tls else "sem TLS"

    for attempt in range(2):
        stage = "conexão"
        try:
            if use_ssl:
                with smtplib.SMTP_SSL(
                    host,
                    port,
                    timeout=timeout,
                    context=ssl.create_default_context(),
                ) as server:
                    stage = "autenticação"
                    server.ehlo()
                    _authenticate(server)
                    stage = "envio"
                    server.send_message(message)
            else:
                with smtplib.SMTP(host, port, timeout=timeout) as server:
                    server.ehlo()
                    if use_tls:
                        server.starttls(context=ssl.create_default_context())
                        server.ehlo()
                    stage = "autenticação"
                    _authenticate(server)
                    stage = "envio"
                    server.send_message(message)
            return
        except smtplib.SMTPServerDisconnected as exc:
            if stage == "autenticação" and attempt == 0:
                current_app.logger.warning(
                    "Servidor SMTP encerrou a conexão durante a autenticação; tentando uma nova conexão."
                )
                continue
            if stage == "autenticação":
                raise RuntimeError(
                    f"O servidor SMTP {host}:{port} encerrou a conexão durante a autenticação "
                    f"(modo {tls_mode}). "
                    "Confira MAIL_USERNAME, MAIL_PASSWORD e o modo TLS/SSL. Para Gmail, use "
                    "smtp.gmail.com:587 com STARTTLS ou :465 com SSL e uma senha de app."
                ) from exc
            if stage == "envio":
                raise RuntimeError(
                    f"O servidor SMTP {host}:{port} encerrou a conexão durante o envio. "
                    "Confira o limite de tamanho permitido pelo provedor."
                ) from exc
            raise RuntimeError(
                f"Não foi possível manter conexão com o servidor SMTP {host}:{port}. "
                "Confira o host, a porta e a configuração TLS/SSL."
            ) from exc
        except smtplib.SMTPAuthenticationError as exc:
            raise RuntimeError(
                "O servidor SMTP rejeitou a autenticação. Confira MAIL_USERNAME e MAIL_PASSWORD; "
                "para Gmail, use o endereço completo e uma senha de app, não a senha normal da conta."
            ) from exc
