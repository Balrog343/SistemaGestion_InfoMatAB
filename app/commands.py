import click
from sqlalchemy import select

from app.extensions import db
from app.models import InformacionInstitucional, Nivel, Usuario
from app.services.seguridad import validar_password

NIVELES = [
    "Pre-Jardín",
    "Jardín",
    "Primer Grado",
    "Segundo Grado",
    "Tercer Grado",
    "Cuarto Grado",
    "Quinto Grado",
    "Sexto Grado",
]

INFORMACION_INSTITUCIONAL = [
    ("requisitos_matricula", "Requisitos de matrícula"),
    ("informacion_general", "Información general"),
    ("contacto", "Contacto"),
]


def _buscar_usuario(nombre_usuario):
    return db.session.scalar(
        select(Usuario).where(Usuario.nombre_usuario == nombre_usuario.strip().lower())
    )


def _pedir_password():
    clave = click.prompt("Contraseña", hide_input=True, confirmation_prompt=True)
    errores = validar_password(clave)
    if errores:
        raise click.ClickException(" ".join(errores))
    return clave


def registrar_comandos(app):
    @app.cli.command("create-user")
    @click.argument("nombre_usuario")
    @click.option("--nombre-completo", prompt="Nombre completo")
    @click.option(
        "--rol",
        type=click.Choice(["administrador", "encargado"]),
        prompt="Rol (administrador/encargado)",
    )
    def crear_usuario(nombre_usuario, nombre_completo, rol):
        """Crea una cuenta de usuario."""
        if _buscar_usuario(nombre_usuario):
            raise click.ClickException("Ya existe un usuario con ese nombre.")
        clave = _pedir_password()
        usuario = Usuario(
            nombre_usuario=nombre_usuario.strip().lower(),
            nombre_completo=nombre_completo.strip(),
            rol=rol,
        )
        usuario.establecer_password(clave)
        db.session.add(usuario)
        db.session.commit()
        click.echo(f"Usuario '{usuario.nombre_usuario}' creado con rol {rol}.")

    @app.cli.command("reset-password")
    @click.argument("nombre_usuario")
    def restablecer_password(nombre_usuario):
        """Restablece la contraseña de un usuario (requiere acceso al servidor)."""
        usuario = _buscar_usuario(nombre_usuario)
        if not usuario:
            raise click.ClickException("No existe ese usuario.")
        clave = _pedir_password()
        usuario.establecer_password(clave)
        usuario.intentos_fallidos = 0
        usuario.bloqueado_hasta = None
        db.session.commit()
        click.echo(f"Contraseña de '{usuario.nombre_usuario}' restablecida.")

    @app.cli.command("seed-datos")
    def cargar_datos_iniciales():
        """Carga los 8 niveles y las 3 filas de información institucional."""
        niveles_creados = 0
        for orden, nombre in enumerate(NIVELES, start=1):
            existe = db.session.scalar(select(Nivel).where(Nivel.nombre == nombre))
            if not existe:
                db.session.add(Nivel(nombre=nombre, orden=orden))
                niveles_creados += 1

        info_creada = 0
        for clave, titulo in INFORMACION_INSTITUCIONAL:
            existe = db.session.scalar(
                select(InformacionInstitucional).where(
                    InformacionInstitucional.clave == clave
                )
            )
            if not existe:
                db.session.add(
                    InformacionInstitucional(
                        clave=clave,
                        titulo=titulo,
                        contenido="Contenido pendiente de redactar.",
                    )
                )
                info_creada += 1

        db.session.commit()
        click.echo(f"Niveles creados: {niveles_creados}")
        click.echo(f"Secciones de información creadas: {info_creada}")