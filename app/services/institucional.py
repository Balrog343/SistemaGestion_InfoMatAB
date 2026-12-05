from app.extensions import db
from app.models.informacion_institucional import InformacionInstitucional


def listar_informacion():
    """Secciones de información institucional, en orden de registro."""
    consulta = db.select(InformacionInstitucional).order_by(
        InformacionInstitucional.id
    )
    return db.session.execute(consulta).scalars().all()

def actualizar_seccion(seccion, titulo, contenido, id_usuario):
    """Guarda el cambio y deja constancia de quién lo hizo."""
    seccion.titulo = titulo.strip()
    seccion.contenido = contenido.strip()
    seccion.id_usuario = id_usuario
    db.session.commit()