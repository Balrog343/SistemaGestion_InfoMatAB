# Archivo WSGI para PythonAnywhere.
#
# Copie este contenido en el archivo WSGI de su aplicación web
# (pestaña "Web" → enlace "WSGI configuration file") y cambie USUARIO
# por su nombre de usuario de PythonAnywhere.
import os
import sys

RUTA_PROYECTO = "/home/USUARIO/SistemaGestion_InfoMatAB"

if RUTA_PROYECTO not in sys.path:
    sys.path.insert(0, RUTA_PROYECTO)

# El resto de la configuración (claves, base de datos) se lee del archivo .env del proyecto.
os.environ.setdefault("FLASK_CONFIG", "production")

from run import app as application  # noqa: E402
