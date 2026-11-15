from flask import Blueprint, flash, redirect, render_template, request, url_for
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.forms.estudiantes import EstudianteForm
from app.models import Acudiente, Estudiante
from app.routes.comunes import proteger_panel
from app.services.acudientes import buscar_acudientes
from app.services.estudiantes import buscar_estudiantes
from app.services.permisos import rol_requerido

bp = Blueprint("estudiantes", __name__, url_prefix="/admin/estudiantes")
proteger_panel(bp)


def _aplicar_formulario(estudiante, form):
    estudiante.tipo_documento = form.tipo_documento.data
    estudiante.numero_documento = form.numero_documento.data
    estudiante.nombres = form.nombres.data
    estudiante.apellidos = form.apellidos.data
    estudiante.fecha_nacimiento = form.fecha_nacimiento.data

def _despues():
    """Continuación del flujo: solo se acepta volver a la matrícula."""
    return "matricula" if request.args.get("despues") == "matricula" else None

@bp.route("/")
def listar():
    texto = request.args.get("q", "").strip()
    pagina = request.args.get("page", 1, type=int)
    resultado = buscar_estudiantes(texto, pagina)
    return render_template("admin/estudiantes/lista.html", resultado=resultado, texto=texto)


@bp.route("/seleccionar-acudiente")
def seleccionar_acudiente():
    """Paso 1 de un estudiante nuevo: buscar o elegir a su acudiente."""
    texto = request.args.get("q", "").strip()
    pagina = request.args.get("page", 1, type=int)
    resultado = buscar_acudientes(texto, pagina)
    return render_template(
        "admin/estudiantes/seleccionar_acudiente.html",
        despues=_despues(),
        resultado=resultado,
        texto=texto,
        estudiante=None,
    )


@bp.route("/nuevo", methods=["GET", "POST"])
def nuevo():
    id_acudiente = request.args.get("acudiente", type=int)
    acudiente = db.session.get(Acudiente, id_acudiente) if id_acudiente else None
    if acudiente is None:
        flash("Primero seleccione o registre al acudiente del estudiante.", "info")
        return redirect(url_for("estudiantes.seleccionar_acudiente"))

    form = EstudianteForm()
    despues = _despues()
    if form.validate_on_submit():
        estudiante = Estudiante(id_acudiente=acudiente.id)
        _aplicar_formulario(estudiante, form)
        db.session.add(estudiante)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Ya existe un estudiante con ese documento.", "danger")
        else:
            flash("Estudiante registrado correctamente.", "success")
            if despues == "matricula":
                return redirect(url_for("matriculas.nueva_para", id_estudiante=estudiante.id))
            return redirect(url_for("estudiantes.detalle", id_estudiante=estudiante.id))
    return render_template(
        "admin/estudiantes/formulario.html",
        form=form,
        titulo="Nuevo estudiante",
        acudiente=acudiente,
        cambiar=url_for("estudiantes.seleccionar_acudiente", despues=despues),
        cancelar=url_for("estudiantes.listar"),
    )


@bp.route("/<int:id_estudiante>")
def detalle(id_estudiante):
    estudiante = db.get_or_404(Estudiante, id_estudiante)
    return render_template("admin/estudiantes/detalle.html", estudiante=estudiante)


@bp.route("/<int:id_estudiante>/editar", methods=["GET", "POST"])
def editar(id_estudiante):
    estudiante = db.get_or_404(Estudiante, id_estudiante)
    form = EstudianteForm(obj=estudiante, estudiante_id=estudiante.id)
    if form.validate_on_submit():
        _aplicar_formulario(estudiante, form)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash("Ya existe un estudiante con ese documento.", "danger")
        else:
            flash("Datos del estudiante actualizados.", "success")
            return redirect(url_for("estudiantes.detalle", id_estudiante=id_estudiante))
    return render_template(
        "admin/estudiantes/formulario.html",
        form=form,
        titulo="Editar estudiante",
        acudiente=estudiante.acudiente,
        cambiar=None,
        cancelar=url_for("estudiantes.detalle", id_estudiante=id_estudiante),
    )


@bp.route("/<int:id_estudiante>/cambiar-acudiente")
def cambiar_acudiente(id_estudiante):
    estudiante = db.get_or_404(Estudiante, id_estudiante)
    texto = request.args.get("q", "").strip()
    pagina = request.args.get("page", 1, type=int)
    resultado = buscar_acudientes(texto, pagina)
    return render_template(
        "admin/estudiantes/seleccionar_acudiente.html",
        resultado=resultado,
        texto=texto,
        estudiante=estudiante,
    )


@bp.route("/<int:id_estudiante>/cambiar-acudiente/<int:id_acudiente>", methods=["POST"])
def asignar_acudiente(id_estudiante, id_acudiente):
    """Reemplaza al acudiente vigente. No elimina al anterior ni toca las matrículas."""
    estudiante = db.get_or_404(Estudiante, id_estudiante)
    acudiente = db.get_or_404(Acudiente, id_acudiente)
    if estudiante.id_acudiente == acudiente.id:
        flash("Ese ya es el acudiente actual del estudiante.", "info")
    else:
        estudiante.id_acudiente = acudiente.id
        db.session.commit()
        flash(f"Acudiente cambiado a {acudiente.nombre_completo}.", "success")
    return redirect(url_for("estudiantes.detalle", id_estudiante=id_estudiante))


@bp.route("/<int:id_estudiante>/eliminar", methods=["POST"])
@rol_requerido("administrador")
def eliminar(id_estudiante):
    estudiante = db.get_or_404(Estudiante, id_estudiante)
    if estudiante.matriculas:
        flash("No se puede eliminar: el estudiante tiene matrículas registradas.", "danger")
        return redirect(url_for("estudiantes.detalle", id_estudiante=id_estudiante))
    db.session.delete(estudiante)
    db.session.commit()
    flash("Estudiante eliminado.", "success")
    return redirect(url_for("estudiantes.listar"))