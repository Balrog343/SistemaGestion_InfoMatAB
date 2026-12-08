import os

from flask import Flask, render_template

from config import CONFIGURACIONES

from app.extensions import csrf, db, limiter, login_manager, migrate

from app.models import Usuario

from app.routes.acudientes import bp as acudientes_bp

from app.routes.estudiantes import bp as estudiantes_bp

from app.routes.matriculas import bp as matriculas_bp

from app.routes.reportes import bp as reportes_bp

from app.routes.institucional import bp as institucional_bp

from app.routes.publicaciones import bp as publicaciones_bp

from werkzeug.middleware.proxy_fix import ProxyFix

def create_app(nombre_config=None):
    nombre_config = nombre_config or os.environ.get("FLASK_CONFIG", "development")

    app = Flask(__name__)
    app.config.from_object(CONFIGURACIONES[nombre_config])
    app.config["ENTORNO"] = nombre_config
    if nombre_config == "production":
        app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)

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

    from app.routes.admin import bp as admin_bp
    from app.routes.auth import bp as auth_bp
    from app.routes.public import bp as public_bp

    app.register_blueprint(public_bp)
    app.register_blueprint(auth_bp)
    app.register_blueprint(admin_bp)
    app.register_blueprint(acudientes_bp)
    app.register_blueprint(estudiantes_bp)
    app.register_blueprint(matriculas_bp)
    app.register_blueprint(reportes_bp)
    app.register_blueprint(institucional_bp)
    app.register_blueprint(publicaciones_bp)    


    from flask import render_template

    def _pagina_error(codigo, mensaje):
        return render_template("errores/error.html", codigo=codigo, mensaje=mensaje), codigo

    @app.errorhandler(403)
    def error_403(error):
        return _pagina_error(403, "No tiene permiso para acceder a esta sección.")

    @app.errorhandler(404)
    def error_404(error):
        return _pagina_error(404, "La página solicitada no existe.")

    @app.errorhandler(429)
    def error_429(error):
        return _pagina_error(429, "Demasiadas solicitudes. Espere un momento e intente de nuevo.")

    @app.errorhandler(413)
    def archivo_demasiado_grande(error):
        return render_template("errores/archivo_grande.html"), 413

    from app.commands import registrar_comandos

    registrar_comandos(app)

    @app.context_processor
    def datos_institucion():
        return {"institucion": app.config["INSTITUCION_NOMBRE"]}

    return app