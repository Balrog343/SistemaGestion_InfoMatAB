from flask_wtf import FlaskForm
from wtforms import PasswordField, StringField, SubmitField
from wtforms.validators import DataRequired, Length


class LoginForm(FlaskForm):
    nombre_usuario = StringField(
        "Usuario",
        validators=[DataRequired(message="Ingrese su usuario."), Length(max=50)],
    )
    password = PasswordField(
        "Contraseña",
        validators=[DataRequired(message="Ingrese su contraseña."), Length(max=128)],
    )
    enviar = SubmitField("Iniciar sesión")