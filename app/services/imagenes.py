import os
import re
import uuid
from io import BytesIO

from flask import current_app
from PIL import Image, ImageOps, UnidentifiedImageError

TAMANO_MAXIMO = 5 * 1024 * 1024  # 5 MB
FORMATOS_PERMITIDOS = {"JPEG", "PNG", "WEBP"}
LADO_MAXIMO = 1600
PIXELES_MAXIMOS = 25_000_000
PATRON_NOMBRE = re.compile(r"^[0-9a-f]{32}\.webp$")


class ErrorImagen(ValueError):
    """La imagen subida no cumple las condiciones del sistema."""


def carpeta_imagenes():
    carpeta = current_app.config.get("CARPETA_IMAGENES") or os.path.join(
        current_app.instance_path, "publicaciones"
    )
    os.makedirs(carpeta, exist_ok=True)
    return carpeta


def _a_rgb(imagen):
    """Convierte a RGB; la transparencia se aplana sobre fondo blanco."""
    if imagen.mode in ("RGBA", "LA", "P"):
        imagen = imagen.convert("RGBA")
        fondo = Image.new("RGB", imagen.size, "white")
        fondo.paste(imagen, mask=imagen.getchannel("A"))
        return fondo
    return imagen.convert("RGB")


def guardar_imagen(archivo):
    """Valida, reduce y guarda la imagen. Devuelve el nombre del archivo."""
    datos = archivo.read(TAMANO_MAXIMO + 1)
    if not datos:
        raise ErrorImagen("Selecciona una imagen.")
    if len(datos) > TAMANO_MAXIMO:
        raise ErrorImagen("La imagen supera el máximo de 5 MB.")

    mensaje_invalida = "El archivo no es una imagen válida (JPG, PNG o WebP)."
    try:
        with Image.open(BytesIO(datos)) as original:
            if original.format not in FORMATOS_PERMITIDOS:
                raise ErrorImagen(mensaje_invalida)
            if original.width * original.height > PIXELES_MAXIMOS:
                raise ErrorImagen("Las dimensiones de la imagen son excesivas.")
            imagen = _a_rgb(ImageOps.exif_transpose(original))
            imagen.thumbnail((LADO_MAXIMO, LADO_MAXIMO))
            nombre = uuid.uuid4().hex + ".webp"
            imagen.save(
                os.path.join(carpeta_imagenes(), nombre), "WEBP", quality=85
            )
    except (UnidentifiedImageError, OSError, Image.DecompressionBombError):
        raise ErrorImagen(mensaje_invalida)
    return nombre


def ruta_imagen(nombre):
    """Ruta completa de una imagen guardada, o None si no existe o es inválida."""
    if not nombre or not PATRON_NOMBRE.match(nombre):
        return None
    ruta = os.path.join(carpeta_imagenes(), nombre)
    return ruta if os.path.isfile(ruta) else None


def eliminar_imagen(nombre):
    """Borra la imagen del disco. Ignora nombres inválidos o ya borrados."""
    ruta = ruta_imagen(nombre)
    if ruta:
        os.remove(ruta)