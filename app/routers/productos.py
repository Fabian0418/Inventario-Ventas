from fastapi import APIRouter, HTTPException, Query, status
from sqlalchemy import select

from app.config import ahora
from app.models import Movimiento, Producto
from app.schemas import ProductoIn, ProductoOut
from app.seguridad import DB, Admin, UsuarioActual

router = APIRouter(prefix="/api/productos", tags=["Productos"])


def a_salida(p):
    salida = ProductoOut.model_validate(p)
    salida.bajo_stock = p.stock <= p.stock_minimo
    return salida


def _buscar(db, producto_id):
    producto = db.get(Producto, producto_id)
    if producto is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Producto no encontrado")
    return producto


@router.get("", response_model=list[ProductoOut])
def listar(db: DB, usuario: UsuarioActual,
           q: str = Query("", max_length=100),
           bajo_stock: bool = False,
           incluir_inactivos: bool = False):
    consulta = select(Producto).order_by(Producto.categoria, Producto.nombre)
    if not (incluir_inactivos and usuario.rol == "admin"):
        consulta = consulta.where(Producto.activo.is_(True))
    if q.strip():
        consulta = consulta.where(Producto.nombre.ilike(f"%{q.strip()}%"))
    productos = [a_salida(p) for p in db.scalars(consulta)]
    return [p for p in productos if p.bajo_stock] if bajo_stock else productos


@router.get("/{producto_id}", response_model=ProductoOut)
def obtener(producto_id: int, db: DB, _: UsuarioActual):
    return a_salida(_buscar(db, producto_id))


@router.post("", response_model=ProductoOut, status_code=status.HTTP_201_CREATED)
def crear(datos: ProductoIn, admin: Admin, db: DB):
    if db.scalar(select(Producto).where(Producto.nombre.ilike(datos.nombre))):
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe un producto con ese nombre")
    producto = Producto(**datos.model_dump())
    db.add(producto)
    db.flush()
    if producto.stock > 0:                                  # el stock inicial queda en el kárdex
        db.add(Movimiento(producto_id=producto.id, tipo="entrada", cantidad=producto.stock,
                          stock_resultante=producto.stock, motivo="Stock inicial",
                          usuario_id=admin.id, fecha=ahora()))
    db.commit()
    return a_salida(producto)


@router.put("/{producto_id}", response_model=ProductoOut)
def actualizar(producto_id: int, datos: ProductoIn, _: Admin, db: DB):
    """Edita nombre, categoría, precios y stock mínimo. El stock se cambia en /api/inventario."""
    producto = _buscar(db, producto_id)
    repetido = db.scalar(select(Producto).where(Producto.nombre.ilike(datos.nombre),
                                                Producto.id != producto_id))
    if repetido:
        raise HTTPException(status.HTTP_409_CONFLICT, "Ya existe un producto con ese nombre")
    cambios = datos.model_dump(exclude={"stock"})
    for campo, valor in cambios.items():
        setattr(producto, campo, valor)
    db.commit()
    return a_salida(producto)


@router.delete("/{producto_id}", status_code=status.HTTP_204_NO_CONTENT)
def desactivar(producto_id: int, _: Admin, db: DB):
    """No se borra de verdad: así el historial de ventas sigue mostrando el producto."""
    _buscar(db, producto_id).activo = False
    db.commit()


@router.post("/{producto_id}/activar", response_model=ProductoOut)
def activar(producto_id: int, _: Admin, db: DB):
    producto = _buscar(db, producto_id)
    producto.activo = True
    db.commit()
    return a_salida(producto)