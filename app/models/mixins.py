from app.extensions import db


class MarcaTiempoMixin:
    """Agrega fecha de creación y de actualización a una tabla."""

    fecha_creacion = db.Column(
        db.DateTime, nullable=False, server_default=db.text("CURRENT_TIMESTAMP")
    )
    fecha_actualizacion = db.Column(
        db.DateTime,
        nullable=False,
        server_default=db.text("CURRENT_TIMESTAMP"),
        onupdate=db.func.now(),
    )