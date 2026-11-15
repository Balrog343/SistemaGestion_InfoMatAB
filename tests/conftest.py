import pytest

from app import create_app
from app.extensions import db
from datetime import date
from app.models import Acudiente, Estudiante, Matricula, Nivel, Usuario
from tests.utilidades import fecha_hace
from sqlalchemy import select



CLAVE_VALIDA = "ClaveSegura2026"


@pytest.fixture(scope="session")
def app():
    """Aplicación de pruebas, conectada ÚNICAMENTE a la base de datos de pruebas."""
    app = create_app("testing")
    with app.app_context():
        nombre_bd = db.engine.url.database
        assert nombre_bd.endswith("_test"), (
            f"Las pruebas solo pueden ejecutarse sobre una base de pruebas, no sobre '{nombre_bd}'."
        )
        db.drop_all()
        db.create_all()
    yield app
    with app.app_context():
        db.session.remove()
        db.drop_all()


@pytest.fixture(autouse=True)
def limpiar_bd(app):
    """Vacía todas las tablas después de cada prueba."""
    yield
    with app.app_context():
        db.session.rollback()
        for tabla in reversed(db.metadata.sorted_tables):
            db.session.execute(tabla.delete())
        db.session.commit()


@pytest.fixture
def client(app):
    return app.test_client()


@pytest.fixture
def clave_valida():
    return CLAVE_VALIDA


@pytest.fixture
def crear_usuario(app):
    def _crear(nombre_usuario, rol, activo=True):
        with app.app_context():
            usuario = Usuario(
                nombre_usuario=nombre_usuario,
                nombre_completo=f"Prueba {nombre_usuario}",
                rol=rol,
                activo=activo,
            )
            usuario.establecer_password(CLAVE_VALIDA)
            db.session.add(usuario)
            db.session.commit()

    return _crear


@pytest.fixture
def login(client):
    def _login(nombre_usuario, clave=None):
        return client.post(
            "/auth/login",
            data={"nombre_usuario": nombre_usuario, "password": clave or CLAVE_VALIDA},
        )

    return _login

@pytest.fixture
def sesion(crear_usuario, login):
    """Crea un usuario de prueba con el rol indicado e inicia sesión."""

    def _iniciar(rol="encargado"):
        crear_usuario("usuario_prueba", rol)
        login("usuario_prueba")

    return _iniciar


@pytest.fixture
def crear_acudiente(app):
    def _crear(
        numero="8-123-456",
        nombres="María",
        apellidos="Pérez",
        fecha=date(1985, 5, 20),
        tipo="cedula",
    ):
        with app.app_context():
            acudiente = Acudiente(
                tipo_documento=tipo,
                numero_documento=numero,
                nombres=nombres,
                apellidos=apellidos,
                fecha_nacimiento=fecha,
                telefono_principal="6000-0000",
            )
            db.session.add(acudiente)
            db.session.commit()
            return acudiente.id

    return _crear

@pytest.fixture
def crear_estudiante(app):
    def _crear(
        id_acudiente,
        numero="E-8-1000",
        nombres="Ana",
        apellidos="Pérez",
        fecha=None,
        tipo="cedula_juvenil",
    ):
        with app.app_context():
            estudiante = Estudiante(
                tipo_documento=tipo,
                numero_documento=numero,
                nombres=nombres,
                apellidos=apellidos,
                fecha_nacimiento=fecha or fecha_hace(8),
                id_acudiente=id_acudiente,
            )
            db.session.add(estudiante)
            db.session.commit()
            return estudiante.id

    return _crear


@pytest.fixture
def crear_niveles(app):
    """Crea los 8 niveles y devuelve sus ids en orden (índice 0 = Pre-Jardín)."""
    nombres = [
        "Pre-Jardín", "Jardín", "Primer Grado", "Segundo Grado",
        "Tercer Grado", "Cuarto Grado", "Quinto Grado", "Sexto Grado",
    ]
    with app.app_context():
        ids = []
        for orden, nombre in enumerate(nombres, start=1):
            nivel = Nivel(nombre=nombre, orden=orden)
            db.session.add(nivel)
            db.session.flush()
            ids.append(nivel.id)
        db.session.commit()
    return ids


@pytest.fixture
def crear_matricula(app):
    def _crear(
        id_estudiante,
        id_nivel,
        anio=None,
        estado="pendiente",
        recibo=None,
        fecha_pago=None,
        observaciones=None,
    ):
        with app.app_context():
            usuario = db.session.scalar(
                select(Usuario).where(Usuario.nombre_usuario == "registrador")
            )
            if usuario is None:
                usuario = Usuario(
                    nombre_usuario="registrador", nombre_completo="Registrador", rol="encargado"
                )
                usuario.establecer_password(CLAVE_VALIDA)
                db.session.add(usuario)
                db.session.flush()
            matricula = Matricula(
                id_estudiante=id_estudiante,
                anio=anio or date.today().year,
                id_nivel=id_nivel,
                id_usuario=usuario.id,
                fecha_matricula=date.today(),
                estado_pago=estado,
                fecha_pago=fecha_pago,
                numero_recibo=recibo,
                observaciones=observaciones,
            )
            db.session.add(matricula)
            db.session.commit()
            return matricula.id

    return _crear