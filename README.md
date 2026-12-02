# 📚 Biblioteca API

API REST hecha con **FastAPI + SQLModel + SQLite + Redis** para que una biblioteca
registre **autores** y sus **libros**.

## 1. Dominio y modelo de datos

Un **Autor** escribe muchos **Libros**, y cada libro pertenece a un solo autor (relación **1—N**).

```
┌──────────────────────────┐ 1        N ┌──────────────────────────────┐
│ Autor                    │────────────│ Libro                        │
├──────────────────────────┤            ├──────────────────────────────┤
│ id            int (PK)   │            │ id                int (PK)   │
│ nombre        str 2-100  │            │ titulo            str 1-200  │
│ nacionalidad  str ≤50 ?  │            │ genero            enum       │
│ foto_url      str ?      │            │ anio_publicacion  1450-actual│
└──────────────────────────┘            │ paginas           1-5000     │
                                        │ autor_id          int (FK)   │
                                        │ portada_url       str ?      │
                                        └──────────────────────────────┘
```

Géneros permitidos: `novela, cuento, poesia, ensayo, ciencia, historia, otro`.

Cada entidad tiene modelos separados (en `app/models.py`):

| Modelo | Para qué sirve |
|---|---|
| `Autor`, `Libro` | Tablas de la base de datos (`table=True`) |
| `AutorCreate`, `LibroCreate` | Validar el body de los POST |
| `AutorUpdate`, `LibroUpdate` | Validar el body de los PATCH (campos opcionales) |
| `AutorRead`, `LibroRead` | Definir lo que devuelve la API |
| `AutorReadConLibros` | Detalle del autor con sus libros |

## 2. Estructura del proyecto

```
biblioteca-api/
├── app/
│   ├── main.py              # crea la app, monta /uploads, manejo de errores 422, /esquemas/libro
│   ├── database.py          # motor SQLite y sesión (dependencia de FastAPI)
│   ├── models.py            # modelos SQLModel / Pydantic
│   ├── cache.py             # funciones de caché con Redis (tolerante a fallos)
│   ├── imagenes.py          # validar y guardar imágenes subidas
│   └── routers/
│       ├── autores.py       # CRUD /autores + foto
│       ├── libros.py        # CRUD /libros + portada + importar con JSON Schema
│       └── estadisticas.py  # /estadisticas cacheado en Redis
├── schemas/libro_importar.schema.json
├── uploads/                 # aquí se guardan las imágenes subidas
├── tests/test_api.py        # pruebas con pytest
├── seed.py                  # datos de ejemplo
└── requirements.txt
```

## 3. Requisitos e instalación (Windows)

- **Python 3.13** (probado con 3.13.17; debería funcionar desde 3.10).
- Redis (opcional: sin Redis la app funciona, solo que sin caché).

```powershell
cd biblioteca-api
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
```

> Si PowerShell no deja activar el venv, ejecuta una vez:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`

## 4. Levantar Redis

**Opción A – WSL (Ubuntu):**

```bash
sudo apt update
sudo apt install redis-server
sudo service redis-server start
redis-cli ping        # debe responder: PONG
```

**Opción B – Docker:**

```bash
docker run -d --name redis -p 6379:6379 redis
```

La URL se configura con la variable de entorno `REDIS_URL`
(por defecto `redis://localhost:6379/0`). En PowerShell:
`$env:REDIS_URL = "redis://localhost:6379/0"`.

> Si Redis no está disponible, la app **no se cae**: calcula las estadísticas sin
> caché y escribe en consola un aviso como `Redis no disponible, se calcula sin caché`.
> La primera petición justo después de arrancar WSL puede tardar y dar ese aviso;
> en la siguiente ya conecta.

## 5. Correr la app

```powershell
python seed.py                    # crea biblioteca.db con 3 autores y 6 libros
uvicorn app.main:app --reload     # inicia el servidor
```

- Documentación interactiva (Swagger): <http://localhost:8000/docs>
- Ahí aparecen los ejemplos definidos con `json_schema_extra`.

## 6. Pruebas

```powershell
pytest -v
```

Las pruebas usan una base de datos separada (`test_biblioteca.db`), **fakeredis**
en lugar de Redis real y una carpeta temporal para las imágenes, así que no
necesitan Redis ni tocan tus datos. Son 15 pruebas: CRUD, 404, 409, 422, importación
con JSON Schema, subida de imágenes y estadísticas con caché.

## 7. Ejemplos con curl

> Los ejemplos están pensados para **Git Bash** (viene con Git para Windows).
> En PowerShell escribe `curl.exe` en vez de `curl`, o usa directamente `/docs`.

### Autores

```bash
# Listar (con paginación)
curl "http://localhost:8000/autores?offset=0&limit=10"

# Detalle (incluye sus libros)
curl http://localhost:8000/autores/1

# Crear
curl -X POST http://localhost:8000/autores \
  -H "Content-Type: application/json" \
  -d '{"nombre": "Juan Rulfo", "nacionalidad": "Mexicana"}'

# Editar solo un campo
curl -X PATCH http://localhost:8000/autores/4 \
  -H "Content-Type: application/json" \
  -d '{"nacionalidad": "Mexicano"}'

# Borrar (si tiene libros responde 409)
curl -X DELETE http://localhost:8000/autores/1     # 409: tiene libros
curl -X DELETE http://localhost:8000/autores/4     # 204: borrado

# Subir foto (solo jpg/png/webp, máx. 2 MB)
curl -X POST http://localhost:8000/autores/1/foto -F "archivo=@foto.jpg"
```

### Libros

```bash
# Listar con filtros opcionales
curl "http://localhost:8000/libros?genero=cuento"
curl "http://localhost:8000/libros?autor_id=1"

# Detalle
curl http://localhost:8000/libros/1

# Crear (si autor_id no existe → 404 "Autor no encontrado")
curl -X POST http://localhost:8000/libros \
  -H "Content-Type: application/json" \
  -d '{"titulo": "El Aleph", "genero": "cuento", "anio_publicacion": 1949, "paginas": 146, "autor_id": 2}'

# Editar
curl -X PATCH http://localhost:8000/libros/1 \
  -H "Content-Type: application/json" \
  -d '{"paginas": 480}'

# Borrar
curl -X DELETE http://localhost:8000/libros/1

# Subir portada
curl -X POST http://localhost:8000/libros/2/portada -F "archivo=@portada.png"
# La respuesta trae "portada_url": "/uploads/<uuid>.png"; ábrela en:
# http://localhost:8000/uploads/<uuid>.png
```

### Importar libros validando con JSON Schema

El body se valida con la librería `jsonschema` contra `schemas/libro_importar.schema.json`.

```bash
# Válido → 201, crea los libros
curl -X POST http://localhost:8000/libros/importar \
  -H "Content-Type: application/json" \
  -d '[{"titulo": "Tala", "genero": "poesia", "anio_publicacion": 1938, "paginas": 180, "autor_id": 3},
       {"titulo": "Lagar", "genero": "poesia", "anio_publicacion": 1954, "paginas": 200, "autor_id": 3}]'

# Inválido → 422 con el mensaje del error
curl -X POST http://localhost:8000/libros/importar \
  -H "Content-Type: application/json" \
  -d '[{"titulo": "X", "genero": "comic", "anio_publicacion": 2000, "paginas": 10, "autor_id": 1}]'
# {"detail":"JSON inválido en 0/genero: 'comic' is not one of ['novela', ...]"}
```

### JSON Schema generado por Pydantic

```bash
curl http://localhost:8000/esquemas/libro
```

### Estadísticas (caché en Redis)

```bash
curl http://localhost:8000/estadisticas    # 1ª vez:  "desde_cache": false
curl http://localhost:8000/estadisticas    # 2ª vez:  "desde_cache": true
```

La respuesta se guarda 60 segundos en la clave `biblioteca:estadisticas`. Al crear,
editar o borrar un autor o libro se borra esa clave, por lo que la siguiente llamada
vuelve a salir `false`. Puedes verla desde WSL:

```bash
redis-cli get biblioteca:estadisticas
redis-cli ttl biblioteca:estadisticas      # segundos que le quedan
```

Ejemplo de respuesta:

```json
{
  "total_autores": 3,
  "total_libros": 6,
  "promedio_paginas": 259.67,
  "libros_por_genero": {"cuento": 2, "novela": 3, "poesia": 1},
  "top_autores": [
    {"nombre": "Gabriel García Márquez", "libros": 3},
    {"nombre": "Jorge Luis Borges", "libros": 2},
    {"nombre": "Gabriela Mistral", "libros": 1}
  ],
  "desde_cache": false
}
```

## 8. Errores HTTP

| Código | Cuándo | Ejemplo de mensaje |
|---|---|---|
| 400 | Archivo que no es jpg/png/webp o mayor a 2 MB | `Tipo de archivo no permitido. Usa jpg, png o webp.` |
| 404 | Autor o libro inexistente | `Autor no encontrado` |
| 409 | Borrar un autor que tiene libros | `No se puede borrar el autor porque tiene 3 libro(s)...` |
| 422 | Datos que no cumplen las restricciones | `Datos inválidos` + lista de `errores` por campo |

## 9. Requisitos de la actividad y dónde se cumplen

| # | Requisito | Dónde se cumple |
|---|---|---|
| 1 | CRUD de 2 entidades relacionadas (GET lista/detalle, POST, PATCH, DELETE) | `app/routers/autores.py`, `app/routers/libros.py`; relación en `app/models.py` (`Relationship`, `autor_id` FK) |
| 2 | Base de datos real SQLite con SQLModel | `app/database.py` (`create_engine`, `biblioteca.db`), `app/models.py` (`table=True`) |
| 3a | Modelos Pydantic y restricciones de campos | `app/models.py`: `Field(min_length, max_length, ge, le)`, `Enum Genero`, modelos Create/Update/Read, ejemplos con `json_schema_extra` |
| 3b | Manejo de errores HTTP | `HTTPException` 400/404/409/422 en routers y `app/imagenes.py`; handler 422 en `app/main.py` |
| 3c | Ejemplo con JSON Schema | `schemas/libro_importar.schema.json` + `POST /libros/importar` (librería `jsonschema`) en `app/routers/libros.py`; `GET /esquemas/libro` (`model_json_schema()`) en `app/main.py` |
| 4 | Redis para cachear endpoint pesado | `app/cache.py` + `app/routers/estadisticas.py` (TTL 60 s, `desde_cache`, invalidación en cada POST/PATCH/DELETE, funciona sin Redis) |
| 5 | Subir imágenes y servirlas como estáticos | `app/imagenes.py`, `POST /autores/{id}/foto`, `POST /libros/{id}/portada`; `StaticFiles` en `/uploads` en `app/main.py` |
| 6 | README y pruebas | Este `README.md` y `tests/test_api.py` (15 pruebas con pytest + TestClient + fakeredis) |
