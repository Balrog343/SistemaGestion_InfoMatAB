import os

from flask import Flask

from config import CONFIGURACIONES

from app.extensions import csrf, db, limiter, login_manager, migrate

from app.models import Usuario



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
        usuario = db.session.get(Usuario, int(id_usuario))
        return usuario if usuario and usuario.activo else None

    from app.routes.public import bp as public_bp

    app.register_blueprint(public_bp)

    from app.commands import registrar_comandos

    registrar_comandos(app)

    return app