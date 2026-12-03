from datetime import UTC, datetime

from tests.conftest import PDF, PNG, owner_sql


async def test_create_ticket_generates_code_and_audit(ana):
    t1 = await ana.new_ticket()
    t2 = await ana.new_ticket(title="Mouse quebrado")
    assert t1["code"] == "SON-0001"
    assert t2["code"] == "SON-0002"
    assert t1["status"] == "open"
    assert t1["requester"]["name"] == "Ana"
    assert [e["type"] for e in t1["events"]] == ["created"]
    assert t1["allowed_transitions"] == []  # funcionário não muda status


async def test_create_validates_enums(ana):
    r = await ana.post(
        "/api/tickets",
        data={"title": "x", "description": "y", "category": "invalida", "priority": "low"},
    )
    assert r.status_code == 422


async def test_funcionario_sees_only_own(ana, bruno, carla):
    t = await ana.new_ticket()
    await bruno.new_ticket(title="Do Bruno")

    page = (await ana.get("/api/tickets")).json()
    assert page["total"] == 1
    assert (await bruno.get(f"/api/tickets/{t['id']}")).status_code == 404
    assert (await carla.get("/api/tickets")).json()["total"] == 2


async def test_funcionario_cannot_change_status_or_see_dashboard(ana):
    t = await ana.new_ticket()
    r = await ana.patch(f"/api/tickets/{t['id']}", json={"status": "resolved"})
    assert r.status_code == 403
    assert (await ana.get("/api/tickets/dashboard")).status_code == 403


async def test_status_flow_and_audit(ana, carla):
    t = await ana.new_ticket()
    tid = t["id"]
    r = await carla.patch(
        f"/api/tickets/{tid}", json={"status": "in_progress", "assignee_id": carla.user.id}
    )
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["assignee"]["name"] == "Carla"
    assert body["allowed_transitions"] == ["waiting_user", "resolved", "closed"]

    r = await carla.patch(f"/api/tickets/{tid}", json={"status": "resolved"})
    assert r.json()["resolved_at"] is not None

    r = await carla.patch(f"/api/tickets/{tid}", json={"status": "in_progress"})
    assert r.status_code == 400  # resolvido só vai para fechado ou reabre

    r = await carla.patch(f"/api/tickets/{tid}", json={"status": "closed"})
    body = r.json()
    assert body["closed_at"] is not None
    assert body["allowed_transitions"] == []

    events = [(e["type"], e["from_value"], e["to_value"]) for e in body["events"]]
    assert events == [
        ("created", None, "open"),
        ("assignee_changed", None, "Carla"),
        ("status_changed", "open", "in_progress"),
        ("status_changed", "in_progress", "resolved"),
        ("status_changed", "resolved", "closed"),
    ]


async def test_assignee_must_be_staff(ana, bruno, carla):
    t = await ana.new_ticket()
    r = await carla.patch(f"/api/tickets/{t['id']}", json={"assignee_id": bruno.user.id})
    assert r.status_code == 400
    r = await carla.patch(f"/api/tickets/{t['id']}", json={"assignee_id": carla.user.id})
    assert r.status_code == 200
    r = await carla.patch(f"/api/tickets/{t['id']}", json={"assignee_id": None})
    assert r.json()["assignee"] is None
    assert r.json()["events"][-1]["from_value"] == "Carla"


async def test_reopen_by_requester(ana, bruno, carla):
    t = await ana.new_ticket()
    assert (await ana.post(f"/api/tickets/{t['id']}/reopen")).status_code == 400
    r = await carla.patch(f"/api/tickets/{t['id']}", json={"status": "resolved"})
    assert r.json()["can_reopen"] is True
    assert (await bruno.post(f"/api/tickets/{t['id']}/reopen")).status_code == 404
    r = await ana.post(f"/api/tickets/{t['id']}/reopen")
    assert r.status_code == 200
    assert r.json()["status"] == "open"
    assert r.json()["resolved_at"] is None


async def test_internal_messages_hidden_from_funcionario(ana, carla):
    t = await ana.new_ticket()
    tid = t["id"]
    r = await carla.post(f"/api/tickets/{tid}/messages", data={"body": "Olá Ana!"})
    assert r.status_code == 201
    r = await carla.post(
        f"/api/tickets/{tid}/messages",
        data={"body": "Garantia vencida", "internal": "true"},
        files=[("files", ("nota.pdf", PDF, "application/pdf"))],
    )
    assert r.status_code == 201
    assert r.json()["attachments"][0]["internal"] is True

    staff_view = (await carla.get(f"/api/tickets/{tid}")).json()
    assert len(staff_view["messages"]) == 2
    user_view = (await ana.get(f"/api/tickets/{tid}")).json()
    assert [m["body"] for m in user_view["messages"]] == ["Olá Ana!"]

    att_id = staff_view["messages"][1]["attachments"][0]["id"]
    assert (await ana.get(f"/api/tickets/{tid}/attachments/{att_id}")).status_code == 404
    assert (await carla.get(f"/api/tickets/{tid}/attachments/{att_id}")).status_code == 200


async def test_funcionario_cannot_post_internal(ana):
    t = await ana.new_ticket()
    r = await ana.post(f"/api/tickets/{t['id']}/messages", data={"body": "x", "internal": "true"})
    assert r.status_code == 403


async def test_requester_reply_moves_waiting_back_to_in_progress(ana, carla):
    t = await ana.new_ticket()
    await carla.patch(f"/api/tickets/{t['id']}", json={"status": "waiting_user"})
    await ana.post(f"/api/tickets/{t['id']}/messages", data={"body": "Segue o print"})
    detail = (await carla.get(f"/api/tickets/{t['id']}")).json()
    assert detail["status"] == "in_progress"
    assert detail["events"][-1]["actor"]["name"] == "Ana"


async def test_closed_ticket_rejects_messages(ana, carla):
    t = await ana.new_ticket()
    await carla.patch(f"/api/tickets/{t['id']}", json={"status": "closed"})
    r = await ana.post(f"/api/tickets/{t['id']}/messages", data={"body": "oi"})
    assert r.status_code == 400


async def test_attachments_on_create_and_download(ana, bruno):
    t = await ana.new_ticket(
        files=[
            ("files", ("print.png", PNG, "image/png")),
            ("files", ("../../etc/nota fiscal.pdf", PDF, "application/pdf")),
        ]
    )
    names = [(a["filename"], a["content_type"]) for a in t["attachments"]]
    assert names == [("print.png", "image/png"), ("nota fiscal.pdf", "application/pdf")]
    att = t["attachments"][0]
    r = await ana.get(f"/api/tickets/{t['id']}/attachments/{att['id']}")
    assert r.status_code == 200
    assert r.content == PNG
    assert r.headers["content-type"] == "image/png"
    assert (await bruno.get(f"/api/tickets/{t['id']}/attachments/{att['id']}")).status_code == 404


async def test_attachment_type_detected_by_content(ana):
    r = await ana.post(
        "/api/tickets",
        data={"title": "x", "description": "y", "category": "other"},
        files=[("files", ("virus.png", b"MZ\x90\x00fake exe", "image/png"))],
    )
    assert r.status_code == 415
    assert (await ana.get("/api/tickets")).json()["total"] == 0


async def test_attachment_size_limit(ana):
    big = b"%PDF-" + b"0" * (10 * 1024 * 1024)
    r = await ana.post(
        "/api/tickets",
        data={"title": "x", "description": "y", "category": "other"},
        files=[("files", ("grande.pdf", big, "application/pdf"))],
    )
    assert r.status_code == 413


async def test_filters_search_and_pagination(ana, carla):
    for i in range(5):
        await ana.new_ticket(title=f"Impressora {i}", category="equipment_request")
    t = await ana.new_ticket(title="VPN não conecta", category="system_access", priority="high")
    await carla.patch(f"/api/tickets/{t['id']}", json={"assignee_id": carla.user.id})

    async def total(**params):
        r = await carla.get("/api/tickets", params=params)
        assert r.status_code == 200, r.text
        return r.json()["total"]

    assert await total() == 6
    assert await total(category="equipment_request") == 5
    assert await total(priority="high") == 1
    assert await total(assignee="me") == 1
    assert await total(assignee="none") == 5
    assert await total(assignee=str(carla.user.id)) == 1
    assert await total(q="vpn") == 1
    assert await total(q="SON-0006") == 1
    assert await total(q="100%") == 0
    assert await total(status=["open", "resolved"]) == 6

    r = (await carla.get("/api/tickets", params={"page": 2, "page_size": 4})).json()
    assert len(r["items"]) == 2
    assert r["items"][0]["code"] == "SON-0002"  # mais recentes primeiro
    assert (await carla.get("/api/tickets", params={"assignee": "x"})).status_code == 400


async def test_filter_by_created_date(ana, carla):
    old = await ana.new_ticket(title="Antigo")
    mid = await ana.new_ticket(title="Do meio")
    await ana.new_ticket(title="Hoje")
    # 02:30 UTC do dia 11 ainda é dia 10 no horário de Brasília
    sql = "UPDATE tickets SET created_at = :at WHERE id = :id"
    await owner_sql(sql, {"at": datetime(2026, 11, 1, 15, tzinfo=UTC), "id": old["id"]})
    await owner_sql(sql, {"at": datetime(2026, 11, 11, 2, 30, tzinfo=UTC), "id": mid["id"]})

    async def titles(**params):
        r = await carla.get("/api/tickets", params=params)
        assert r.status_code == 200, r.text
        return sorted(t["title"] for t in r.json()["items"])

    assert await titles(created_from="2026-11-01", created_to="2026-11-10") == ["Antigo", "Do meio"]
    assert await titles(created_from="2026-11-02", created_to="2026-11-10") == ["Do meio"]
    assert await titles(created_to="2026-11-09") == ["Antigo"]
    assert await titles(created_from="2026-11-11") == ["Hoje"]
    assert (await carla.get("/api/tickets", params={"created_from": "ontem"})).status_code == 422


async def test_dashboard_counts(ana, carla):
    ids = [(await ana.new_ticket(title=f"T{i}"))["id"] for i in range(5)]
    await carla.patch(f"/api/tickets/{ids[0]}", json={"status": "in_progress"})
    await carla.patch(f"/api/tickets/{ids[1]}", json={"status": "waiting_user"})
    await carla.patch(f"/api/tickets/{ids[2]}", json={"status": "resolved"})
    await carla.patch(f"/api/tickets/{ids[3]}", json={"status": "closed"})
    r = (await carla.get("/api/tickets/dashboard")).json()
    assert r == {
        "open": 1,
        "in_progress": 1,
        "waiting_user": 1,
        "resolved_today": 2,
        "sla_breached": 0,
        "sla_due_soon": 0,
    }
