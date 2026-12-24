from tests.conftest import stock_de, vender


def test_reposicion_suma_stock(client, admin):
    r = client.post("/api/inventario/reposicion",
                    json={"producto_id": 2, "cantidad": 20, "motivo": "Pedido proveedor"}, headers=admin)
    assert r.status_code == 200 and r.json()["stock"] == 22 and r.json()["bajo_stock"] is False


def test_reposicion_con_cantidad_invalida(client, admin):
    r = client.post("/api/inventario/reposicion", json={"producto_id": 1, "cantidad": 0}, headers=admin)
    assert r.status_code == 422


def test_vendedor_no_puede_reponer(client, vendedor):
    r = client.post("/api/inventario/reposicion", json={"producto_id": 1, "cantidad": 5}, headers=vendedor)
    assert r.status_code == 403


def test_ajuste_corrige_el_stock_y_queda_registrado(client, admin):
    r = client.post("/api/inventario/ajuste",
                    json={"producto_id": 1, "stock_real": 7, "motivo": "Conteo físico"}, headers=admin)
    assert r.status_code == 200 and r.json()["stock"] == 7
    ultimo = client.get("/api/inventario/movimientos", headers=admin).json()[0]
    assert ultimo["tipo"] == "ajuste" and ultimo["cantidad"] == -3 and ultimo["stock_resultante"] == 7


def test_ajuste_sin_diferencia(client, admin):
    r = client.post("/api/inventario/ajuste",
                    json={"producto_id": 1, "stock_real": 10, "motivo": "Conteo físico"}, headers=admin)
    assert r.status_code == 400


def test_el_karex_registra_ventas_y_anulaciones(client, admin):
    venta_id = vender(client, admin, [(1, 3)]).json()["id"]
    client.post(f"/api/ventas/{venta_id}/anular", headers=admin)
    mov = client.get("/api/inventario/movimientos?producto_id=1", headers=admin).json()
    assert [(m["tipo"], m["cantidad"]) for m in mov] == [("anulacion", 3), ("venta", -3)]
    assert mov[0]["stock_resultante"] == 10 and stock_de(client, admin, 1) == 10