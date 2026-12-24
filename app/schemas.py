"""Formato de los datos que entran y salen de la API (Pydantic)."""
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, PlainSerializer, field_validator

Dinero = Annotated[
    Decimal,
    Field(ge=0, max_digits=10, decimal_places=2),
    PlainSerializer(float, return_type=float, when_used="json"),
]
MetodoPago = Literal["efectivo", "yape", "plin", "tarjeta"]


class Base(BaseModel):
    model_config = ConfigDict(from_attributes=True)


# ---------- Usuarios y sesión ----------
class UsuarioOut(Base):
    id: int
    nombre: str
    username: str
    rol: str


class UsuarioIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_.-]+$")
    password: str = Field(min_length=6, max_length=100)
    rol: Literal["admin", "vendedor"] = "vendedor"


class TokenOut(BaseModel):
    access_token: str
    token_type: str = "bearer"
    usuario: UsuarioOut


# ---------- Productos ----------
class ProductoIn(BaseModel):
    nombre: str = Field(min_length=2, max_length=100)
    categoria: str = Field(min_length=2, max_length=50)
    precio_compra: Dinero
    precio_venta: Dinero
    stock: int = Field(default=0, ge=0)
    stock_minimo: int = Field(default=5, ge=0)

    @field_validator("nombre", "categoria")
    @classmethod
    def sin_espacios_sobrantes(cls, v):
        return " ".join(v.split())

    @field_validator("precio_venta")
    @classmethod
    def precio_venta_positivo(cls, v):
        if v <= 0:
            raise ValueError("El precio de venta debe ser mayor que cero")
        return v


class ProductoOut(Base):
    id: int
    nombre: str
    categoria: str
    precio_compra: Dinero
    precio_venta: Dinero
    stock: int
    stock_minimo: int
    activo: bool
    bajo_stock: bool = False


# ---------- Ventas ----------
class ItemIn(BaseModel):
    producto_id: int
    cantidad: int = Field(gt=0, le=1000)


class VentaIn(BaseModel):
    metodo_pago: MetodoPago
    items: list[ItemIn] = Field(min_length=1, max_length=100)


class DetalleOut(Base):
    producto_id: int
    producto: str
    cantidad: int
    precio_unitario: Dinero
    subtotal: Dinero


class VentaOut(Base):
    id: int
    fecha: datetime
    vendedor: str
    metodo_pago: str
    total: Dinero
    estado: str
    detalles: list[DetalleOut] = []


# ---------- Inventario ----------
class ReposicionIn(BaseModel):
    producto_id: int
    cantidad: int = Field(gt=0, le=100000)
    motivo: str = Field(default="Reposición", max_length=200)


class AjusteIn(BaseModel):
    producto_id: int
    stock_real: int = Field(ge=0, le=1000000)
    motivo: str = Field(min_length=3, max_length=200)


class MovimientoOut(Base):
    id: int
    fecha: datetime
    producto_id: int
    producto: str
    tipo: str
    cantidad: int
    stock_resultante: int
    motivo: str
    usuario: str