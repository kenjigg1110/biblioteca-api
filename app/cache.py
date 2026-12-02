"""Caché con Redis.

Si Redis no está disponible, las funciones NO lanzan error: registran un aviso
y la app sigue funcionando sin caché.
"""
import json
import logging
import os

import redis

logger = logging.getLogger("biblioteca")

REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
CLAVE_ESTADISTICAS = "biblioteca:estadisticas"
TTL_SEGUNDOS = 60

# Timeouts cortos para no dejar colgada la petición si Redis está apagado.
# (Las pruebas reemplazan este cliente por uno de fakeredis.)
cliente = redis.Redis.from_url(
    REDIS_URL, decode_responses=True, socket_connect_timeout=1, socket_timeout=1
)


def obtener(clave: str) -> dict | None:
    """Devuelve el valor guardado (como dict) o None si no existe o Redis falla."""
    try:
        valor = cliente.get(clave)
    except redis.RedisError as error:
        logger.warning("Redis no disponible, se calcula sin caché: %s", error)
        return None
    return json.loads(valor) if valor else None


def guardar(clave: str, datos: dict, ttl: int = TTL_SEGUNDOS) -> None:
    """Guarda un dict como JSON con un tiempo de expiración (en segundos)."""
    try:
        cliente.set(clave, json.dumps(datos), ex=ttl)
    except redis.RedisError as error:
        logger.warning("No se pudo guardar en Redis: %s", error)


def invalidar_estadisticas() -> None:
    """Borra las estadísticas cacheadas (se llama al crear/editar/borrar datos)."""
    try:
        cliente.delete(CLAVE_ESTADISTICAS)
    except redis.RedisError as error:
        logger.warning("No se pudo invalidar la caché: %s", error)
