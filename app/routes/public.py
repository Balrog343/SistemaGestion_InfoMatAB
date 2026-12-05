from flask import Blueprint, abort, render_template, send_file

from app.services.imagenes import ruta_imagen
from app.services.institucional import listar_informacion
from app.services.publicaciones import (
    listar_publicadas,
    obtener_publicada_por_imagen,
)

bp = Blueprint("public", __name__)


@bp.route("/")
def inicio():
    info = {seccion.clave: seccion for seccion in listar_informacion()}
    return render_template(
        "public/inicio.html", info=info, publicaciones=listar_publicadas()
    )


@bp.route("/publicaciones/imagen/<nombre>")
def imagen_publicacion(nombre):
    """Solo se sirven imágenes de publicaciones ya publicadas."""
    ruta = ruta_imagen(nombre) if obtener_publicada_por_imagen(nombre) else None
    if not ruta:
        abort(404)
    return send_file(ruta, mimetype="image/webp", max_age=3600)