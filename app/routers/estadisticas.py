"""Endpoint "pesado" de estadísticas, cacheado en Redis durante 60 segundos."""
from fastapi import APIRouter
from sqlmodel import func, select

from app import cache
from app.database import SessionDep
from app.models import Autor, Genero, Libro

router = APIRouter(tags=["Estadísticas"])


def calcular_estadisticas(session) -> dict:
    """Hace las consultas a la base de datos (lo que queremos evitar repetir)."""
    total_autores = session.exec(select(func.count()).select_from(Autor)).one()
    total_libros = session.exec(select(func.count()).select_from(Libro)).one()
    promedio = session.exec(select(func.avg(Libro.paginas))).one()

    por_genero = session.exec(select(Libro.genero, func.count()).group_by(Libro.genero)).all()

    top = session.exec(
        select(Autor.nombre, func.count(Libro.id).label("total"))
        .join(Libro)
        .group_by(Autor.id)
        .order_by(func.count(Libro.id).desc())
        .limit(3)
    ).all()

    return {
        "total_autores": total_autores,
        "total_libros": total_libros,
        "promedio_paginas": round(promedio or 0, 2),
        "libros_por_genero": {Genero(g).value: n for g, n in por_genero},
        "top_autores": [{"nombre": nombre, "libros": n} for nombre, n in top],
    }


@router.get("/estadisticas")
def estadisticas(session: SessionDep):
    # 1) Intentar leer de Redis
    datos = cache.obtener(cache.CLAVE_ESTADISTICAS)
    if datos is not None:
        return {**datos, "desde_cache": True}

    # 2) Si no está en caché (o Redis no responde), calcular y guardar
    datos = calcular_estadisticas(session)
    cache.guardar(cache.CLAVE_ESTADISTICAS, datos)
    return {**datos, "desde_cache": False}
