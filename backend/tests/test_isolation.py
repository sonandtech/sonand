"""Isolamento entre empresas: nada de uma empresa pode ser visto ou alterado por outra."""

from sqlalchemy import select, text

from app.core.config import get_settings
from app.core.db import TENANT_KEY, SessionLocal
from app.core.security import create_token
from app.modules.tickets.models import Ticket, TicketMessage
from app.modules.users.models import Role, User
from tests.conftest import PNG, Api, client, host, make_user


async def _pair(acme, globex):
    a = Api(await make_user(acme, "Ana", Role.admin), acme)
    g = Api(await make_user(globex, "Gil", Role.admin), globex)
    return a, g


async def test_each_company_sees_only_its_own_data(acme, globex):
    a, g = await _pair(acme, globex)
    ta = await a.new_ticket(title="Segredo da Acme", files=[("files", ("x.png", PNG, "image/png"))])
    tg = await g.new_ticket(title="Segredo da Globex")

    # numeração independente, com prefixo de cada empresa
    assert ta["code"] == "SON-0001"
    assert tg["code"] == "GLX-0001"

    assert [t["title"] for t in (await a.get("/api/tickets")).json()["items"]] == [
        "Segredo da Acme"
    ]
    assert [t["title"] for t in (await g.get("/api/tickets")).json()["items"]] == [
        "Segredo da Globex"
    ]
    assert (await g.get("/api/tickets", params={"q": "Acme"})).json()["total"] == 0
    users = {u["email"] for u in (await g.get("/api/users")).json()}
    assert all(e.endswith("@globex.example.com") for e in users)

    # acesso direto por id de outra empresa: não existe para quem pergunta
    assert (await g.get(f"/api/tickets/{ta['id']}")).status_code == 404
    att = ta["attachments"][0]["id"]
    assert (await g.get(f"/api/tickets/{ta['id']}/attachments/{att}")).status_code == 404
    assert (
        await g.post(f"/api/tickets/{ta['id']}/messages", data={"body": "oi"})
    ).status_code == 404
    r = await g.patch(f"/api/tickets/{ta['id']}", json={"status": "closed"})
    assert r.status_code == 404
    # atribuir a um usuário de outra empresa
    r = await g.patch(f"/api/tickets/{tg['id']}", json={"assignee_id": a.user.id})
    assert r.status_code == 400
    assert (await g.get("/api/tickets/dashboard")).json()["open"] == 1


async def test_dashboards_are_isolated(acme, globex):
    a, g = await _pair(acme, globex)
    d = (await a.post("/api/dashboards", json={"name": "Painel da Acme"})).json()
    await a.new_ticket(title="Só da Acme")
    assert (await g.get("/api/dashboards")).json() == []
    assert (await g.patch(f"/api/dashboards/{d['id']}", json={"name": "x"})).status_code == 404
    assert (await g.delete(f"/api/dashboards/{d['id']}")).status_code == 404
    assert (await g.get("/api/tickets/stats", params={"days": 7})).json()["opened"] == 0


async def test_departments_are_isolated(acme, globex):
    a, g = await _pair(acme, globex)
    r = await a.post("/api/departments", json={"name": "Financeiro Acme"})
    dep = r.json()["id"]
    names = [d["name"] for d in (await g.get("/api/departments/admin")).json()]
    assert names == ["TI"]  # só o setor padrão da própria Globex
    r = await g.patch(f"/api/departments/{dep}", json={"name": "x"})
    assert r.status_code == 404
    # não dá para mandar chamado, dar acesso ou transferir para setor de outra empresa
    r = await g.post(
        "/api/tickets",
        data={
            "title": "x",
            "description": "y",
            "category": "other",
            "priority": "low",
            "department_id": str(dep),
        },
    )
    assert r.status_code == 400
    g_ti = (await g.get("/api/departments")).json()[0]["id"]
    r = await g.patch(f"/api/departments/{g_ti}", json={"can_view_ids": [dep]})
    assert r.status_code == 400
    tg = await g.new_ticket()
    r = await g.patch(f"/api/tickets/{tg['id']}", json={"department_id": dep})
    assert r.status_code == 400


async def test_payables_access_is_isolated(acme, globex):
    carla = Api(await make_user(acme, "Carla", Role.ti), acme)
    g = Api(await make_user(globex, "Gil", Role.admin), globex)
    # pessoa de outra empresa não entra na lista
    r = await g.put("/api/payables/access", json={"user_ids": [carla.user.id]})
    assert r.status_code == 400
    a = Api(await make_user(acme, "Root", Role.admin), acme)
    await a.put("/api/payables/access", json={"user_ids": [carla.user.id]})
    assert (await g.get("/api/payables/access")).json()["user_ids"] == []


async def test_ticket_email_is_isolated(acme, globex, monkeypatch):
    """Código de chamado de outra empresa no assunto não vira resposta nela."""
    from datetime import timedelta

    from app.core.config import get_settings
    from app.core.db import utcnow
    from app.core.mailbox import IncomingMessage
    from app.modules.tickets import inbound

    a, g = await _pair(acme, globex)
    ta = await a.new_ticket(title="Segredo da Acme")

    class Src:
        async def fetch(self, tenant, mailbox, since):
            return [
                IncomingMessage(
                    id="<x@test>",
                    from_name=None,
                    from_email=g.user.email,
                    subject=f"RE: [{ta['code']}] Segredo",  # código da Acme na caixa da Globex
                    received_at=utcnow() - timedelta(minutes=1),
                    body="oi",
                )
            ]

    monkeypatch.setattr(get_settings(), "ticket_mail_integration", "live")
    monkeypatch.setattr(inbound, "GraphMailSource", lambda: Src())
    await g.put("/api/tickets/email/settings", json={"mailbox": "c@globex.com", "enabled": True})
    assert (await g.post("/api/tickets/email/sync")).json()["created"] == 1
    assert (await a.get(f"/api/tickets/{ta['id']}")).json()["messages"] == []
    assert (await a.get("/api/tickets/email/log")).json() == []
    assert (await a.get("/api/tickets/email/settings")).json()["mailbox"] is None


async def test_token_is_bound_to_its_company(acme, globex):
    a, _ = await _pair(acme, globex)
    token = create_token(sub=a.user.id, aud="tenant", tid=acme.id, settings=get_settings())
    async with client(host(globex), token) as c:  # token da Acme no subdomínio da Globex
        assert (await c.get("/api/auth/me")).status_code == 401
    platform = create_token(sub=1, aud="platform", settings=get_settings())
    async with client(host(acme), platform) as c:  # token do console não acessa empresas
        assert (await c.get("/api/tickets")).status_code == 401


async def test_unknown_reserved_and_suspended_hosts(acme, owner_sql_fixture=None):
    from tests.conftest import owner_sql

    async with client("naoexiste.sonand.test") as c:
        assert (await c.get("/api/tenant")).status_code == 404
    async with client("admin.sonand.test") as c:
        assert (await c.get("/api/tenant")).status_code == 404
    async with client("sonand.test") as c:
        assert (await c.get("/api/tenant")).status_code == 404

    a = Api(await make_user(acme, "Ana", Role.admin), acme)
    await owner_sql("UPDATE tenants SET status='suspended'")
    assert (await a.get("/api/tickets")).status_code == 403
    async with client(host(acme)) as c:  # a tela de login ainda informa a suspensão
        assert (await c.get("/api/tenant")).json()["status"] == "suspended"


async def test_rls_blocks_even_buggy_queries(acme, globex):
    """Mesmo uma consulta sem filtro de empresa só enxerga a empresa da sessão."""
    a, g = await _pair(acme, globex)
    await a.new_ticket(title="Acme 1")
    await g.new_ticket(title="Globex 1")

    async with SessionLocal() as db:  # sem empresa: nada
        assert (await db.scalars(select(Ticket))).all() == []
        assert (await db.scalars(select(User))).all() == []

    async with SessionLocal() as db:
        db.info[TENANT_KEY] = globex.id
        titles = [t.title for t in (await db.scalars(select(Ticket))).unique().all()]
        assert titles == ["Globex 1"]
        # contexto persiste entre transações da mesma sessão
        await db.commit()
        assert (await db.scalar(select(text("count(*)")).select_from(Ticket))) == 1

        # gravar um registro marcado com outra empresa é recusado pelo banco
        acme_ticket = (await a.get("/api/tickets")).json()["items"][0]["id"]
        db.add(
            TicketMessage(tenant_id=acme.id, ticket_id=acme_ticket, author_id=g.user.id, body="x")
        )
        try:
            await db.commit()
            raise AssertionError("RLS deveria recusar")
        except Exception as exc:  # noqa: BLE001
            assert "row-level security" in str(exc)


async def test_same_email_in_two_companies_are_separate_accounts(acme, globex):
    from tests.conftest import client as c_

    a = await make_user(acme, "Pat", Role.funcionario, password="senha-da-acme-1")
    g = await make_user(globex, "Pat", Role.funcionario, password="senha-da-globex-1")
    assert a.email.split("@")[0] == g.email.split("@")[0]
    async with c_(host(acme)) as c:
        ok = await c.post("/api/auth/login", json={"email": a.email, "password": "senha-da-acme-1"})
        assert ok.status_code == 200
        bad = await c.post(
            "/api/auth/login", json={"email": a.email, "password": "senha-da-globex-1"}
        )
        assert bad.status_code == 401


async def test_every_tenant_table_has_rls():
    """Rede de segurança: toda tabela com tenant_id precisa de RLS + política."""
    from tests.conftest import owner_sql

    rows = await owner_sql(
        """
        SELECT c.relname, c.relrowsecurity,
               EXISTS (SELECT 1 FROM pg_policies p
                        WHERE p.tablename = c.relname AND p.policyname = 'tenant_isolation')
          FROM pg_class c
          JOIN pg_attribute a ON a.attrelid = c.oid AND a.attname = 'tenant_id'
          JOIN pg_namespace n ON n.oid = c.relnamespace AND n.nspname = 'public'
         WHERE c.relkind = 'r'
        """
    )
    assert len(rows) >= 10
    missing = [name for name, rls, policy in rows if not (rls and policy)]
    assert missing == [], f"tabelas sem RLS: {missing}"


async def test_api_keys_are_isolated(acme, globex):
    """Chave de uma empresa não vale no subdomínio de outra nem aparece na lista dela."""
    a, g = await _pair(acme, globex)
    key = (await a.post("/api/integrations/keys", json={"name": "Acme"})).json()
    other = client(host(globex))
    other.headers["Authorization"] = f"Bearer {key['key']}"
    async with other:
        assert (await other.get("/api/tickets")).status_code == 401
    assert (await g.get("/api/integrations/keys")).json() == []
    assert (await g.delete(f"/api/integrations/keys/{key['id']}")).status_code == 404
