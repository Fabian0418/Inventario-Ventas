"""Punto de entrada de la API.

Ejecutar:  uvicorn app.main:app --reload
Documentación interactiva:  http://localhost:8000/docs
"""
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.staticfiles import StaticFiles

from app import models  
from app.database import Base, SessionLocal, engine
from app.routers import auth, inventario, productos, reportes, ventas
from app.seed import sembrar

ESTATICOS = Path(__file__).resolve().parent.parent / "static"


@asynccontextmanager
async def ciclo_de_vida(app):
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        sembrar(db)                   
    yield


app = FastAPI(title="Inventario y Ventas", version="1.0.0", lifespan=ciclo_de_vida,
              description="API de un sistema de inventario y punto de venta para una bodega.")

for router in (auth.router, productos.router, inventario.router, ventas.router, reportes.router):
    app.include_router(router)


@app.get("/api/salud", tags=["Sistema"])
def salud():
    return {"estado": "ok"}


app.mount("/", StaticFiles(directory=ESTATICOS, html=True), name="web")