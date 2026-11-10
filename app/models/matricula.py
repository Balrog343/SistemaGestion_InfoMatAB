from app.extensions import db
from app.models.mixins import MarcaTiempoMixin


class Matricula(MarcaTiempoMixin, db.Model):
    __tablename__ = "matriculas"
    __table_args__ = (
        db.UniqueConstraint("id_estudiante", "anio", name="uq_matricula_estudiante_anio"),
        db.UniqueConstraint("numero_recibo", name="uq_matricula_numero_recibo"),
        db.CheckConstraint("anio BETWEEN 2000 AND 2100", name="ck_matricula_anio"),
        db.CheckConstraint(
            "(estado_pago = 'pagado' AND fecha_pago IS NOT NULL "
            "AND numero_recibo IS NOT NULL) "
            "OR (estado_pago = 'pendiente' AND fecha_pago IS NULL "
            "AND numero_recibo IS NULL)",
            name="ck_matricula_pago",
        ),
        db.Index("ix_matriculas_anio_nivel", "anio", "id_nivel"),
        db.Index("ix_matriculas_anio_pago", "anio", "estado_pago"),
    )

    id = db.Column(db.Integer, primary_key=True)
    id_estudiante = db.Column(
        db.Integer, db.ForeignKey("estudiantes.id", ondelete="RESTRICT"), nullable=False
    )
    anio = db.Column(db.SmallInteger, nullable=False)
    id_nivel = db.Column(
        db.Integer, db.ForeignKey("niveles.id", ondelete="RESTRICT"), nullable=False
    )
    id_usuario = db.Column(
        db.Integer, db.ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False
    )
    fecha_matricula = db.Column(db.Date, nullable=False)
    estado_pago = db.Column(
        db.Enum("pagado", "pendiente", name="estado_pago"),
        nullable=False,
        default="pendiente",
        server_default="pendiente",
    )
    fecha_pago = db.Column(db.Date)
    numero_recibo = db.Column(db.String(30))
    observaciones = db.Column(db.String(500))

    estudiante = db.relationship("Estudiante", back_populates="matriculas")
    nivel = db.relationship("Nivel", back_populates="matriculas")
    usuario = db.relationship("Usuario", back_populates="matriculas")