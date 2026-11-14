from app.extensions import db
from app.models.mixins import MarcaTiempoMixin, PersonaMixin

class Acudiente(PersonaMixin, MarcaTiempoMixin, db.Model):
    __tablename__ = "acudientes"
    __table_args__ = (
        db.UniqueConstraint(
            "tipo_documento", "numero_documento", name="uq_acudiente_documento"
        ),
        db.Index("ix_acudientes_apellidos_nombres", "apellidos", "nombres"),
    )

    id = db.Column(db.Integer, primary_key=True)
    tipo_documento = db.Column(
        db.Enum("cedula", "pasaporte", "otro", name="tipo_doc_acudiente"),
        nullable=False,
    )
    numero_documento = db.Column(db.String(30), nullable=False)
    nombres = db.Column(db.String(100), nullable=False)
    apellidos = db.Column(db.String(100), nullable=False)
    fecha_nacimiento = db.Column(db.Date, nullable=False)
    telefono_principal = db.Column(db.String(20), nullable=False)
    telefono_secundario = db.Column(db.String(20))

    estudiantes = db.relationship("Estudiante", back_populates="acudiente")