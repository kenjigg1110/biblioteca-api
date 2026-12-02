"""Carga datos de ejemplo: 3 autores y 6 libros. Ejecutar con: python seed.py"""
from sqlmodel import Session, select

from app import cache
from app.database import crear_tablas, engine
from app.models import Autor, Genero, Libro


def main():
    crear_tablas()
    with Session(engine) as session:
        if session.exec(select(Autor)).first():
            print("La base de datos ya tiene datos; no se cargó nada.")
            return

        garcia = Autor(nombre="Gabriel García Márquez", nacionalidad="Colombiana")
        borges = Autor(nombre="Jorge Luis Borges", nacionalidad="Argentina")
        mistral = Autor(nombre="Gabriela Mistral", nacionalidad="Chilena")

        libros = [
            Libro(titulo="Cien años de soledad", genero=Genero.novela, anio_publicacion=1967, paginas=471, autor=garcia),
            Libro(titulo="El amor en los tiempos del cólera", genero=Genero.novela, anio_publicacion=1985, paginas=368, autor=garcia),
            Libro(titulo="Crónica de una muerte anunciada", genero=Genero.novela, anio_publicacion=1981, paginas=122, autor=garcia),
            Libro(titulo="Ficciones", genero=Genero.cuento, anio_publicacion=1944, paginas=203, autor=borges),
            Libro(titulo="El Aleph", genero=Genero.cuento, anio_publicacion=1949, paginas=146, autor=borges),
            Libro(titulo="Desolación", genero=Genero.poesia, anio_publicacion=1922, paginas=248, autor=mistral),
        ]
        session.add_all(libros)  # los autores se guardan junto con sus libros
        session.commit()

    cache.invalidar_estadisticas()
    print("Datos de ejemplo cargados: 3 autores y 6 libros.")


if __name__ == "__main__":
    main()
