import os

from flask import Flask

from config import CONFIGURACIONES

from app.extensions import csrf, db, limiter, login_manager, migrate


def create_app(nombre_config=None):
    nombre_config = nombre_config or os.environ.get("FLASK_CONFIG", "development")

    app = Flask(__name__)
    app.config.from_object(CONFIGURACIONES[nombre_config])

    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    limiter.init_app(app)

    login_manager.login_view = "auth.login"
    login_manager.login_message = "Inicie sesión para continuar."
    login_manager.login_message_category = "warning"

    @login_manager.user_loader
    def cargar_usuario(id_usuario):
        # Temporal: se reemplaza en el Paso 4 por la consulta al modelo Usuario.
        return None

    from app.routes.public import bp as public_bp

    app.register_blueprint(public_bp)

    return app