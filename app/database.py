"""Conexión a la base de datos con SQLAlchemy."""
import warnings

from sqlalchemy import create_engine
from sqlalchemy.exc import SAWarning
from sqlalchemy.orm import DeclarativeBase, sessionmaker

from app.config import DATABASE_URL

warnings.filterwarnings("ignore", category=SAWarning, message=".*Decimal.*")

argumentos = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(DATABASE_URL, connect_args=argumentos)
SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


def get_db():
    """Una sesión por petición; se cierra sola al terminar."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()