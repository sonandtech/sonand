"""Leitura da caixa de e-mail de contas.

- `simulated` (padrão, teste local): devolve três boletos de exemplo por mês — nada sai da
  Sonand. A importação é idempotente (id da mensagem), então ler de novo não duplica.
- `live`: Microsoft Graph (`core/mailbox.py`), permissão de aplicativo **Mail.Read**.
"""

from app.core.config import get_settings
from app.core.db import utcnow
from app.core.mailbox import GraphMailSource, IncomingMessage, MailSource
from app.modules.contas import demo

__all__ = ["IncomingMessage", "MailSource", "mail_source"]


class SimulatedMailSource:
    async def fetch(self, tenant, mailbox, since) -> list[IncomingMessage]:
        now = utcnow()
        return [
            IncomingMessage(
                id=m["id"],
                from_name=m["from_name"],
                from_email=m["from_email"],
                subject=m["subject"],
                received_at=now,
                body=m["body"],
                attachments=m["attachments"],
            )
            for m in demo.demo_messages(now.date())
        ]


_simulated = SimulatedMailSource()


def mail_source() -> MailSource:
    return _simulated if get_settings().payables_integration == "simulated" else GraphMailSource()
