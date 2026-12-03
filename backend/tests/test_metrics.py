async def test_operator_metrics(ana, carla, diego, admin, clock, always_on):
    # Carla: responde em 30 min e resolve em 2h (no SLA de Alta: 1h/8h)
    t1 = await ana.new_ticket(title="T1", priority="high")
    await carla.patch(f"/api/tickets/{t1['id']}", json={"assignee_id": carla.user.id})
    clock.advance(minutes=30)
    await carla.post(f"/api/tickets/{t1['id']}/messages", data={"body": "Vendo"})
    clock.advance(minutes=90)
    await carla.patch(f"/api/tickets/{t1['id']}", json={"status": "resolved"})

    # Diego: responde em 2h (estourou 1h) e resolve em 10h (estourou 8h); depois é reaberto
    t2 = await ana.new_ticket(title="T2", priority="high")
    await diego.patch(f"/api/tickets/{t2['id']}", json={"assignee_id": diego.user.id})
    clock.advance(hours=2)
    await diego.post(f"/api/tickets/{t2['id']}/messages", data={"body": "Oi"})
    clock.advance(hours=8)
    await diego.patch(f"/api/tickets/{t2['id']}", json={"status": "resolved"})
    await ana.post(f"/api/tickets/{t2['id']}/reopen")
    clock.advance(minutes=10)
    await diego.patch(f"/api/tickets/{t2['id']}", json={"status": "resolved"})

    # fila: um chamado aberto para Diego, com SLA estourado
    t3 = await ana.new_ticket(title="T3", priority="high")
    await diego.patch(f"/api/tickets/{t3['id']}", json={"assignee_id": diego.user.id})
    clock.advance(hours=2)

    r = await admin.get("/api/tickets/metrics")
    assert r.status_code == 200, r.text
    m = r.json()
    by = {o["user"]["name"]: o for o in m["operators"]}
    assert set(by) == {"Carla", "Diego", "Admin", "Dono Acme Ltda"}

    c = by["Carla"]
    assert (c["first_responses"], c["avg_first_response_minutes"], c["first_response_sla_pct"]) == (
        1,
        30.0,
        100.0,
    )
    assert (c["resolved"], c["avg_resolution_minutes"], c["resolution_sla_pct"]) == (
        1,
        120.0,
        100.0,
    )
    assert (c["open_assigned"], c["open_breached"], c["reopened"]) == (0, 0, 0)

    d = by["Diego"]
    assert (d["first_responses"], d["first_response_sla_pct"]) == (1, 0.0)
    # 10h até a 1ª resolução + 10 min após reabrir (tempo resolvido fica pausado)
    assert d["avg_resolution_minutes"] == 610.0
    assert d["resolution_sla_pct"] == 0.0
    assert (d["open_assigned"], d["open_breached"], d["reopened"]) == (1, 1, 1)

    team = m["team"]
    assert team["user"] is None
    assert team["resolved"] == 2
    assert team["avg_resolution_minutes"] == 365.0
    assert team["resolution_sla_pct"] == 50.0
    assert team["open_assigned"] == 1


async def test_metrics_permissions_and_period(ana, carla, diego, clock):
    assert (await ana.get("/api/tickets/metrics")).status_code == 403
    m = (await carla.get("/api/tickets/metrics")).json()
    assert [o["user"]["name"] for o in m["operators"]] == ["Carla"]  # TI só vê a si
    r = await carla.get(
        "/api/tickets/metrics", params={"date_from": "2026-02-01", "date_to": "2026-01-01"}
    )
    assert r.status_code == 400
    m = (
        await carla.get(
            "/api/tickets/metrics", params={"date_from": "2020-01-01", "date_to": "2020-01-31"}
        )
    ).json()
    assert m["team"]["resolved"] == 0
    assert m["team"]["avg_resolution_minutes"] is None
