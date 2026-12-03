from tests.conftest import client, host


async def test_platform_requires_operator(acme):
    async with client("admin.sonand.test") as c:
        assert (await c.get("/api/platform/tenants")).status_code == 401
        r = await c.post("/api/platform/login", json={"email": "x@y.com", "password": "nope"})
        assert r.status_code == 401


async def test_operator_login(operator):
    async with client("admin.sonand.test") as c:
        r = await c.post(
            "/api/platform/login",
            json={"email": "ops@sonand.example.com", "password": "senha-forte-123"},
        )
        assert r.status_code == 200
        token = r.json()["access_token"]
    async with client(host("acme")) as c:  # token do console não serve como sessão de empresa
        c.headers["Authorization"] = f"Bearer {token}"
        assert (await c.get("/api/auth/me")).status_code == 404  # e "acme" nem existe aqui


async def test_create_tenant_provisions_and_invites_admin(operator):
    r = await operator.post(
        "/api/platform/tenants",
        json={
            "slug": "initech",
            "name": "Initech",
            "admin_email": "Lumbergh@Initech.com",
            "admin_name": "Bill",
        },
    )
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["tenant"]["ticket_prefix"] == "INI"
    assert body["tenant"]["url"] == "https://initech.sonand.test/"
    url = body["admin_invite_url"]
    assert url.startswith("https://initech.sonand.test/convite/")
    token = url.rsplit("/", 1)[1]

    async with client(host("initech")) as c:
        info = (await c.get(f"/api/auth/invite/{token}")).json()
        assert info["email"] == "lumbergh@initech.com"
        weak = await c.post(f"/api/auth/invite/{token}", json={"name": "Bill", "password": "123"})
        assert weak.status_code == 400
        r = await c.post(
            f"/api/auth/invite/{token}", json={"name": "Bill L.", "password": "tps-reports-42"}
        )
        assert r.status_code == 200
        me = r.json()["user"]
        assert (me["role"], me["name"], me["status"]) == ("admin", "Bill L.", "active")
        # convite é de uso único
        assert (await c.get(f"/api/auth/invite/{token}")).status_code == 404
        c.headers["Authorization"] = f"Bearer {r.json()['access_token']}"
        sla = (await c.get("/api/tickets/sla/config")).json()
        assert len(sla["policies"]) == 3
        t = await c.post(
            "/api/tickets", data={"title": "x", "description": "y", "category": "other"}
        )
        assert t.json()["code"] == "INI-0001"


async def test_tenant_validation_and_conflicts(operator, acme):
    base = {"name": "Xpto", "admin_email": "a@b.com", "admin_name": "A"}
    for slug in ("admin", "A", "com espaco", "-x-", "ab"):
        r = await operator.post("/api/platform/tenants", json={**base, "slug": slug})
        assert r.status_code == 422, slug
    r = await operator.post("/api/platform/tenants", json={**base, "slug": "acme"})
    assert r.status_code == 409
    r = await operator.post(
        "/api/platform/tenants", json={**base, "slug": "novo", "entra_tenant_id": "nao-guid"}
    )
    assert r.status_code == 422


async def test_suspend_and_admin_invite(operator, acme, ana):
    tenants = (await operator.get("/api/platform/tenants")).json()
    assert [t["slug"] for t in tenants] == ["acme"]
    r = await operator.patch(f"/api/platform/tenants/{acme.id}", json={"status": "suspended"})
    assert r.json()["status"] == "suspended"
    assert (await ana.get("/api/tickets")).status_code == 403
    await operator.patch(f"/api/platform/tenants/{acme.id}", json={"status": "active"})
    assert (await ana.get("/api/tickets")).status_code == 200

    r = await operator.post(
        f"/api/platform/tenants/{acme.id}/admin-invite",
        json={"email": "novo.admin@acme.example.com", "name": "Novo"},
    )
    assert r.status_code == 200
    token = r.json()["invite_url"].rsplit("/", 1)[1]
    async with client(host(acme)) as c:
        r = await c.post(
            f"/api/auth/invite/{token}", json={"name": "Novo", "password": "abc-12345678"}
        )
        assert r.json()["user"]["role"] == "admin"


async def test_operator_cannot_read_company_data(operator, acme, ana):
    await ana.new_ticket(title="Confidencial")
    # não existe rota de chamados no console, e as rotas de empresa exigem sessão de empresa
    operator.headers["Host"] = host(acme)
    assert (await operator.get("/api/tickets")).status_code == 401
