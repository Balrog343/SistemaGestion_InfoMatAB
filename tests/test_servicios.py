from datetime import date

import pytest

from app.services.edad import calcular_edad
from app.services.normalizacion import documento_valido, limpiar_texto, normalizar_documento


@pytest.mark.parametrize(
    "entrada, esperado",
    [
        ("8-123-456", "8-123-456"),
        (" 8 - 123 - 456 ", "8-123-456"),
        ("8\u2013123\u2013456", "8-123-456"),
        ("pe-12-345", "PE-12-345"),
        ("e 8 12345", "E812345"),
    ],
)
def test_normalizar_documento(entrada, esperado):
    assert normalizar_documento(entrada) == esperado


@pytest.mark.parametrize(
    "valor, valido",
    [
        ("8-123-456", True),
        ("PE-12-345", True),
        ("E-8-12345", True),
        ("AB123456", True),
        ("", False),
        ("12", False),
        ("12#45", False),
        ("N/A", False),
        ("8--123", False),
        ("-8-123", False),
        ("8-123-", False),
        ("A" * 31, False),
    ],
)
def test_documento_valido(valor, valido):
    assert documento_valido(valor) is valido


def test_limpiar_texto():
    assert limpiar_texto("  María   José  ") == "María José"
    assert limpiar_texto(None) is None


@pytest.mark.parametrize(
    "nacimiento, referencia, esperada",
    [
        (date(2015, 6, 15), date(2026, 6, 14), 10),  # un día antes del cumpleaños
        (date(2015, 6, 15), date(2026, 6, 15), 11),  # el día del cumpleaños
        (date(2015, 6, 15), date(2026, 6, 16), 11),  # un día después
        (date(2016, 2, 29), date(2026, 2, 28), 9),   # nacido un 29 de febrero
        (date(2016, 2, 29), date(2026, 3, 1), 10),
    ],
)
def test_calcular_edad(nacimiento, referencia, esperada):
    assert calcular_edad(nacimiento, referencia) == esperada