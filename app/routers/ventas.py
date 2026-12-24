from datetime import date, datetime, time
from decimal import Decimal

from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select, update
from sqlalchemy.orm import selectinload

from app.config import ahora
from app.models import DetalleVenta, Movimiento, Producto, Venta
from app.schemas import DetalleOut, VentaIn, VentaOut
from app.seguridad import DB, Admin, UsuarioActual

router = APIRouter(prefix="/api/ventas", tags=["Ventas"])


def a_salida(venta, con_detalle=True):
    detalles = []
    if con_detalle:
        detalles = [DetalleOut(producto_id=d.producto_id, producto=d.producto.nombre,
                               cantidad=d.cantidad, precio_unitario=d.precio_unitario,
                               subtotal=d.subtotal) for d in venta.detalles]
    return VentaOut(id=venta.id, fecha=venta.fecha, vendedor=venta.usuario.nombre,
                    metodo_pago=venta.metodo_pago, total=venta.total, estado=venta.estado,
                    detalles=detalles)


def _buscar(db, venta_id, usuario):
    venta = db.get(Venta, venta_id)
    if venta is None or (usuario.rol != "admin" and venta.usuario_id != usuario.id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Venta no encontrada")
    return venta


@router.post("", response_model=VentaOut, status_code=status.HTTP_201_CREATED)
def registrar(datos: VentaIn, usuario: UsuarioActual, db: DB):
    cantidades = {}
    for item in datos.items:
        cantidades[item.producto_id] = cantidades.get(item.producto_id, 0) + item.cantidad

    productos = {p.id: p for p in db.scalars(select(Producto).where(Producto.id.in_(cantidades)))}
    venta = Venta(usuario_id=usuario.id, metodo_pago=datos.metodo_pago,
                  fecha=ahora(), total=Decimal("0"))
    total = Decimal("0")

    for producto_id in sorted(cantidades):
        cantidad = cantidades[producto_id]
        producto = productos.get(producto_id)
        if producto is None or not producto.activo:
            raise HTTPException(status.HTTP_404_NOT_FOUND,
                                f"El producto {producto_id} no existe o está desactivado")

        resultado = db.execute(update(Producto)
                               .where(Producto.id == producto_id, Producto.stock >= cantidad)
                               .values(stock=Producto.stock - cantidad))
        if resultado.rowcount != 1:
            raise HTTPException(status.HTTP_409_CONFLICT,
                                f"Stock insuficiente de «{producto.nombre}» "
                                f"(disponible: {producto.stock})")
        db.refresh(producto)

        subtotal = producto.precio_venta * cantidad
        total += subtotal
        venta.detalles.append(DetalleVenta(
            producto_id=producto.id, cantidad=cantidad, subtotal=subtotal,
            precio_unitario=producto.precio_venta, costo_unitario=producto.precio_compra))
        db.add(Movimiento(producto_id=producto.id, tipo="venta", cantidad=-cantidad,
                          stock_resultante=producto.stock, usuario_id=usuario.id,
                          fecha=venta.fecha, motivo="Venta"))

    venta.total = total
    db.add(venta)
    db.commit()                     
    return a_salida(venta)


@router.get("", response_model=list[VentaOut])
def listar(db: DB, usuario: UsuarioActual,
           desde: date | None = None, hasta: date | None = None,
           limite: int = Query(50, ge=1, le=500)):
    consulta = (select(Venta).options(selectinload(Venta.usuario))
                .order_by(Venta.id.desc()).limit(limite))
    if usuario.rol != "admin":
        consulta = consulta.where(Venta.usuario_id == usuario.id)
    if desde:
        consulta = consulta.where(Venta.fecha >= datetime.combine(desde, time.min))
    if hasta:
        consulta = consulta.where(Venta.fecha <= datetime.combine(hasta, time.max))
    return [a_salida(v, con_detalle=False) for v in db.scalars(consulta)]


@router.get("/{venta_id}", response_model=VentaOut)
def obtener(venta_id: int, db: DB, usuario: UsuarioActual):
    return a_salida(_buscar(db, venta_id, usuario))


@router.post("/{venta_id}/anular", response_model=VentaOut)
def anular(venta_id: int, admin: Admin, db: DB):
    """Anula la venta y devuelve los productos al stock."""
    venta = _buscar(db, venta_id, admin)
    if venta.estado == "anulada":
        raise HTTPException(status.HTTP_409_CONFLICT, "La venta ya está anulada")
    for detalle in venta.detalles:
        producto = detalle.producto
        producto.stock += detalle.cantidad
        db.add(Movimiento(producto_id=producto.id, tipo="anulacion", cantidad=detalle.cantidad,
                          stock_resultante=producto.stock, usuario_id=admin.id, fecha=ahora(),
                          motivo=f"Anulación de la venta #{venta.id}"))
    venta.estado = "anulada"
    db.commit()
    return a_salida(venta)