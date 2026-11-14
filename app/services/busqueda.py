from sqlalchemy import func, or_, select

from app.extensions import db
from app.services.normalizacion import compactar_documento, normalizar_documento


def documento_existente_en(modelo, tipo, numero, excluir_id=None):
    """Indica si ya existe una persona con ese documento, aunque esté escrito con
    otro formato (por ejemplo, 8123456 frente a 8-123-456)."""
    consulta = select(modelo.id).where(
        modelo.tipo_documento == tipo,
        func.replace(modelo.numero_documento, "-", "") == compactar_documento(numero),
    )
    if excluir_id is not None:
        consulta = consulta.where(modelo.id != excluir_id)
    return db.session.scalar(consulta.limit(1)) is not None


def buscar_personas(modelo, texto, pagina, por_pagina=15):
    """Cada palabra debe aparecer en el nombre, el apellido o el documento."""
    consulta = select(modelo)
    for palabra in (texto or "").split():
        compacta = compactar_documento(normalizar_documento(palabra))
        condiciones = [
            modelo.nombres.contains(palabra, autoescape=True),
            modelo.apellidos.contains(palabra, autoescape=True),
            modelo.numero_documento.contains(palabra, autoescape=True),
        ]
        if compacta:
            condiciones.append(
                func.replace(modelo.numero_documento, "-", "").contains(
                    compacta, autoescape=True
                )
            )
        consulta = consulta.where(or_(*condiciones))
    consulta = consulta.order_by(modelo.apellidos, modelo.nombres)
    return db.paginate(consulta, page=pagina, per_page=por_pagina, error_out=False)