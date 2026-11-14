from datetime import date


def fecha_hace(anios):
    """Fecha de nacimiento de alguien que hoy cumple exactamente `anios` años."""
    hoy = date.today()
    try:
        return hoy.replace(year=hoy.year - anios)
    except ValueError:  # hoy es 29 de febrero
        return hoy.replace(year=hoy.year - anios, day=28)