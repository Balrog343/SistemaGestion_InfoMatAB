from datetime import date

from sqlalchemy import select

from app.extensions import db
from app.models import Matricula, Nivel


def anio_sugerido(hoy=None):
    """De octubre a diciembre se matricula para el año siguiente."""
    hoy = hoy or date.today()
    return hoy.year + 1 if hoy.month >= 10 else hoy.year


def ultima_matricula(id_estudiante):
    """Matrícula más reciente del estudiante, o None si no tiene."""
    return db.session.scalar(
        select(Matricula)
        .where(Matricula.id_estudiante == id_estudiante)
        .order_by(Matricula.anio.desc())
        .limit(1)
    )


def nivel_sugerido(id_estudiante):
    """Id del nivel siguiente al último cursado. None si no hay historial o ya
    cursó el último nivel. Quien repite grado elige el mismo nivel a mano."""
    ultima = ultima_matricula(id_estudiante)
    if ultima is None:
        return None
    siguiente = db.session.scalar(
        select(Nivel)
        .where(Nivel.activo.is_(True), Nivel.orden > ultima.nivel.orden)
        .order_by(Nivel.orden)
        .limit(1)
    )
    return siguiente.id if siguiente else None