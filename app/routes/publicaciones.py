from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user
from flask_wtf import FlaskForm
from flask_wtf.file import FileAllowed, FileField, FileRequired
from wtforms import StringField, SubmitField
from wtforms.validators import DataRequired, Length

from app.extensions import db
from app.models.publicacion import Publicacion
from app.routes.comunes import proteger_panel
from app.services.imagenes import ErrorImagen, ruta_imagen
from app.services.publicaciones import (
    actualizar_publicacion,
    cambiar_estado,
    crear_publicacion,
    eliminar_publicacion,
    listar_todas,
)

bp = Blueprint("publicaciones", __name__, url_prefix="/admin/publicaciones")
proteger_panel(bp)

EXTENSIONES = ["jpg", "jpeg", "png", "webp"]
MENSAJE_EXTENSION = "Solo se permiten imágenes JPG, PNG o WebP."


@bp.before_request
def solo_administrador():
    """Las publicaciones del sitio público las gestiona solo el administrador."""
    if current_user.is_authenticated and not current_user.es_administrador:
        abort(403)


def _limpiar(valor):
    return valor.strip() if isinstance(valor, str) else valor


class PublicacionForm(FlaskForm):
    titulo = StringField(
        "Título",
        filters=[_limpiar],
        validators=[
            DataRequired("El título es obligatorio."),
            Length(max=150, message="Máximo 150 caracteres."),
        ],
    )
    imagen = FileField(
        "Imagen", validators=[FileAllowed(EXTENSIONES, MENSAJE_EXTENSION)]
    )
    borrador = SubmitField("Guardar como borrador")
    publicar = SubmitField("Guardar y publicar")


class NuevaPublicacionForm(PublicacionForm):
    imagen = FileField(
        "Imagen",
        validators=[
            FileRequired("Selecciona una imagen."),
            FileAllowed(EXTENSIONES, MENSAJE_EXTENSION),
        ],
    )


def _estado(form):
    return "publicada" if form.publicar.data else "borrador"


@bp.route("/")
def listar():
    return render_template(
        "admin/publicaciones/lista.html", publicaciones=listar_todas()
    )


@bp.route("/nueva", methods=["GET", "POST"])
def nueva():
    form = NuevaPublicacionForm()
    if form.validate_on_submit():
        try:
            crear_publicacion(
                form.titulo.data, form.imagen.data, _estado(form), current_user.id
            )
        except ErrorImagen as error:
            form.imagen.errors.append(str(error))
        else:
            flash("Publicación guardada.", "success")
            return redirect(url_for("publicaciones.listar"))
    return render_template(
        "admin/publicaciones/formulario.html", form=form, publicacion=None
    )


@bp.route("/<int:id_publicacion>/editar", methods=["GET", "POST"])
def editar(id_publicacion):
    publicacion = db.get_or_404(Publicacion, id_publicacion)
    form = PublicacionForm()
    if request.method == "GET":
        form.titulo.data = publicacion.titulo
    if form.validate_on_submit():
        try:
            actualizar_publicacion(
                publicacion, form.titulo.data, form.imagen.data, _estado(form)
            )
        except ErrorImagen as error:
            form.imagen.errors.append(str(error))
        else:
            flash("Publicación actualizada.", "success")
            return redirect(url_for("publicaciones.listar"))
    return render_template(
        "admin/publicaciones/formulario.html", form=form, publicacion=publicacion
    )


@bp.route("/<int:id_publicacion>/estado", methods=["POST"])
def estado(id_publicacion):
    publicacion = db.get_or_404(Publicacion, id_publicacion)
    nuevo = cambiar_estado(publicacion)
    flash(
        "Publicación publicada." if nuevo == "publicada" else "Publicación en borrador.",
        "success",
    )
    return redirect(url_for("publicaciones.listar"))


@bp.route("/<int:id_publicacion>/eliminar", methods=["POST"])
def eliminar(id_publicacion):
    publicacion = db.get_or_404(Publicacion, id_publicacion)
    eliminar_publicacion(publicacion)
    flash("Publicación eliminada.", "success")
    return redirect(url_for("publicaciones.listar"))


@bp.route("/<int:id_publicacion>/imagen")
def imagen(id_publicacion):
    """Vista previa para el administrador, incluso de borradores."""
    publicacion = db.get_or_404(Publicacion, id_publicacion)
    ruta = ruta_imagen(publicacion.imagen)
    if not ruta:
        abort(404)
    return send_file(ruta, mimetype="image/webp", max_age=0)