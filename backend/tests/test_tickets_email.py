"""Chamados por e-mail: chamado novo, resposta pelo código no assunto, setor pelo
destinatário, remetentes ignorados e leitura idempotente."""

from datetime import timedelta

import pytest

from app.core import mail
from app.core.config import get_settings
from app.core.db import utcnow
from app.core.mailbox import IncomingMessage
from app.modules.tickets import inbound
from tests.conftest import PNG

MAILBOX = "chamados@acme.example.com"


class FakeSource:
    def __init__(self):
        self.messages: list[IncomingMessage] = []

    async def fetch(self, tenant, mailbox, since):
        assert mailbox == MAILBOX
        return list(self.messages)


@pytest.fixture
async def box(admin, monkeypatch):
    """Caixa "live" configurada, lendo de uma fonte falsa."""
    src = FakeSource()
    monkeypatch.setattr(get_settings(), "ticket_mail_integration", "live")
    monkeypatch.setattr(inbound, "GraphMailSource", lambda: src)
    r = await admin.put("/api/tickets/email/settings", json={"mailbox": MAILBOX, "enabled": True})
    assert r.status_code == 200, r.text
    assert r.json()["enabled"] is True
    return src


_seq = iter(range(1, 10_000))


def msg(sender: str, subject: str, body: str = "Texto", **kw) -> IncomingMessage:
    n = next(_seq)
    return IncomingMessage(
        id=f"<m{n}@test>",
        from_name=None,
        from_email=sender,
        subject=subject,
        received_at=utcnow() + timedelta(seconds=n),
        body=body,
        **kw,
    )


async def sync(admin) -> dict:
    r = await admin.post("/api/tickets/email/sync")
    assert r.status_code == 200, r.text
    return r.json()


def test_text_helpers():
    assert inbound.clean_subject("RE: Fwd: [SON-0007] Impressora") == "Impressora"
    assert inbound.clean_subject("   ") == "(sem assunto)"
    for real in ("Férias em janeiro", "Notebook não entregue", "Estou ausente amanhã"):
        assert not inbound._AUTO_REPLY_RE.search(real), real
    assert inbound.ticket_code("Re: [SON-0042] x", "SON") == 42
    assert inbound.ticket_code("Re: [GLX-0042] x", "SON") is None
    body = "Pode ser amanhã?\n\nEm qua., 3 de dez. de 2026, Carla escreveu:\n> Quando?\n> ok"
    assert inbound.clean_body(body) == "Pode ser amanhã?"
    outlook = "Segue.\r\n\r\n________________________________\r\nDe: Carla\r\nEnviado: hoje"
    assert inbound.clean_body(outlook) == "Segue."
    assert inbound.clean_body("De: Ana\nPara: TI\nTexto").startswith("De: Ana")


async def test_new_ticket_and_reply_by_email(box, admin, ana, carla):
    mail.outbox.clear()
    box.messages = [
        msg(
            ana.user.email.upper(),  # maiúsculas no endereço não importam
            "Notebook não liga",
            "Apertei o botão e nada.\n\nObrigada\n\nEm seg., alguém escreveu:\n> antigo",
            attachments=[("print.png", "image/png", PNG), ("dados.zip", "application/zip", b"PK")],
        )
    ]
    assert await sync(admin) == {"created": 1, "replied": 0, "ignored": 0, "error": None}
    t = (await ana.get("/api/tickets")).json()["items"][0]
    assert t["title"] == "Notebook não liga" and t["source"] == "email"
    d = (await ana.get(f"/api/tickets/{t['id']}")).json()
    assert d["description"].startswith("Apertei o botão e nada.\n\nObrigada")
    assert "antigo" not in d["description"]
    assert "Anexos ignorados: dados.zip" in d["description"]
    assert [a["filename"] for a in d["attachments"]] == ["print.png"]
    # confirmação ao solicitante com Reply-To na caixa: responder vira mensagem
    conf = next(m for m in mail.outbox if ana.user.email in m.to)
    assert conf.headers.get("Reply-To") == MAILBOX
    assert "responda este e-mail" in conf.text.lower()

    # resposta do solicitante (assunto com o código)
    box.messages.append(msg(ana.user.email, f"RE: [{t['code']}] Notebook não liga", "Agora liga!"))
    assert (await sync(admin))["replied"] == 1
    d = (await ana.get(f"/api/tickets/{t['id']}")).json()
    assert [m["body"] for m in d["messages"]] == ["Agora liga!"]

    # ler de novo não duplica nada
    assert await sync(admin) == {"created": 0, "replied": 0, "ignored": 0, "error": None}

    # resolvido + resposta do solicitante = reabre
    await carla.patch(f"/api/tickets/{t['id']}", json={"status": "resolved"})
    box.messages.append(msg(ana.user.email, f"Re: [{t['code']}] x", "Parou de novo"))
    await sync(admin)
    assert (await ana.get(f"/api/tickets/{t['id']}")).json()["status"] == "open"

    log = (await admin.get("/api/tickets/email/log")).json()
    assert [e["outcome"] for e in log] == ["replied", "replied", "created"]
    assert log[-1]["ticket"]["code"] == t["code"]


async def test_reply_from_someone_who_cannot_see_becomes_new_ticket(box, admin, ana, bruno):
    t = await ana.new_ticket(title="Do Ana")
    box.messages = [msg(bruno.user.email, f"RE: [{t['code']}] Do Ana", "Também preciso")]
    assert (await sync(admin))["created"] == 1
    d = (await ana.get(f"/api/tickets/{t['id']}")).json()
    assert d["messages"] == []  # nada vazou para o chamado da Ana
    assert (await bruno.get("/api/tickets")).json()["items"][0]["title"] == "Do Ana"


async def test_ignored_senders(box, admin, ana):
    box.messages = [
        msg("estranho@fora.com", "Oi"),
        msg(MAILBOX, "Loop"),
        msg(ana.user.email, "Resposta automática: Ausente"),
        msg(ana.user.email, "Undeliverable: Mouse"),
        msg(None, "Sem remetente"),
    ]
    assert await sync(admin) == {"created": 0, "replied": 0, "ignored": 5, "error": None}
    details = {e["detail"] for e in (await admin.get("/api/tickets/email/log")).json()}
    assert "Remetente não é usuário ativo da empresa" in details
    assert "Resposta automática" in details
    assert (await ana.get("/api/tickets")).json()["total"] == 0


async def test_routes_by_department_address(box, admin, ana, diego):
    rh = await admin.post(
        "/api/departments",
        json={"name": "RH", "email": "RH@acme.example.com", "member_ids": [diego.user.id]},
    )
    assert rh.json()["email"] == "rh@acme.example.com"
    ti = next(d for d in (await admin.get("/api/departments")).json() if d["name"] == "TI")
    await admin.put(
        "/api/tickets/email/settings",
        json={"mailbox": MAILBOX, "enabled": True, "default_department_id": ti["id"]},
    )
    box.messages = [
        msg(ana.user.email, "Férias", to=["rh@acme.example.com"]),
        msg(ana.user.email, "Mouse", to=[MAILBOX]),
    ]
    await sync(admin)
    items = (await ana.get("/api/tickets")).json()["items"]
    assert {i["title"]: i["department"]["name"] for i in items} == {"Férias": "RH", "Mouse": "TI"}
    # mesmo e-mail em dois setores não pode
    r = await admin.post("/api/departments", json={"name": "Outro", "email": "rh@acme.example.com"})
    assert r.status_code == 409


async def test_only_admin_configures(admin, carla):
    for method, path in [
        ("get", "/api/tickets/email/settings"),
        ("put", "/api/tickets/email/settings"),
        ("post", "/api/tickets/email/sync"),
        ("get", "/api/tickets/email/log"),
    ]:
        kw = {"json": {}} if method == "put" else {}
        assert (await getattr(carla, method)(path, **kw)).status_code == 403
    r = await admin.put("/api/tickets/email/settings", json={"default_department_id": 999})
    assert r.status_code == 400
    # sem caixa não dá para ativar
    r = await admin.put("/api/tickets/email/settings", json={"enabled": True})
    assert r.json()["enabled"] is False


async def test_simulated_mode(admin, ana):
    r = await sync(admin)
    assert r == {"created": 1, "replied": 0, "ignored": 1, "error": None}
    t = (await ana.get("/api/tickets")).json()["items"][0]
    assert t["source"] == "email" and "toner" in t["title"]
    assert (await sync(admin))["created"] == 0
