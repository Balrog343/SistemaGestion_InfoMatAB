from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.forms.acudientes import AcudienteForm
from app.models import Acudiente
from app.routes.comunes import proteger_panel
from app.services.acudientes import buscar_acudientes
from app.services.permisos import rol_requerido

bp = Blueprint("acudientes", __name__, url_prefix="/admin/acudientes")
proteger_panel(bp)


def _aplicar_formulario(acudiente, form):
    acudiente.tipo_documento = form.tipo_documento.data
    acudiente.numero_documento = form.numero_documento.data
    acudiente.nombres = form.nombres.data
    acudiente.apellidos = form.apellidos.data
    acudiente.fecha_nacimiento = form.fecha_nacimiento.data
    acudiente.telefono_principal = form.telefono_principal.data
    acudiente.telefono_secundario = form.telefono_secundario.data or None

def _destino_tras_crear(acudiente):
    """Si se vino desde el flujo de estudiantes, continúa allí."""
    siguiente = request.args.get("siguiente", "")
    despues = "matricula" if request.args.get("despues") == "matricula" else None
    if siguiente == "estudiante":
        return url_for("estudiantes.nuevo", acudiente=acudiente.id, despues=despues)
    if siguiente.startswith("cambiar-") and siguiente[8:].isdigit():
        return url_for(
            "estudiantes.cambiar_acudiente",
            id_estudiante=int(siguiente[8:]),
            q=acudiente.numero_documento,
        )
    return url_for("acudientes.detalle", id_acudiente=acudiente.id)

@bp.route("/")
def listar():
    texto = request.args.get("q", "").strip()
    pagina = request.args.get("page", 1, type=int)
    resultado = buscar_acudientes(texto, pagina)
    return render_template("admin/acudientes/lista.html", resultado=resultado, texto=texto)


@bp.route("/nuevo", methods=["GET", "POST"])
def nuevo():
    form = AcudienteForm()
    if form.validate_on_submit():
        acudiente = Acudiente()
        _aplicar_formulario(acudiente, form)
        db.session.add(acudiente)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Ya existe un acudiente con ese documento.", "danger")
        else:
            flash("Acudiente registrado correctamente.", "success")
            return redirect(_destino_tras_crear(acudiente))
    return render_template(
        "admin/acudientes/formulario.html",
        form=form,
        titulo="Nuevo acudiente",
        cancelar=url_for("acudientes.listar"),
    )


@bp.route("/<int:id_acudiente>")
def detalle(id_acudiente):
    acudiente = db.get_or_404(Acudiente, id_acudiente)
    return render_template("admin/acudientes/detalle.html", acudiente=acudiente)


@bp.route("/<int:id_acudiente>/editar", methods=["GET", "POST"])
def editar(id_acudiente):
    acudiente = db.get_or_404(Acudiente, id_acudiente)
    form = AcudienteForm(obj=acudiente, acudiente_id=acudiente.id)
    if form.validate_on_submit():
        _aplicar_formulario(acudiente, form)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Ya existe un acudiente con ese documento.", "danger")
        else:
            flash("Datos del acudiente actualizados.", "success")
            return redirect(url_for("acudientes.detalle", id_acudiente=id_acudiente))
    return render_template(
        "admin/acudientes/formulario.html",
        form=form,
        titulo="Editar acudiente",
        cancelar=url_for("acudientes.detalle", id_acudiente=id_acudiente),
    )


@bp.route("/<int:id_acudiente>/eliminar", methods=["POST"])
@rol_requerido("administrador")
def eliminar(id_acudiente):
    acudiente = db.get_or_404(Acudiente, id_acudiente)
    if acudiente.estudiantes:
        flash("No se puede eliminar: el acudiente tiene estudiantes asociados.", "danger")
        return redirect(url_for("acudientes.detalle", id_acudiente=id_acudiente))
    db.session.delete(acudiente)
    db.session.commit()
    flash("Acudiente eliminado.", "success")
    return redirect(url_for("acudientes.listar"))