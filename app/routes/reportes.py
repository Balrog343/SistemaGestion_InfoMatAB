from datetime import date, datetime

from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_login import current_user
from sqlalchemy import select

from app.extensions import db
from app.models import Nivel
from app.routes.comunes import proteger_panel
from app.services.consulta_matriculas import ESTADOS, anios_disponibles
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
    if clave not in CONSTRUCTORES:
        abort(404)
    try:
        reporte = construir_reporte(clave, _parametros())
    except ErrorReporte as error:
        flash(str(error), "danger")
        return redirect(url_for("reportes.indice"))
    return render_template("admin/reportes/ver.html", reporte=reporte, generado=datetime.now())