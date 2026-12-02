"""Punto de entrada de la API. Ejecutar con: uvicorn app.main:app --reload"""
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from app.database import crear_tablas
from app.imagenes import UPLOADS_DIR
from app.models import LibroCreate
from app.routers import autores, estadisticas, libros


@asynccontextmanager
async def lifespan(app: FastAPI):
    crear_tablas()  # crea biblioteca.db y sus tablas al arrancar
    yield


app = FastAPI(
    title="Biblioteca API",
    description="Autores y sus libros. FastAPI + SQLModel + SQLite + Redis.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(autores.router)
app.include_router(libros.router)
app.include_router(estadisticas.router)

# Archivos estáticos: lo que está en uploads/ se sirve en /uploads/<archivo>
app.mount("/uploads", StaticFiles(directory=UPLOADS_DIR), name="uploads")


@app.exception_handler(RequestValidationError)
async def error_validacion(request: Request, exc: RequestValidationError):
    """Errores 422 de Pydantic con un mensaje en español y el detalle de cada campo."""
    return JSONResponse(
        status_code=422,
        content={"detail": "Datos inválidos", "errores": jsonable_encoder(exc.errors())},
    )


@app.get("/", tags=["Inicio"])
def inicio():
    return {"mensaje": "Bienvenido a la Biblioteca API. Documentación en /docs"}


@app.get("/esquemas/libro", tags=["Esquemas"])
def esquema_libro():
    """JSON Schema que Pydantic genera a partir del modelo LibroCreate."""
    return LibroCreate.model_json_schema()
