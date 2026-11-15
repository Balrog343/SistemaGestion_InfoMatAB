from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from app.extensions import db
from app.models import Acudiente, Estudiante, Matricula, Nivel, Usuario
from tests.utilidades import fecha_hace

URL = "/admin/estudiantes"


def datos_validos(**cambios):
    datos = {
        "tipo_documento": "cedula_juvenil",
        "numero_documento": "E-8-1000",
        "nombres": "Ana",
        "apellidos": "Pérez",
        "fecha_nacimiento": fecha_hace(8).isoformat(),
    }
    datos.update(cambios)
    return datos


def _leer(app, numero):
    with app.app_context():
        e = db.session.scalar(select(Estudiante).where(Estudiante.numero_documento == numero))
        if e is None:
            return None
        return {
            "id": e.id,
            "id_acudiente": e.id_acudiente,
            "fecha_nacimiento": e.fecha_nacimiento,
        }


def _contar(app, modelo=Estudiante):
    with app.app_context():
        return db.session.scalar(select(func.count()).select_from(modelo))


# ---------- Acceso ----------

@pytest.mark.parametrize(
    "ruta", [URL + "/", URL + "/nuevo", URL + "/seleccionar-acudiente"]
)
def test_rutas_exigen_sesion(client, ruta):
    respuesta = client.get(ruta)
    assert respuesta.status_code == 302
    assert "/auth/login" in respuesta.headers["Location"]


# ---------- Registro ----------

def test_registrar_estudiante_valido(app, client, sesion, crear_acudiente):
    id_acudiente = crear_acudiente()
    sesion()
    respuesta = client.post(f"{URL}/nuevo?acudiente={id_acudiente}", data=datos_validos())
    assert respuesta.status_code == 302
    guardado = _leer(app, "E-8-1000")
    assert guardado is not None
    assert guardado["id_acudiente"] == id_acudiente
    assert respuesta.headers["Location"].endswith(f"{URL}/{guardado['id']}")


def test_nuevo_sin_acudiente_redirige_a_seleccion(client, sesion):
    sesion()
    respuesta = client.get(URL + "/nuevo")
    assert respuesta.status_code == 302
    assert respuesta.headers["Location"].endswith(URL + "/seleccionar-acudiente")


def test_nuevo_con_acudiente_inexistente_redirige_a_seleccion(client, sesion):
    sesion()
    respuesta = client.get(URL + "/nuevo?acudiente=99999")
    assert respuesta.status_code == 302
    assert respuesta.headers["Location"].endswith(URL + "/seleccionar-acudiente")


def test_formulario_muestra_al_acudiente(client, sesion, crear_acudiente):
    id_acudiente = crear_acudiente()
    sesion()
    html = client.get(f"{URL}/nuevo?acudiente={id_acudiente}").get_data(as_text=True)
    assert "María Pérez" in html


def test_documento_se_guarda_normalizado(app, client, sesion, crear_acudiente):
    id_acudiente = crear_acudiente()
    sesion()
    client.post(
        f"{URL}/nuevo?acudiente={id_acudiente}",
        data=datos_validos(numero_documento=" e - 8 - 2000 "),
    )
    assert _leer(app, "E-8-2000") is not None


def test_rechaza_documento_duplicado_con_otro_formato(app, client, sesion, crear_acudiente, crear_estudiante):
    id_acudiente = crear_acudiente()
    crear_estudiante(id_acudiente, numero="E-8-1000")
    sesion()
    respuesta = client.post(
        f"{URL}/nuevo?acudiente={id_acudiente}", data=datos_validos(numero_documento="E81000")
    )
    assert respuesta.status_code == 200
    assert "Ya existe un estudiante" in respuesta.get_data(as_text=True)
    assert _contar(app) == 1


@pytest.mark.parametrize("numero", ["N/A", "12#45", "AB", "8--123"])
def test_rechaza_documento_invalido(app, client, sesion, crear_acudiente, numero):
    id_acudiente = crear_acudiente()
    sesion()
    respuesta = client.post(
        f"{URL}/nuevo?acudiente={id_acudiente}", data=datos_validos(numero_documento=numero)
    )
    assert respuesta.status_code == 200
    assert _contar(app) == 0


def test_rechaza_fecha_futura(app, client, sesion, crear_acudiente):
    id_acudiente = crear_acudiente()
    sesion()
    futura = (date.today() + timedelta(days=1)).isoformat()
    respuesta = client.post(
        f"{URL}/nuevo?acudiente={id_acudiente}", data=datos_validos(fecha_nacimiento=futura)
    )
    assert respuesta.status_code == 200
    assert "no puede ser futura" in respuesta.get_data(as_text=True)
    assert _contar(app) == 0


@pytest.mark.parametrize("anios", [2, 16])
def test_rechaza_edad_fuera_de_rango(app, client, sesion, crear_acudiente, anios):
    id_acudiente = crear_acudiente()
    sesion()
    respuesta = client.post(
        f"{URL}/nuevo?acudiente={id_acudiente}",
        data=datos_validos(fecha_nacimiento=fecha_hace(anios).isoformat()),
    )
    assert respuesta.status_code == 200
    assert "entre 3 y 15" in respuesta.get_data(as_text=True)
    assert _contar(app) == 0


def test_un_acudiente_puede_tener_varios_estudiantes(app, client, sesion, crear_acudiente):
    id_acudiente = crear_acudiente()
    sesion()
    client.post(f"{URL}/nuevo?acudiente={id_acudiente}", data=datos_validos())
    client.post(
        f"{URL}/nuevo?acudiente={id_acudiente}",
        data=datos_validos(numero_documento="E-8-1001", nombres="Luis"),
    )
    assert _leer(app, "E-8-1000")["id_acudiente"] == id_acudiente
    assert _leer(app, "E-8-1001")["id_acudiente"] == id_acudiente
    html = client.get(f"/admin/acudientes/{id_acudiente}").get_data(as_text=True)
    assert "Pérez, Ana" in html
    assert "Pérez, Luis" in html


# ---------- Flujo con acudiente nuevo ----------

def _datos_acudiente():
    return {
        "tipo_documento": "cedula",
        "numero_documento": "8-123-456",
        "nombres": "María",
        "apellidos": "Pérez",
        "fecha_nacimiento": "1985-05-20",
        "telefono_principal": "6000-0000",
        "telefono_secundario": "",
    }


def test_registrar_acudiente_nuevo_continua_con_el_estudiante(app, client, sesion):
    sesion()
    respuesta = client.post(
        "/admin/acudientes/nuevo?siguiente=estudiante", data=_datos_acudiente()
    )
    with app.app_context():
        id_acudiente = db.session.scalar(select(Acudiente.id))
    assert respuesta.status_code == 302
    assert respuesta.headers["Location"].endswith(f"{URL}/nuevo?acudiente={id_acudiente}")


def test_registrar_acudiente_nuevo_para_cambiar_acudiente(client, sesion):
    sesion()
    respuesta = client.post(
        "/admin/acudientes/nuevo?siguiente=cambiar-5", data=_datos_acudiente()
    )
    assert respuesta.status_code == 302
    assert f"{URL}/5/cambiar-acudiente" in respuesta.headers["Location"]
    assert "q=8-123-456" in respuesta.headers["Location"]


def test_seleccionar_acudiente_ofrece_enlace_para_continuar(client, sesion, crear_acudiente):
    id_acudiente = crear_acudiente()
    sesion()
    html = client.get(URL + "/seleccionar-acudiente?q=perez").get_data(as_text=True)
    assert "Pérez" in html
    assert f"{URL}/nuevo?acudiente={id_acudiente}" in html


# ---------- Edición ----------

def test_editar_corrige_fecha_de_nacimiento_y_edad(app, client, sesion, crear_acudiente, crear_estudiante):
    id_estudiante = crear_estudiante(crear_acudiente())
    sesion()
    nueva = fecha_hace(10)
    respuesta = client.post(
        f"{URL}/{id_estudiante}/editar", data=datos_validos(fecha_nacimiento=nueva.isoformat())
    )
    assert respuesta.status_code == 302
    assert _leer(app, "E-8-1000")["fecha_nacimiento"] == nueva
    assert "10 años" in client.get(f"{URL}/{id_estudiante}").get_data(as_text=True)


def test_editar_permite_conservar_su_propio_documento(client, sesion, crear_acudiente, crear_estudiante):
    id_estudiante = crear_estudiante(crear_acudiente())
    sesion()
    respuesta = client.post(f"{URL}/{id_estudiante}/editar", data=datos_validos(nombres="Ana María"))
    assert respuesta.status_code == 302


def test_editar_rechaza_documento_de_otro_estudiante(client, sesion, crear_acudiente, crear_estudiante):
    id_acudiente = crear_acudiente()
    crear_estudiante(id_acudiente, numero="E-8-1000")
    id_segundo = crear_estudiante(id_acudiente, numero="E-8-1001", nombres="Luis")
    sesion()
    respuesta = client.post(
        f"{URL}/{id_segundo}/editar", data=datos_validos(numero_documento="E-8-1000")
    )
    assert respuesta.status_code == 200
    assert "Ya existe un estudiante" in respuesta.get_data(as_text=True)


# ---------- Cambio de acudiente ----------

def test_cambiar_acudiente_no_elimina_al_anterior(app, client, sesion, crear_acudiente, crear_estudiante):
    primero = crear_acudiente(numero="8-123-456")
    segundo = crear_acudiente(numero="4-111-222", nombres="Luis", apellidos="Gómez")
    id_estudiante = crear_estudiante(primero)
    sesion()
    respuesta = client.post(f"{URL}/{id_estudiante}/cambiar-acudiente/{segundo}")
    assert respuesta.status_code == 302
    assert _leer(app, "E-8-1000")["id_acudiente"] == segundo
    assert _contar(app, Acudiente) == 2


def test_cambiar_acudiente_no_afecta_a_los_hermanos(app, client, sesion, crear_acudiente, crear_estudiante):
    primero = crear_acudiente(numero="8-123-456")
    segundo = crear_acudiente(numero="4-111-222", nombres="Luis", apellidos="Gómez")
    id_estudiante = crear_estudiante(primero, numero="E-8-1000")
    crear_estudiante(primero, numero="E-8-1001", nombres="Luis")
    sesion()
    client.post(f"{URL}/{id_estudiante}/cambiar-acudiente/{segundo}")
    assert _leer(app, "E-8-1001")["id_acudiente"] == primero


def test_cambiar_al_mismo_acudiente_no_hace_cambios(app, client, sesion, crear_acudiente, crear_estudiante):
    id_acudiente = crear_acudiente()
    id_estudiante = crear_estudiante(id_acudiente)
    sesion()
    respuesta = client.post(f"{URL}/{id_estudiante}/cambiar-acudiente/{id_acudiente}")
    assert respuesta.status_code == 302
    assert _leer(app, "E-8-1000")["id_acudiente"] == id_acudiente


def test_pagina_de_cambio_muestra_la_busqueda(client, sesion, crear_acudiente, crear_estudiante):
    primero = crear_acudiente(numero="8-123-456")
    crear_acudiente(numero="4-111-222", nombres="Luis", apellidos="Gómez")
    id_estudiante = crear_estudiante(primero)
    sesion()
    html = client.get(f"{URL}/{id_estudiante}/cambiar-acudiente?q=gomez").get_data(as_text=True)
    assert "Gómez" in html
    assert "Asignar" in html


def test_cambiar_acudiente_exige_post(client, sesion, crear_acudiente, crear_estudiante):
    id_acudiente = crear_acudiente()
    id_estudiante = crear_estudiante(id_acudiente)
    sesion()
    assert client.get(f"{URL}/{id_estudiante}/cambiar-acudiente/{id_acudiente}").status_code == 405


# ---------- Consulta y búsqueda ----------

def test_detalle_muestra_datos_y_acudiente(client, sesion, crear_acudiente, crear_estudiante):
    id_estudiante = crear_estudiante(crear_acudiente())
    sesion()
    html = client.get(f"{URL}/{id_estudiante}").get_data(as_text=True)
    assert "Ana Pérez" in html
    assert "María Pérez" in html
    assert "Sin matrículas registradas" in html


def test_detalle_inexistente_devuelve_404(client, sesion):
    sesion()
    assert client.get(f"{URL}/99999").status_code == 404


def test_busqueda_ignora_tildes_y_mayusculas(client, sesion, crear_acudiente, crear_estudiante):
    crear_estudiante(crear_acudiente())
    sesion()
    assert "Pérez" in client.get(URL + "/?q=perez").get_data(as_text=True)
    assert "Pérez" in client.get(URL + "/?q=ANA").get_data(as_text=True)


def test_busqueda_por_documento_sin_guiones(client, sesion, crear_acudiente, crear_estudiante):
    crear_estudiante(crear_acudiente())
    sesion()
    assert "Pérez" in client.get(URL + "/?q=E81000").get_data(as_text=True)


def test_busqueda_sin_resultados(client, sesion, crear_acudiente, crear_estudiante):
    crear_estudiante(crear_acudiente())
    sesion()
    assert "No se encontraron estudiantes" in client.get(URL + "/?q=zzzz").get_data(as_text=True)


def test_paginacion(client, sesion, crear_acudiente, crear_estudiante):
    id_acudiente = crear_acudiente()
    for i in range(16):
        crear_estudiante(id_acudiente, numero=f"E-8-{2000 + i}", nombres=f"Nombre{i:02d}", apellidos="Prueba")
    sesion()
    pagina1 = client.get(URL + "/").get_data(as_text=True)
    pagina2 = client.get(URL + "/?page=2").get_data(as_text=True)
    assert "16 resultado(s)" in pagina1
    assert "Nombre15" not in pagina1
    assert "Nombre15" in pagina2


# ---------- Eliminación ----------

def test_encargado_no_puede_eliminar(app, client, sesion, crear_acudiente, crear_estudiante):
    id_estudiante = crear_estudiante(crear_acudiente())
    sesion("encargado")
    assert client.post(f"{URL}/{id_estudiante}/eliminar").status_code == 403
    assert _contar(app) == 1


def test_administrador_elimina_estudiante_sin_matriculas(app, client, sesion, crear_acudiente, crear_estudiante):
    id_estudiante = crear_estudiante(crear_acudiente())
    sesion("administrador")
    assert client.post(f"{URL}/{id_estudiante}/eliminar").status_code == 302
    assert _contar(app) == 0


def test_no_se_elimina_estudiante_con_matriculas(app, client, sesion, crear_acudiente, crear_estudiante):
    id_estudiante = crear_estudiante(crear_acudiente())
    sesion("administrador")
    with app.app_context():
        usuario = db.session.scalar(
            select(Usuario).where(Usuario.nombre_usuario == "usuario_prueba")
        )
        nivel = Nivel(nombre="Primer Grado", orden=3)
        db.session.add(nivel)
        db.session.flush()
        db.session.add(
            Matricula(
                id_estudiante=id_estudiante,
                anio=date.today().year,
                id_nivel=nivel.id,
                id_usuario=usuario.id,
                fecha_matricula=date.today(),
                estado_pago="pendiente",
            )
        )
        db.session.commit()
    respuesta = client.post(f"{URL}/{id_estudiante}/eliminar")
    assert respuesta.status_code == 302
    assert _contar(app) == 1
    html = client.get(f"{URL}/{id_estudiante}").get_data(as_text=True)
    assert "Primer Grado" in html
    assert "Pago pendiente" in html