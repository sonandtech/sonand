"""Acessos: concessão/revogação via integração, desligamento, validade, permissões."""

from datetime import timedelta

import httpx
import pytest

from app.core.db import utcnow
from app.modules.acessos import providers, service
from app.modules.acessos.providers import ControlIdProvider, GraphProvider, IntegrationError
from app.modules.users.models import Role
from tests.conftest import Api, make_user, owner_sql


@pytest.fixture(autouse=True)
def _reset_calls():
    providers.SimulatedProvider.calls.clear()


async def _resource(api, kind="m365_group", name="Financeiro (SharePoint)", **kw):
    r = await api.post("/api/access/resources", json={"kind": kind, "name": name, **kw})
    assert r.status_code == 201, r.text
    return r.json()


async def _grant(api, **kw):
    return await api.post("/api/access/grants", json=kw)


async def test_grant_and_revoke(admin, carla, ana):
    res = await _resource(admin, external_id="grp-123")
    r = await _grant(carla, resource_id=res["id"], user_id=ana.user.id, notes="Novo analista")
    assert r.status_code == 201, r.text
    g = r.json()
    assert (g["status"], g["user"]["id"], g["granted_by"]["id"]) == (
        "active",
        ana.user.id,
        carla.user.id,
    )
    assert providers.SimulatedProvider.calls == [("grant", res["name"], ana.user.email)]
    # duplicado
    assert (await _grant(carla, resource_id=res["id"], user_id=ana.user.id)).status_code == 409
    # funcionária vê o próprio acesso
    mine = (await ana.get("/api/access/me")).json()
    assert [m["resource"]["name"] for m in mine] == [res["name"]]
    # revoga
    r = await carla.post(f"/api/access/grants/{g['id']}/revoke", json={"reason": "Mudou de área"})
    assert r.json()["status"] == "revoked" and r.json()["revoke_reason"] == "Mudou de área"
    assert (await ana.get("/api/access/me")).json() == []
    # pode conceder de novo depois de revogado
    assert (await _grant(carla, resource_id=res["id"], user_id=ana.user.id)).status_code == 201
    counts = (await carla.get("/api/access/resources")).json()[0]["active_grants"]
    assert counts == 1


async def test_permissions(admin, carla, ana):
    assert (await _resource(admin, kind="door", name="Recepção", external_id="1"))["kind"] == "door"
    # ti concede mas não cadastra recurso; funcionário nada
    r = await carla.post("/api/access/resources", json={"kind": "door", "name": "X"})
    assert r.status_code == 403
    assert (await ana.get("/api/access/grants")).status_code == 403
    assert (await ana.get("/api/access/resources")).status_code == 403
    assert (await ana.get("/api/access/me")).status_code == 200


async def test_device_password_is_encrypted_and_never_returned(admin):
    res = await _resource(
        admin,
        kind="door",
        name="Portaria",
        external_id="2",
        device_url="10.0.0.5",
        device_login="admin",
        device_password="segredo-123",
    )
    assert res["device_url"] == "http://10.0.0.5" and res["has_device_password"]
    assert "segredo" not in str(res) and "device_secret" not in res
    stored = (await owner_sql("SELECT device_secret FROM access_resources"))[0][0]
    assert stored and "segredo" not in stored
    # campos de equipamento não valem para grupos
    r = await admin.post(
        "/api/access/resources", json={"kind": "m365_group", "name": "G", "device_url": "x"}
    )
    assert r.status_code == 422


async def test_ticket_link(admin, carla, ana):
    door = await _resource(admin, kind="door", name="Sala de servidores", external_id="3")
    system = await _resource(admin, name="ERP")
    t = await ana.new_ticket("Acesso ao ERP", category="system_access")
    # porta não vale para chamado de sistema
    r = await _grant(carla, resource_id=door["id"], ticket_id=t["id"])
    assert r.status_code == 400 and "Acesso físico" in r.json()["detail"]
    r = await _grant(carla, resource_id=system["id"], ticket_id=t["id"])
    assert r.status_code == 201
    assert r.json()["user"]["id"] == ana.user.id  # padrão: solicitante
    assert r.json()["ticket"]["code"] == t["code"]
    detail = (await carla.get(f"/api/tickets/{t['id']}")).json()
    notes = [m["body"] for m in detail["messages"] if m["internal"]]
    assert notes == ["Acesso concedido: ERP para Ana."]
    linked = (await carla.get("/api/access/grants", params={"ticket_id": t["id"]})).json()
    assert len(linked) == 1


async def test_integration_failure_is_recorded_and_retried(admin, carla, ana, monkeypatch):
    res = await _resource(admin, name="Licença E3", kind="m365_license", external_id="sku")

    class Down:
        async def grant(self, t):
            raise IntegrationError("Microsoft 365 respondeu 503")

        async def revoke(self, t, ref):
            raise IntegrationError("Microsoft 365 respondeu 503")

    monkeypatch.setattr(service, "provider_for", lambda kind: Down())
    g = (await _grant(carla, resource_id=res["id"], user_id=ana.user.id)).json()
    assert g["status"] == "failed" and "503" in g["last_error"]
    assert (await carla.get("/api/access/summary")).json()["attention"] == 1
    assert (await ana.get("/api/access/me")).json() == []

    monkeypatch.undo()
    g = (await carla.post(f"/api/access/grants/{g['id']}/retry")).json()
    assert g["status"] == "active" and g["last_error"] is None

    # revogação que falha mantém o acesso ativo, com erro visível
    monkeypatch.setattr(service, "provider_for", lambda kind: Down())
    r = await carla.post(f"/api/access/grants/{g['id']}/revoke", json={})
    assert r.status_code == 502
    g2 = (await carla.get("/api/access/grants", params={"attention": True})).json()
    assert g2[0]["status"] == "active" and g2[0]["last_error"].startswith("Falha ao revogar")
    monkeypatch.undo()
    g3 = (await carla.post(f"/api/access/grants/{g['id']}/retry")).json()
    assert g3["status"] == "revoked"


async def test_deactivating_user_revokes_everything(admin, carla, ana):
    a = await _resource(admin, name="VPN")
    b = await _resource(admin, kind="door", name="Recepção", external_id="1")
    for res in (a, b):
        await _grant(carla, resource_id=res["id"], user_id=ana.user.id)
    r = await admin.patch(f"/api/users/{ana.user.id}", json={"is_active": False})
    assert r.status_code == 200
    grants = (await carla.get("/api/access/grants", params={"user_id": ana.user.id})).json()
    assert {g["status"] for g in grants} == {"revoked"}
    assert {g["revoke_reason"] for g in grants} == {"Usuário desativado"}
    # usuário desativado não recebe acesso novo
    r = await _grant(carla, resource_id=a["id"], user_id=ana.user.id)
    assert r.status_code == 400


async def test_temporary_access_expires(admin, carla, ana, acme):
    res = await _resource(admin, kind="door", name="Almoxarifado", external_id="4")
    past = await _grant(
        carla,
        resource_id=res["id"],
        user_id=ana.user.id,
        expires_at=(utcnow() - timedelta(hours=1)).isoformat(),
    )
    assert past.status_code == 400
    g = (
        await _grant(
            carla,
            resource_id=res["id"],
            user_id=ana.user.id,
            expires_at=(utcnow() + timedelta(days=2)).isoformat(),
        )
    ).json()
    assert (await carla.get("/api/access/summary")).json()["expiring_7d"] == 1
    await owner_sql(
        "UPDATE access_grants SET expires_at = now() - interval '1 minute' WHERE id = :i",
        {"i": g["id"]},
    )
    assert await service.expire_all_tenants() == 1
    g = (await carla.get("/api/access/grants")).json()[0]
    assert (g["status"], g["revoke_reason"], g["revoked_by"]) == (
        "revoked",
        "Validade expirada",
        None,
    )


async def test_access_isolated_between_companies(admin, carla, ana, globex):
    res = await _resource(admin, name="ERP")
    await _grant(carla, resource_id=res["id"], user_id=ana.user.id)
    g = Api(await make_user(globex, "Gil", Role.admin), globex)
    assert (await g.get("/api/access/resources")).json() == []
    assert (await g.get("/api/access/grants")).json() == []
    # recurso e pessoa de outra empresa não existem para ela
    assert (await _grant(g, resource_id=res["id"], user_id=g.user.id)).status_code == 404
    own = await _resource(g, name="ERP Globex")
    r = await _grant(g, resource_id=own["id"], user_id=ana.user.id)
    assert r.status_code == 400
    assert (await g.get("/api/access/summary")).json()["active"] == 0


# ------------------------------------------------------------- adaptadores reais (HTTP falso)


class _Tenant:
    entra_tenant_id = "dir-1"


class _Res:
    def __init__(self, **kw):
        self.__dict__.update(kw)


class _User:
    id, name, email = 7, "Ana", "ana@acme.com"


async def test_graph_adapter_adds_and_removes_member(monkeypatch):
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "ms_client_id", "app")
    monkeypatch.setattr(get_settings(), "ms_client_secret", "s3cr3t")
    seen = []

    def handler(req: httpx.Request) -> httpx.Response:
        seen.append((req.method, req.url.path))
        if "oauth2" in req.url.path:
            return httpx.Response(200, json={"access_token": "tok"})
        assert req.headers["Authorization"] == "Bearer tok"
        if req.url.path.endswith("/users/ana@acme.com"):
            return httpx.Response(200, json={"id": "uid-1"})
        return httpx.Response(204)

    from app.modules.acessos.models import ResourceKind

    target = providers.Target(
        _Tenant(), _Res(kind=ResourceKind.m365_group, external_id="g1"), _User()
    )
    client = lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler))  # noqa: E731
    assert await GraphProvider(client()).grant(target) == "uid-1"
    await GraphProvider(client()).revoke(target, "uid-1")
    assert ("POST", "/v1.0/groups/g1/members/$ref") in seen
    assert ("DELETE", "/v1.0/groups/g1/members/uid-1/$ref") in seen
    assert ("POST", "/dir-1/oauth2/v2.0/token") in seen


async def test_controlid_adapter(monkeypatch):
    from app.core.crypto import encrypt
    from app.modules.acessos.models import ResourceKind

    bodies = []

    def handler(req: httpx.Request) -> httpx.Response:
        import json

        body = json.loads(req.content or b"{}")
        bodies.append((req.url.path, body))
        if req.url.path == "/login.fcgi":
            assert body == {"login": "admin", "password": "pw"}
            return httpx.Response(200, json={"session": "abc"})
        assert req.url.params["session"] == "abc"
        if req.url.path == "/load_objects.fcgi":
            return httpx.Response(200, json={"users": []})
        return httpx.Response(200, json={})

    res = _Res(
        kind=ResourceKind.door,
        external_id="5",
        device_url="http://10.0.0.5",
        device_login="admin",
        device_secret=encrypt("pw"),
    )
    target = providers.Target(_Tenant(), res, _User())
    client = lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler))  # noqa: E731
    assert await ControlIdProvider(client()).grant(target) == "7"
    paths = [p for p, _ in bodies]
    assert paths == [
        "/login.fcgi",
        "/load_objects.fcgi",
        "/create_objects.fcgi",
        "/create_objects.fcgi",
    ]
    assert bodies[3][1]["values"] == [{"user_id": 7, "access_rule_id": 5}]
    await ControlIdProvider(client()).revoke(target, "7")
    assert bodies[-1][0] == "/destroy_objects.fcgi"

    # equipamento fora do ar vira erro legível
    def down(req):
        raise httpx.ConnectError("timeout")

    with pytest.raises(IntegrationError, match="inacessível"):
        await ControlIdProvider(httpx.AsyncClient(transport=httpx.MockTransport(down))).grant(
            target
        )
