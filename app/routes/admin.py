from datetime import date

from flask import Blueprint, render_template, request

from app.routes.comunes import proteger_panel
from app.services.consulta_matriculas import anios_disponibles
from app.services.dashboard import resumen
from app.services.permisos import rol_requerido

bp = Blueprint("admin", __name__, url_prefix="/admin")
proteger_panel(bp)


@bp.route("/")
def dashboard():
    anios = anios_disponibles()
    anio = request.args.get("anio", type=int)
    if anio not in anios:  # vacío, inválido o fuera de la lista: se usa el año actual
        anio = date.today().year
    return render_template("admin/dashboard.html", anio=anio, anios=anios, **resumen(anio))


@bp.route("/reportes")
@rol_requerido("administrador")
def reportes():
    # Ruta provisional para probar los permisos por rol.
    return render_template("admin/reportes.html")