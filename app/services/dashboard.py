from sqlalchemy import case, func, select
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models import Estudiante, Matricula, Nivel

RECIENTES = 8


def resumen(anio):
    """Indicadores del panel para un año lectivo, calculados con los registros existentes."""
    total, pagadas = db.session.execute(
        select(
            func.count(Matricula.id),
            func.coalesce(func.sum(case((Matricula.estado_pago == "pagado", 1), else_=0)), 0),
        ).where(Matricula.anio == anio)
    ).one()
    total, pagadas = int(total), int(pagadas)

    estudiantes = db.session.scalar(select(func.count(Estudiante.id))) or 0

    # Todos los niveles activos, también los que no tienen matrículas (cantidad 0).
    por_nivel = [
        (nombre, int(cantidad))
        for nombre, cantidad in db.session.execute(
            select(Nivel.nombre, func.count(Matricula.id))
            .select_from(Nivel)
            .outerjoin(Matricula, (Matricula.id_nivel == Nivel.id) & (Matricula.anio == anio))
            .where(Nivel.activo.is_(True))
            .group_by(Nivel.id, Nivel.nombre, Nivel.orden)
            .order_by(Nivel.orden)
        ).all()
    ]

    recientes = db.session.scalars(
        select(Matricula)
        .where(Matricula.anio == anio)
        .options(joinedload(Matricula.estudiante), joinedload(Matricula.nivel))
        .order_by(Matricula.id.desc())
        .limit(RECIENTES)
    ).all()

    return {
        "total": total,
        "pagadas": pagadas,
        "pendientes": total - pagadas,
        "estudiantes": int(estudiantes),
        "por_nivel": por_nivel,
        "maximo_nivel": max((cantidad for _, cantidad in por_nivel), default=0),
        "recientes": recientes,
    }