"""Modelos de datos.

- Las clases con `table=True` son tablas de la base de datos.
- Las demás (Create, Update, Read) son modelos Pydantic que validan
  lo que entra y definen lo que sale de la API.
"""
from datetime import date
from enum import Enum
from typing import Optional

from sqlmodel import Field, Relationship, SQLModel

ANIO_ACTUAL = date.today().year


class Genero(str, Enum):
    """Géneros permitidos para un libro (cualquier otro valor da error 422)."""

    novela = "novela"
    cuento = "cuento"
    poesia = "poesia"
    ensayo = "ensayo"
    ciencia = "ciencia"
    historia = "historia"
    otro = "otro"


# ----------------------------------------------------------------- AUTOR ---
class AutorBase(SQLModel):
    nombre: str = Field(min_length=2, max_length=100)
    nacionalidad: Optional[str] = Field(default=None, max_length=50)


class Autor(AutorBase, table=True):
    """Tabla `autor`. Un autor tiene muchos libros (relación 1—N)."""

    id: Optional[int] = Field(default=None, primary_key=True)
    foto_url: Optional[str] = None
    libros: list["Libro"] = Relationship(back_populates="autor")


class AutorCreate(AutorBase):
    """Datos para crear un autor (POST)."""

    model_config = {
        "json_schema_extra": {
            "examples": [{"nombre": "Juan Rulfo", "nacionalidad": "Mexicana"}]
        }
    }


class AutorUpdate(SQLModel):
    """Datos para editar un autor (PATCH): todos los campos son opcionales."""

    nombre: Optional[str] = Field(default=None, min_length=2, max_length=100)
    nacionalidad: Optional[str] = Field(default=None, max_length=50)

    model_config = {"json_schema_extra": {"examples": [{"nacionalidad": "Mexicano"}]}}


class AutorRead(AutorBase):
    """Lo que la API devuelve de un autor."""

    id: int
    foto_url: Optional[str] = None


# ----------------------------------------------------------------- LIBRO ---
class LibroBase(SQLModel):
    titulo: str = Field(min_length=1, max_length=200)
    genero: Genero
    anio_publicacion: int = Field(ge=1450, le=ANIO_ACTUAL)
    paginas: int = Field(ge=1, le=5000)
    autor_id: int = Field(foreign_key="autor.id")


class Libro(LibroBase, table=True):
    """Tabla `libro`. Cada libro pertenece a un autor (autor_id)."""

    id: Optional[int] = Field(default=None, primary_key=True)
    portada_url: Optional[str] = None
    autor: Optional[Autor] = Relationship(back_populates="libros")


class LibroCreate(LibroBase):
    """Datos para crear un libro (POST)."""

    model_config = {
        "json_schema_extra": {
            "examples": [
                {
                    "titulo": "Pedro Páramo",
                    "genero": "novela",
                    "anio_publicacion": 1955,
                    "paginas": 124,
                    "autor_id": 1,
                }
            ]
        }
    }


class LibroUpdate(SQLModel):
    """Datos para editar un libro (PATCH): todos los campos son opcionales."""

    titulo: Optional[str] = Field(default=None, min_length=1, max_length=200)
    genero: Optional[Genero] = None
    anio_publicacion: Optional[int] = Field(default=None, ge=1450, le=ANIO_ACTUAL)
    paginas: Optional[int] = Field(default=None, ge=1, le=5000)
    autor_id: Optional[int] = None

    model_config = {"json_schema_extra": {"examples": [{"paginas": 130}]}}


class LibroRead(LibroBase):
    """Lo que la API devuelve de un libro."""

    id: int
    portada_url: Optional[str] = None


class AutorReadConLibros(AutorRead):
    """Detalle de un autor incluyendo la lista de sus libros."""

    libros: list[LibroRead] = []
