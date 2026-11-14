from sqlalchemy import func, or_, select

from app.extensions import db
from app.models import Acudiente
from app.services.normalizacion import compactar_documento, normalizar_documento


def documento_existente(tipo, numero, excluir_id=None):
    """Indica si ya hay un acudiente con ese documento, aunque esté escrito con
    otro formato (por ejemplo, 8123456 frente a 8-123-456)."""
    consulta = select(Acudiente.id).where(
        Acudiente.tipo_documento == tipo,
        func.replace(Acudiente.numero_documento, "-", "") == compactar_documento(numero),
    )
    if excluir_id is not None:
        consulta = consulta.where(Acudiente.id != excluir_id)
    return db.session.scalar(consulta.limit(1)) is not None


def buscar_acudientes(texto, pagina, por_pagina=15):
    """Cada palabra debe aparecer en el nombre, el apellido o el documento."""
    consulta = select(Acudiente)
    for palabra in (texto or "").split():
        compacta = compactar_documento(normalizar_documento(palabra))
        condiciones = [
            Acudiente.nombres.contains(palabra, autoescape=True),
            Acudiente.apellidos.contains(palabra, autoescape=True),
            Acudiente.numero_documento.contains(palabra, autoescape=True),
        ]
        if compacta:
            condiciones.append(
                func.replace(Acudiente.numero_documento, "-", "").contains(
                    compacta, autoescape=True
                )
            )
        consulta = consulta.where(or_(*condiciones))
    consulta = consulta.order_by(Acudiente.apellidos, Acudiente.nombres)
    return db.paginate(consulta, page=pagina, per_page=por_pagina, error_out=False)