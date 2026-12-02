"""Función compartida para guardar imágenes subidas en la carpeta uploads/."""
import os
import uuid
from pathlib import Path

from fastapi import HTTPException, UploadFile

# Carpeta donde se guardan las imágenes (configurable; las pruebas usan otra).
UPLOADS_DIR = Path(os.getenv("UPLOADS_DIR", "uploads"))
UPLOADS_DIR.mkdir(parents=True, exist_ok=True)

TIPOS_PERMITIDOS = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp"}
EXTENSIONES_PERMITIDAS = {".jpg", ".jpeg", ".png", ".webp"}
TAMANIO_MAXIMO = 2 * 1024 * 1024  # 2 MB


async def guardar_imagen(archivo: UploadFile) -> str:
    """Valida y guarda la imagen. Devuelve la URL pública, p. ej. /uploads/abc.png."""
    extension = Path(archivo.filename or "").suffix.lower()
    if archivo.content_type not in TIPOS_PERMITIDOS or extension not in EXTENSIONES_PERMITIDAS:
        raise HTTPException(400, "Tipo de archivo no permitido. Usa jpg, png o webp.")

    contenido = await archivo.read()
    if len(contenido) > TAMANIO_MAXIMO:
        raise HTTPException(400, "La imagen supera el tamaño máximo de 2 MB.")
    if not contenido:
        raise HTTPException(400, "El archivo está vacío.")

    # Nombre único para no sobrescribir archivos con el mismo nombre.
    nombre = uuid.uuid4().hex + TIPOS_PERMITIDOS[archivo.content_type]
    (UPLOADS_DIR / nombre).write_bytes(contenido)
    return f"/uploads/{nombre}"
