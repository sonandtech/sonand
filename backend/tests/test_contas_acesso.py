"""Contas a Pagar só para o admin e para pessoas/setores que ele liberar."""

from tests.conftest import Api


async def _can(api: Api) -> bool:
    return (await api.get("/api/payables/summary")).status_code == 200


async def test_only_admin_until_released(admin, carla, diego, ana):
    assert await _can(admin)
    assert (await admin.get("/api/auth/me")).json()["can_payables"] is True
    for who in (carla, diego, ana):
        assert not await _can(who)
        assert (await who.get("/api/payables/bills")).status_code == 403
        assert (await who.post("/api/payables/sync")).status_code == 403
        assert (await who.get("/api/auth/me")).json()["can_payables"] is False

    # libera uma pessoa (pode ser de qualquer perfil, ex.: alguém do financeiro)
    r = await admin.put("/api/payables/access", json={"user_ids": [ana.user.id]})
    assert r.status_code == 200, r.text
    assert await _can(ana) and not await _can(carla)
    assert (await ana.get("/api/auth/me")).json()["can_payables"] is True
    # o login já devolve a permissão (o menu é montado com ela)
    r = await ana.post("/api/auth/dev-login", json={"user_id": ana.user.id})
    assert r.status_code == 200, r.text
    assert r.json()["user"]["can_payables"] is True

    # retira
    await admin.put("/api/payables/access", json={})
    assert not await _can(ana)


async def test_release_by_setor(admin, carla, diego):
    ti = (await admin.get("/api/departments")).json()[0]["id"]
    rh = (
        await admin.post(
            "/api/departments", json={"name": "Financeiro", "member_ids": [diego.user.id]}
        )
    ).json()["id"]
    await admin.patch(f"/api/departments/{ti}", json={"member_ids": [carla.user.id]})

    r = await admin.put("/api/payables/access", json={"department_ids": [rh]})
    assert r.json() == {"user_ids": [], "department_ids": [rh]}
    assert await _can(diego) and not await _can(carla)

    # sair do setor tira o acesso
    await admin.patch(f"/api/departments/{rh}", json={"member_ids": []})
    assert not await _can(diego)


async def test_access_admin_rules(admin, carla):
    assert (await carla.get("/api/payables/access")).status_code == 403
    assert (await carla.put("/api/payables/access", json={})).status_code == 403
    assert (await admin.put("/api/payables/access", json={"user_ids": [999]})).status_code == 400
    r = await admin.put("/api/payables/access", json={"department_ids": [999]})
    assert r.status_code == 400
    assert (await admin.get("/api/payables/access")).json() == {
        "user_ids": [],
        "department_ids": [],
    }


async def test_dashboard_drops_payables_widget_without_access(admin, carla):
    widgets = [{"id": "a", "type": "payables"}, {"id": "b", "type": "tickets_trend"}]
    d = (await carla.post("/api/dashboards", json={"name": "x", "widgets": widgets})).json()
    assert [w["type"] for w in d["widgets"]] == ["tickets_trend"]

    await admin.put("/api/payables/access", json={"user_ids": [carla.user.id]})
    r = await carla.patch(f"/api/dashboards/{d['id']}", json={"widgets": widgets})
    assert [w["type"] for w in r.json()["widgets"]] == ["payables", "tickets_trend"]
