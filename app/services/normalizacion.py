import re

# Distintos tipos de guion que pueden llegar al copiar y pegar (‐ ‑ ‒ – — −).
_GUIONES = dict.fromkeys(map(ord, "\u2010\u2011\u2012\u2013\u2014\u2212"), "-")
_PATRON_DOCUMENTO = re.compile(r"[A-Z0-9]+(-[A-Z0-9]+)*")

ETIQUETAS_DOCUMENTO = {
    "cedula": "Cédula",
    "cedula_juvenil": "Cédula juvenil",
    "pasaporte": "Pasaporte",
    "otro": "Otro",
}
TIPOS_DOCUMENTO_ACUDIENTE = [
    ("cedula", "Cédula"),
    ("pasaporte", "Pasaporte"),
    ("otro", "Otro"),
]
TIPOS_DOCUMENTO_ESTUDIANTE = [
    ("cedula_juvenil", "Cédula juvenil"),
    ("pasaporte", "Pasaporte"),
    ("otro", "Otro"),
]


def limpiar_texto(valor):
    """Quita espacios al inicio, al final y los repetidos entre palabras."""
    if valor is None:
        return None
    return " ".join(valor.split())


def normalizar_documento(valor):
    """Sin espacios, en mayúsculas y con un solo tipo de guion."""
    if valor is None:
        return None
    return "".join(valor.split()).upper().translate(_GUIONES)


def documento_valido(valor):
    """Letras, números y guiones entre grupos; de 3 a 30 caracteres."""
    return (
        bool(valor)
        and 3 <= len(valor) <= 30
        and _PATRON_DOCUMENTO.fullmatch(valor) is not None
    )


def compactar_documento(valor):
    """Versión sin guiones, para detectar duplicados escritos con otro formato."""
    return valor.replace("-", "")