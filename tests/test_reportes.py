from tests.conftest import vender


def test_resumen_refleja_las_ventas(client, admin):
    vender(client, admin, [(1, 2), (2, 1)])          # 2 x 4.80 + 1 x 6.50 = 16.10
    r = client.get("/api/reportes/resumen", headers=admin).json()
    assert r["ventas_hoy"] == 16.1 and r["cantidad_hoy"] == 1
    assert r["utilidad_mes"] == 3.5                  # (4.80-3.80) x 2 + (6.50-5.00) x 1
    assert r["ultimos_dias"][-1]["total"] == 16.1 and len(r["ultimos_dias"]) == 14
    assert r["productos_bajo_stock"] == 1            # solo la gaseosa (stock 1, mínimo 5)
    assert r["top_productos"][0]["producto"] == "Arroz"


def test_las_ventas_anuladas_no_cuentan(client, admin):
    venta_id = vender(client, admin, [(1, 2)]).json()["id"]
    client.post(f"/api/ventas/{venta_id}/anular", headers=admin)
    r = client.get("/api/reportes/resumen", headers=admin).json()
    assert r["ventas_hoy"] == 0 and r["cantidad_hoy"] == 0


def test_vendedor_no_ve_los_reportes(client, vendedor):
    assert client.get("/api/reportes/resumen", headers=vendedor).status_code == 403