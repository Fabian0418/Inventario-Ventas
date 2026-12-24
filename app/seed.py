"""Datos de ejemplo: usuarios, productos de una bodega y 30 días de ventas.

Se ejecuta solo la primera vez (cuando la base está vacía).
Para empezar de cero:  python -m app.seed --reset
"""
import argparse
import random
from datetime import datetime, time, timedelta
from decimal import Decimal

from sqlalchemy import func, select

from app.config import ADMIN_PASSWORD, VENDEDOR_PASSWORD, ahora
from app.database import Base, SessionLocal, engine
from app.models import DetalleVenta, Movimiento, Producto, Usuario, Venta
from app.seguridad import hashear

# (nombre, categoría, precio de compra, precio de venta)
PRODUCTOS = [
    ("Inca Kola 1.5L", "Bebidas", "5.20", "6.50"),
    ("Coca Cola 1.5L", "Bebidas", "5.30", "6.50"),
    ("Agua San Luis 625ml", "Bebidas", "0.90", "1.50"),
    ("Cerveza Cusqueña 620ml", "Bebidas", "6.00", "8.00"),
    ("Arroz Costeño 1kg", "Abarrotes", "3.80", "4.80"),
    ("Azúcar Rubia 1kg", "Abarrotes", "3.20", "4.00"),
    ("Aceite Primor 1L", "Abarrotes", "8.50", "10.50"),
    ("Fideos Don Vittorio 500g", "Abarrotes", "2.60", "3.50"),
    ("Atún Florida 170g", "Abarrotes", "4.80", "6.20"),
    ("Leche Gloria 400g", "Lácteos", "3.70", "4.50"),
    ("Yogurt Gloria 1L", "Lácteos", "5.50", "7.00"),
    ("Huevos (unidad)", "Lácteos", "0.50", "0.70"),
    ("Pan francés (unidad)", "Panadería", "0.25", "0.40"),
    ("Galletas Soda Field", "Snacks", "0.80", "1.20"),
    ("Papas Lays", "Snacks", "1.60", "2.50"),
    ("Chizito", "Snacks", "0.90", "1.50"),
    ("Papel higiénico (4 rollos)", "Limpieza", "4.50", "6.00"),
    ("Detergente Bolívar 500g", "Limpieza", "5.00", "6.80"),
    ("Lejía Clorox 1L", "Limpieza", "3.20", "4.50"),
    ("Jabón de tocador", "Limpieza", "1.80", "2.80"),
]
METODOS = ["efectivo", "yape", "plin", "tarjeta"]
PESOS_METODO = [50, 30, 10, 10]


def _planificar_ventas(rng, productos):
    """Decide qué se vendió cada día (todavía sin tocar la base de datos)."""
    ahora_ = ahora()
    ventas = []
    for atras in range(29, -1, -1):
        dia = ahora_.date() - timedelta(days=atras)
        n = rng.randint(8, 14) + (6 if dia.weekday() >= 4 else 0)
        for _ in range(n):
            momento = datetime.combine(dia, time(rng.randint(8, 20), rng.randint(0, 59)))
            if momento > ahora_:
                continue
            items = {}
            for p in rng.sample(productos, rng.choice([1, 2, 2, 3, 4])):
                items[p.id] = rng.choice([1, 1, 1, 2, 3])
            ventas.append((momento, rng.choices(METODOS, PESOS_METODO)[0], items))
    return ventas


def sembrar(db):
    """Crea los datos de ejemplo si la base está vacía. Devuelve True si los creó."""
    if db.scalar(select(func.count(Usuario.id))):
        return False

    admin = Usuario(nombre="Administrador", username="admin", rol="admin",
                    password_hash=hashear(ADMIN_PASSWORD))
    vendedor = Usuario(nombre="María Quispe", username="vendedor", rol="vendedor",
                       password_hash=hashear(VENDEDOR_PASSWORD))
    db.add_all([admin, vendedor])

    rng = random.Random(7)
    productos = [Producto(nombre=n, categoria=c, precio_compra=Decimal(pc), precio_venta=Decimal(pv),
                          stock=0, stock_minimo=rng.randint(8, 15)) for n, c, pc, pv in PRODUCTOS]
    db.add_all(productos)
    db.flush()

    plan = _planificar_ventas(rng, productos)
    vendido = {p.id: 0 for p in productos}
    for _, _, items in plan:
        for pid, cantidad in items.items():
            vendido[pid] += cantidad

    pocos = {p.id for p in rng.sample(productos, 4)}
    inicio = datetime.combine(ahora().date() - timedelta(days=30), time(8, 0))
    actual = {}
    for p in productos:
        final = rng.randint(0, p.stock_minimo) if p.id in pocos else rng.randint(20, 90)
        actual[p.id] = vendido[p.id] + final
        p.stock = final
        db.add(Movimiento(producto_id=p.id, tipo="entrada", cantidad=actual[p.id],
                          stock_resultante=actual[p.id], motivo="Stock inicial",
                          usuario_id=admin.id, fecha=inicio))

    por_id = {p.id: p for p in productos}
    for momento, metodo, items in plan:
        cajero = rng.choice([admin, vendedor, vendedor])
        venta = Venta(fecha=momento, usuario_id=cajero.id, metodo_pago=metodo, total=Decimal("0"))
        total = Decimal("0")
        for pid, cantidad in items.items():
            p = por_id[pid]
            subtotal = p.precio_venta * cantidad
            total += subtotal
            actual[pid] -= cantidad
            venta.detalles.append(DetalleVenta(producto_id=pid, cantidad=cantidad, subtotal=subtotal,
                                               precio_unitario=p.precio_venta,
                                               costo_unitario=p.precio_compra))
            db.add(Movimiento(producto_id=pid, tipo="venta", cantidad=-cantidad,
                              stock_resultante=actual[pid], usuario_id=cajero.id,
                              fecha=momento, motivo="Venta"))
        venta.total = total
        db.add(venta)
    db.commit()
    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Crea datos de ejemplo")
    parser.add_argument("--reset", action="store_true", help="borra todo y vuelve a crear")
    args = parser.parse_args()
    if args.reset:
        Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    with SessionLocal() as sesion:
        print("Datos de ejemplo creados." if sembrar(sesion) else "La base ya tiene datos (usa --reset).")