from app.extensions import db
from app.models.mixins import MarcaTiempoMixin, PersonaMixin


class Estudiante(PersonaMixin, MarcaTiempoMixin, db.Model):
    __tablename__ = "estudiantes"
    __table_args__ = (
        db.UniqueConstraint(
            "tipo_documento", "numero_documento", name="uq_estudiante_documento"
        ),
        db.Index("ix_estudiantes_apellidos_nombres", "apellidos", "nombres"),
    )

    id = db.Column(db.Integer, primary_key=True)
    tipo_documento = db.Column(
        db.Enum("cedula_juvenil", "pasaporte", "otro", name="tipo_doc_estudiante"),
        nullable=False,
    )
    numero_documento = db.Column(db.String(30), nullable=False)
    nombres = db.Column(db.String(100), nullable=False)
    apellidos = db.Column(db.String(100), nullable=False)
    fecha_nacimiento = db.Column(db.Date, nullable=False)
    id_acudiente = db.Column(
        db.Integer, db.ForeignKey("acudientes.id", ondelete="RESTRICT"), nullable=False
    )

    acudiente = db.relationship("Acudiente", back_populates="estudiantes")
    matriculas = db.relationship("Matricula", back_populates="estudiante")