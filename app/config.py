"""Configuración leída de variables de entorno (con valores por defecto para desarrollo)."""
import os
from datetime import datetime, timedelta, timezone

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./inventario.db")
SECRET_KEY = os.getenv("SECRET_KEY", "clave-solo-para-desarrollo-cambiala-en-produccion")
TOKEN_HORAS = int(os.getenv("TOKEN_HORAS", "8"))
ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "admin123")
VENDEDOR_PASSWORD = os.getenv("VENDEDOR_PASSWORD", "vendedor123")

# Perú no tiene horario de verano: siempre es UTC-5.
LIMA = timezone(timedelta(hours=-5))


def ahora():
    """Fecha y hora actual de Lima (sin zona, para guardar en la base de datos)."""
    return datetime.now(LIMA).replace(tzinfo=None, microsecond=0)