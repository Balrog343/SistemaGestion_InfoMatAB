from datetime import datetime, timedelta

from sqlalchemy import select

from app.extensions import db
from app.models import Usuario

MAX_INTENTOS = 5
MINUTOS_BLOQUEO = 15


def autenticar(nombre_usuario, clave):
    """Devuelve (usuario, error). El error es None si el acceso es válido."""
    usuario = db.session.scalar(
        select(Usuario).where(Usuario.nombre_usuario == nombre_usuario.strip().lower())
    )
    if usuario is None or not usuario.activo:
        return None, "Usuario o contraseña incorrectos."

    ahora = datetime.now()
    if usuario.bloqueado_hasta and usuario.bloqueado_hasta > ahora:
        restante = int((usuario.bloqueado_hasta - ahora).total_seconds() // 60) + 1
        return None, f"Demasiados intentos fallidos. Intente de nuevo en {restante} minuto(s)."

    if not usuario.verificar_password(clave):
        usuario.intentos_fallidos += 1
        if usuario.intentos_fallidos >= MAX_INTENTOS:
            usuario.bloqueado_hasta = ahora + timedelta(minutes=MINUTOS_BLOQUEO)
            usuario.intentos_fallidos = 0
        db.session.commit()
        return None, "Usuario o contraseña incorrectos."

    usuario.intentos_fallidos = 0
    usuario.bloqueado_hasta = None
    usuario.ultimo_acceso = ahora
    db.session.commit()
    return usuario, None