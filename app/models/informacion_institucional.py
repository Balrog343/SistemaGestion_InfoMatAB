from app.extensions import db
from app.models.mixins import MarcaTiempoMixin


class InformacionInstitucional(MarcaTiempoMixin, db.Model):
    __tablename__ = "informacion_institucional"

    id = db.Column(db.Integer, primary_key=True)
    clave = db.Column(db.String(50), unique=True, nullable=False)
    titulo = db.Column(db.String(150), nullable=False)
    contenido = db.Column(db.Text, nullable=False)
    id_usuario = db.Column(
        db.Integer, db.ForeignKey("usuarios.id", ondelete="RESTRICT")
    )