"""Pruebas de la API. Ejecutar con: pytest

- Usan una base de datos SQLite separada (test_biblioteca.db).
- Usan fakeredis (Redis falso en memoria), así no hace falta tener Redis corriendo.
- Las imágenes se guardan en una carpeta temporal, no en uploads/.
"""
import os
import tempfile

# Estas variables deben definirse ANTES de importar la app.
os.environ["DATABASE_URL"] = "sqlite:///./test_biblioteca.db"
os.environ["UPLOADS_DIR"] = tempfile.mkdtemp(prefix="biblioteca_uploads_")

import fakeredis  # noqa: E402
import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from sqlmodel import SQLModel  # noqa: E402

from app import cache  # noqa: E402
from app.database import engine  # noqa: E402
from app.main import app  # noqa: E402

cache.cliente = fakeredis.FakeRedis(decode_responses=True)


@pytest.fixture
def client():
    """Cliente con base de datos y caché vacías en cada prueba."""
    SQLModel.metadata.drop_all(engine)
    SQLModel.metadata.create_all(engine)
    cache.cliente.flushall()
    with TestClient(app) as c:
        yield c


def crear_autor(client, nombre="Juan Rulfo"):
    r = client.post("/autores", json={"nombre": nombre, "nacionalidad": "Mexicana"})
    assert r.status_code == 201
    return r.json()


def crear_libro(client, autor_id, titulo="Pedro Páramo", genero="novela"):
    r = client.post(
        "/libros",
        json={"titulo": titulo, "genero": genero, "anio_publicacion": 1955,
              "paginas": 124, "autor_id": autor_id},
    )
    assert r.status_code == 201, r.text
    return r.json()


# ------------------------------------------------------------- CRUD ---
def test_crear_autor(client):
    autor = crear_autor(client)
    assert autor["id"] == 1
    assert autor["nombre"] == "Juan Rulfo"


def test_crear_libro(client):
    autor = crear_autor(client)
    libro = crear_libro(client, autor["id"])
    assert libro["titulo"] == "Pedro Páramo"
    assert libro["autor_id"] == autor["id"]


def test_lista_y_detalle(client):
    autor = crear_autor(client)
    crear_libro(client, autor["id"])
    crear_libro(client, autor["id"], titulo="El llano en llamas", genero="cuento")

    assert len(client.get("/autores").json()) == 1
    assert len(client.get("/libros").json()) == 2
    assert len(client.get("/libros", params={"genero": "cuento"}).json()) == 1

    detalle = client.get(f"/autores/{autor['id']}").json()
    assert len(detalle["libros"]) == 2  # el detalle incluye los libros
    assert client.get("/libros/1").json()["titulo"] == "Pedro Páramo"


def test_patch(client):
    autor = crear_autor(client)
    libro = crear_libro(client, autor["id"])

    r = client.patch(f"/autores/{autor['id']}", json={"nacionalidad": "Mexicano"})
    assert r.status_code == 200
    assert r.json()["nacionalidad"] == "Mexicano"
    assert r.json()["nombre"] == "Juan Rulfo"  # lo no enviado no cambia

    r = client.patch(f"/libros/{libro['id']}", json={"paginas": 130})
    assert r.json()["paginas"] == 130


def test_delete(client):
    autor = crear_autor(client)
    libro = crear_libro(client, autor["id"])

    assert client.delete(f"/libros/{libro['id']}").status_code == 204
    assert client.get(f"/libros/{libro['id']}").status_code == 404
    assert client.delete(f"/autores/{autor['id']}").status_code == 204
    assert client.get(f"/autores/{autor['id']}").status_code == 404


# ----------------------------------------------------------- ERRORES ---
def test_autor_inexistente_404(client):
    r = client.get("/autores/999")
    assert r.status_code == 404
    assert r.json()["detail"] == "Autor no encontrado"

    # Crear un libro con un autor que no existe también da 404
    r = client.post("/libros", json={"titulo": "X", "genero": "otro",
                                     "anio_publicacion": 2000, "paginas": 10, "autor_id": 999})
    assert r.status_code == 404
    assert r.json()["detail"] == "Autor no encontrado"


def test_borrar_autor_con_libros_409(client):
    autor = crear_autor(client)
    crear_libro(client, autor["id"])
    r = client.delete(f"/autores/{autor['id']}")
    assert r.status_code == 409
    assert "tiene 1 libro" in r.json()["detail"]


def test_validacion_422(client):
    autor = crear_autor(client)
    # nombre demasiado corto
    assert client.post("/autores", json={"nombre": "A"}).status_code == 422
    # género no permitido, año fuera de rango y páginas en 0
    r = client.post("/libros", json={"titulo": "X", "genero": "comic",
                                     "anio_publicacion": 1200, "paginas": 0,
                                     "autor_id": autor["id"]})
    assert r.status_code == 422
    assert r.json()["detail"] == "Datos inválidos"
    assert len(r.json()["errores"]) == 3


# ------------------------------------------------------- JSON SCHEMA ---
def test_importar_json_invalido_422(client):
    autor = crear_autor(client)
    # Falta "paginas" y sobra "precio" (additionalProperties: false)
    r = client.post("/libros/importar", json=[
        {"titulo": "X", "genero": "novela", "anio_publicacion": 2000,
         "autor_id": autor["id"], "precio": 100}
    ])
    assert r.status_code == 422
    assert "JSON inválido" in r.json()["detail"]


def test_importar_json_valido(client):
    autor = crear_autor(client)
    r = client.post("/libros/importar", json=[
        {"titulo": "Uno", "genero": "novela", "anio_publicacion": 2000, "paginas": 100, "autor_id": autor["id"]},
        {"titulo": "Dos", "genero": "ensayo", "anio_publicacion": 2010, "paginas": 200, "autor_id": autor["id"]},
    ])
    assert r.status_code == 201
    assert len(r.json()) == 2


def test_esquema_pydantic(client):
    esquema = client.get("/esquemas/libro").json()
    assert "titulo" in esquema["required"]
    assert esquema["properties"]["paginas"]["maximum"] == 5000


# ---------------------------------------------------------- IMÁGENES ---
def test_subir_imagen_valida(client):
    autor = crear_autor(client)
    archivo = {"archivo": ("foto.png", b"\x89PNG\r\n\x1a\n contenido", "image/png")}
    r = client.post(f"/autores/{autor['id']}/foto", files=archivo)
    assert r.status_code == 200
    url = r.json()["foto_url"]
    assert url.startswith("/uploads/") and url.endswith(".png")
    # La imagen se puede descargar por la ruta estática
    assert client.get(url).status_code == 200


def test_subir_archivo_no_permitido(client):
    autor = crear_autor(client)
    libro = crear_libro(client, autor["id"])
    archivo = {"archivo": ("notas.txt", b"hola", "text/plain")}
    r = client.post(f"/libros/{libro['id']}/portada", files=archivo)
    assert r.status_code == 400


def test_subir_imagen_muy_grande(client):
    autor = crear_autor(client)
    grande = b"0" * (2 * 1024 * 1024 + 1)
    r = client.post(f"/autores/{autor['id']}/foto", files={"archivo": ("big.jpg", grande, "image/jpeg")})
    assert r.status_code == 400


# ------------------------------------------------------ ESTADÍSTICAS ---
def test_estadisticas_y_cache(client):
    autor = crear_autor(client)
    crear_libro(client, autor["id"])

    primera = client.get("/estadisticas").json()
    assert primera["desde_cache"] is False
    assert primera["total_autores"] == 1
    assert primera["total_libros"] == 1
    assert primera["libros_por_genero"] == {"novela": 1}
    assert primera["top_autores"][0]["nombre"] == "Juan Rulfo"

    assert client.get("/estadisticas").json()["desde_cache"] is True

    # Crear un libro invalida la caché
    crear_libro(client, autor["id"], titulo="Otro")
    tercera = client.get("/estadisticas").json()
    assert tercera["desde_cache"] is False
    assert tercera["total_libros"] == 2
