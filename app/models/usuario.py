from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db
from app.models.mixins import MarcaTiempoMixin


class Usuario(UserMixin, MarcaTiempoMixin, db.Model):
    __tablename__ = "usuarios"

    id = db.Column(db.Integer, primary_key=True)
    nombre_usuario = db.Column(db.String(50), unique=True, nullable=False)
    nombre_completo = db.Column(db.String(150), nullable=False)
    rol = db.Column(
        db.Enum("administrador", "encargado", name="rol_usuario"), nullable=False
    )
    password_hash = db.Column(db.String(255), nullable=False)
    totp_secret = db.Column(db.String(255))
    activo = db.Column(
        db.Boolean, nullable=False, default=True, server_default=db.text("1")
    )
    intentos_fallidos = db.Column(
        db.Integer, nullable=False, default=0, server_default=db.text("0")
    )
    bloqueado_hasta = db.Column(db.DateTime)
    ultimo_acceso = db.Column(db.DateTime)

    matriculas = db.relationship("Matricula", back_populates="usuario")

    def establecer_password(self, clave):
        self.password_hash = generate_password_hash(clave, method="scrypt")

    def verificar_password(self, clave):
        return check_password_hash(self.password_hash, clave)

    @property
    def is_active(self):
        return self.activo

    @property
    def es_administrador(self):
        return self.rol == "administrador"