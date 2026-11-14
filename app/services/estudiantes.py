from app.models import Estudiante
from app.services.busqueda import buscar_personas, documento_existente_en


def documento_existente(tipo, numero, excluir_id=None):
    return documento_existente_en(Estudiante, tipo, numero, excluir_id)


def buscar_estudiantes(texto, pagina, por_pagina=15):
    return buscar_personas(Estudiante, texto, pagina, por_pagina)