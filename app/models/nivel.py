from app.extensions import db
from app.models.mixins import MarcaTiempoMixin


class Nivel(MarcaTiempoMixin, db.Model):
    __tablename__ = "niveles"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)
    orden = db.Column(db.SmallInteger, unique=True, nullable=False)
    activo = db.Column(
        db.Boolean, nullable=False, default=True, server_default=db.text("1")
    )

    matriculas = db.relationship("Matricula", back_populates="nivel")