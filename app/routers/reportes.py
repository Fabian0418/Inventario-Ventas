from datetime import datetime, time, timedelta

from fastapi import APIRouter
from pydantic import BaseModel
from sqlalchemy import func, select

from app.config import ahora
from app.models import DetalleVenta, Producto, Venta
from app.seguridad import DB, Admin

router = APIRouter(prefix="/api/reportes", tags=["Reportes"])


class DiaOut(BaseModel):
    fecha: str
    total: float


class TopOut(BaseModel):
    producto: str
    unidades: int
    total: float


class ResumenOut(BaseModel):
    ventas_hoy: float
    cantidad_hoy: int
    ventas_mes: float
    utilidad_mes: float
    cantidad_mes: int
    productos_bajo_stock: int
    valor_inventario: float
    ultimos_dias: list[DiaOut]
    top_productos: list[TopOut]


@router.get("/resumen", response_model=ResumenOut)
def resumen(_: Admin, db: DB):
    hoy = ahora().date()
    inicio_hoy = datetime.combine(hoy, time.min)
    inicio_mes = datetime.combine(hoy.replace(day=1), time.min)
    desde_14 = datetime.combine(hoy - timedelta(days=13), time.min)
    completada = Venta.estado == "completada"

    def total_y_cantidad(desde):
        total, cantidad = db.execute(
            select(func.coalesce(func.sum(Venta.total), 0), func.count(Venta.id))
            .where(completada, Venta.fecha >= desde)).one()
        return float(total), cantidad

    ventas_hoy, cantidad_hoy = total_y_cantidad(inicio_hoy)
    ventas_mes, cantidad_mes = total_y_cantidad(inicio_mes)

    utilidad_mes = db.scalar(
        select(func.coalesce(func.sum(DetalleVenta.subtotal
                                      - DetalleVenta.costo_unitario * DetalleVenta.cantidad), 0))
        .join(Venta).where(completada, Venta.fecha >= inicio_mes))

    por_dia = dict(db.execute(
        select(func.date(Venta.fecha), func.sum(Venta.total))
        .where(completada, Venta.fecha >= desde_14).group_by(func.date(Venta.fecha))).all())
    ultimos = []
    for i in range(14):
        dia = (hoy - timedelta(days=13 - i)).isoformat()
        ultimos.append(DiaOut(fecha=dia, total=float(por_dia.get(dia, 0))))

    top = db.execute(
        select(Producto.nombre, func.sum(DetalleVenta.cantidad), func.sum(DetalleVenta.subtotal))
        .join(DetalleVenta, DetalleVenta.producto_id == Producto.id)
        .join(Venta, Venta.id == DetalleVenta.venta_id)
        .where(completada, Venta.fecha >= inicio_mes)
        .group_by(Producto.id).order_by(func.sum(DetalleVenta.subtotal).desc()).limit(5)).all()

    bajo_stock = db.scalar(select(func.count(Producto.id))
                           .where(Producto.activo.is_(True), Producto.stock <= Producto.stock_minimo))
    valor = db.scalar(select(func.coalesce(func.sum(Producto.stock * Producto.precio_compra), 0))
                      .where(Producto.activo.is_(True)))

    return ResumenOut(
        ventas_hoy=ventas_hoy, cantidad_hoy=cantidad_hoy, ventas_mes=ventas_mes,
        cantidad_mes=cantidad_mes, utilidad_mes=float(utilidad_mes or 0),
        productos_bajo_stock=bajo_stock, valor_inventario=float(valor or 0),
        ultimos_dias=ultimos,
        top_productos=[TopOut(producto=n, unidades=int(u), total=float(t)) for n, u, t in top])