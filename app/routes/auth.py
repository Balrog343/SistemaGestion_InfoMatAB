from flask import Blueprint, flash, redirect, render_template, request, session, url_for
from flask_login import current_user, login_required, login_user, logout_user

from app.extensions import limiter
from app.forms.auth import LoginForm
from app.services.autenticacion import autenticar

bp = Blueprint("auth", __name__, url_prefix="/auth")


def _destino_seguro(destino):
    """Acepta solo rutas internas, para evitar redirecciones a sitios externos.

    Se rechazan los caracteres de control: el navegador elimina tabuladores y saltos
    de línea, y "/<tab>/sitio.com" terminaría siendo "//sitio.com" (otro dominio).
    """
    if (
        destino
        and destino.startswith("/")
        and not destino.startswith("//")
        and "\\" not in destino
        and all(ord(caracter) >= 32 and caracter != "\x7f" for caracter in destino)
    ):
        return destino
    return None


@bp.route("/login", methods=["GET", "POST"])
@limiter.limit("10 per minute", methods=["POST"])
def login():
    if current_user.is_authenticated:
        return redirect(url_for("admin.dashboard"))

    form = LoginForm()
    if form.validate_on_submit():
        usuario, error = autenticar(form.nombre_usuario.data, form.password.data)
        if error:
            flash(error, "danger")
        else:
            session.clear()
            login_user(usuario)
            session.permanent = True
            destino = _destino_seguro(request.args.get("next"))
            return redirect(destino or url_for("admin.dashboard"))

    return render_template("auth/login.html", form=form)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    logout_user()
    session.clear()
    flash("Sesión cerrada correctamente.", "success")
    return redirect(url_for("auth.login"))