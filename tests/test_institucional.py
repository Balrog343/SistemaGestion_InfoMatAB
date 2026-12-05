import pytest

from app.extensions import db
from app.models.informacion_institucional import InformacionInstitucional

URL = "/admin/institucional"


@pytest.fixture
def id_seccion(app):
    """Una sección de ejemplo; devuelve su id."""
    with app.app_context():
        seccion = InformacionInstitucional(
            clave="requisitos_matricula",
            titulo="Nuestra misión",
            contenido="Formar con valores.",
        )
        db.session.add(seccion)
        db.session.commit()
        return seccion.id


def _leer(app, id_seccion):
    with app.app_context():
        seccion = db.session.get(InformacionInstitucional, id_seccion)
        return seccion.titulo, seccion.contenido, seccion.id_usuario


# --- Acceso -----------------------------------------------------------------

@pytest.mark.parametrize("ruta", [f"{URL}/", f"{URL}/1/editar"])
def test_rutas_exigen_sesion(client, ruta):
    respuesta = client.get(ruta)
    assert respuesta.status_code == 302
    assert "login" in respuesta.headers["Location"].lower()


def test_encargado_no_ve_la_lista_ni_el_formulario(client, sesion, id_seccion):
    sesion("encargado")
    assert client.get(f"{URL}/").status_code == 403
    assert client.get(f"{URL}/{id_seccion}/editar").status_code == 403


def test_encargado_no_puede_modificar(client, app, sesion, id_seccion):
    sesion("encargado")
    respuesta = client.post(
        f"{URL}/{id_seccion}/editar",
        data={"titulo": "Cambiado", "contenido": "Cambiado"},
    )
    assert respuesta.status_code == 403
    titulo, contenido, id_usuario = _leer(app, id_seccion)
    assert titulo == "Nuestra misión"
    assert contenido == "Formar con valores."
    assert id_usuario is None


# --- Funcionamiento -----------------------------------------------------------

def test_administrador_ve_las_secciones(client, sesion, id_seccion):
    sesion("administrador")
    html = client.get(f"{URL}/").get_data(as_text=True)
    assert "Nuestra misión" in html
    assert f"{URL}/{id_seccion}/editar" in html


def test_administrador_edita_y_queda_registrado_quien_lo_hizo(
    client, app, sesion, id_seccion
):
    sesion("administrador")
    respuesta = client.post(
        f"{URL}/{id_seccion}/editar",
        data={
            "titulo": "  Nueva misión  ",
            "contenido": "  Primera línea\nSegunda línea  ",
        },
    )
    assert respuesta.status_code == 302
    titulo, contenido, id_usuario = _leer(app, id_seccion)
    assert titulo == "Nueva misión"
    assert contenido == "Primera línea\nSegunda línea"
    assert id_usuario is not None


def test_el_cambio_se_ve_en_el_sitio_publico(client, sesion, id_seccion):
    sesion("administrador")
    client.post(
        f"{URL}/{id_seccion}/editar",
        data={"titulo": "Título nuevo", "contenido": "Contenido nuevo"},
    )
    html = client.get("/").get_data(as_text=True)
    assert "Título nuevo" in html
    assert "Contenido nuevo" in html


# --- Validación ---------------------------------------------------------------

def test_campos_vacios_no_se_guardan(client, app, sesion, id_seccion):
    sesion("administrador")
    respuesta = client.post(
        f"{URL}/{id_seccion}/editar", data={"titulo": "   ", "contenido": ""}
    )
    assert respuesta.status_code == 200
    html = respuesta.get_data(as_text=True)
    assert "El título es obligatorio." in html
    assert "El contenido es obligatorio." in html
    assert _leer(app, id_seccion)[:2] == ("Nuestra misión", "Formar con valores.")


def test_contenido_demasiado_largo_no_se_guarda(client, app, sesion, id_seccion):
    sesion("administrador")
    respuesta = client.post(
        f"{URL}/{id_seccion}/editar",
        data={"titulo": "Misión", "contenido": "x" * 2001},
    )
    assert respuesta.status_code == 200
    assert "Máximo 2000 caracteres." in respuesta.get_data(as_text=True)
    assert _leer(app, id_seccion)[1] == "Formar con valores."


def test_seccion_inexistente_devuelve_404(client, sesion):
    sesion("administrador")
    assert client.get(f"{URL}/9999/editar").status_code == 404