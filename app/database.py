"""Conexión a la base de datos SQLite usando SQLModel."""
import os
from typing import Annotated

from fastapi import Depends
from sqlmodel import Session, SQLModel, create_engine

# La URL se puede cambiar con una variable de entorno (las pruebas usan otra BD).
DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./biblioteca.db")

# check_same_thread=False es necesario en SQLite porque FastAPI usa varios hilos.
engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})


def crear_tablas() -> None:
    """Crea las tablas definidas en app/models.py si no existen."""
    from app import models  # noqa: F401  (importar registra las tablas)

    SQLModel.metadata.create_all(engine)


def get_session():
    """Dependencia de FastAPI: abre una sesión por petición y la cierra al terminar."""
    with Session(engine) as session:
        yield session


# Atajo para declarar la sesión en los endpoints: `session: SessionDep`
SessionDep = Annotated[Session, Depends(get_session)]
