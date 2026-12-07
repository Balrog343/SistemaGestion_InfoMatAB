import os
from io import BytesIO

import pytest
from PIL import Image
from sqlalchemy import func, select

from app.extensions import db
from app.models.publicacion import Publicacion
from app.services.imagenes import PATRON_NOMBRE

URL = "/admin/publicaciones"
MULTIPART = "multipart/form-data"


@pytest.fixture(autouse=True)
def carpeta(app, tmp_path):
    """Todas las pruebas guardan las imágenes en una carpeta temporal."""
    app.config["CARPETA_IMAGENES"] = str(tmp_path)
    return tmp_path


def _foto(color="red"):
    buffer = BytesIO()
    Image.new("RGB", (40, 30), color).save(buffer, "JPEG")
    buffer.seek(0)
    return buffer


def _subir(client, titulo="Feria de ciencias", boton="publicar", foto=True):
    datos = {"titulo": titulo, boton: "1"}
    if foto:
        datos["imagen"] = (_foto(), "foto.jpg")
    return client.post(f"{URL}/nueva", data=datos, content_type=MULTIPART)


def _buscar(app, titulo):
    with app.app_context():
        p = db.session.execute(
            select(Publicacion).filter_by(titulo=titulo)
        ).scalar_one_or_none()
        if p is None:
            return None
        return {
            "id": p.id,
            "imagen": p.imagen,
            "estado": p.estado,
            "fecha": p.fecha_publicacion,
            "id_usuario": p.id_usuario,
        }


def _total(app):
    with app.app_context():
        return db.session.scalar(select(func.count()).select_from(Publicacion))


# --- Acceso -----------------------------------------------------------------

@pytest.mark.parametrize("ruta", [f"{URL}/", f"{URL}/nueva"])
def test_rutas_exigen_sesion(client, ruta):
    respuesta = client.get(ruta)
    assert respuesta.status_code == 302
    assert "login" in respuesta.headers["Location"].lower()


def test_encargado_recibe_403_y_no_crea_nada(client, app, sesion, carpeta):
    sesion("encargado")
    assert client.get(f"{URL}/").status_code == 403
    assert client.get(f"{URL}/nueva").status_code == 403
    assert _subir(client).status_code == 403
    assert _total(app) == 0
    assert os.listdir(carpeta) == []


# --- Crear ------------------------------------------------------------------

def test_administrador_crea_y_publica(client, app, sesion, carpeta):
    sesion("administrador")
    assert _subir(client).status_code == 302
    p = _buscar(app, "Feria de ciencias")
    assert p["estado"] == "publicada"
    assert p["fecha"] is not None
    assert p["id_usuario"] is not None
    assert PATRON_NOMBRE.match(p["imagen"])
    assert (carpeta / p["imagen"]).is_file()


def test_guardar_como_borrador_no_fija_fecha(client, app, sesion):
    sesion("administrador")
    _subir(client, boton="borrador")
    p = _buscar(app, "Feria de ciencias")
    assert p["estado"] == "borrador"
    assert p["fecha"] is None


def test_titulo_vacio_se_rechaza(client, app, sesion, carpeta):
    sesion("administrador")
    respuesta = _subir(client, titulo="")
    assert respuesta.status_code == 200
    assert "El título es obligatorio." in respuesta.get_data(as_text=True)
    assert _total(app) == 0
    assert os.listdir(carpeta) == []


def test_sin_imagen_se_rechaza(client, app, sesion):
    sesion("administrador")
    respuesta = _subir(client, foto=False)
    assert respuesta.status_code == 200
    assert "Selecciona una imagen." in respuesta.get_data(as_text=True)
    assert _total(app) == 0


def test_archivo_que_no_es_imagen_se_rechaza(client, app, sesion, carpeta):
    sesion("administrador")
    respuesta = client.post(
        f"{URL}/nueva",
        data={
            "titulo": "Falsa",
            "publicar": "1",
            "imagen": (BytesIO(b"no soy una imagen"), "falsa.jpg"),
        },
        content_type=MULTIPART,
    )
    assert respuesta.status_code == 200
    assert "no es una imagen válida" in respuesta.get_data(as_text=True)
    assert _total(app) == 0
    assert os.listdir(carpeta) == []


def test_imagen_de_mas_de_5_mb_se_rechaza(client, app, sesion):
    sesion("administrador")
    respuesta = client.post(
        f"{URL}/nueva",
        data={
            "titulo": "Pesada",
            "publicar": "1",
            "imagen": (BytesIO(b"0" * int(5.5 * 1024 * 1024)), "grande.jpg"),
        },
        content_type=MULTIPART,
    )
    assert respuesta.status_code == 200
    assert "5 MB" in respuesta.get_data(as_text=True)
    assert _total(app) == 0


def test_peticion_de_mas_de_6_mb_devuelve_413(client, sesion):
    sesion("administrador")
    respuesta = client.post(
        f"{URL}/nueva",
        data={
            "titulo": "Enorme",
            "publicar": "1",
            "imagen": (BytesIO(b"0" * (7 * 1024 * 1024)), "enorme.jpg"),
        },
        content_type=MULTIPART,
    )
    assert respuesta.status_code == 413
    assert "5 MB" in respuesta.get_data(as_text=True)


# --- Editar, publicar y eliminar ----------------------------------------------

def test_editar_titulo_conserva_la_imagen(client, app, sesion, carpeta):
    sesion("administrador")
    _subir(client)
    antes = _buscar(app, "Feria de ciencias")
    client.post(
        f"{URL}/{antes['id']}/editar",
        data={"titulo": "Feria de ciencias 2026", "publicar": "1"},
        content_type=MULTIPART,
    )
    despues = _buscar(app, "Feria de ciencias 2026")
    assert despues["imagen"] == antes["imagen"]
    assert (carpeta / despues["imagen"]).is_file()


def test_editar_con_imagen_nueva_borra_la_anterior(client, app, sesion, carpeta):
    sesion("administrador")
    _subir(client)
    antes = _buscar(app, "Feria de ciencias")
    client.post(
        f"{URL}/{antes['id']}/editar",
        data={
            "titulo": "Nuevo título",
            "publicar": "1",
            "imagen": (_foto("blue"), "otra.jpg"),
        },
        content_type=MULTIPART,
    )
    despues = _buscar(app, "Nuevo título")
    assert despues["imagen"] != antes["imagen"]
    assert (carpeta / despues["imagen"]).is_file()
    assert not (carpeta / antes["imagen"]).exists()


def test_cambiar_estado_alterna_borrador_y_publicada(client, app, sesion):
    sesion("administrador")
    _subir(client, boton="borrador")
    id_p = _buscar(app, "Feria de ciencias")["id"]
    assert client.post(f"{URL}/{id_p}/estado").status_code == 302
    publicada = _buscar(app, "Feria de ciencias")
    assert publicada["estado"] == "publicada"
    assert publicada["fecha"] is not None
    client.post(f"{URL}/{id_p}/estado")
    borrador = _buscar(app, "Feria de ciencias")
    assert borrador["estado"] == "borrador"
    assert borrador["fecha"] is None


def test_eliminar_borra_el_registro_y_el_archivo(client, app, sesion, carpeta):
    sesion("administrador")
    _subir(client)
    p = _buscar(app, "Feria de ciencias")
    assert client.post(f"{URL}/{p['id']}/eliminar").status_code == 302
    assert _buscar(app, "Feria de ciencias") is None
    assert not (carpeta / p["imagen"]).exists()


def test_eliminar_solo_acepta_post(client, app, sesion):
    sesion("administrador")
    _subir(client)
    id_p = _buscar(app, "Feria de ciencias")["id"]
    assert client.get(f"{URL}/{id_p}/eliminar").status_code == 405
    assert _buscar(app, "Feria de ciencias") is not None


# --- Imágenes -------------------------------------------------------------------

def test_imagen_publica_solo_si_la_publicacion_esta_publicada(client, app, sesion):
    sesion("administrador")
    _subir(client, boton="borrador")
    p = _buscar(app, "Feria de ciencias")
    ruta_publica = f"/publicaciones/imagen/{p['imagen']}"
    assert client.get(ruta_publica).status_code == 404
    client.post(f"{URL}/{p['id']}/estado")
    respuesta = client.get(ruta_publica)
    assert respuesta.status_code == 200
    assert respuesta.mimetype == "image/webp"
    assert client.get("/publicaciones/imagen/inexistente.webp").status_code == 404


def test_administrador_ve_la_imagen_de_un_borrador(client, app, sesion):
    sesion("administrador")
    _subir(client, boton="borrador")
    id_p = _buscar(app, "Feria de ciencias")["id"]
    respuesta = client.get(f"{URL}/{id_p}/imagen")
    assert respuesta.status_code == 200
    assert respuesta.mimetype == "image/webp"