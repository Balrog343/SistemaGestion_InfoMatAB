from functools import wraps

from flask import abort, current_app
from flask_login import current_user


def rol_requerido(*roles):
    """Permite el acceso solo a los roles indicados."""

    def decorador(vista):
        @wraps(vista)
        def envoltura(*args, **kwargs):
            if not current_user.is_authenticated:
                return current_app.login_manager.unauthorized()
            if current_user.rol not in roles:
                abort(403)
            return vista(*args, **kwargs)

        return envoltura

    return decorador