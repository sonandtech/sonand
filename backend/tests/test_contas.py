"""Contas a Pagar: importação por e-mail/upload, conferência, pagamento, isolamento."""

from datetime import timedelta
from decimal import Decimal

import pytest

from app.core.db import utcnow
from app.modules.contas import service
from app.modules.contas.demo import boleto_pdf, minimal_pdf
from app.modules.contas.mailbox import IncomingMessage
from app.modules.users.models import Role
from tests.conftest import Api, make_user, owner_sql


@pytest.fixture
async def carla(acme):
    """Pessoa da equipe com Contas a Pagar liberado pelo admin."""
    user = await make_user(acme, "Carla", Role.ti)
    await owner_sql(
        "INSERT INTO payables_access_users (tenant_id, user_id) VALUES (:t, :u)",
        {"t": acme.id, "u": user.id},
    )
    return Api(user, acme)


def _pdf(amount="899.90", days=6, seq=1, supplier="Conecta Fibra Telecom Ltda"):
    return boleto_pdf(
        supplier=supplier,
        cnpj="12.345.678/0001-95",
        amount=Decimal(amount),
        due=service.today_sp() + timedelta(days=days),
        seq=seq,
    )


async def test_simulated_mailbox_sync_is_idempotent(carla):
    r = await carla.post("/api/payables/sync")
    assert r.json() == {"imported": 3, "skipped": 0, "error": None}
    assert (await carla.post("/api/payables/sync")).json()["imported"] == 0
    bills = (await carla.get("/api/payables/bills")).json()
    assert len(bills) == 3 and {b["status"] for b in bills} == {"to_review"}
    # exemplo de impressoras venceu há 2 dias: pendente de conferência também é "vencida"
    assert [b["supplier_name"] for b in bills if b["overdue"]] == [
        "Imprime Mais Locação de Impressoras"
    ]
    b = next(b for b in bills if b["supplier_name"].startswith("Conecta"))
    assert b["amount"] == "899.90" and b["source"] == "email" and b["file_name"] == "boleto-1.pdf"
    assert b["barcode_formatted"].count(" ") == 4 and b["warnings"] == []
    # PDF original disponível
    f = await carla.get(f"/api/payables/bills/{b['id']}/file")
    assert f.status_code == 200 and f.content.startswith(b"%PDF-")
    settings = (await carla.get("/api/payables/settings")).json()
    assert settings["integration"] == "simulated" and settings["last_sync_imported"] == 0


async def test_review_pay_and_reverse(carla, monkeypatch):
    pdf, line = _pdf()
    r = await carla.post(
        "/api/payables/bills/import", files={"file": ("fatura.pdf", pdf, "application/pdf")}
    )
    assert r.status_code == 201, r.text
    b = r.json()
    assert (b["status"], b["source"], b["barcode"]) == ("to_review", "upload", line)
    # pagar direto de "a conferir" é permitido; editar antes
    r = await carla.patch(f"/api/payables/bills/{b['id']}", json={"description": "Link 1 Gbps"})
    assert r.json()["description"] == "Link 1 Gbps"
    r = await carla.patch(f"/api/payables/bills/{b['id']}", json={"status": "open"})
    assert r.json()["status"] == "open"
    r = await carla.patch(f"/api/payables/bills/{b['id']}", json={"status": "paid"})
    paid = r.json()
    assert (paid["status"], paid["paid_amount"], paid["paid_by"]["id"]) == (
        "paid",
        "899.90",
        carla.user.id,
    )
    assert paid["paid_at"] == service.today_sp().isoformat()
    summary = (await carla.get("/api/payables/summary")).json()
    assert summary["paid_month"] == {"count": 1, "total": "899.90"}
    # estorno
    r = await carla.patch(f"/api/payables/bills/{b['id']}", json={"status": "open"})
    assert r.json()["status"] == "open" and r.json()["paid_at"] is None
    # transição inválida
    await carla.patch(f"/api/payables/bills/{b['id']}", json={"status": "canceled"})
    r = await carla.patch(f"/api/payables/bills/{b['id']}", json={"status": "paid"})
    assert r.status_code == 400


async def test_confirm_requires_amount_and_due(carla):
    r = await carla.post(
        "/api/payables/bills/import",
        files={"file": ("nota.pdf", minimal_pdf(["Obrigado pela compra"]), "application/pdf")},
    )
    b = r.json()
    assert b["amount"] is None and "Valor não encontrado" in b["warnings"]
    r = await carla.patch(f"/api/payables/bills/{b['id']}", json={"status": "open"})
    assert r.status_code == 400
    _, line = _pdf(amount="45.00", days=3, seq=9)
    r = await carla.patch(
        f"/api/payables/bills/{b['id']}",
        json={"barcode": line, "supplier_name": "Papelaria", "status": "open"},
    )
    assert r.status_code == 200, r.text
    assert (r.json()["amount"], r.json()["status"], r.json()["warnings"]) == ("45.00", "open", [])
    # linha errada é recusada
    r = await carla.patch(
        f"/api/payables/bills/{b['id']}",
        json={"barcode": line[:-1] + str((int(line[-1]) + 1) % 10)},
    )
    assert r.status_code == 400
    # upload que não é PDF
    r = await carla.post(
        "/api/payables/bills/import",
        files={"file": ("x.png", b"\x89PNG\r\n\x1a\n" + b"0" * 20, "image/png")},
    )
    assert r.status_code == 415


async def test_manual_bill_overdue_and_duplicates(carla):
    yesterday = (service.today_sp() - timedelta(days=1)).isoformat()
    r = await carla.post(
        "/api/payables/bills",
        json={"supplier_name": "Aluguel sala TI", "amount": "1500.00", "due_date": yesterday},
    )
    assert r.status_code == 201 and r.json()["status"] == "open" and r.json()["overdue"] is True
    s = (await carla.get("/api/payables/summary")).json()
    assert s["overdue"] == {"count": 1, "total": "1500.00"}
    assert len((await carla.get("/api/payables/bills", params={"overdue": True})).json()) == 1
    assert (await carla.post("/api/payables/bills", json={"supplier_name": "X"})).status_code == 400
    # mesma linha digitável duas vezes: segunda conta vem com aviso
    _, line = _pdf(amount="10.00", seq=5)
    await carla.post("/api/payables/bills", json={"supplier_name": "A", "barcode": line})
    r = await carla.post("/api/payables/bills", json={"supplier_name": "A", "barcode": line})
    assert "Possível duplicata" in r.json()["warnings"][0]
    assert r.json()["amount"] == "10.00"  # veio da linha
    found = (await carla.get("/api/payables/bills", params={"q": line[-10:]})).json()
    assert len(found) == 2


async def test_mail_import_rules(carla, monkeypatch):
    pdf, _ = _pdf()
    msgs = [
        IncomingMessage(
            "m1",
            "Conecta",
            "c@x.com",
            "Fatura",
            utcnow(),
            "Segue boleto",
            [("b.pdf", "application/pdf", pdf)],
        ),
        IncomingMessage("m2", "Fulano", "f@x.com", "Almoço sexta?", utcnow(), "Bora?", []),
        IncomingMessage(
            "m3",
            "Conecta",
            "c@x.com",
            "Fatura (reenvio)",
            utcnow(),
            "",
            [("b.pdf", "application/pdf", pdf)],
        ),
    ]

    class Source:
        async def fetch(self, tenant, mailbox, since):
            return msgs

    monkeypatch.setattr(service, "mail_source", lambda: Source())
    r = (await carla.post("/api/payables/sync")).json()
    assert (r["imported"], r["skipped"]) == (2, 1)  # e-mail sem conta é ignorado
    bills = (await carla.get("/api/payables/bills")).json()
    assert any("Possível duplicata" in w for b in bills for w in b["warnings"])
    assert {b["email_subject"] for b in bills} == {"Fatura", "Fatura (reenvio)"}


async def test_permissions(carla, ana, admin):
    assert (await ana.get("/api/payables/bills")).status_code == 403
    assert (await ana.post("/api/payables/sync")).status_code == 403
    r = await carla.put(
        "/api/payables/settings", json={"mailbox": "contas@acme.com", "enabled": True}
    )
    assert r.status_code == 403
    r = await admin.put(
        "/api/payables/settings", json={"mailbox": "Contas@Acme.com", "enabled": True}
    )
    assert r.json()["mailbox"] == "contas@acme.com" and r.json()["enabled"] is True


async def test_payables_isolated_between_companies(carla, globex):
    await carla.post("/api/payables/sync")
    bill_id = (await carla.get("/api/payables/bills")).json()[0]["id"]
    g = Api(await make_user(globex, "Gil", Role.admin), globex)
    assert (await g.get("/api/payables/bills")).json() == []
    assert (await g.get(f"/api/payables/bills/{bill_id}")).status_code == 404
    assert (await g.get(f"/api/payables/bills/{bill_id}/file")).status_code == 404
    assert (await g.get("/api/payables/summary")).json()["to_review"] == 0
    # a mesma mensagem pode existir nas duas empresas (cada uma tem sua caixa)
    assert (await g.post("/api/payables/sync")).json()["imported"] == 3
    keys = await owner_sql("SELECT tenant_id, file_key FROM bills")
    assert all(key.startswith(f"t{tid}/") for tid, key in keys)


async def test_settings_row_created_once_under_concurrency(carla):
    import asyncio

    rs = await asyncio.gather(*(carla.get("/api/payables/settings") for _ in range(5)))
    assert {r.status_code for r in rs} == {200}
    assert (await owner_sql("SELECT count(*) FROM payables_settings"))[0][0] == 1
