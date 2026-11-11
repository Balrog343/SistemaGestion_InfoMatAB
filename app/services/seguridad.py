def validar_password(clave):
    """Devuelve una lista con los problemas de la contraseña (vacía si es válida)."""
    errores = []
    if len(clave) < 12:
        errores.append("Debe tener al menos 12 caracteres.")
    if not any(c.isalpha() for c in clave):
        errores.append("Debe incluir letras.")
    if not any(c.isdigit() for c in clave):
        errores.append("Debe incluir números.")
    return errores