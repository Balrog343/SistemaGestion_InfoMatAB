import re
from datetime import date

from flask_wtf import FlaskForm
from wtforms import DateField, SelectChoice, SelectField, StringField, SubmitField
from wtforms.validators import DataRequired, Length, Optional, ValidationError

from app.services.acudientes import documento_existente
from app.services.edad import calcular_edad
from app.services.normalizacion import (
    TIPOS_DOCUMENTO_ACUDIENTE,
    documento_valido,
    limpiar_texto,
    normalizar_documento,
)


def validar_telefono(formulario, campo):
    texto = campo.data or ""
    digitos = sum(caracter.isdigit() for caracter in texto)
    if not re.fullmatch(r"[0-9+()\s-]{7,20}", texto) or digitos < 7:
        raise ValidationError(
            "Ingrese un teléfono válido (solo números, espacios, guiones o +)."
        )


class AcudienteForm(FlaskForm):
    tipo_documento = SelectField(
        "Tipo de documento",
        choices=[SelectChoice(valor, texto) for valor, texto in TIPOS_DOCUMENTO_ACUDIENTE],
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
    telefono_principal = StringField(
        "Teléfono principal",
        filters=[limpiar_texto],
        validators=[DataRequired(message="Ingrese el teléfono principal."), validar_telefono],
    )
    telefono_secundario = StringField(
        "Teléfono secundario (opcional)",
        filters=[limpiar_texto],
        validators=[Optional(), validar_telefono],
    )
    guardar = SubmitField("Guardar")

    def __init__(self, *args, acudiente_id=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.acudiente_id = acudiente_id  # se usa al editar, para no chocar consigo mismo

    def validate_numero_documento(self, campo):
        if not documento_valido(campo.data):
            raise ValidationError(
                "Use solo letras, números y guiones (por ejemplo: 8-123-456)."
            )
        if documento_existente(self.tipo_documento.data, campo.data, self.acudiente_id):
            raise ValidationError("Ya existe un acudiente registrado con ese documento.")

    def validate_fecha_nacimiento(self, campo):
        if campo.data > date.today():
            raise ValidationError("La fecha de nacimiento no puede ser futura.")
        if campo.data.year < 1900:
            raise ValidationError("La fecha de nacimiento no es válida.")
        if calcular_edad(campo.data) < 18:
            raise ValidationError("El acudiente debe ser mayor de edad (18 años o más).")