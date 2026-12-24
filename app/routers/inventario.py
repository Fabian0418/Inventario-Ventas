"""Reposición, ajustes de stock y kárdex (historial de movimientos)."""
from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.config import ahora
from app.models import Movimiento, Producto
from app.schemas import AjusteIn, MovimientoOut, ProductoOut, ReposicionIn
from app.routers.productos import a_salida
from app.seguridad import DB, Admin, UsuarioActual

router = APIRouter(prefix="/api/inventario", tags=["Inventario"])


def _producto_activo(db, producto_id):
    producto = db.get(Producto, producto_id)
    if producto is None or not producto.activo:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Producto no encontrado")
    return producto


def _a_movimiento(m):
    return MovimientoOut(id=m.id, fecha=m.fecha, producto_id=m.producto_id,
                         producto=m.producto.nombre, tipo=m.tipo, cantidad=m.cantidad,
                         stock_resultante=m.stock_resultante, motivo=m.motivo,
                         usuario=m.usuario.nombre)


@router.post("/reposicion", response_model=ProductoOut)
def reponer(datos: ReposicionIn, admin: Admin, db: DB):
    producto = _producto_activo(db, datos.producto_id)
    producto.stock += datos.cantidad
    db.add(Movimiento(producto_id=producto.id, tipo="entrada", cantidad=datos.cantidad,
                      stock_resultante=producto.stock, motivo=datos.motivo,
                      usuario_id=admin.id, fecha=ahora()))
    db.commit()
    return a_salida(producto)


@router.post("/ajuste", response_model=ProductoOut)
def ajustar(datos: AjusteIn, admin: Admin, db: DB):
    """Corrige el stock cuando el conteo físico no coincide con el sistema."""
    producto = _producto_activo(db, datos.producto_id)
    diferencia = datos.stock_real - producto.stock
    if diferencia == 0:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "El stock ya coincide, no hay nada que ajustar")
    producto.stock = datos.stock_real
    db.add(Movimiento(producto_id=producto.id, tipo="ajuste", cantidad=diferencia,
                      stock_resultante=producto.stock, motivo=datos.motivo,
                      usuario_id=admin.id, fecha=ahora()))
    db.commit()
    return a_salida(producto)


@router.get("/movimientos", response_model=list[MovimientoOut])
def movimientos(db: DB, _: UsuarioActual,
                producto_id: int | None = None,
                limite: int = Query(100, ge=1, le=500)):
    consulta = select(Movimiento).order_by(Movimiento.id.desc()).limit(limite)
    if producto_id:
        consulta = consulta.where(Movimiento.producto_id == producto_id)
    return [_a_movimiento(m) for m in db.scalars(consulta)]