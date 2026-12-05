import os
from io import BytesIO

import pytest
from PIL import Image
from werkzeug.datastructures import FileStorage

from app.services.imagenes import (
    PATRON_NOMBRE,
    TAMANO_MAXIMO,
    ErrorImagen,
    eliminar_imagen,
    guardar_imagen,
    ruta_imagen,
)


@pytest.fixture
def carpeta(app, tmp_path):
    app.config["CARPETA_IMAGENES"] = str(tmp_path)
    return tmp_path


def _archivo(formato="JPEG", tamano=(40, 30), modo="RGB", color="red", **extra):
    buffer = BytesIO()
    Image.new(modo, tamano, color).save(buffer, formato, **extra)
    buffer.seek(0)
    return FileStorage(stream=buffer, filename=f"foto.{formato.lower()}")


def _subida(contenido, nombre="foto.jpg"):
    return FileStorage(stream=BytesIO(contenido), filename=nombre)


def test_guarda_imagen_valida_como_webp_con_nombre_aleatorio(app, carpeta):
    with app.app_context():
        nombre = guardar_imagen(_archivo("JPEG"))
    assert PATRON_NOMBRE.match(nombre)
    with Image.open(carpeta / nombre) as guardada:
        assert guardada.format == "WEBP"


@pytest.mark.parametrize("formato", ["PNG", "WEBP"])
def test_acepta_png_y_webp(app, carpeta, formato):
    with app.app_context():
        nombre = guardar_imagen(_archivo(formato))
    assert (carpeta / nombre).is_file()


def test_reduce_imagenes_grandes(app, carpeta):
    with app.app_context():
        nombre = guardar_imagen(_archivo("JPEG", tamano=(3000, 2000)))
    with Image.open(carpeta / nombre) as guardada:
        assert guardada.size == (1600, 1067)


def test_png_con_transparencia_se_guarda_en_rgb(app, carpeta):
    with app.app_context():
        nombre = guardar_imagen(
            _archivo("PNG", modo="RGBA", color=(255, 0, 0, 0))
        )
    with Image.open(carpeta / nombre) as guardada:
        assert guardada.mode == "RGB"


def test_elimina_los_metadatos_exif(app, carpeta):
    exif = Image.Exif()
    exif[0x010E] = "descripcion privada"
    with app.app_context():
        nombre = guardar_imagen(_archivo("JPEG", exif=exif))
    with Image.open(carpeta / nombre) as guardada:
        assert len(guardada.getexif()) == 0


def test_rechaza_archivo_que_no_es_imagen_aunque_se_llame_jpg(app, carpeta):
    with app.app_context(), pytest.raises(ErrorImagen):
        guardar_imagen(_subida(b"esto es texto, no una imagen", "foto.jpg"))
    assert os.listdir(carpeta) == []


def test_rechaza_formato_no_permitido(app, carpeta):
    with app.app_context(), pytest.raises(ErrorImagen):
        guardar_imagen(_archivo("GIF"))
    assert os.listdir(carpeta) == []


def test_rechaza_imagen_de_mas_de_5_mb(app, carpeta):
    with app.app_context(), pytest.raises(ErrorImagen, match="5 MB"):
        guardar_imagen(_subida(b"0" * (TAMANO_MAXIMO + 1)))


def test_rechaza_archivo_vacio(app, carpeta):
    with app.app_context(), pytest.raises(ErrorImagen):
        guardar_imagen(_subida(b""))


def test_elimina_la_imagen_y_ignora_nombres_peligrosos(app, carpeta):
    with app.app_context():
        nombre = guardar_imagen(_archivo("JPEG"))
        assert ruta_imagen(nombre) is not None
        eliminar_imagen(nombre)
        assert ruta_imagen(nombre) is None
        assert not (carpeta / nombre).exists()
        # no debe fallar ni salirse de la carpeta
        eliminar_imagen("../../config.py")
        eliminar_imagen(None)
        assert ruta_imagen("../../config.py") is None