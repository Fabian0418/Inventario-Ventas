NUEVO = {"nombre": "Aceite 1L", "categoria": "Abarrotes", "precio_compra": 8.5,
         "precio_venta": 10.5, "stock": 6, "stock_minimo": 2}


def test_crear_producto(client, admin):
    r = client.post("/api/productos", json=NUEVO, headers=admin)
    assert r.status_code == 201
    assert r.json()["precio_venta"] == 10.5 and r.json()["stock"] == 6
    nombres = [p["nombre"] for p in client.get("/api/productos", headers=admin).json()]
    assert "Aceite 1L" in nombres


def test_el_stock_inicial_queda_en_el_karex(client, admin):
    pid = client.post("/api/productos", json=NUEVO, headers=admin).json()["id"]
    mov = client.get(f"/api/inventario/movimientos?producto_id={pid}", headers=admin).json()
    assert len(mov) == 1 and mov[0]["motivo"] == "Stock inicial" and mov[0]["cantidad"] == 6


def test_nombre_repetido_aunque_cambien_las_mayusculas(client, admin):
    r = client.post("/api/productos", json={**NUEVO, "nombre": "arroz"}, headers=admin)
    assert r.status_code == 409


def test_precios_invalidos(client, admin):
    assert client.post("/api/productos", json={**NUEVO, "precio_venta": -1}, headers=admin).status_code == 422
    assert client.post("/api/productos", json={**NUEVO, "precio_venta": 0}, headers=admin).status_code == 422
    assert client.post("/api/productos", json={**NUEVO, "stock": -3}, headers=admin).status_code == 422


def test_vendedor_no_puede_crear(client, vendedor):
    assert client.post("/api/productos", json=NUEVO, headers=vendedor).status_code == 403


def test_editar_precio(client, admin):
    r = client.put("/api/productos/1", json={**NUEVO, "nombre": "Arroz", "precio_venta": 5.2}, headers=admin)
    assert r.status_code == 200 and r.json()["precio_venta"] == 5.2


def test_editar_no_cambia_el_stock(client, admin):
    client.put("/api/productos/1", json={**NUEVO, "nombre": "Arroz", "stock": 999}, headers=admin)
    assert client.get("/api/productos/1", headers=admin).json()["stock"] == 10


def test_desactivar_lo_oculta_pero_el_admin_puede_verlo(client, admin, vendedor):
    assert client.delete("/api/productos/1", headers=admin).status_code == 204
    visibles = [p["id"] for p in client.get("/api/productos", headers=vendedor).json()]
    assert 1 not in visibles
    todos = client.get("/api/productos?incluir_inactivos=true", headers=admin).json()
    assert 1 in [p["id"] for p in todos]


def test_filtro_de_stock_bajo(client, admin):
    r = client.get("/api/productos?bajo_stock=true", headers=admin).json()
    assert [p["nombre"] for p in r] == ["Gaseosa"] and r[0]["bajo_stock"] is True


def test_busqueda_por_nombre(client, admin):
    r = client.get("/api/productos?q=arr", headers=admin).json()
    assert [p["nombre"] for p in r] == ["Arroz"]