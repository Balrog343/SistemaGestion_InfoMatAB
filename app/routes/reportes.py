from datetime import date, datetime
from io import BytesIO

from flask import (
    Blueprint,
    abort,
    current_app,
    flash,
    redirect,
    render_template,
    request,
    send_file,
    url_for,
)
from flask_login import current_user
from sqlalchemy import select

from app.extensions import db
from app.models import Nivel
from app.routes.comunes import proteger_panel
from app.services.consulta_matriculas import ESTADOS, anios_disponibles
from app.services.exportar_pdf import generar_pdf
from app.services.reportes import CATALOGO, CONSTRUCTORES, ErrorReporte, construir_reporte

bp = Blueprint("reportes", __name__, url_prefix="/admin/reportes")
proteger_panel(bp)


@bp.before_request
def solo_administrador():
    """Los reportes reúnen datos de muchos estudiantes: solo los ve el administrador."""
    if current_user.is_authenticated and not current_user.es_administrador:
        abort(403)


def _parametros():
    estado = request.args.get("estado", "")
    return {
        "anio": request.args.get("anio", type=int),
        "id_nivel": request.args.get("nivel", type=int),
        "estado": estado if estado in ESTADOS else "",
        "documento": request.args.get("documento", "").strip(),
    }


def _consulta(parametros):
    """Criterios ya validados, con los nombres que usa la dirección de la página."""
    equivalencias = {
        "anio": parametros["anio"],
        "nivel": parametros["id_nivel"],
        "estado": parametros["estado"],
        "documento": parametros["documento"],
    }
    return {clave: valor for clave, valor in equivalencias.items() if valor}


def _generar(clave):
    if clave not in CONSTRUCTORES:
        abort(404)
    parametros = _parametros()
    return parametros, construir_reporte(clave, parametros)


@bp.route("")
def indice():
    niveles = db.session.scalars(
        select(Nivel).where(Nivel.activo.is_(True)).order_by(Nivel.orden)
    ).all()
    return render_template(
        "admin/reportes/indice.html",
        catalogo=CATALOGO,
        niveles=niveles,
        anios=anios_disponibles(),
        anio_defecto=date.today().year,
    )


@bp.route("/<clave>")
def ver(clave):
    try:
        parametros, reporte = _generar(clave)
    except ErrorReporte as error:
        flash(str(error), "danger")
        return redirect(url_for("reportes.indice"))
    return render_template(
        "admin/reportes/ver.html",
        reporte=reporte,
        generado=datetime.now(),
        enlace_pdf=url_for("reportes.pdf", clave=clave, **_consulta(parametros)),
    )


@bp.route("/<clave>/pdf")
def pdf(clave):
    try:
        _, reporte = _generar(clave)
    except ErrorReporte as error:
        flash(str(error), "danger")
        return redirect(url_for("reportes.indice"))
    generado = datetime.now()
    contenido = generar_pdf(reporte, current_app.config["INSTITUCION_NOMBRE"], generado)
    return send_file(
        BytesIO(contenido),
        mimetype="application/pdf",
        as_attachment=True,
        # El nombre no incluye datos personales (por ejemplo, la cédula del historial).
        download_name=f"{reporte.clave}_{generado:%Y-%m-%d}.pdf",
    )