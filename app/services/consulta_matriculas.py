from datetime import date

from sqlalchemy import func, or_, select
from sqlalchemy.orm import contains_eager

from app.extensions import db
from app.models import Estudiante, Matricula, Nivel
from app.services.normalizacion import compactar_documento, normalizar_documento

ESTADOS = ("pagado", "pendiente")

# Columnas por las que se puede ordenar la lista.
ORDENES = {
    "anio": (Matricula.anio,),
    "estudiante": (Estudiante.apellidos, Estudiante.nombres),
    "nivel": (Nivel.orden,),
    "pago": (Matricula.estado_pago,),
    "fecha": (Matricula.fecha_matricula,),
}


def _normalizar_recibo(texto):
    return "".join((texto or "").split()).upper()


def construir_consulta(filtros, orden="anio", direccion="desc"):
    """Consulta de matrículas con filtros y orden. También servirá para los reportes.

    Filtros admitidos (todos opcionales): q, anio, id_nivel, estado_pago, recibo.
    """
    consulta = (
        select(Matricula)
        .join(Matricula.estudiante)
        .join(Matricula.nivel)
        .options(contains_eager(Matricula.estudiante), contains_eager(Matricula.nivel))
    )

    # Cada palabra debe aparecer en el nombre, el apellido o el documento del estudiante.
    for palabra in (filtros.get("q") or "").split():
        compacta = compactar_documento(normalizar_documento(palabra))
        condiciones = [
            Estudiante.nombres.contains(palabra, autoescape=True),
            Estudiante.apellidos.contains(palabra, autoescape=True),
            Estudiante.numero_documento.contains(palabra, autoescape=True),
        ]
        if compacta:
            condiciones.append(
                func.replace(Estudiante.numero_documento, "-", "").contains(
                    compacta, autoescape=True
                )
            )
        consulta = consulta.where(or_(*condiciones))

    if filtros.get("anio"):
        consulta = consulta.where(Matricula.anio == filtros["anio"])
    if filtros.get("id_nivel"):
        consulta = consulta.where(Matricula.id_nivel == filtros["id_nivel"])
    if filtros.get("estado_pago") in ESTADOS:
        consulta = consulta.where(Matricula.estado_pago == filtros["estado_pago"])
    recibo = _normalizar_recibo(filtros.get("recibo"))
    if recibo:
        consulta = consulta.where(Matricula.numero_recibo.contains(recibo, autoescape=True))

    columnas = ORDENES.get(orden, ORDENES["anio"])
    columnas = [c.asc() if direccion == "asc" else c.desc() for c in columnas]
    return consulta.order_by(*columnas, Estudiante.apellidos, Estudiante.nombres, Matricula.id)


def buscar_matriculas(filtros, orden="anio", direccion="desc", pagina=1, por_pagina=15):
    return db.paginate(
        construir_consulta(filtros, orden, direccion),
        page=pagina,
        per_page=por_pagina,
        error_out=False,
    )


def anios_disponibles():
    """Años con matrículas registradas, más el año actual."""
    anios = set(db.session.scalars(select(Matricula.anio).distinct()).all())
    anios.add(date.today().year)
    return sorted(anios, reverse=True)