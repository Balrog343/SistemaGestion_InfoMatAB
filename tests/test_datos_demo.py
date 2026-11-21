from sqlalchemy import func, select

from app.extensions import db
from app.models import Acudiente, Estudiante, Matricula


def _contar(app, modelo):
    with app.app_context():
        return db.session.scalar(select(func.count()).select_from(modelo))


def ejecutar(app, *argumentos):
    return app.test_cli_runner().invoke(args=["seed-demo", *argumentos])


def test_seed_demo_solo_funciona_en_desarrollo(app):
    resultado = ejecutar(app)
    assert resultado.exit_code != 0
    assert "solo puede usarse en el entorno de desarrollo" in resultado.output


def test_seed_demo_exige_un_administrador(app, monkeypatch, crear_niveles):
    monkeypatch.setitem(app.config, "ENTORNO", "development")
    resultado = ejecutar(app)
    assert resultado.exit_code != 0
    assert "administrador" in resultado.output


def test_seed_demo_exige_los_niveles(app, monkeypatch, crear_usuario):
    monkeypatch.setitem(app.config, "ENTORNO", "development")
    crear_usuario("directora", "administrador")
    resultado = ejecutar(app)
    assert resultado.exit_code != 0
    assert "seed-datos" in resultado.output


def test_seed_demo_crea_sin_duplicar_y_elimina(app, monkeypatch, crear_usuario, crear_niveles):
    monkeypatch.setitem(app.config, "ENTORNO", "development")
    crear_usuario("directora", "administrador")

    assert ejecutar(app, "--cantidad", "10").exit_code == 0
    assert _contar(app, Estudiante) == 10
    assert _contar(app, Acudiente) == 10
    assert _contar(app, Matricula) == 18  # 10 del año actual y 8 del anterior

    assert ejecutar(app, "--cantidad", "10").exit_code == 0  # no duplica
    assert _contar(app, Estudiante) == 10
    assert _contar(app, Matricula) == 18

    assert ejecutar(app, "--eliminar").exit_code == 0
    assert _contar(app, Estudiante) == 0
    assert _contar(app, Acudiente) == 0
    assert _contar(app, Matricula) == 0