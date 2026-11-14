from datetime import date


def calcular_edad(fecha_nacimiento, referencia=None):
    """Años cumplidos a la fecha de referencia (por defecto, hoy)."""
    referencia = referencia or date.today()
    anios = referencia.year - fecha_nacimiento.year
    if (referencia.month, referencia.day) < (fecha_nacimiento.month, fecha_nacimiento.day):
        anios -= 1
    return anios