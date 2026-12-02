"""CRUD de libros + subida de portada + importación validada con JSON Schema."""
import json
from pathlib import Path
from typing import Any, Optional

import jsonschema
from fastapi import APIRouter, Body, File, HTTPException, Query, UploadFile
from pydantic import ValidationError
from sqlmodel import select

from app import cache
from app.database import SessionDep
from app.imagenes import guardar_imagen
from app.models import Autor, Genero, Libro, LibroCreate, LibroRead, LibroUpdate

router = APIRouter(prefix="/libros", tags=["Libros"])

# Se carga una sola vez el JSON Schema usado por POST /libros/importar.
RUTA_ESQUEMA = Path(__file__).resolve().parents[2] / "schemas" / "libro_importar.schema.json"
ESQUEMA_IMPORTAR = json.loads(RUTA_ESQUEMA.read_text(encoding="utf-8"))


def buscar_libro(session, libro_id: int) -> Libro:
    libro = session.get(Libro, libro_id)
    if not libro:
        raise HTTPException(404, "Libro no encontrado")
    return libro


def verificar_autor(session, autor_id: int) -> None:
    if not session.get(Autor, autor_id):
        raise HTTPException(404, "Autor no encontrado")


@router.get("", response_model=list[LibroRead])
def listar_libros(
    session: SessionDep,
    genero: Optional[Genero] = None,
    autor_id: Optional[int] = None,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
):
    consulta = select(Libro)
    if genero:
        consulta = consulta.where(Libro.genero == genero)
    if autor_id:
        consulta = consulta.where(Libro.autor_id == autor_id)
    return session.exec(consulta.offset(offset).limit(limit)).all()


@router.get("/{libro_id}", response_model=LibroRead)
def obtener_libro(libro_id: int, session: SessionDep):
    return buscar_libro(session, libro_id)


@router.post("", response_model=LibroRead, status_code=201)
def crear_libro(datos: LibroCreate, session: SessionDep):
    verificar_autor(session, datos.autor_id)
    libro = Libro.model_validate(datos)
    session.add(libro)
    session.commit()
    session.refresh(libro)
    cache.invalidar_estadisticas()
    return libro


@router.post("/importar", response_model=list[LibroRead], status_code=201)
def importar_libros(session: SessionDep, datos: Any = Body(...)):
    """Crea varios libros a la vez. El body se valida con la librería `jsonschema`
    contra el archivo schemas/libro_importar.schema.json."""
    try:
        jsonschema.validate(instance=datos, schema=ESQUEMA_IMPORTAR)
    except jsonschema.ValidationError as error:
        ruta = "/".join(str(p) for p in error.absolute_path) or "(raíz)"
        raise HTTPException(422, f"JSON inválido en {ruta}: {error.message}")

    libros = []
    for item in datos:
        try:
            libro_nuevo = LibroCreate(**item)  # valida también el año máximo (año actual)
        except ValidationError as error:
            raise HTTPException(422, f"Libro inválido: {error.errors()[0]['msg']}")
        verificar_autor(session, libro_nuevo.autor_id)
        libros.append(Libro.model_validate(libro_nuevo))

    # Se guardan todos juntos: si alguno falla antes, no se guarda ninguno.
    session.add_all(libros)
    session.commit()
    for libro in libros:
        session.refresh(libro)
    cache.invalidar_estadisticas()
    return libros


@router.patch("/{libro_id}", response_model=LibroRead)
def editar_libro(libro_id: int, datos: LibroUpdate, session: SessionDep):
    libro = buscar_libro(session, libro_id)
    cambios = datos.model_dump(exclude_unset=True, exclude_none=True)
    if "autor_id" in cambios:
        verificar_autor(session, cambios["autor_id"])
    libro.sqlmodel_update(cambios)
    session.add(libro)
    session.commit()
    session.refresh(libro)
    cache.invalidar_estadisticas()
    return libro


@router.delete("/{libro_id}", status_code=204)
def borrar_libro(libro_id: int, session: SessionDep):
    libro = buscar_libro(session, libro_id)
    session.delete(libro)
    session.commit()
    cache.invalidar_estadisticas()


@router.post("/{libro_id}/portada", response_model=LibroRead)
async def subir_portada(libro_id: int, session: SessionDep, archivo: UploadFile = File(...)):
    libro = buscar_libro(session, libro_id)
    libro.portada_url = await guardar_imagen(archivo)
    session.add(libro)
    session.commit()
    session.refresh(libro)
    return libro
