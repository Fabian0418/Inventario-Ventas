# 🛒 Inventario y Ventas

Sistema web de **inventario y punto de venta** para una bodega o tienda pequeña: control de stock, ventas con descuento automático de inventario, historial de movimientos (kárdex), roles de usuario y panel con indicadores.

Backend en **FastAPI + SQLAlchemy**, base de datos SQL y un frontend ligero en HTML/CSS/JavaScript sin frameworks.

> 🔗 **Demo:** _(agrega aquí el enlace de Render cuando lo publiques)_
> Usuarios de prueba: `admin / admin123` y `vendedor / vendedor123`

## ✨ Funcionalidades

- **Login con JWT** y contraseñas cifradas con Argon2.
- **Dos roles**: `admin` (todo) y `vendedor` (vender, ver productos y sus propias ventas).
- **Punto de venta**: buscador, carrito, método de pago (efectivo, Yape, Plin, tarjeta).
- **Stock seguro**: la venta descuenta stock de forma atómica; si falta stock la venta se rechaza completa (nunca queda stock negativo, ni con ventas simultáneas).
- **Kárdex**: cada entrada, venta, anulación o ajuste queda registrado con usuario, motivo y stock resultante.
- **Anulación de ventas** (admin): devuelve el stock y deja constancia.
- **Productos**: crear, editar, reponer, ajustar por conteo físico, desactivar (sin perder el historial).
- **Panel** con ventas de hoy y del mes, utilidad, valor del inventario, gráfico de 14 días, más vendidos y alertas de stock bajo.
- **Precios congelados**: cada venta guarda el precio y costo del momento, así los reportes no cambian si luego cambias precios.
- Dinero con `Decimal` (nunca `float`) y hora de Lima.
- **40 pruebas automáticas** con pytest + integración continua en GitHub Actions.

## 🧱 Modelo de datos

```mermaid
erDiagram
    USUARIO ||--o{ VENTA : registra
    VENTA ||--|{ DETALLE_VENTA : contiene
    PRODUCTO ||--o{ DETALLE_VENTA : "se vende en"
    PRODUCTO ||--o{ MOVIMIENTO : "historial de"
    USUARIO ||--o{ MOVIMIENTO : realiza
```

## 🚀 Cómo ejecutarlo

```bash
git clone https://github.com/Fabian0418/inventario-ventas.git
cd inventario-ventas
python -m venv venv
venv\Scripts\activate          # Windows (en Linux/Mac: source venv/bin/activate)
pip install -r requirements-dev.txt
uvicorn app.main:app --reload
```

Abre <http://127.0.0.1:8000> (la app) o <http://127.0.0.1:8000/docs> (documentación interactiva de la API).
La primera vez se crea la base de datos con 20 productos y 30 días de ventas de ejemplo. Para reiniciarla: `python -m app.seed --reset`.

## 🧪 Pruebas

```bash
pytest
```

## 🔌 Endpoints principales

| Método | Ruta | Quién |
|---|---|---|
| POST | `/api/auth/login` | todos |
| GET | `/api/productos` | autenticado |
| POST / PUT / DELETE | `/api/productos[/{id}]` | admin |
| POST | `/api/inventario/reposicion` · `/ajuste` | admin |
| GET | `/api/inventario/movimientos` | autenticado |
| POST | `/api/ventas` | autenticado |
| GET | `/api/ventas` | admin (todas) / vendedor (las suyas) |
| POST | `/api/ventas/{id}/anular` | admin |
| GET | `/api/reportes/resumen` | admin |

## ⚙️ Configuración

Variables de entorno (ver `.env.example`): `SECRET_KEY`, `DATABASE_URL`, `TOKEN_HORAS`, `ADMIN_PASSWORD`, `VENDEDOR_PASSWORD`.
**En producción cambia siempre `SECRET_KEY` y las contraseñas de demo.**

## 🛠️ Tecnologías

Python · FastAPI · SQLAlchemy 2 · Pydantic v2 · SQLite · JWT · Argon2 · pytest · HTML/CSS/JavaScript · GitHub Actions

## 📄 Licencia

MIT