"""Estoque: saldo por movimentações, vínculo com pedido de equipamento, permissões."""

import asyncio

from app.modules.users.models import Role
from tests.conftest import Api, make_user


async def _item(api, sku="NB-01", qty=3, **kw):
    r = await api.post(
        "/api/inventory/items",
        json={
            "sku": sku,
            "name": kw.pop("name", "Notebook Dell"),
            "category": "computer",
            "initial_quantity": qty,
            "min_quantity": kw.pop("min_quantity", 1),
            **kw,
        },
    )
    assert r.status_code == 201, r.text
    return r.json()


async def _move(api, item_id, kind, quantity, **kw):
    return await api.post(
        f"/api/inventory/items/{item_id}/movements",
        json={"kind": kind, "quantity": quantity, **kw},
    )


async def test_balance_follows_movements(carla):
    item = await _item(carla, sku="nb-01")
    assert (item["sku"], item["quantity"], item["low_stock"]) == ("NB-01", 3, False)
    assert (await _move(carla, item["id"], "entry", 2, notes="Compra NF 123")).status_code == 201
    r = await _move(carla, item["id"], "exit", 4)
    assert r.json()["balance_after"] == 1 and r.json()["delta"] == -4
    # saída maior que o saldo é recusada
    r = await _move(carla, item["id"], "exit", 2)
    assert r.status_code == 409 and "Saldo insuficiente" in r.json()["detail"]
    # ajuste de inventário define o saldo contado
    r = await _move(carla, item["id"], "adjustment", 5)
    assert (r.json()["delta"], r.json()["balance_after"]) == (4, 5)
    assert (await _move(carla, item["id"], "adjustment", 5)).status_code == 400
    assert (await _move(carla, item["id"], "entry", 0)).status_code == 422

    detail = (await carla.get(f"/api/inventory/items/{item['id']}")).json()
    assert detail["quantity"] == 5
    assert [m["kind"] for m in detail["movements"]] == [
        "adjustment",
        "exit",
        "entry",
        "entry",
    ]  # mais recente primeiro; a 1ª é o saldo inicial
    assert detail["movements"][-1]["notes"] == "Saldo inicial"


async def test_low_stock_filter_and_summary(carla):
    a = await _item(carla, sku="A", qty=1, min_quantity=2, name="Mouse")
    await _item(carla, sku="B", qty=10, min_quantity=2, name="Teclado")
    low = (await carla.get("/api/inventory/items", params={"low_stock": True})).json()
    assert [i["sku"] for i in low] == ["A"] and low[0]["low_stock"] is True
    await _move(carla, a["id"], "exit", 1)
    s = (await carla.get("/api/inventory/summary")).json()
    assert s == {"items": 2, "units": 10, "low_stock": 1, "exits_30d": 1}
    found = (await carla.get("/api/inventory/items", params={"q": "tecl"})).json()
    assert [i["sku"] for i in found] == ["B"]


async def test_duplicate_sku_and_deactivate(carla):
    item = await _item(carla, sku="X1")
    r = await carla.post(
        "/api/inventory/items", json={"sku": "x1", "name": "Outro", "category": "other"}
    )
    assert r.status_code == 409
    await carla.patch(f"/api/inventory/items/{item['id']}", json={"is_active": False})
    assert (await carla.get("/api/inventory/items")).json() == []
    assert (await _move(carla, item["id"], "entry", 1)).status_code == 400


async def test_exit_linked_to_equipment_request(carla, ana):
    item = await _item(carla)
    pedido = await ana.new_ticket(title="Preciso de notebook", category="equipment_request")
    outro = await ana.new_ticket(title="Wi-fi caiu")

    r = await _move(carla, item["id"], "exit", 1, ticket_id=outro["id"])
    assert r.status_code == 400  # só pedido de equipamento
    r = await _move(carla, item["id"], "exit", 1, ticket_id=pedido["id"], notes="Patrimônio 991")
    assert r.status_code == 201
    m = r.json()
    assert m["ticket"]["code"] == pedido["code"] and m["recipient"]["name"] == "Ana"

    linked = (
        await carla.get("/api/inventory/movements", params={"ticket_id": pedido["id"]})
    ).json()
    assert [x["id"] for x in linked] == [m["id"]]
    # o chamado registra a entrega como nota interna (o solicitante não vê)
    staff_view = (await carla.get(f"/api/tickets/{pedido['id']}")).json()
    assert any(
        "Saída de estoque: 1 un de Notebook Dell" in x["body"] for x in staff_view["messages"]
    )
    user_view = (await ana.get(f"/api/tickets/{pedido['id']}")).json()
    assert not any("Saída de estoque" in x["body"] for x in user_view["messages"])


async def test_only_staff(ana, carla):
    item = await _item(carla)
    assert (await ana.get("/api/inventory/items")).status_code == 403
    assert (await ana.get(f"/api/inventory/items/{item['id']}")).status_code == 403
    assert (await _move(ana, item["id"], "entry", 1)).status_code == 403


async def test_concurrent_exits_never_go_negative(carla, diego):
    item = await _item(carla, qty=1)
    r1, r2 = await asyncio.gather(
        _move(carla, item["id"], "exit", 1), _move(diego, item["id"], "exit", 1)
    )
    assert sorted([r1.status_code, r2.status_code]) == [201, 409]
    assert (await carla.get(f"/api/inventory/items/{item['id']}")).json()["quantity"] == 0


async def test_inventory_isolated_between_companies(carla, globex):
    item = await _item(carla)
    g = Api(await make_user(globex, "Gil", Role.admin), globex)
    assert (await g.get("/api/inventory/items")).json() == []
    assert (await g.get(f"/api/inventory/items/{item['id']}")).status_code == 404
    assert (await _move(g, item["id"], "exit", 1)).status_code == 404
    # mesmo SKU pode existir em outra empresa
    await _item(g, sku="NB-01")
    # chamado/destinatário de outra empresa não podem ser vinculados
    r = await _move(
        g,
        (await g.get("/api/inventory/items")).json()[0]["id"],
        "exit",
        1,
        recipient_id=carla.user.id,
    )
    assert r.status_code == 400
