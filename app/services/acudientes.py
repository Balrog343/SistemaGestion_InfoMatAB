from app.models import Acudiente
from app.services.busqueda import buscar_personas, documento_existente_en


def documento_existente(tipo, numero, excluir_id=None):
    return documento_existente_en(Acudiente, tipo, numero, excluir_id)


def buscar_acudientes(texto, pagina, por_pagina=15):
    return buscar_personas(Acudiente, texto, pagina, por_pagina)