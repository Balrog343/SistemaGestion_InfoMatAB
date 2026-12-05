from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user
from flask_wtf import FlaskForm
from wtforms import StringField, TextAreaField
from wtforms.validators import DataRequired, Length

from app.extensions import db
from app.models.informacion_institucional import InformacionInstitucional
from app.routes.comunes import proteger_panel
from app.services.institucional import actualizar_seccion, listar_informacion

bp = Blueprint("institucional", __name__, url_prefix="/admin/institucional")
proteger_panel(bp)


@bp.before_request
def solo_administrador():
    """La información pública del centro la gestiona solo el administrador."""
    if current_user.is_authenticated and not current_user.es_administrador:
        abort(403)


def _limpiar(valor):
    return valor.strip() if isinstance(valor, str) else valor


class SeccionForm(FlaskForm):
    titulo = StringField(
        "Título",
        filters=[_limpiar],
        validators=[
            DataRequired("El título es obligatorio."),
            Length(max=150, message="Máximo 150 caracteres."),
        ],
    )
    contenido = TextAreaField(
        "Contenido",
        filters=[_limpiar],
        validators=[
            DataRequired("El contenido es obligatorio."),
            Length(max=2000, message="Máximo 2000 caracteres."),
        ],
    )


@bp.route("/")
def listar():
    return render_template(
        "admin/institucional/lista.html", secciones=listar_informacion()
    )


@bp.route("/<int:id_seccion>/editar", methods=["GET", "POST"])
def editar(id_seccion):
    seccion = db.get_or_404(InformacionInstitucional, id_seccion)
    form = SeccionForm(obj=seccion)
    if form.validate_on_submit():
        actualizar_seccion(
            seccion, form.titulo.data, form.contenido.data, current_user.id
        )
        flash("Información actualizada.", "success")
        return redirect(url_for("institucional.listar"))
    return render_template(
        "admin/institucional/editar.html", form=form, seccion=seccion
    )