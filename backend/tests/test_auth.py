from app.core.config import get_settings


async def test_requires_auth(anon):
    r = await anon.get("/api/tickets")
    assert r.status_code == 401


async def test_invalid_token(anon):
    r = await anon.get("/api/auth/me", headers={"Authorization": "Bearer lixo"})
    assert r.status_code == 401


async def test_dev_login_flow(anon, ana):
    info = (await anon.get("/api/tenant")).json()
    assert info["name"] == "Acme Ltda" and info["dev_login"] is True
    users = (await anon.get("/api/auth/dev-users")).json()
    assert sorted(u["name"] for u in users) == ["Ana", "Dono Acme Ltda"]
    r = await anon.post("/api/auth/dev-login", json={"user_id": ana.user.id})
    assert r.status_code == 200
    token = r.json()["access_token"]
    me = await anon.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.json()["role"] == "funcionario"


async def test_dev_endpoints_hidden_when_disabled(anon, monkeypatch):
    monkeypatch.setattr(get_settings(), "dev_login", False)
    assert (await anon.get("/api/auth/dev-users")).status_code == 404
    assert (await anon.post("/api/auth/dev-login", json={"user_id": 1})).status_code == 404


async def test_inactive_user_blocked(admin, ana):
    r = await admin.patch(f"/api/users/{ana.user.id}", json={"is_active": False})
    assert r.status_code == 200
    assert (await ana.get("/api/auth/me")).status_code == 403


async def test_user_management_is_admin_only(carla, ana, admin):
    assert (await carla.patch(f"/api/users/{ana.user.id}", json={"role": "ti"})).status_code == 403
    assert (await ana.get("/api/users")).status_code == 403
    r = await admin.patch(f"/api/users/{ana.user.id}", json={"role": "ti"})
    assert r.json()["role"] == "ti"


async def test_admin_cannot_demote_self(admin):
    r = await admin.patch(f"/api/users/{admin.user.id}", json={"role": "ti"})
    assert r.status_code == 400
