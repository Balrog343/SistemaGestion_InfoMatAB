import re
from datetime import date

from flask_wtf import FlaskForm
from sqlalchemy import select
from wtforms import (
    DateField,
    SelectChoice,
    SelectField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.validators import DataRequired, Length, Optional, ValidationError

from app.extensions import db
from app.models import Matricula, Nivel
from app.services.matriculas import anio_sugerido, nivel_sugerido

_PATRON_RECIBO = re.compile(r"[A-Z0-9][A-Z0-9/-]*")


def _normalizar_recibo(valor):
    """Sin espacios y en mayúsculas; vacío se convierte en None."""
    if valor is None:
        return None
    return "".join(valor.split()).upper() or None


def _limpiar_observaciones(valor):
    if valor is None:
        return None
    return valor.strip() or None


class MatriculaForm(FlaskForm):
    anio = SelectField(
        "Año lectivo",
        validators=[DataRequired(message="Seleccione el año lectivo.")],
    )
    id_nivel = SelectField(
        "Nivel (grado)",
        validators=[DataRequired(message="Seleccione el nivel.")],
    )
    fecha_matricula = DateField(
        "Fecha de matrícula",
        default=date.today,
        validators=[DataRequired(message="Ingrese la fecha de matrícula.")],
    )
    estado_pago = SelectField(
        "Estado de pago",
        choices=[
            SelectChoice("pendiente", "Pago pendiente"),
            SelectChoice("pagado", "Pagado"),
        ],
        validators=[DataRequired(message="Seleccione el estado de pago.")],
    )
    numero_recibo = StringField(
        "Número de recibo",
        filters=[_normalizar_recibo],
        validators=[Optional(), Length(max=30)],
    )
    fecha_pago = DateField("Fecha de pago", validators=[Optional()])
    observaciones = TextAreaField(
        "Observaciones (opcional)",
        filters=[_limpiar_observaciones],
        validators=[Optional(), Length(max=500, message="Máximo 500 caracteres.")],
    )
    guardar = SubmitField("Guardar matrícula")

    def __init__(self, *args, estudiante, matricula_id=None, anio_actual=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.estudiante = estudiante
        self.matricula_id = matricula_id  # al editar, para no chocar consigo misma
        self.matricula_existente = None

        # Años: 5 hacia atrás y 1 hacia adelante (más el de la matrícula que se edita).
        anio_hoy = date.today().year
        anios = set(range(anio_hoy - 5, anio_hoy + 2))
        if anio_actual:
            anios.add(anio_actual)
        self.anio.choices = [
            SelectChoice(str(a), str(a)) for a in sorted(anios, reverse=True)
        ]

        niveles = db.session.scalars(
            select(Nivel).where(Nivel.activo.is_(True)).order_by(Nivel.orden)
        ).all()
        self.id_nivel.choices = [SelectChoice("", "Seleccione un nivel")] + [
            SelectChoice(str(n.id), n.nombre) for n in niveles
        ]

        # Valores sugeridos, solo al abrir una matrícula nueva.
        if not self.is_submitted() and kwargs.get("obj") is None:
            self.anio.data = str(anio_sugerido())
            id_sugerido = nivel_sugerido(estudiante.id)
            self.id_nivel.data = str(id_sugerido) if id_sugerido else ""

    def validate_anio(self, campo):
        if not campo.data or not str(campo.data).isdigit():
            return
        existente = db.session.scalar(
            select(Matricula).where(
                Matricula.id_estudiante == self.estudiante.id,
                Matricula.anio == int(campo.data),
            )
        )
        if existente is not None and existente.id != self.matricula_id:
            self.matricula_existente = existente
            raise ValidationError(f"Este estudiante ya tiene una matrícula en {campo.data}.")

    def validate_fecha_matricula(self, campo):
        if campo.data > date.today():
            raise ValidationError("La fecha de matrícula no puede ser futura.")
        if campo.data < self.estudiante.fecha_nacimiento:
            raise ValidationError(
                "La fecha de matrícula no puede ser anterior al nacimiento del estudiante."
            )

    def validate_numero_recibo(self, campo):
        if self.estado_pago.data != "pagado" or not campo.data:
            return
        if not _PATRON_RECIBO.fullmatch(campo.data):
            raise ValidationError(
                "Use solo letras, números, guiones o barras (por ejemplo: A-1234)."
            )
        consulta = select(Matricula.id).where(Matricula.numero_recibo == campo.data)
        if self.matricula_id is not None:
            consulta = consulta.where(Matricula.id != self.matricula_id)
        if db.session.scalar(consulta.limit(1)) is not None:
            raise ValidationError("Ese número de recibo ya está registrado en otra matrícula.")

    def validate_fecha_pago(self, campo):
        if self.estado_pago.data != "pagado" or not campo.data:
            return
        if campo.data > date.today():
            raise ValidationError("La fecha de pago no puede ser futura.")

    def validate(self, extra_validators=None):
        valido = super().validate(extra_validators)
        # Si está pagada, el recibo y la fecha de pago son obligatorios.
        if self.estado_pago.data == "pagado":
            if not self.numero_recibo.data:
                self.numero_recibo.errors.append("Ingrese el número de recibo.")
                valido = False
            if not self.fecha_pago.data and not self.fecha_pago.errors:
                self.fecha_pago.errors.append("Ingrese la fecha de pago.")
                valido = False
        return valido