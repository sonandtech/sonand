"""Chaves de API: criação pelo admin, escopo leitura/escrita, revogação, validade,
chamado aberto em nome de alguém e documentação OpenAPI."""

from app.modules.integrations import service as keys_service
from app.modules.users.models import Role
from tests.conftest import Api, client, host, make_user

TICKET = {
    "title": "Alerta do Zabbix",
    "description": "Servidor de arquivos sem espaço",
    "category": "technical_issue",
}


async def new_key(admin, scope="write", **kw) -> dict:
    r = await admin.post("/api/integrations/keys", json={"name": "Zabbix", "scope": scope, **kw})
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["key"].startswith("snd_") and body["key"].startswith(body["prefix"])
    return body


def with_key(acme, key: str, header: str = "bearer"):
    c = client(host(acme))
    c.headers.update(
        {"Authorization": f"Bearer {key}"} if header == "bearer" else {"X-API-Key": key}
    )
    return c


async def test_write_key_opens_ticket_on_behalf(acme, admin, ana, carla):
    k = await new_key(admin)
    async with with_key(acme, k["key"]) as api:
        r = await api.post("/api/tickets", data={**TICKET, "requester_email": ana.user.email})
        assert r.status_code == 201, r.text
        t = r.json()
        assert t["source"] == "api" and t["requester"]["id"] == ana.user.id
        # a Ana vê o chamado como dela
        assert (await ana.get(f"/api/tickets/{t['id']}")).status_code == 200
        # sem requester_email: em nome do admin que criou a chave
        r = await api.post("/api/tickets", data=TICKET)
        assert r.json()["requester"]["id"] == admin.user.id
        # responder e mudar status também funcionam
        r = await api.post(f"/api/tickets/{t['id']}/messages", data={"body": "Liberado espaço"})
        assert r.status_code == 201
        r = await api.patch(f"/api/tickets/{t['id']}", json={"status": "resolved"})
        assert r.json()["status"] == "resolved"
        # e-mail de quem não é da empresa
        r = await api.post("/api/tickets", data={**TICKET, "requester_email": "x@fora.com"})
        assert r.status_code == 400
    # requester_email só com chave (usuário logado não abre em nome de outro)
    r = await carla.post("/api/tickets", data={**TICKET, "requester_email": ana.user.email})
    assert r.status_code == 400
    keys = (await admin.get("/api/integrations/keys")).json()
    assert keys[0]["last_used_at"] is not None and "key" not in keys[0]


async def test_read_key_only_reads(acme, admin, ana):
    await ana.new_ticket()
    k = await new_key(admin, scope="read")
    async with with_key(acme, k["key"], header="x-api-key") as api:
        assert (await api.get("/api/tickets")).json()["total"] == 1
        r = await api.post("/api/tickets", data=TICKET)
        assert r.status_code == 403 and r.json()["detail"] == "Chave somente leitura"


async def test_key_cannot_manage_keys_or_account(acme, admin):
    k = await new_key(admin)
    async with with_key(acme, k["key"]) as api:
        assert (await api.get("/api/integrations/keys")).status_code == 403
        r = await api.post("/api/integrations/keys", json={"name": "outra"})
        assert r.status_code == 403
        r = await api.post("/api/auth/logout-all")
        assert r.status_code == 403


async def test_revoked_expired_and_unknown_keys(acme, admin, clock, monkeypatch):
    monkeypatch.setattr(keys_service, "utcnow", clock)
    k = await new_key(admin)
    short = await new_key(admin, expires_in_days=1)
    async with with_key(acme, short["key"]) as api:
        assert (await api.get("/api/tickets")).status_code == 200
        clock.advance(days=2)
        r = await api.get("/api/tickets")
        assert r.status_code == 401 and r.json()["detail"] == "Chave de API expirada"
    r = await admin.delete(f"/api/integrations/keys/{k['id']}")
    assert r.json()["revoked_at"] is not None
    async with with_key(acme, k["key"]) as api:
        assert (await api.get("/api/tickets")).status_code == 401
    async with with_key(acme, "snd_naoexiste") as api:
        assert (await api.get("/api/tickets")).status_code == 401
    assert (await admin.delete("/api/integrations/keys/9999")).status_code == 404


async def test_key_dies_with_admin_role(acme, admin):
    other = await make_user(acme, "Root", Role.admin)
    root = Api(other, acme)
    k = await new_key(root)
    r = await admin.patch(f"/api/users/{other.id}", json={"role": "ti"})
    assert r.status_code == 200, r.text
    async with with_key(acme, k["key"]) as api:
        assert (await api.get("/api/tickets")).status_code == 401


async def test_only_admin_manages_keys(carla, ana):
    for c in (carla, ana):
        assert (await c.get("/api/integrations/keys")).status_code == 403
        assert (await c.post("/api/integrations/keys", json={"name": "x"})).status_code == 403


async def test_openapi_published(anon):
    r = await anon.get("/api/openapi.json")
    spec = r.json()
    assert "/api/tickets" in spec["paths"]
    schemes = spec["components"]["securitySchemes"]
    assert {"HTTPBearer", "APIKeyHeader"} <= set(schemes)
    assert (await anon.get("/api/docs")).status_code == 200
