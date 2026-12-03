from datetime import datetime, timedelta

from sqlalchemy import text

from app.core.db import SessionLocal


def dt(s: str) -> datetime:
    return datetime.fromisoformat(s)


async def test_due_dates_follow_priority_policy(ana, clock, always_on):
    t = await ana.new_ticket(priority="high")
    created = dt(t["created_at"])
    assert dt(t["first_response_due_at"]) - created == timedelta(minutes=60)
    assert dt(t["resolution_due_at"]) - created == timedelta(minutes=480)
    assert t["sla"]["state"] == "ok"
    assert t["sla"]["target"] == "first_response"


async def test_due_dates_use_business_hours(ana, clock):
    # sexta-feira 17h (horário de Brasília) = 20h UTC; Alta = 1h de primeira resposta
    clock.now = dt("2026-03-06T20:00:00+00:00")
    t = await ana.new_ticket(priority="high")
    assert dt(t["first_response_due_at"]) == dt("2026-03-06T21:00:00+00:00")  # 18h local
    # resolução: 8h úteis → 1h na sexta + 7h na segunda = segunda 15h local
    assert dt(t["resolution_due_at"]) == dt("2026-03-09T18:00:00+00:00")


async def test_first_response_only_by_public_staff_reply(ana, carla, clock, always_on):
    t = await ana.new_ticket()
    tid = t["id"]
    clock.advance(minutes=10)
    await ana.post(f"/api/tickets/{tid}/messages", data={"body": "mais detalhes"})
    await carla.post(f"/api/tickets/{tid}/messages", data={"body": "nota", "internal": "true"})
    assert (await carla.get(f"/api/tickets/{tid}")).json()["first_response_at"] is None
    clock.advance(minutes=20)
    await carla.post(f"/api/tickets/{tid}/messages", data={"body": "Olá!"})
    d = (await carla.get(f"/api/tickets/{tid}")).json()
    assert dt(d["first_response_at"]) == clock.now
    assert d["sla"]["target"] == "resolution"


async def test_waiting_user_pauses_and_extends_resolution(ana, carla, clock, always_on):
    t = await ana.new_ticket(priority="high")
    tid = t["id"]
    due = dt(t["resolution_due_at"])
    clock.advance(minutes=30)
    r = await carla.patch(f"/api/tickets/{tid}", json={"status": "waiting_user"})
    assert r.json()["sla"]["state"] == "paused"
    clock.advance(hours=3)
    await ana.post(f"/api/tickets/{tid}/messages", data={"body": "Respondido"})
    d = (await carla.get(f"/api/tickets/{tid}")).json()
    assert d["status"] == "in_progress"
    assert d["sla_paused_at"] is None
    assert dt(d["resolution_due_at"]) == due + timedelta(hours=3)


async def test_priority_change_recomputes_due(ana, carla, clock, always_on):
    t = await ana.new_ticket(priority="low")
    r = await carla.patch(f"/api/tickets/{t['id']}", json={"priority": "high"})
    d = r.json()
    assert dt(d["resolution_due_at"]) - dt(d["created_at"]) == timedelta(minutes=480)


async def test_resolution_met_and_breached(ana, carla, clock, always_on):
    fast = await ana.new_ticket(priority="high")
    slow = await ana.new_ticket(priority="high")
    clock.advance(hours=2)
    r = await carla.patch(f"/api/tickets/{fast['id']}", json={"status": "resolved"})
    d = r.json()
    assert d["sla"]["state"] == "met"
    # resolver sem responder conta como primeira resposta (atrasada: 2h > 1h)
    assert d["first_response_at"] is not None
    clock.advance(hours=7)
    r = await carla.patch(f"/api/tickets/{slow['id']}", json={"status": "closed"})
    assert r.json()["sla"]["state"] == "breached"


async def test_breached_filter_dashboard_and_order(ana, carla, clock, always_on):
    a = await ana.new_ticket(title="Alta", priority="high")
    b = await ana.new_ticket(title="Baixa", priority="low")
    c = await ana.new_ticket(title="Média", priority="medium")
    await carla.patch(f"/api/tickets/{c['id']}", json={"status": "waiting_user"})
    clock.advance(minutes=61)  # primeira resposta da Alta estourou; Média está pausada

    page = (await carla.get("/api/tickets", params={"sla": "breached"})).json()
    assert [i["title"] for i in page["items"]] == ["Alta"]
    assert page["items"][0]["sla"]["state"] == "breached"
    dash = (await carla.get("/api/tickets/dashboard")).json()
    assert dash["sla_breached"] == 1

    order = (await carla.get("/api/tickets", params={"order": "sla"})).json()
    assert [i["id"] for i in order["items"]] == [a["id"], b["id"], c["id"]]

    clock.advance(minutes=60 * 8 - 61 - 30)  # Baixa: 1ª resposta (8h) vence em 30 min
    soon = (await carla.get("/api/tickets", params={"sla": "due_soon"})).json()
    assert [i["title"] for i in soon["items"]] == ["Baixa"]


async def test_legacy_ticket_without_sla(ana, carla):
    t = await ana.new_ticket()
    async with SessionLocal() as db:
        await db.execute(
            text("UPDATE tickets SET first_response_due_at=NULL, resolution_due_at=NULL")
        )
        await db.commit()
    d = (await carla.get(f"/api/tickets/{t['id']}")).json()
    assert d["sla"]["state"] == "none"
    r = await carla.patch(f"/api/tickets/{t['id']}", json={"status": "resolved"})
    assert r.status_code == 200
    assert r.json()["sla"]["state"] == "none"


async def test_sla_config_permissions_and_validation(carla, admin, ana):
    cfg = (await carla.get("/api/tickets/sla/config")).json()
    assert [p["priority"] for p in cfg["policies"]] == ["low", "medium", "high"]
    assert cfg["workdays"] == [0, 1, 2, 3, 4]
    assert (await ana.get("/api/tickets/sla/config")).status_code == 403
    assert (await carla.put("/api/tickets/sla/config", json=cfg)).status_code == 403

    cfg["policies"][2]["first_response_minutes"] = 30
    cfg["holidays"] = ["2026-12-25"]
    r = await admin.put("/api/tickets/sla/config", json=cfg)
    assert r.status_code == 200, r.text
    assert r.json()["holidays"] == ["2026-12-25"]
    assert r.json()["policies"][2]["first_response_minutes"] == 30

    bad = {**cfg, "policies": cfg["policies"][:2]}
    assert (await admin.put("/api/tickets/sla/config", json=bad)).status_code == 422
    bad = {**cfg, "business_start": "18:00:00", "business_end": "08:00:00"}
    assert (await admin.put("/api/tickets/sla/config", json=bad)).status_code == 422
    pol = [{**p} for p in cfg["policies"]]
    pol[0]["first_response_minutes"] = pol[0]["resolution_minutes"] + 1
    assert (
        await admin.put("/api/tickets/sla/config", json={**cfg, "policies": pol})
    ).status_code == 422


async def test_new_policy_applies_to_new_tickets(ana, admin, clock, always_on):
    cfg = (await admin.get("/api/tickets/sla/config")).json()
    cfg["policies"][2] = {
        "priority": "high",
        "first_response_minutes": 15,
        "resolution_minutes": 120,
    }
    await admin.put("/api/tickets/sla/config", json=cfg)
    t = await ana.new_ticket(priority="high")
    assert dt(t["first_response_due_at"]) - dt(t["created_at"]) == timedelta(minutes=15)
