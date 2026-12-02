"""CRUD de autores + subida de foto."""
from fastapi import APIRouter, File, HTTPException, Query, UploadFile
from sqlmodel import select

from app import cache
from app.database import SessionDep
from app.imagenes import guardar_imagen
from app.models import Autor, AutorCreate, AutorRead, AutorReadConLibros, AutorUpdate

router = APIRouter(prefix="/autores", tags=["Autores"])


def buscar_autor(session, autor_id: int) -> Autor:
    """Devuelve el autor o lanza 404 si no existe."""
    autor = session.get(Autor, autor_id)
    if not autor:
        raise HTTPException(404, "Autor no encontrado")
    return autor


@router.get("", response_model=list[AutorRead])
def listar_autores(
    session: SessionDep,
    offset: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
):
    return session.exec(select(Autor).offset(offset).limit(limit)).all()


@router.get("/{autor_id}", response_model=AutorReadConLibros)
def obtener_autor(autor_id: int, session: SessionDep):
    return buscar_autor(session, autor_id)


@router.post("", response_model=AutorRead, status_code=201)
def crear_autor(datos: AutorCreate, session: SessionDep):
    autor = Autor.model_validate(datos)
    session.add(autor)
    session.commit()
    session.refresh(autor)
    cache.invalidar_estadisticas()
    return autor


@router.patch("/{autor_id}", response_model=AutorRead)
def editar_autor(autor_id: int, datos: AutorUpdate, session: SessionDep):
    autor = buscar_autor(session, autor_id)
    # Solo se cambian los campos enviados (exclude_none evita poner null en campos obligatorios).
    autor.sqlmodel_update(datos.model_dump(exclude_unset=True, exclude_none=True))
    session.add(autor)
    session.commit()
    session.refresh(autor)
    cache.invalidar_estadisticas()
    return autor


@router.delete("/{autor_id}", status_code=204)
def borrar_autor(autor_id: int, session: SessionDep):
    autor = buscar_autor(session, autor_id)
    if autor.libros:
        raise HTTPException(
            409,
            f"No se puede borrar el autor porque tiene {len(autor.libros)} libro(s). "
            "Borra o reasigna sus libros primero.",
        )
    session.delete(autor)
    session.commit()
    cache.invalidar_estadisticas()


@router.post("/{autor_id}/foto", response_model=AutorRead)
async def subir_foto(autor_id: int, session: SessionDep, archivo: UploadFile = File(...)):
    autor = buscar_autor(session, autor_id)
    autor.foto_url = await guardar_imagen(archivo)
    session.add(autor)
    session.commit()
    session.refresh(autor)
    return autor
