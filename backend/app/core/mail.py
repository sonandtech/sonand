"""Envio de e-mail com backends trocáveis por variável de ambiente.

- console: escreve no log (padrão em dev);
- smtp: qualquer servidor SMTP (Mailpit em dev, SES/SendGrid/Google Workspace em produção);
- memory: guarda em `outbox` (testes);
- disabled: não envia.

O envio roda em BackgroundTasks, depois da resposta: falha de e-mail nunca derruba a ação.
"""

import logging
import smtplib
import ssl
from dataclasses import dataclass, field
from email.message import EmailMessage
from email.utils import make_msgid

from fastapi import BackgroundTasks
from starlette.concurrency import run_in_threadpool

from app.core.config import Settings, get_settings

log = logging.getLogger("sonand.mail")


@dataclass
class Email:
    to: list[str]
    subject: str
    text: str
    html: str | None = None
    headers: dict[str, str] = field(default_factory=dict)


outbox: list[Email] = []  # backend "memory"


def _build(msg: Email, settings: Settings) -> EmailMessage:
    m = EmailMessage()
    m["From"] = settings.mail_from
    m["To"] = ", ".join(msg.to)
    m["Subject"] = msg.subject
    m["Message-ID"] = make_msgid(domain="sonand")
    for k, v in msg.headers.items():
        m[k] = v
    m.set_content(msg.text)
    if msg.html:
        m.add_alternative(msg.html, subtype="html")
    return m


def _smtp_send(m: EmailMessage, s: Settings) -> None:
    ctx = ssl.create_default_context()
    if s.smtp_ssl:
        server: smtplib.SMTP = smtplib.SMTP_SSL(s.smtp_host, s.smtp_port, context=ctx, timeout=20)
    else:
        server = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=20)
    with server:
        if s.smtp_starttls and not s.smtp_ssl:
            server.starttls(context=ctx)
        if s.smtp_username:
            server.login(s.smtp_username, s.smtp_password)
        server.send_message(m)


async def send(msg: Email) -> None:
    settings = get_settings()
    to = sorted({a.strip().lower() for a in msg.to if a and "@" in a})
    if not to or settings.mail_backend == "disabled":
        return
    msg.to = to
    try:
        if settings.mail_backend == "memory":
            outbox.append(msg)
        elif settings.mail_backend == "console":
            log.info("E-mail para %s: %s\n%s", ", ".join(to), msg.subject, msg.text)
        else:
            await run_in_threadpool(_smtp_send, _build(msg, settings), settings)
    except Exception:  # noqa: BLE001 — e-mail é melhor esforço
        log.exception("Falha ao enviar e-mail para %s (%s)", to, msg.subject)


def send_later(background: BackgroundTasks, *messages: Email) -> None:
    for m in messages:
        background.add_task(send, m)


def enabled() -> bool:
    return get_settings().mail_backend != "disabled"
