import random
from datetime import date, timedelta

import click
from flask import current_app
from sqlalchemy import delete, select

from app.extensions import db
from app.models import (
    Acudiente,
    Estudiante,
    InformacionInstitucional,
    Matricula,
    Nivel,
    Usuario,
)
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

PREFIJO_DEMO = "DEMO"
NOMBRES_DEMO = [
    "Ana", "Luis", "María", "Carlos", "Sofía", "Diego", "Valeria", "Andrés", "Camila",
    "José", "Daniela", "Miguel", "Lucía", "Mateo", "Isabela", "Gabriel", "Paola",
    "Esteban", "Natalia", "Samuel",
]
APELLIDOS_DEMO = [
    "Pérez", "González", "Rodríguez", "Martínez", "Herrera", "Castillo", "Mora", "Ríos",
    "Vargas", "Jiménez", "Cedeño", "Batista", "Quintero", "Samaniego", "Ortega",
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


def _hace_anios(anios, azar):
    """Fecha de nacimiento de alguien con `anios` años cumplidos hoy."""
    hoy = date.today()
    try:
        cumpleanios = hoy.replace(year=hoy.year - anios)
    except ValueError:  # hoy es 29 de febrero
        cumpleanios = hoy.replace(year=hoy.year - anios, day=28)
    return cumpleanios - timedelta(days=azar.randint(0, 330))


def _eliminar_demo():
    estudiantes = db.session.scalars(
        select(Estudiante).where(Estudiante.numero_documento.like(f"{PREFIJO_DEMO}-%"))
    ).all()
    ids = [e.id for e in estudiantes]
    if ids:
        db.session.execute(delete(Matricula).where(Matricula.id_estudiante.in_(ids)))
    for estudiante in estudiantes:
        db.session.delete(estudiante)
    db.session.flush()
    acudientes = db.session.scalars(
        select(Acudiente).where(Acudiente.numero_documento.like(f"{PREFIJO_DEMO}-%"))
    ).all()
    for acudiente in acudientes:
        if not acudiente.estudiantes:
            db.session.delete(acudiente)
    db.session.commit()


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

    @app.cli.command("seed-demo")
    @click.option("--cantidad", default=40, show_default=True, type=click.IntRange(1, 300))
    @click.option("--eliminar", is_flag=True, help="Elimina los datos de demostración.")
    def datos_demostracion(cantidad, eliminar):
        """Crea (o elimina) datos FICTICIOS para probar y tomar capturas. Solo en desarrollo."""
        if current_app.config.get("ENTORNO") != "development":
            raise click.ClickException(
                "Este comando solo puede usarse en el entorno de desarrollo."
            )
        if eliminar:
            _eliminar_demo()
            click.echo("Datos de demostración eliminados.")
            return

        administrador = db.session.scalar(
            select(Usuario)
            .where(Usuario.rol == "administrador", Usuario.activo.is_(True))
            .limit(1)
        )
        if administrador is None:
            raise click.ClickException(
                "Cree primero un usuario administrador con: flask --app run create-user"
            )
        niveles = db.session.scalars(select(Nivel).order_by(Nivel.orden)).all()
        if len(niveles) < 8:
            raise click.ClickException("Cargue primero los niveles con: flask --app run seed-datos")

        azar = random.Random(2026)  # semilla fija: siempre se generan los mismos datos
        hoy = date.today()
        creados = 0
        for i in range(1, cantidad + 1):
            documento = f"{PREFIJO_DEMO}-E-{i:04d}"
            ya_existe = db.session.scalar(
                select(Estudiante.id).where(Estudiante.numero_documento == documento).limit(1)
            )
            if ya_existe:
                continue

            apellido = azar.choice(APELLIDOS_DEMO)
            acudiente = Acudiente(
                tipo_documento="otro",
                numero_documento=f"{PREFIJO_DEMO}-A-{i:04d}",
                nombres=azar.choice(NOMBRES_DEMO),
                apellidos=apellido,
                fecha_nacimiento=date(1975 + azar.randint(0, 20), azar.randint(1, 12), azar.randint(1, 28)),
                telefono_principal=f"6{azar.randint(100, 999)}-{azar.randint(1000, 9999)}",
            )
            db.session.add(acudiente)
            db.session.flush()

            nivel = niveles[(i - 1) % 8]
            estudiante = Estudiante(
                tipo_documento="otro",
                numero_documento=documento,
                nombres=azar.choice(NOMBRES_DEMO),
                apellidos=apellido,
                fecha_nacimiento=_hace_anios(nivel.orden + 3, azar),
                id_acudiente=acudiente.id,
            )
            db.session.add(estudiante)
            db.session.flush()

            if nivel.orden > 1:  # el año anterior cursó el nivel previo, ya pagado
                db.session.add(
                    Matricula(
                        id_estudiante=estudiante.id,
                        anio=hoy.year - 1,
                        id_nivel=niveles[nivel.orden - 2].id,
                        id_usuario=administrador.id,
                        fecha_matricula=date(hoy.year - 1, 3, azar.randint(1, 28)),
                        estado_pago="pagado",
                        fecha_pago=date(hoy.year - 1, 3, azar.randint(1, 28)),
                        numero_recibo=f"{PREFIJO_DEMO}-{hoy.year - 1}-{i:04d}",
                    )
                )

            pagada = azar.random() < 0.65
            db.session.add(
                Matricula(
                    id_estudiante=estudiante.id,
                    anio=hoy.year,
                    id_nivel=nivel.id,
                    id_usuario=administrador.id,
                    fecha_matricula=hoy - timedelta(days=azar.randint(0, 60)),
                    estado_pago="pagado" if pagada else "pendiente",
                    fecha_pago=hoy if pagada else None,
                    numero_recibo=f"{PREFIJO_DEMO}-{hoy.year}-{i:04d}" if pagada else None,
                )
            )
            creados += 1

        db.session.commit()
        click.echo(f"Estudiantes de demostración creados: {creados}")