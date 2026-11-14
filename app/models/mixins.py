from app.extensions import db
from app.services.edad import calcular_edad
from app.services.normalizacion import ETIQUETAS_DOCUMENTO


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


class PersonaMixin:
    """Propiedades comunes de estudiantes y acudientes. La edad nunca se guarda."""

    @property
    def nombre_completo(self):
        return f"{self.nombres} {self.apellidos}"

    @property
    def edad(self):
        return calcular_edad(self.fecha_nacimiento)

    def edad_en(self, fecha):
        """Edad a una fecha dada (por ejemplo, la de la matrícula)."""
        return calcular_edad(self.fecha_nacimiento, fecha)

    @property
    def tipo_documento_texto(self):
        return ETIQUETAS_DOCUMENTO.get(self.tipo_documento, self.tipo_documento)