from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.extensions import db
from app.forms.matriculas import MatriculaForm
from app.models import Estudiante, Matricula, Nivel
from app.routes.comunes import proteger_panel
from app.services.estudiantes import buscar_estudiantes
from app.services.matriculas import ultima_matricula
from app.services.permisos import rol_requerido
from app.services.consulta_matriculas import (
    ESTADOS,
    ORDENES,
    anios_disponibles,
    buscar_matriculas,
)

bp = Blueprint("matriculas", __name__, url_prefix="/admin/matriculas")
proteger_panel(bp)

MENSAJE_CONFLICTO = (
    "No se pudo guardar: ya existe una matrícula de ese estudiante en ese año, "
    "o el número de recibo ya está registrado."
)


def _aplicar_formulario(matricula, form):
    matricula.anio = int(form.anio.data)
    matricula.id_nivel = int(form.id_nivel.data)
    matricula.fecha_matricula = form.fecha_matricula.data
    matricula.observaciones = form.observaciones.data or None
    if form.estado_pago.data == "pagado":
        matricula.estado_pago = "pagado"
        matricula.fecha_pago = form.fecha_pago.data
        matricula.numero_recibo = form.numero_recibo.data
    else:
        # Pendiente: no hay fecha ni recibo (se borran si antes estaba pagada).
        matricula.estado_pago = "pendiente"
        matricula.fecha_pago = None
        matricula.numero_recibo = None


@bp.route("/")
def listar():
    filtros = {
        "q": request.args.get("q", "").strip(),
        "anio": request.args.get("anio", type=int),
        "id_nivel": request.args.get("nivel", type=int),
        "estado_pago": request.args.get("estado", ""),
        "recibo": request.args.get("recibo", "").strip(),
    }
    if filtros["estado_pago"] not in ESTADOS:
        filtros["estado_pago"] = ""

    orden = request.args.get("orden", "")
    direccion = request.args.get("direccion", "")
    if orden not in ORDENES:
        orden, direccion = "anio", "desc"
    elif direccion not in ("asc", "desc"):
        direccion = "desc" if orden == "anio" else "asc"

    pagina = request.args.get("page", 1, type=int)
    resultado = buscar_matriculas(filtros, orden, direccion, pagina)

    # Parámetros que se conservan al ordenar, paginar o volver a filtrar.
    activos = {
        "q": filtros["q"],
        "anio": filtros["anio"],
        "nivel": filtros["id_nivel"],
        "estado": filtros["estado_pago"],
        "recibo": filtros["recibo"],
    }
    activos = {clave: valor for clave, valor in activos.items() if valor not in (None, "")}

    enlaces_orden = {}
    for columna in ORDENES:
        nuevo = "desc" if (orden == columna and direccion == "asc") else "asc"
        enlaces_orden[columna] = {
            "url": url_for("matriculas.listar", **activos, orden=columna, direccion=nuevo),
            "flecha": ("▲" if direccion == "asc" else "▼") if orden == columna else "",
        }

    niveles = db.session.scalars(
        select(Nivel).where(Nivel.activo.is_(True)).order_by(Nivel.orden)
    ).all()
    return render_template(
        "admin/matriculas/lista.html",
        resultado=resultado,
        filtros=filtros,
        parametros={**activos, "orden": orden, "direccion": direccion},
        enlaces_orden=enlaces_orden,
        niveles=niveles,
        anios=anios_disponibles(),
        hay_filtros=bool(activos),
    )


@bp.route("/nueva")
def buscar_estudiante():
    """Paso 1: buscar al estudiante por su cédula (o por nombre)."""
    texto = request.args.get("q", "").strip()
    pagina = request.args.get("page", 1, type=int)
    resultado = buscar_estudiantes(texto, pagina) if texto else None
    return render_template(
        "admin/matriculas/buscar_estudiante.html", resultado=resultado, texto=texto
    )


@bp.route("/nueva/<int:id_estudiante>", methods=["GET", "POST"])
def nueva_para(id_estudiante):
    """Paso 2: datos de la matrícula del estudiante elegido."""
    estudiante = db.get_or_404(Estudiante, id_estudiante)
    form = MatriculaForm(estudiante=estudiante)
    if form.validate_on_submit():
        matricula = Matricula(id_estudiante=estudiante.id, id_usuario=current_user.id)
        _aplicar_formulario(matricula, form)
        db.session.add(matricula)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash(MENSAJE_CONFLICTO, "danger")
        else:
            flash("Matrícula registrada correctamente.", "success")
            return redirect(url_for("matriculas.detalle", id_matricula=matricula.id))
    return render_template(
        "admin/matriculas/formulario.html",
        form=form,
        titulo="Nueva matrícula",
        estudiante=estudiante,
        ultima=ultima_matricula(estudiante.id),
        cancelar=url_for("matriculas.buscar_estudiante"),
    )


@bp.route("/<int:id_matricula>")
def detalle(id_matricula):
    matricula = db.get_or_404(Matricula, id_matricula)
    return render_template("admin/matriculas/detalle.html", matricula=matricula)


@bp.route("/<int:id_matricula>/editar", methods=["GET", "POST"])
def editar(id_matricula):
    """Corrige año, nivel, fecha, pago, recibo y observaciones. El estudiante no cambia."""
    matricula = db.get_or_404(Matricula, id_matricula)
    form = MatriculaForm(
        obj=matricula,
        estudiante=matricula.estudiante,
        matricula_id=matricula.id,
        anio_actual=matricula.anio,
    )
    if form.validate_on_submit():
        _aplicar_formulario(matricula, form)
        try:
            db.session.commit()
        except IntegrityError:
            db.session.rollback()
            flash(MENSAJE_CONFLICTO, "danger")
        else:
            flash("Matrícula actualizada.", "success")
            return redirect(url_for("matriculas.detalle", id_matricula=id_matricula))
    return render_template(
        "admin/matriculas/formulario.html",
        form=form,
        titulo="Editar matrícula",
        estudiante=matricula.estudiante,
        ultima=None,
        cancelar=url_for("matriculas.detalle", id_matricula=id_matricula),
    )


@bp.route("/<int:id_matricula>/eliminar", methods=["POST"])
@rol_requerido("administrador")
def eliminar(id_matricula):
    matricula = db.get_or_404(Matricula, id_matricula)
    db.session.delete(matricula)
    db.session.commit()
    flash("Matrícula eliminada.", "success")
    return redirect(url_for("matriculas.listar"))