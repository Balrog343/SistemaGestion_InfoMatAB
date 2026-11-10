from app.extensions import db
from app.models.mixins import MarcaTiempoMixin


class Publicacion(MarcaTiempoMixin, db.Model):
    __tablename__ = "publicaciones"
    __table_args__ = (
        db.Index("ix_publicaciones_estado_fecha", "estado", "fecha_publicacion"),
    )

    id = db.Column(db.Integer, primary_key=True)
    titulo = db.Column(db.String(150), nullable=False)
    imagen = db.Column(db.String(255), nullable=False)
    estado = db.Column(
        db.Enum("borrador", "publicada", name="estado_publicacion"),
        nullable=False,
        default="borrador",
        server_default="borrador",
    )
    fecha_publicacion = db.Column(db.DateTime)
    id_usuario = db.Column(
        db.Integer, db.ForeignKey("usuarios.id", ondelete="RESTRICT"), nullable=False
    )