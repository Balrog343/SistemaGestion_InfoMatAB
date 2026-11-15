from datetime import date

from flask_wtf import FlaskForm
from wtforms import DateField, SelectChoice, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, ValidationError

from app.services.edad import calcular_edad
from app.services.estudiantes import documento_existente
from app.services.normalizacion import (
    TIPOS_DOCUMENTO_ESTUDIANTE,
    documento_valido,
    limpiar_texto,
    normalizar_documento,
)

EDAD_MINIMA = 3
EDAD_MAXIMA = 15


class EstudianteForm(FlaskForm):
    tipo_documento = SelectField(
        "Tipo de documento",
        choices=[SelectChoice(valor, texto) for valor, texto in TIPOS_DOCUMENTO_ESTUDIANTE],
        validators=[DataRequired(message="Seleccione el tipo de documento.")],
    )
    numero_documento = StringField(
        "Número de documento",
        filters=[normalizar_documento],
        validators=[DataRequired(message="Ingrese el número de documento.")],
    )
    nombres = StringField(
        "Nombres",
        filters=[limpiar_texto],
        validators=[DataRequired(message="Ingrese los nombres."), Length(max=100)],
    )
    apellidos = StringField(
        "Apellidos",
        filters=[limpiar_texto],
        validators=[DataRequired(message="Ingrese los apellidos."), Length(max=100)],
    )
    fecha_nacimiento = DateField(
        "Fecha de nacimiento",
        validators=[DataRequired(message="Ingrese una fecha de nacimiento válida.")],
    )
    guardar = SubmitField("Guardar")

    def __init__(self, *args, estudiante_id=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.estudiante_id = estudiante_id  # se usa al editar, para no chocar consigo mismo

    def validate_numero_documento(self, campo):
        if not documento_valido(campo.data):
            raise ValidationError(
                "Use solo letras, números y guiones (por ejemplo: 8-123-456)."
            )
        if documento_existente(self.tipo_documento.data, campo.data, self.estudiante_id):
            raise ValidationError("Ya existe un estudiante registrado con ese documento.")

    def validate_fecha_nacimiento(self, campo):
        if campo.data > date.today():
            raise ValidationError("La fecha de nacimiento no puede ser futura.")
        edad = calcular_edad(campo.data)
        if not EDAD_MINIMA <= edad <= EDAD_MAXIMA:
            raise ValidationError(
                f"La edad del estudiante debe estar entre {EDAD_MINIMA} y {EDAD_MAXIMA} "
                "años. Revise la fecha de nacimiento."
            )