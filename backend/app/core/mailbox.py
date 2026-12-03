"""Leitura de caixas de e-mail do Microsoft 365 (Graph, client credentials).

Usada por Contas a Pagar (boletos) e por Tickets (chamados por e-mail). Permissão de
aplicativo **Mail.Read** no diretório da empresa (`tenants.entra_tenant_id`); recomenda-se
restringir o app às caixas usadas com uma Application Access Policy do Exchange.
"""

import base64
import html
import re
from dataclasses import dataclass, field
from datetime import datetime
from typing import Protocol

import httpx

from app.core.graph import GRAPH, IntegrationError, graph_token
from app.modules.platform.models import Tenant

MAX_ATTACHMENT = 15 * 1024 * 1024


@dataclass
class IncomingMessage:
    id: str
    from_name: str | None
    from_email: str | None
    subject: str | None
    received_at: datetime
    body: str
    attachments: list[tuple[str, str, bytes]] = field(default_factory=list)  # nome, tipo, bytes
    to: list[str] = field(default_factory=list)  # destinatários (para + cópia), minúsculos


class MailSource(Protocol):
    async def fetch(
        self, tenant: Tenant, mailbox: str, since: datetime | None
    ) -> list[IncomingMessage]: ...


class GraphMailSource:
    def __init__(self, client: httpx.AsyncClient | None = None):
        self._client = client

    async def fetch(self, tenant, mailbox, since) -> list[IncomingMessage]:
        async with self._client or httpx.AsyncClient(timeout=httpx.Timeout(30.0)) as http:
            token = await graph_token(http, tenant.entra_tenant_id)
            http.headers["Authorization"] = f"Bearer {token}"
            params = {
                "$select": (
                    "id,internetMessageId,subject,from,toRecipients,ccRecipients,"
                    "receivedDateTime,body,hasAttachments"
                ),
                "$orderby": "receivedDateTime desc",
                "$top": "50",
            }
            if since:
                params["$filter"] = f"receivedDateTime ge {since:%Y-%m-%dT%H:%M:%SZ}"
            r = await http.get(f"{GRAPH}/users/{mailbox}/mailFolders/inbox/messages", params=params)
            if r.status_code == 404:
                raise IntegrationError(f"Caixa {mailbox} não encontrada no Microsoft 365")
            if r.status_code == 403:
                raise IntegrationError("Sem permissão para ler a caixa (Mail.Read)")
            if r.status_code >= 400:
                raise IntegrationError(f"Microsoft 365 respondeu {r.status_code}")
            out = []
            for m in r.json().get("value", []):
                attachments = []
                if m.get("hasAttachments"):
                    a = await http.get(f"{GRAPH}/users/{mailbox}/messages/{m['id']}/attachments")
                    for att in a.json().get("value", []) if a.status_code == 200 else []:
                        if att.get("@odata.type") != "#microsoft.graph.fileAttachment":
                            continue
                        if att.get("size", 0) > MAX_ATTACHMENT or att.get("isInline"):
                            continue  # imagens de assinatura vêm como anexos "inline"
                        attachments.append(
                            (
                                att.get("name") or "anexo",
                                att.get("contentType") or "application/octet-stream",
                                base64.b64decode(att.get("contentBytes") or ""),
                            )
                        )
                sender = (m.get("from") or {}).get("emailAddress") or {}
                to = [
                    (r.get("emailAddress") or {}).get("address", "").lower()
                    for r in (m.get("toRecipients") or []) + (m.get("ccRecipients") or [])
                ]
                body = (m.get("body") or {}).get("content") or ""
                out.append(
                    IncomingMessage(
                        id=m.get("internetMessageId") or m["id"],
                        from_name=sender.get("name"),
                        from_email=sender.get("address"),
                        subject=m.get("subject"),
                        received_at=datetime.fromisoformat(
                            m["receivedDateTime"].replace("Z", "+00:00")
                        ),
                        body=_strip_html(body),
                        attachments=attachments,
                        to=[a for a in to if a],
                    )
                )
            return out


def _strip_html(s: str) -> str:
    s = re.sub(r"(?is)<(script|style).*?</\1>", " ", s)
    s = re.sub(r"(?i)<br\s*/?>|</p>|</div>|</tr>", "\n", s)
    return html.unescape(re.sub(r"<[^>]+>", " ", s))
