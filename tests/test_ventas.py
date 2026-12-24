from tests.conftest import stock_de, vender


def test_la_venta_descuenta_stock_y_calcula_el_total(client, vendedor):
    r = vender(client, vendedor, [(1, 2), (2, 1)])
    assert r.status_code == 201
    venta = r.json()
    assert venta["total"] == 16.1                      # 2 x 4.80 + 1 x 6.50
    assert venta["estado"] == "completada" and len(venta["detalles"]) == 2
    assert stock_de(client, vendedor, 1) == 8
    assert stock_de(client, vendedor, 2) == 1


def test_lineas_repetidas_se_suman(client, vendedor):
    r = vender(client, vendedor, [(1, 2), (1, 3)])
    assert r.status_code == 201
    assert len(r.json()["detalles"]) == 1 and r.json()["detalles"][0]["cantidad"] == 5
    assert stock_de(client, vendedor, 1) == 5


def test_stock_insuficiente_no_cambia_nada(client, vendedor):
    # El arroz alcanza, pero la gaseosa no (hay 2): no debe descontarse ni el arroz
    r = vender(client, vendedor, [(1, 3), (2, 5)])
    assert r.status_code == 409 and "Stock insuficiente" in r.json()["detail"]
    assert stock_de(client, vendedor, 1) == 10
    assert stock_de(client, vendedor, 2) == 2
    assert client.get("/api/ventas", headers=vendedor).json() == []


def test_se_puede_vender_todo_el_stock(client, vendedor):
    assert vender(client, vendedor, [(2, 2)]).status_code == 201
    assert stock_de(client, vendedor, 2) == 0
    assert vender(client, vendedor, [(2, 1)]).status_code == 409


def test_producto_desactivado_no_se_vende(client, admin):
    client.delete("/api/productos/1", headers=admin)
    assert vender(client, admin, [(1, 1)]).status_code == 404


def test_producto_inexistente(client, vendedor):
    assert vender(client, vendedor, [(999, 1)]).status_code == 404


def test_datos_invalidos(client, vendedor):
    assert vender(client, vendedor, []).status_code == 422
    assert vender(client, vendedor, [(1, 0)]).status_code == 422
    assert vender(client, vendedor, [(1, 1)], metodo="cheque").status_code == 422


def test_el_precio_de_la_venta_no_cambia_si_el_producto_sube(client, admin, vendedor):
    venta_id = vender(client, vendedor, [(1, 1)]).json()["id"]
    cuerpo = {"nombre": "Arroz", "categoria": "Abarrotes", "precio_compra": 3.8, "precio_venta": 9.9}
    client.put("/api/productos/1", json=cuerpo, headers=admin)
    detalle = client.get(f"/api/ventas/{venta_id}", headers=vendedor).json()["detalles"][0]
    assert detalle["precio_unitario"] == 4.8


def test_anular_devuelve_el_stock(client, admin, vendedor):
    venta_id = vender(client, vendedor, [(1, 4)]).json()["id"]
    assert stock_de(client, admin, 1) == 6
    r = client.post(f"/api/ventas/{venta_id}/anular", headers=admin)
    assert r.status_code == 200 and r.json()["estado"] == "anulada"
    assert stock_de(client, admin, 1) == 10


def test_no_se_anula_dos_veces(client, admin):
    venta_id = vender(client, admin, [(1, 1)]).json()["id"]
    client.post(f"/api/ventas/{venta_id}/anular", headers=admin)
    assert client.post(f"/api/ventas/{venta_id}/anular", headers=admin).status_code == 409
    assert stock_de(client, admin, 1) == 10


def test_vendedor_no_puede_anular(client, vendedor):
    venta_id = vender(client, vendedor, [(1, 1)]).json()["id"]
    assert client.post(f"/api/ventas/{venta_id}/anular", headers=vendedor).status_code == 403


def test_cada_vendedor_ve_solo_sus_ventas(client, admin, vendedor):
    vender(client, admin, [(1, 1)])
    propia = vender(client, vendedor, [(1, 1)]).json()["id"]
    assert [v["id"] for v in client.get("/api/ventas", headers=vendedor).json()] == [propia]
    assert len(client.get("/api/ventas", headers=admin).json()) == 2


def test_vendedor_no_puede_ver_la_venta_de_otro(client, admin, vendedor):
    ajena = vender(client, admin, [(1, 1)]).json()["id"]
    assert client.get(f"/api/ventas/{ajena}", headers=vendedor).status_code == 404