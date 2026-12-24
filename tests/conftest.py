from decimal import Decimal

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.models import Producto, Usuario
from app.seguridad import hashear


# Argon2 es lento a propósito; se calcula una sola vez para todas las pruebas
HASH_ADMIN = hashear("admin123")
HASH_VENDEDOR = hashear("vendedor123")


@pytest.fixture
def sesion():
    """Base de datos en memoria, limpia y con datos mínimos para cada prueba."""
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(engine)
    fabrica = sessionmaker(bind=engine, autoflush=False)
    with fabrica() as db:
        db.add_all([
            Usuario(nombre="Admin", username="admin", rol="admin", password_hash=HASH_ADMIN),
            Usuario(nombre="María", username="vendedor", rol="vendedor", password_hash=HASH_VENDEDOR),
            Producto(nombre="Arroz", categoria="Abarrotes", precio_compra=Decimal("3.80"),
                     precio_venta=Decimal("4.80"), stock=10, stock_minimo=3),       # id 1
            Producto(nombre="Gaseosa", categoria="Bebidas", precio_compra=Decimal("5.00"),
                     precio_venta=Decimal("6.50"), stock=2, stock_minimo=5),        # id 2 (stock bajo)
        ])
        db.commit()
    yield fabrica
    engine.dispose()


@pytest.fixture
def client(sesion):
    def usar_base_de_prueba():
        with sesion() as db:
            yield db

    app.dependency_overrides[get_db] = usar_base_de_prueba
    yield TestClient(app)       # sin "with": no ejecuta el arranque (no toca la base real)
    app.dependency_overrides.clear()


def _entrar(client, usuario, password):
    r = client.post("/api/auth/login", data={"username": usuario, "password": password})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def admin(client):
    return _entrar(client, "admin", "admin123")


@pytest.fixture
def vendedor(client):
    return _entrar(client, "vendedor", "vendedor123")


def vender(client, headers, items, metodo="efectivo"):
    """Atajo: items = [(producto_id, cantidad), ...]"""
    cuerpo = {"metodo_pago": metodo,
              "items": [{"producto_id": p, "cantidad": c} for p, c in items]}
    return client.post("/api/ventas", json=cuerpo, headers=headers)


def stock_de(client, headers, producto_id):
    return client.get(f"/api/productos/{producto_id}", headers=headers).json()["stock"]