from app.core.config import get_settings
from app.modules.users.models import Role
from tests.conftest import client, host, make_user, owner_sql


async def test_password_login_and_lockout(acme, monkeypatch):
    user = await make_user(acme, "Rita", Role.ti, password="correta-123456")
    async with client(host(acme)) as c:
        ok = await c.post(
            "/api/auth/login", json={"email": user.email.upper(), "password": "correta-123456"}
        )
        assert ok.status_code == 200
        token = ok.json()["access_token"]
        me = await c.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
        assert me.json()["email"] == user.email

        unknown = await c.post(
            "/api/auth/login", json={"email": "ninguem@x.com", "password": "abc"}
        )
        wrong = await c.post("/api/auth/login", json={"email": user.email, "password": "errada"})
        assert unknown.status_code == wrong.status_code == 401
        assert unknown.json()["detail"] == wrong.json()["detail"]  # não revela se o e-mail existe

        for _ in range(get_settings().max_failed_logins - 1):
            await c.post("/api/auth/login", json={"email": user.email, "password": "errada"})
        locked = await c.post(
            "/api/auth/login", json={"email": user.email, "password": "correta-123456"}
        )
        assert locked.status_code == 429


async def test_admin_invites_user_and_resets_password(admin, acme):
    r = await admin.post(
        "/api/users", json={"email": "nova@acme.example.com", "name": "Nova", "role": "ti"}
    )
    assert r.status_code == 201, r.text
    assert r.json()["user"]["status"] == "invited"
    assert r.json()["invite_url"].startswith("https://acme.sonand.test/convite/")
    dup = await admin.post("/api/users", json={"email": "NOVA@acme.example.com", "name": "x"})
    assert dup.status_code == 409

    token = r.json()["invite_url"].rsplit("/", 1)[1]
    uid = r.json()["user"]["id"]
    async with client(host(acme)) as c:
        await c.post(f"/api/auth/invite/{token}", json={"name": "Nova", "password": "primeira-123"})
        # link de redefinição gerado pelo admin
        reset = (await admin.post(f"/api/users/{uid}/invite")).json()["invite_url"]
        await c.post(
            f"/api/auth/invite/{reset.rsplit('/', 1)[1]}",
            json={"name": "Nova", "password": "segunda-4567"},
        )
        old = await c.post(
            "/api/auth/login", json={"email": "nova@acme.example.com", "password": "primeira-123"}
        )
        new = await c.post(
            "/api/auth/login", json={"email": "nova@acme.example.com", "password": "segunda-4567"}
        )
        assert (old.status_code, new.status_code) == (401, 200)


async def test_invite_expires_and_is_admin_only(admin, carla, acme):
    assert (
        await carla.post("/api/users", json={"email": "z@z.com", "name": "Z"})
    ).status_code == 403
    r = await admin.post("/api/users", json={"email": "z@z.com", "name": "Z"})
    token = r.json()["invite_url"].rsplit("/", 1)[1]
    await owner_sql("UPDATE users SET invite_expires_at = now() - interval '1 minute'")
    async with client(host(acme)) as c:
        assert (await c.get(f"/api/auth/invite/{token}")).status_code == 404


async def test_microsoft_login_requires_matching_directory(acme, monkeypatch):
    from app.core import security

    settings = get_settings()
    monkeypatch.setattr(settings, "ms_client_id", "client-id")
    claims = {
        "tid": "11111111-1111-1111-1111-111111111111",
        "oid": "oid-1",
        "preferred_username": "Joao@Acme.com",
        "name": "João",
        "roles": ["ti"],
    }
    monkeypatch.setattr(security, "validate_microsoft_token", lambda token, s: dict(claims))
    from app.modules.users import router as users_router

    monkeypatch.setattr(users_router, "validate_microsoft_token", lambda token, s: dict(claims))

    async with client(host(acme)) as c:
        info = (await c.get("/api/tenant")).json()
        assert info["microsoft"] is False  # empresa sem diretório vinculado
        r = await c.post("/api/auth/microsoft", json={"access_token": "x"})
        assert r.status_code == 403

        await owner_sql(f"UPDATE tenants SET entra_tenant_id = '{claims['tid']}'")
        assert (await c.get("/api/tenant")).json()["microsoft"] is True
        r = await c.post("/api/auth/microsoft", json={"access_token": "x"})
        assert r.status_code == 200, r.text
        assert (r.json()["user"]["role"], r.json()["user"]["email"]) == ("ti", "joao@acme.com")

        claims["tid"] = "22222222-2222-2222-2222-222222222222"  # outro diretório
        assert (await c.post("/api/auth/microsoft", json={"access_token": "x"})).status_code == 403


def test_microsoft_issuer_must_match_token_tenant(monkeypatch):
    import jwt as pyjwt
    import pytest
    from fastapi import HTTPException

    from app.core import security

    settings = get_settings()
    monkeypatch.setattr(settings, "ms_client_id", "client-id")

    class Key:
        key = "segredo-de-teste-com-32-bytes-ok!!"

    monkeypatch.setattr(
        security,
        "_ms_jwks",
        lambda: type("J", (), {"get_signing_key_from_jwt": lambda self, t: Key()})(),
    )
    real_decode = pyjwt.decode
    monkeypatch.setattr(
        security.jwt,
        "decode",
        lambda token, key, algorithms, **kw: real_decode(token, key, algorithms=["HS256"], **kw),
    )
    good = {
        "tid": "t1",
        "oid": "o",
        "iss": "https://login.microsoftonline.com/t1/v2.0",
        "aud": "client-id",
        "exp": 9999999999,
    }
    tok = pyjwt.encode(good, Key.key, algorithm="HS256")
    assert security.validate_microsoft_token(tok, settings)["tid"] == "t1"
    forged = pyjwt.encode(
        {**good, "iss": "https://login.microsoftonline.com/t2/v2.0"}, Key.key, algorithm="HS256"
    )
    with pytest.raises(HTTPException):
        security.validate_microsoft_token(forged, settings)
