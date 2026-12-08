import os
from datetime import timedelta
from pathlib import Path

from dotenv import load_dotenv
from sqlalchemy.engine import URL

BASE_DIR = Path(__file__).resolve().parent
load_dotenv(BASE_DIR / ".env")


def _url_bd(nombre_bd):
    """Construye la URL de conexión a MySQL a partir de variables de entorno."""
    return URL.create(
        "mysql+pymysql",
        username=os.environ["DB_USER"],
        password=os.environ["DB_PASSWORD"],
        host=os.environ.get("DB_HOST", "localhost"),
        port=int(os.environ.get("DB_PORT", 3306)),
        database=nombre_bd,
        query={"charset": "utf8mb4"},
    )


class Config:
    SECRET_KEY = os.environ["SECRET_KEY"]
    SQLALCHEMY_DATABASE_URI = _url_bd(os.environ["DB_NAME"])
    # Algunos servidores MySQL (por ejemplo, PythonAnywhere) cierran las conexiones
    # inactivas a los 5 minutos: se renuevan antes y se comprueban antes de usarlas.
    SQLALCHEMY_ENGINE_OPTIONS = {"pool_recycle": 280, "pool_pre_ping": True}
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = False
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)
    MAX_CONTENT_LENGTH = 6 * 1024 * 1024  # 6 MB: 5 MB de imagen + campos del formulario   
    RATELIMIT_STORAGE_URI = "memory://"
    INSTITUCION_NOMBRE = os.environ.get(
        "INSTITUCION_NOMBRE", "Centro Educativo Básico General Aguas Blancas"
    ) 


class DevelopmentConfig(Config):
    DEBUG = True


class TestingConfig(Config):
    TESTING = True
    # Con .get(): en el servidor de producción esta variable no tiene por qué existir.
    SQLALCHEMY_DATABASE_URI = _url_bd(
        os.environ.get("DB_NAME_TEST", os.environ["DB_NAME"] + "_test")
    )
    WTF_CSRF_ENABLED = False
    RATELIMIT_ENABLED = False


class ProductionConfig(Config):
    DEBUG = False
    SESSION_COOKIE_SECURE = True  # solo por HTTPS


CONFIGURACIONES = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}