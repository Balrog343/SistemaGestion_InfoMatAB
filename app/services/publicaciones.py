from datetime import datetime

from sqlalchemy import select

from app.extensions import db
from app.models.publicacion import Publicacion
from app.services.imagenes import eliminar_imagen, guardar_imagen


def listar_todas():
    consulta = select(Publicacion).order_by(Publicacion.id.desc())
    return db.session.execute(consulta).scalars().all()


def listar_publicadas(limite=12):
    consulta = (
        select(Publicacion)
        .filter_by(estado="publicada")
        .order_by(Publicacion.fecha_publicacion.desc())
        .limit(limite)
    )
    return db.session.execute(consulta).scalars().all()


def obtener_publicada_por_imagen(nombre):
    consulta = select(Publicacion).filter_by(imagen=nombre, estado="publicada")
    return db.session.execute(consulta).scalars().first()


def _fecha(estado, anterior):
    """Publicada: conserva su fecha o la fija ahora. Borrador: sin fecha."""
    if estado != "publicada":
        return None
    return anterior or datetime.now()


def crear_publicacion(titulo, archivo, estado, id_usuario):
    nombre = guardar_imagen(archivo)
    try:
        publicacion = Publicacion(
            titulo=titulo.strip(),
            imagen=nombre,
            estado=estado,
            fecha_publicacion=_fecha(estado, None),
            id_usuario=id_usuario,
        )
        db.session.add(publicacion)
        db.session.commit()
    except Exception:
        db.session.rollback()
        eliminar_imagen(nombre)
        raise
    return publicacion


def actualizar_publicacion(publicacion, titulo, archivo, estado):
    """Edita la publicación; si llega una imagen nueva, reemplaza la anterior."""
    nombre_nuevo = guardar_imagen(archivo) if archivo else None
    imagen_anterior = None
    try:
        publicacion.titulo = titulo.strip()
        if nombre_nuevo:
            imagen_anterior = publicacion.imagen
            publicacion.imagen = nombre_nuevo
        publicacion.fecha_publicacion = _fecha(
            estado, publicacion.fecha_publicacion
        )
        publicacion.estado = estado
        db.session.commit()
    except Exception:
        db.session.rollback()
        if nombre_nuevo:
            eliminar_imagen(nombre_nuevo)
        raise
    if imagen_anterior:
        eliminar_imagen(imagen_anterior)


def cambiar_estado(publicacion):
    nuevo = "borrador" if publicacion.estado == "publicada" else "publicada"
    publicacion.fecha_publicacion = _fecha(nuevo, publicacion.fecha_publicacion)
    publicacion.estado = nuevo
    db.session.commit()
    return nuevo


def eliminar_publicacion(publicacion):
    nombre = publicacion.imagen
    db.session.delete(publicacion)
    db.session.commit()
    eliminar_imagen(nombre)