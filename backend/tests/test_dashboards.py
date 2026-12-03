from datetime import UTC, datetime, timedelta

from tests.conftest import owner_sql

TRIO = [
    {"id": "a", "type": "tickets_overview", "size": "l"},
    {"id": "b", "type": "tickets_trend", "size": "m", "period": 30},
    {"id": "c", "type": "inventory", "size": "s"},
]


async def test_create_list_update_delete(carla):
    assert (await carla.get("/api/dashboards")).json() == []
    r = await carla.post("/api/dashboards", json={"name": "  Meu painel ", "widgets": TRIO})
    assert r.status_code == 201, r.text
    d = r.json()
    assert d["name"] == "Meu painel"
    assert [w["type"] for w in d["widgets"]] == ["tickets_overview", "tickets_trend", "inventory"]
    assert d["widgets"][1]["period"] == 30

    second = (await carla.post("/api/dashboards", json={"name": "Financeiro"})).json()
    assert second["position"] == 1 and second["widgets"] == []

    # reordenar widgets, mudar tamanho e renomear
    new = [{**TRIO[2], "size": "l"}, TRIO[0]]
    r = await carla.patch(f"/api/dashboards/{d['id']}", json={"name": "Operação", "widgets": new})
    assert r.status_code == 200, r.text
    assert [(w["id"], w["size"]) for w in r.json()["widgets"]] == [("c", "l"), ("a", "l")]
    assert r.json()["name"] == "Operação"

    await carla.patch(f"/api/dashboards/{second['id']}", json={"position": 0})
    await carla.patch(f"/api/dashboards/{d['id']}", json={"position": 1})
    assert [x["name"] for x in (await carla.get("/api/dashboards")).json()] == [
        "Financeiro",
        "Operação",
    ]

    assert (await carla.delete(f"/api/dashboards/{second['id']}")).status_code == 204
    assert [x["name"] for x in (await carla.get("/api/dashboards")).json()] == ["Operação"]


async def test_validation(carla):
    bad = [
        {"name": "", "widgets": []},
        {"name": "x", "widgets": [{"id": "a", "type": "nao_existe"}]},
        {
            "name": "x",
            "widgets": [{"id": "a", "type": "tickets_trend"}, {"id": "a", "type": "inventory"}],
        },
        {"name": "x", "widgets": [{"id": "a b", "type": "tickets_trend"}]},
        {"name": "x", "widgets": [{"id": "a", "type": "tickets_trend", "size": "xl"}]},
        {"name": "x", "widgets": [{"id": "a", "type": "tickets_trend", "period": 15}]},
        {"name": "x", "widgets": [{"id": f"w{i}", "type": "tickets_trend"} for i in range(25)]},
    ]
    for body in bad:
        assert (await carla.post("/api/dashboards", json=body)).status_code == 422, body
    for i in range(10):
        assert (await carla.post("/api/dashboards", json={"name": f"P{i}"})).status_code == 201
    assert (await carla.post("/api/dashboards", json={"name": "demais"})).status_code == 409


async def test_employee_only_gets_own_widgets(ana, carla):
    staff_only = {"name": "x", "widgets": [{"id": "a", "type": "inventory"}]}
    assert (await ana.post("/api/dashboards", json=staff_only)).status_code == 403
    ok = {
        "name": "Meus chamados",
        "widgets": [{"id": "a", "type": "recent_tickets"}, {"id": "b", "type": "my_access"}],
    }
    d = (await ana.post("/api/dashboards", json=ok)).json()
    r = await ana.patch(f"/api/dashboards/{d['id']}", json={"widgets": staff_only["widgets"]})
    assert r.status_code == 403

    # painel de outra pessoa da mesma empresa: não existe para quem pergunta
    assert (
        await carla.patch(f"/api/dashboards/{d['id']}", json={"name": "meu"})
    ).status_code == 404
    assert (await carla.delete(f"/api/dashboards/{d['id']}")).status_code == 404
    assert (await carla.get("/api/dashboards")).json() == []


async def test_ticket_stats(ana, bruno, carla):
    t1 = await ana.new_ticket(title="Um", category="technical_issue", priority="high")
    await ana.new_ticket(title="Dois", category="technical_issue")
    await bruno.new_ticket(title="Três", category="other", priority="low")
    old = await ana.new_ticket(title="Antigo")
    await carla.patch(f"/api/tickets/{t1['id']}", json={"status": "resolved"})
    long_ago = datetime.now(UTC) - timedelta(days=40)
    await owner_sql(
        "UPDATE tickets SET created_at = :at WHERE id = :id", {"at": long_ago, "id": old["id"]}
    )

    s = (await carla.get("/api/tickets/stats", params={"days": 7})).json()
    assert s["days"] == 7 and len(s["trend"]) == 7
    assert s["opened"] == 3 and s["resolved"] == 1
    assert s["trend"][-1] == {"day": s["trend"][-1]["day"], "opened": 3, "resolved": 1}
    assert s["by_category"]["technical_issue"] == 2 and s["by_category"]["other"] == 1
    assert s["by_category"]["physical_access"] == 0
    assert s["by_priority"] == {"low": 1, "medium": 1, "high": 1}
    assert (await carla.get("/api/tickets/stats", params={"days": 90})).json()["opened"] == 4

    # funcionário: só os próprios chamados
    mine = (await ana.get("/api/tickets/stats", params={"days": 7})).json()
    assert mine["opened"] == 2 and mine["by_category"]["other"] == 0
    assert (await carla.get("/api/tickets/stats", params={"days": 15})).status_code == 422
