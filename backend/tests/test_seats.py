"""Licenças: N usuários contratados + 1 administrador incluso."""

from app.modules.users.models import Role
from tests.conftest import client, host, make_user, owner_sql


async def _limit(n):
    await owner_sql("UPDATE tenants SET max_users = :n WHERE slug = 'acme'", {"n": n})


async def _invite(api, name, role="funcionario"):
    return await api.post(
        "/api/users",
        json={"email": f"{name}@acme.example.com", "name": name, "role": role},
    )


async def test_limit_counts_users_beyond_one_admin(admin, acme, globex):
    # acme já tem: "Dono Acme Ltda" (admin do provisionamento) + Admin (fixture) = 1 vaga usada
    await _limit(2)
    seats = (await admin.get("/api/users/seats")).json()
    assert seats == {"limit": 2, "used": 1, "available": 1, "exceeded": False}

    assert (await _invite(admin, "u1")).status_code == 201  # convite pendente ocupa vaga
    r = await _invite(admin, "u2")
    assert r.status_code == 409
    assert "Limite de licenças" in r.json()["detail"]
    # promover a admin não fura o limite: só 1 admin é gratuito
    assert (await _invite(admin, "chefe", role="admin")).status_code == 409

    # outra empresa não é afetada pelo limite da acme
    g = await make_user(globex, "Gil", Role.admin)
    from tests.conftest import Api

    gapi = Api(g, globex)
    assert (
        await gapi.post("/api/users", json={"email": "x@g.com", "name": "X"})
    ).status_code == 201


async def test_deactivating_frees_a_seat_and_reactivating_needs_one(admin, acme):
    # Dono (admin incluso) + Admin da fixture (2º admin, conta) = 1 vaga usada
    await _limit(2)
    u1 = (await _invite(admin, "u1")).json()
    assert u1["user"]["status"] == "invited"
    assert (await admin.get("/api/users/seats")).json()["used"] == 2

    await admin.patch(f"/api/users/{u1['user']['id']}", json={"is_active": False})
    assert (await admin.get("/api/users/seats")).json()["used"] == 1  # desativar libera

    await _limit(1)  # plano reduzido: reativar precisaria de uma vaga que não há
    r = await admin.patch(f"/api/users/{u1['user']['id']}", json={"is_active": True})
    assert r.status_code == 409
    await _limit(None)
    r = await admin.patch(f"/api/users/{u1['user']['id']}", json={"is_active": True})
    assert r.status_code == 200


async def test_unlimited_by_default(admin):
    assert (await admin.get("/api/users/seats")).json()["limit"] is None
    for i in range(3):
        assert (await _invite(admin, f"p{i}")).status_code == 201


async def test_seats_endpoint_is_admin_only(carla):
    assert (await carla.get("/api/users/seats")).status_code == 403


async def test_microsoft_auto_signup_respects_limit(acme, monkeypatch, admin):
    from app.core.config import get_settings
    from app.modules.users import router as users_router

    monkeypatch.setattr(get_settings(), "ms_client_id", "client-id")
    tid = "11111111-1111-1111-1111-111111111111"
    claims = {"tid": tid, "oid": "novo", "preferred_username": "novo@acme.com", "name": "Novo"}
    monkeypatch.setattr(users_router, "validate_microsoft_token", lambda t, s: dict(claims))
    await owner_sql(f"UPDATE tenants SET entra_tenant_id = '{tid}'")
    await _limit(1)  # Dono (admin incluso) + Admin da fixture = 1/1
    async with client(host(acme)) as c:
        r = await c.post("/api/auth/microsoft", json={"access_token": "x"})
        assert r.status_code == 403
        assert "limite de usuários" in r.json()["detail"]
        await _limit(2)
        assert (await c.post("/api/auth/microsoft", json={"access_token": "x"})).status_code == 200


async def test_console_sets_limit_and_sees_usage_only(operator, acme, admin):
    r = await operator.patch(f"/api/platform/tenants/{acme.id}", json={"max_users": 10})
    assert (r.json()["max_users"], r.json()["users_used"]) == (10, 1)
    await _invite(admin, "u1")
    row = next(
        t for t in (await operator.get("/api/platform/tenants")).json() if t["id"] == acme.id
    )
    assert row["users_used"] == 2
    assert (
        await operator.patch(f"/api/platform/tenants/{acme.id}", json={"max_users": -1})
    ).status_code == 422
    r = await operator.patch(f"/api/platform/tenants/{acme.id}", json={"max_users": None})
    assert r.json()["max_users"] is None

    created = await operator.post(
        "/api/platform/tenants",
        json={
            "slug": "nova",
            "name": "Nova SA",
            "admin_email": "a@nova.com",
            "admin_name": "A",
            "max_users": 5,
        },
    )
    t = created.json()["tenant"]
    assert (t["max_users"], t["users_used"]) == (5, 0)  # o admin convidado é o incluso


async def test_console_ticket_counts(operator, acme, ana, admin):
    t = await ana.new_ticket()
    await ana.new_ticket()
    await admin.patch(f"/api/tickets/{t['id']}", json={"status": "resolved"})
    row = next(
        x for x in (await operator.get("/api/platform/tenants")).json() if x["id"] == acme.id
    )
    assert (row["tickets_open"], row["tickets_30d"]) == (1, 2)
