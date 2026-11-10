from app.extensions import db
from app.models.mixins import MarcaTiempoMixin


class Respaldo(MarcaTiempoMixin, db.Model):
    __tablename__ = "respaldos"

    id = db.Column(db.Integer, primary_key=True)
    tipo = db.Column(
        db.Enum("excel", "mysql", "combinado", name="tipo_respaldo"), nullable=False
    )
    resultado = db.Column(
        db.Enum("exitoso", "fallido", name="resultado_respaldo"), nullable=False
    )
    nombre_archivo = db.Column(db.String(255))
    tamano_bytes = db.Column(db.BigInteger)
    hash_sha256 = db.Column(db.CHAR(64))
    mensaje_error = db.Column(db.String(255))
    id_usuario = db.Column(
        db.Integer, db.ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False
    )
    fecha_eliminacion = db.Column(db.DateTime)