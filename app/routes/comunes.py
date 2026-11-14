from flask_login import login_required


def proteger_panel(bp):
    """Exige sesión en todas las rutas del Blueprint y evita guardar páginas en caché."""

    @bp.before_request
    @login_required
    def exigir_sesion():
        pass

    @bp.after_request
    def sin_cache(respuesta):
        respuesta.headers["Cache-Control"] = "no-store"
        return respuesta