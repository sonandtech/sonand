"""Setores: o chamado vai para um setor e só a equipe desse setor (ou com acesso dado
pelo admin) o enxerga e atende."""

import pytest

from app.core import mail
from app.modules.users.models import Role
from tests.conftest import Api, make_user


@pytest.fixture
async def setores(acme, admin, carla, diego):
    """TI (Carla) e RH (Diego). Devolve os ids dos dois setores."""
    ti = (await admin.get("/api/departments")).json()[0]
    assert ti["name"] == "TI"
    r = await admin.post(
        "/api/departments",
        json={"name": "RH", "description": "Pessoas", "member_ids": [diego.user.id]},
    )
    assert r.status_code == 201, r.text
    rh = r.json()
    r = await admin.patch(f"/api/departments/{ti['id']}", json={"member_ids": [carla.user.id]})
    assert r.json()["member_ids"] == [carla.user.id]
    return ti["id"], rh["id"]


def _mails_to(user) -> list:
    return [m for m in mail.outbox if user.email in m.to]


async def test_single_setor_is_automatic(ana):
    t = await ana.new_ticket()
    assert t["department"]["name"] == "TI"


async def test_ticket_goes_only_to_its_setor(setores, ana, admin, carla, diego):
    ti, rh = setores
    # com mais de um setor ativo, quem abre escolhe
    r = await ana.post(
        "/api/tickets",
        data={"title": "x", "description": "y", "category": "other", "priority": "low"},
    )
    assert r.status_code == 400
    assert "setor" in r.json()["detail"]

    mail.outbox.clear()
    t = await ana.new_ticket(title="Férias", department_id=rh)
    assert t["department"] == {"id": rh, "name": "RH"}
    assert t["can_manage"] is False and t["assignable"] == []
    # e-mail de chamado novo vai para a equipe do setor (e admins), não para a TI
    assert _mails_to(diego.user) and _mails_to(admin.user)
    assert not _mails_to(carla.user)

    # Carla (TI) não enxerga nada do RH
    assert (await carla.get("/api/tickets")).json()["total"] == 0
    assert (await carla.get(f"/api/tickets/{t['id']}")).status_code == 404
    assert (
        await carla.patch(f"/api/tickets/{t['id']}", json={"status": "closed"})
    ).status_code == 404
    r = await carla.post(f"/api/tickets/{t['id']}/messages", data={"body": "oi"})
    assert r.status_code == 404
    assert (await carla.get("/api/tickets/dashboard")).json()["open"] == 0
    assert (await carla.get("/api/tickets/stats", params={"days": 7})).json()["opened"] == 0

    # Diego (RH) atende; responsável só pode ser quem atende o RH
    d = (await diego.get(f"/api/tickets/{t['id']}")).json()
    assert d["can_manage"] is True
    names = {u["name"] for u in d["assignable"]}  # equipe do RH + admins (inclui o dono)
    assert {"Diego", "Admin"} <= names and "Carla" not in names
    r = await diego.patch(f"/api/tickets/{t['id']}", json={"assignee_id": carla.user.id})
    assert r.status_code == 400
    r = await diego.patch(
        f"/api/tickets/{t['id']}", json={"assignee_id": diego.user.id, "status": "in_progress"}
    )
    assert r.status_code == 200, r.text
    assert (await diego.get("/api/tickets/dashboard")).json()["in_progress"] == 1

    # admin vê todos os setores; filtro por setor na lista
    await ana.new_ticket(title="Mouse", department_id=ti)
    assert (await admin.get("/api/tickets")).json()["total"] == 2
    page = (await admin.get("/api/tickets", params={"department": ti})).json()
    assert [i["title"] for i in page["items"]] == ["Mouse"]
    assert page["items"][0]["department"]["name"] == "TI"


async def test_admin_lets_one_setor_see_another(setores, ana, admin, carla, diego):
    ti, rh = setores
    t = await ana.new_ticket(title="Férias", department_id=rh)
    await ana.new_ticket(title="Mouse", department_id=ti)

    r = await admin.patch(f"/api/departments/{ti}", json={"can_view_ids": [rh]})
    assert r.json()["can_view_ids"] == [rh]

    # TI passa a ver e atender o RH
    titles = {i["title"] for i in (await carla.get("/api/tickets")).json()["items"]}
    assert titles == {"Férias", "Mouse"}
    d = (await carla.get(f"/api/tickets/{t['id']}")).json()
    assert d["can_manage"] is True
    assert carla.user.id in {u["id"] for u in d["assignable"]}
    # o acesso é de mão única: RH continua sem ver a TI
    assert [i["title"] for i in (await diego.get("/api/tickets")).json()["items"]] == ["Férias"]

    # admin retira o acesso
    await admin.patch(f"/api/departments/{ti}", json={"can_view_ids": []})
    assert (await carla.get(f"/api/tickets/{t['id']}")).status_code == 404


async def test_transfer_to_another_setor(setores, ana, carla, diego):
    ti, rh = setores
    t = await ana.new_ticket(title="Na fila errada", department_id=rh)
    await diego.patch(f"/api/tickets/{t['id']}", json={"assignee_id": diego.user.id})

    mail.outbox.clear()
    r = await diego.patch(f"/api/tickets/{t['id']}", json={"department_id": ti})
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["department"]["name"] == "TI"
    assert body["assignee"] is None  # Diego não atende a TI
    assert body["can_manage"] is False  # quem transferiu deixa de gerenciar
    types = [(e["type"], e["from_value"], e["to_value"]) for e in body["events"]]
    assert ("department_changed", "RH", "TI") in types
    assert _mails_to(carla.user)

    assert (await diego.get(f"/api/tickets/{t['id']}")).status_code == 404
    assert (await carla.get(f"/api/tickets/{t['id']}")).json()["can_manage"] is True

    # setor inexistente ou inativo
    r = await carla.patch(f"/api/tickets/{t['id']}", json={"department_id": 999})
    assert r.status_code == 400


async def test_staff_as_requester_in_other_setor(setores, carla, diego):
    _, rh = setores
    # Carla (TI) abre chamado para o RH: vê como solicitante, sem notas internas
    t = await carla.new_ticket(title="Holerite", department_id=rh)
    r = await diego.post(
        f"/api/tickets/{t['id']}/messages", data={"body": "conferir com DP", "internal": "true"}
    )
    assert r.status_code == 201
    d = (await carla.get(f"/api/tickets/{t['id']}")).json()
    assert d["can_manage"] is False
    assert d["messages"] == [] and d["allowed_transitions"] == []
    r = await carla.patch(f"/api/tickets/{t['id']}", json={"status": "closed"})
    assert r.status_code == 403
    r = await carla.post(f"/api/tickets/{t['id']}/messages", data={"body": "x", "internal": "true"})
    assert r.status_code == 403
    r = await carla.post(f"/api/tickets/{t['id']}/messages", data={"body": "obrigada"})
    assert r.status_code == 201


async def test_staff_without_setor_sees_only_own(setores, acme, admin, ana):
    ti, _ = setores
    eva = Api(await make_user(acme, "Eva", Role.ti), acme)  # make_user põe na TI
    await ana.new_ticket(title="Mouse", department_id=ti)
    await admin.patch(f"/api/departments/{ti}", json={"member_ids": [eva.user.id]})
    assert (await eva.get("/api/tickets")).json()["total"] == 1
    # fora de todos os setores, a pessoa da equipe só vê o que ela mesma abriu
    await admin.patch(f"/api/departments/{ti}", json={"member_ids": []})
    assert (await eva.get("/api/tickets")).json()["total"] == 0
    assert (await eva.get("/api/tickets/dashboard")).json()["open"] == 0


async def test_department_admin_rules(setores, admin, ana, carla):
    ti, rh = setores
    assert (await ana.get("/api/departments")).status_code == 200
    assert (await carla.get("/api/departments/admin")).status_code == 403
    assert (await carla.post("/api/departments", json={"name": "X"})).status_code == 403

    assert (await admin.post("/api/departments", json={"name": "RH"})).status_code == 409
    r = await admin.post("/api/departments", json={"name": "Compras", "member_ids": [ana.user.id]})
    assert r.status_code == 400  # funcionário não é membro de setor
    r = await admin.patch(f"/api/departments/{ti}", json={"can_view_ids": [ti, 999]})
    assert r.status_code == 400

    # setor inativo não recebe chamados; o último ativo não pode ser desativado
    lista = (await admin.get("/api/departments/admin")).json()
    for d in lista:
        if d["id"] != ti:
            assert (
                await admin.patch(f"/api/departments/{d['id']}", json={"is_active": False})
            ).status_code == 200
    r = await admin.patch(f"/api/departments/{ti}", json={"is_active": False})
    assert r.status_code == 400
    assert [d["name"] for d in (await ana.get("/api/departments")).json()] == ["TI"]
    r = await ana.post(
        "/api/tickets",
        data={
            "title": "x",
            "description": "y",
            "category": "other",
            "priority": "low",
            "department_id": str(rh),
        },
    )
    assert r.status_code == 400
    # com um só setor ativo, ele é escolhido sozinho
    assert (await ana.new_ticket())["department"]["name"] == "TI"
    lista = (await admin.get("/api/departments/admin")).json()
    assert [d["open_tickets"] for d in lista if d["id"] == ti] == [1]
