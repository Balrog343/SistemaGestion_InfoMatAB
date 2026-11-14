from flask import Blueprint, render_template

from app.routes.comunes import proteger_panel
from app.services.permisos import rol_requerido

bp = Blueprint("admin", __name__, url_prefix="/admin")
proteger_panel(bp)


@bp.route("/")
def dashboard():
    return render_template("admin/dashboard.html")


@bp.route("/reportes")
@rol_requerido("administrador")
def reportes():
    # Ruta provisional para probar los permisos por rol.
    return render_template("admin/reportes.html")