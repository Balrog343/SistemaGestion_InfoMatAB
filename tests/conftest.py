import pytest

from app import create_app
from app.extensions import db
from app.models import Usuario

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