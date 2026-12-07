from io import BytesIO

import pytest
from PIL import Image

from app.extensions import db
from app.models.informacion_institucional import InformacionInstitucional


@pytest.fixture(autouse=True)
def carpeta(app, tmp_path):
    app.config["CARPETA_IMAGENES"] = str(tmp_path)
    return tmp_path


def _crear_seccion(client, clave, titulo, contenido):
    with client.application.app_context():
        db.session.add(
            InformacionInstitucional(
                clave=clave, titulo=titulo, contenido=contenido
            )
        )
        db.session.commit()


def _publicar(client, titulo, boton="publicar"):
    buffer = BytesIO()
    Image.new("RGB", (40, 30), "red").save(buffer, "JPEG")
    buffer.seek(0)
    return client.post(
        "/admin/publicaciones/nueva",
        data={"titulo": titulo, boton: "1", "imagen": (buffer, "foto.jpg")},
        content_type="multipart/form-data",
    )


def test_inicio_es_publico_y_muestra_el_nombre(client):
    respuesta = client.get("/")
    assert respuesta.status_code == 200
    assert "Aguas Blancas".encode() in respuesta.data


def test_inicio_enlaza_al_acceso_del_sistema(client):
    assert b"Acceso Administrativo" in client.get("/").data


def test_inicio_tiene_las_secciones_del_sitio(client):
    html = client.get("/").get_data(as_text=True)
    for ancla in ("mision", "noticias", "instalaciones"):
        assert f'id="{ancla}"' in html


def test_mision_y_vision_son_texto_fijo(client):
    html = client.get("/").get_data(as_text=True)
    assert "Misión y Visión" in html
    assert "preparar a estudiantes con técnicas y métodos activos" in html
    assert "convertirse en un centro unigrado" in html


def test_instalaciones_muestran_las_fotos(client):
    html = client.get("/").get_data(as_text=True)
    for foto in ("1.jpg", "2.jpg", "3.jpg"):
        assert f"img/instalaciones/{foto}" in html


def test_noticias_sin_publicaciones_muestra_aviso(client):
    assert "Pronto compartiremos novedades." in client.get("/").get_data(
        as_text=True
    )


def test_noticias_muestra_solo_las_publicadas(client, sesion):
    sesion("administrador")
    _publicar(client, "Feria visible")
    _publicar(client, "Borrador oculto", boton="borrador")
    html = client.get("/").get_data(as_text=True)
    assert "Feria visible" in html
    assert "Borrador oculto" not in html
    assert "Pronto compartiremos novedades." not in html


def test_informacion_para_las_familias(client):
    _crear_seccion(client, "requisitos_matricula", "Requisitos de matrícula", "Copia de cédula.")
    _crear_seccion(client, "informacion_general", "Información general", "Clases de 7:00 a 12:00.")
    html = client.get("/").get_data(as_text=True)
    assert 'id="informacion"' in html
    assert "Requisitos de matrícula" in html
    assert "Copia de cédula." in html
    assert "Clases de 7:00 a 12:00." in html


def test_sin_informacion_no_se_muestra_la_seccion(client):
    assert 'id="informacion"' not in client.get("/").get_data(as_text=True)


def test_contacto_aparece_en_el_pie(client):
    _crear_seccion(client, "contacto", "Contacto", "Teléfono: (507) 6841-6290")
    html = client.get("/").get_data(as_text=True)
    assert "Teléfono: (507) 6841-6290" in html


def test_el_contenido_editable_se_escapa(client):
    _crear_seccion(client, "informacion_general", "General", "<script>alert(1)</script>")
    html = client.get("/").get_data(as_text=True)
    assert "<script>alert(1)</script>" not in html
    assert "&lt;script&gt;" in html

def test_las_imagenes_de_noticias_se_pueden_ampliar(client, sesion):
    sesion("administrador")
    _publicar(client, "Feria visible")
    html = client.get("/").get_data(as_text=True)
    assert 'aria-label="Ampliar imagen: Feria visible"' in html


def test_las_fotos_de_instalaciones_se_pueden_ampliar(client):
    html = client.get("/").get_data(as_text=True)
    assert html.count("data-ampliar") == 7


def test_la_pagina_incluye_el_visor_de_imagenes(client):
    html = client.get("/").get_data(as_text=True)
    assert '<dialog class="visor" id="visor"' in html

def test_la_cabecera_muestra_la_insignia_de_la_escuela(client):
    html = client.get("/").get_data(as_text=True)
    assert "img/logo.png" in html
    assert client.get("/static/img/logo.png").status_code == 200

def test_el_login_permite_volver_al_sitio_publico(client):
    html = client.get("/admin/reportes", follow_redirects=True).get_data(
        as_text=True
    )
    assert "Volver al sitio" in html
    assert 'href="/"' in html