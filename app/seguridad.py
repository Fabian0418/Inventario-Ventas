"""Contraseñas, tokens JWT y control de acceso por rol."""
from datetime import datetime, timedelta, timezone
from typing import Annotated

import jwt
from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from pwdlib import PasswordHash
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import SECRET_KEY, TOKEN_HORAS
from app.database import get_db
from app.models import Usuario

ALGORITMO = "HS256"
hasher = PasswordHash.recommended()          # Argon2
esquema = OAuth2PasswordBearer(tokenUrl="/api/auth/login")


def hashear(password):
    return hasher.hash(password)


def verificar(password, password_hash):
    return hasher.verify(password, password_hash)


def crear_token(username):
    expira = datetime.now(timezone.utc) + timedelta(hours=TOKEN_HORAS)
    return jwt.encode({"sub": username, "exp": expira}, SECRET_KEY, algorithm=ALGORITMO)


def usuario_actual(token: Annotated[str, Depends(esquema)],
                   db: Annotated[Session, Depends(get_db)]) -> Usuario:
    no_autorizado = HTTPException(status.HTTP_401_UNAUTHORIZED, "Sesión inválida o vencida",
                                  headers={"WWW-Authenticate": "Bearer"})
    try:
        datos = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITMO])
    except jwt.PyJWTError:
        raise no_autorizado
    usuario = db.scalar(select(Usuario).where(Usuario.username == datos.get("sub")))
    if usuario is None or not usuario.activo:
        raise no_autorizado
    return usuario


def solo_admin(usuario: Annotated[Usuario, Depends(usuario_actual)]) -> Usuario:
    if usuario.rol != "admin":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Solo el administrador puede hacer esto")
    return usuario


UsuarioActual = Annotated[Usuario, Depends(usuario_actual)]
Admin = Annotated[Usuario, Depends(solo_admin)]
DB = Annotated[Session, Depends(get_db)]