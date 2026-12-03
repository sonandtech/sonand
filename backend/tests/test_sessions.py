"""Troca de senha e encerramento de sessões."""

from app.modules.users.models import Role
from tests.conftest import client, host, make_user


async def _login(tenant, email, password):
    async with client(host(tenant)) as c:
        r = await c.post("/api/auth/login", json={"email": email, "password": password})
        assert r.status_code == 200, r.text
        return r.json()["access_token"]


async def _me(tenant, token):
    async with client(host(tenant), token) as c:
        return await c.get("/api/auth/me")


async def test_change_password_revokes_other_sessions(acme):
    user = await make_user(acme, "Rita", Role.ti, password="antiga-12345")
    other_device = await _login(acme, user.email, "antiga-12345")
    me = (await _me(acme, other_device)).json()
    assert (me["has_password"], me["microsoft"]) == (True, False)

    async with client(host(acme), other_device) as c:
        bad = await c.post(
            "/api/auth/password",
            json={"current_password": "errada", "new_password": "nova-senha-123"},
        )
        assert bad.status_code == 400
        weak = await c.post(
            "/api/auth/password",
            json={"current_password": "antiga-12345", "new_password": "123"},
        )
        assert weak.status_code == 400
        ok = await c.post(
            "/api/auth/password",
            json={"current_password": "antiga-12345", "new_password": "nova-senha-123"},
        )
        assert ok.status_code == 200
        fresh = ok.json()["access_token"]

    r = await _me(acme, other_device)
    assert r.status_code == 401
    assert r.json()["detail"] == "Sessão encerrada. Entre novamente."
    assert (await _me(acme, fresh)).status_code == 200
    await _login(acme, user.email, "nova-senha-123")


async def test_logout_everywhere_and_deactivation(acme, admin):
    user = await make_user(acme, "Lia", Role.funcionario, password="senha-da-lia-1")
    token = await _login(acme, user.email, "senha-da-lia-1")
    async with client(host(acme), token) as c:
        assert (await c.post("/api/auth/logout-all")).status_code == 204
    assert (await _me(acme, token)).status_code == 401

    token = await _login(acme, user.email, "senha-da-lia-1")
    assert (await _me(acme, token)).status_code == 200
    await admin.patch(f"/api/users/{user.id}", json={"is_active": False})
    await admin.patch(f"/api/users/{user.id}", json={"is_active": True})
    # reativar não ressuscita sessões abertas antes da desativação
    assert (await _me(acme, token)).status_code == 401


async def test_microsoft_only_user_cannot_set_password(acme):
    from app.core.config import get_settings
    from app.core.security import create_token

    user = await make_user(acme, "Mia", Role.funcionario)
    token = create_token(sub=user.id, aud="tenant", tid=acme.id, settings=get_settings())
    async with client(host(acme), token) as c:
        r = await c.post(
            "/api/auth/password", json={"current_password": "x", "new_password": "nova-senha-123"}
        )
        assert r.status_code == 400


async def test_security_headers(acme):
    async with client(host(acme)) as c:
        r = await c.get("/api/tenant")
    assert r.headers["x-content-type-options"] == "nosniff"
    assert r.headers["x-frame-options"] == "DENY"
    assert r.headers["cache-control"] == "no-store"
