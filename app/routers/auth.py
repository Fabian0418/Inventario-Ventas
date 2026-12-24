"""Inicio de sesión y usuarios."""
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from sqlalchemy import select

from app.models import Usuario
from app.schemas import TokenOut, UsuarioIn, UsuarioOut
from app.seguridad import DB, Admin, UsuarioActual, crear_token, hashear, verificar

router = APIRouter(prefix="/api", tags=["Autenticación"])

# Hash de relleno: así tarda lo mismo si el usuario no existe (evita adivinar usuarios por tiempo)
_FALSO = hashear("relleno")


@router.post("/auth/login", response_model=TokenOut)
def login(form: Annotated[OAuth2PasswordRequestForm, Depends()], db: DB):
    usuario = db.scalar(select(Usuario).where(Usuario.username == form.username))
    ok = verificar(form.password, usuario.password_hash if usuario else _FALSO)
    if not usuario or not ok or not usuario.activo:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Usuario o contraseña incorrectos")
    return TokenOut(access_token=crear_token(usuario.username), usuario=usuario)


@router.get("/auth/yo", response_model=UsuarioOut)
def yo(usuario: UsuarioActual):
    return usuario


@router.get("/usuarios", response_model=list[UsuarioOut])
def listar_usuarios(_: Admin, db: DB):
    return db.scalars(select(Usuario).order_by(Usuario.id)).all()


@router.post("/usuarios", response_model=UsuarioOut, status_code=status.HTTP_201_CREATED)
def crear_usuario(datos: UsuarioIn, _: Admin, db: DB):
    if db.scalar(select(Usuario).where(Usuario.username == datos.username)):
        raise HTTPException(status.HTTP_409_CONFLICT, "Ese nombre de usuario ya existe")
    usuario = Usuario(nombre=datos.nombre, username=datos.username, rol=datos.rol,
                      password_hash=hashear(datos.password))
    db.add(usuario)
    db.commit()
    return usuario