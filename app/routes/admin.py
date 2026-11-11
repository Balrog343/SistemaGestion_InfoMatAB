from flask import Blueprint, render_template
from flask_login import login_required

from app.services.permisos import rol_requerido

bp = Blueprint("admin", __name__, url_prefix="/admin")


@bp.before_request
@login_required
def exigir_sesion():
    """Protege todas las rutas del panel privado: sin sesión, no se entra."""


@bp.after_request
def sin_cache(respuesta):
    """Evita que el navegador guarde páginas privadas."""
    respuesta.headers["Cache-Control"] = "no-store"
    return respuesta


@bp.route("/")
def dashboard():
    return render_template("admin/dashboard.html")


@bp.route("/reportes")
@rol_requerido("administrador")
def reportes():
    # Ruta provisional para probar los permisos por rol.
    return render_template("admin/reportes.html")