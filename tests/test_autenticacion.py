import pytest
from sqlalchemy import select

from app.extensions import db
from app.models import Usuario
from app.services.seguridad import validar_password
from flask import url_for

CLAVE_INCORRECTA = "ClaveIncorrecta99"


def _leer_usuario(app, nombre_usuario):
    with app.app_context():
        usuario = db.session.scalar(
            select(Usuario).where(Usuario.nombre_usuario == nombre_usuario)
        )
        return {
            "password_hash": usuario.password_hash,
            "intentos_fallidos": usuario.intentos_fallidos,
            "bloqueado_hasta": usuario.bloqueado_hasta,
            "ultimo_acceso": usuario.ultimo_acceso,
        }


# ---------- Inicio y cierre de sesión ----------

def test_login_correcto_redirige_al_panel(app, client, crear_usuario, login):
    crear_usuario("directora", "administrador")
    respuesta = login("directora")
    assert respuesta.status_code == 302
    assert respuesta.headers["Location"].endswith("/admin/")
    assert _leer_usuario(app, "directora")["ultimo_acceso"] is not None
    panel = client.get("/admin/")
    assert panel.status_code == 200
    assert "Panel principal" in panel.get_data(as_text=True)


def test_login_acepta_usuario_en_mayusculas(crear_usuario, login):
    crear_usuario("directora", "administrador")
    assert login("DIRECTORA").status_code == 302


def test_logout_cierra_la_sesion(client, crear_usuario, login):
    crear_usuario("directora", "administrador")
    login("directora")
    respuesta = client.post("/auth/logout")
    assert respuesta.status_code == 302
    assert "/auth/login" in respuesta.headers["Location"]
    assert client.get("/admin/").status_code == 302


def test_logout_no_acepta_get(client, crear_usuario, login):
    crear_usuario("directora", "administrador")
    login("directora")
    assert client.get("/auth/logout").status_code == 405


# ---------- Contraseñas incorrectas ----------

def test_contrasena_incorrecta_muestra_mensaje_generico(client, crear_usuario, login):
    crear_usuario("directora", "administrador")
    respuesta = login("directora", CLAVE_INCORRECTA)
    assert respuesta.status_code == 200
    assert "Usuario o contraseña incorrectos" in respuesta.get_data(as_text=True)
    assert client.get("/admin/").status_code == 302


def test_usuario_inexistente_muestra_el_mismo_mensaje(login):
    respuesta = login("noexiste", CLAVE_INCORRECTA)
    assert respuesta.status_code == 200
    assert "Usuario o contraseña incorrectos" in respuesta.get_data(as_text=True)


def test_usuario_desactivado_no_puede_entrar(client, crear_usuario, login):
    crear_usuario("baja", "encargado", activo=False)
    respuesta = login("baja")
    assert "Usuario o contraseña incorrectos" in respuesta.get_data(as_text=True)
    assert client.get("/admin/").status_code == 302


def test_bloqueo_tras_cinco_intentos_fallidos(app, client, crear_usuario, login, clave_valida):
    crear_usuario("directora", "administrador")
    for _ in range(5):
        login("directora", CLAVE_INCORRECTA)
    assert _leer_usuario(app, "directora")["bloqueado_hasta"] is not None
    respuesta = login("directora", clave_valida)
    assert "Demasiados intentos fallidos" in respuesta.get_data(as_text=True)
    assert client.get("/admin/").status_code == 302


def test_acceso_correcto_reinicia_el_contador(app, crear_usuario, login):
    crear_usuario("directora", "administrador")
    for _ in range(3):
        login("directora", CLAVE_INCORRECTA)
    assert _leer_usuario(app, "directora")["intentos_fallidos"] == 3
    login("directora")
    assert _leer_usuario(app, "directora")["intentos_fallidos"] == 0


# ---------- Protección de rutas ----------

@pytest.mark.parametrize("ruta", ["/admin/", "/admin/reportes"])
def test_rutas_privadas_exigen_sesion(client, ruta):
    respuesta = client.get(ruta)
    assert respuesta.status_code == 302
    assert "/auth/login" in respuesta.headers["Location"]


def test_paginas_publicas_son_accesibles(client):
    assert client.get("/").status_code == 200
    assert client.get("/auth/login").status_code == 200


def test_redireccion_externa_se_ignora(client, crear_usuario, clave_valida):
    crear_usuario("directora", "administrador")
    respuesta = client.post(
        "/auth/login?next=https://sitio-externo.example",
        data={"nombre_usuario": "directora", "password": clave_valida},
    )
    assert "sitio-externo" not in respuesta.headers["Location"]
    assert respuesta.headers["Location"].endswith("/admin/")


@pytest.mark.parametrize("destino", ["/%09/sitio-externo.example", "/%0A/sitio-externo.example"])
def test_redireccion_con_caracteres_de_control_se_ignora(client, crear_usuario, clave_valida, destino):
    # El navegador quita tabuladores y saltos de línea: "/\t/sitio" se volvería "//sitio".
    crear_usuario("directora", "administrador")
    respuesta = client.post(
        f"/auth/login?next={destino}",
        data={"nombre_usuario": "directora", "password": clave_valida},
    )
    assert respuesta.status_code == 302
    assert respuesta.headers["Location"].endswith("/admin/")


def test_redireccion_interna_se_respeta(client, crear_usuario, clave_valida):
    crear_usuario("directora", "administrador")
    respuesta = client.post(
        "/auth/login?next=/admin/reportes",
        data={"nombre_usuario": "directora", "password": clave_valida},
    )
    assert respuesta.headers["Location"].endswith("/admin/reportes")


def test_panel_no_se_guarda_en_cache(client, crear_usuario, login):
    crear_usuario("directora", "administrador")
    login("directora")
    assert "no-store" in client.get("/admin/").headers["Cache-Control"]


def test_pagina_404_personalizada(client):
    respuesta = client.get("/no-existe")
    assert respuesta.status_code == 404
    assert "La página solicitada no existe" in respuesta.get_data(as_text=True)


# ---------- Permisos por rol ----------

def test_encargado_recibe_403_en_reportes(client, crear_usuario, login):
    crear_usuario("encargado1", "encargado")
    login("encargado1")
    assert client.get("/admin/reportes").status_code == 403


def test_administrador_accede_a_reportes(client, crear_usuario, login):
    crear_usuario("directora", "administrador")
    login("directora")
    assert client.get("/admin/reportes").status_code == 200


@pytest.mark.parametrize("rol, ve_reportes", [("administrador", True), ("encargado", False)])
def test_menu_de_reportes_segun_rol(client, crear_usuario, login, rol, ve_reportes):
    crear_usuario("usuario1", rol)
    login("usuario1")
    html = client.get("/admin/").get_data(as_text=True)
    assert ("/admin/reportes" in html) is ve_reportes


# ---------- Almacenamiento y validación de contraseñas ----------

def test_contrasena_se_guarda_como_hash(app, crear_usuario, clave_valida):
    crear_usuario("directora", "administrador")
    hash_guardado = _leer_usuario(app, "directora")["password_hash"]
    assert hash_guardado.startswith("scrypt:")
    assert clave_valida not in hash_guardado


@pytest.mark.parametrize(
    "clave, valida",
    [
        ("ClaveSegura2026", True),
        ("Corta1", False),
        ("SoloLetrasLargas", False),
        ("123456789012", False),
    ],
)
def test_validacion_de_contrasenas(clave, valida):
    assert (validar_password(clave) == []) is valida

def _inicio_del_panel(client):
    with client.application.test_request_context():
        ruta = url_for("admin.dashboard")
    return client.get(ruta).get_data(as_text=True)


def test_el_menu_muestra_directora_para_el_administrador(client, sesion):
    sesion("administrador")
    html = _inicio_del_panel(client)
    assert '<span class="navbar-text me-3">Directora</span>' in html


def test_el_menu_muestra_encargado_para_el_encargado(client, sesion):
    sesion("encargado")
    html = _inicio_del_panel(client)
    assert '<span class="navbar-text me-3">Encargado</span>' in html