import re
from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from app.extensions import db
from app.models import Estudiante, Matricula, Usuario
from app.services.matriculas import anio_sugerido, nivel_sugerido
from tests.utilidades import fecha_hace

URL = "/admin/matriculas"
HOY = date.today()


def datos(id_nivel, **cambios):
    base = {
        "anio": str(HOY.year),
        "id_nivel": str(id_nivel),
        "fecha_matricula": HOY.isoformat(),
        "estado_pago": "pendiente",
        "observaciones": "",
    }
    base.update(cambios)
    return base


def datos_pagado(id_nivel, **cambios):
    base = datos(
        id_nivel,
        estado_pago="pagado",
        numero_recibo="R-1001",
        fecha_pago=HOY.isoformat(),
    )
    base.update(cambios)
    return base


def _leer(app, id_estudiante, anio=None):
    with app.app_context():
        m = db.session.scalar(
            select(Matricula).where(
                Matricula.id_estudiante == id_estudiante,
                Matricula.anio == (anio or HOY.year),
            )
        )
        if m is None:
            return None
        return {
            "id": m.id,
            "id_nivel": m.id_nivel,
            "id_usuario": m.id_usuario,
            "estado_pago": m.estado_pago,
            "fecha_pago": m.fecha_pago,
            "numero_recibo": m.numero_recibo,
            "observaciones": m.observaciones,
        }


def _contar(app, modelo=Matricula):
    with app.app_context():
        return db.session.scalar(select(func.count()).select_from(modelo))


@pytest.fixture
def contexto(crear_acudiente, crear_estudiante, crear_niveles):
    id_acudiente = crear_acudiente()
    id_estudiante = crear_estudiante(id_acudiente)
    return {"acudiente": id_acudiente, "estudiante": id_estudiante, "niveles": crear_niveles}


# ---------- Acceso ----------

@pytest.mark.parametrize(
    "ruta", [URL + "/", URL + "/nueva", URL + "/nueva/1", URL + "/1", URL + "/1/editar"]
)
def test_rutas_exigen_sesion(client, ruta):
    respuesta = client.get(ruta)
    assert respuesta.status_code == 302
    assert "/auth/login" in respuesta.headers["Location"]


# ---------- Búsqueda del estudiante ----------

def test_buscar_estudiante_por_cedula(client, sesion, contexto):
    sesion()
    html = client.get(URL + "/nueva?q=E81000").get_data(as_text=True)
    assert "Pérez, Ana" in html
    assert f"{URL}/nueva/{contexto['estudiante']}" in html


def test_buscar_sin_resultados_ofrece_registrar_estudiante(client, sesion, contexto):
    sesion()
    html = client.get(URL + "/nueva?q=zzzz").get_data(as_text=True)
    assert "No se encontró" in html
    assert "despues=matricula" in html


def test_formulario_de_estudiante_inexistente_devuelve_404(client, sesion):
    sesion()
    assert client.get(URL + "/nueva/99999").status_code == 404


def test_formulario_muestra_estudiante_y_acudiente(client, sesion, contexto):
    sesion()
    html = client.get(f"{URL}/nueva/{contexto['estudiante']}").get_data(as_text=True)
    assert "Ana Pérez" in html
    assert "María Pérez" in html


# ---------- Registro ----------

def test_registrar_matricula_pendiente(app, client, sesion, contexto):
    sesion()
    nivel = contexto["niveles"][4]
    respuesta = client.post(
        f"{URL}/nueva/{contexto['estudiante']}",
        data=datos(nivel, observaciones="Falta la copia del acta"),
    )
    assert respuesta.status_code == 302
    guardada = _leer(app, contexto["estudiante"])
    assert guardada["id_nivel"] == nivel
    assert guardada["estado_pago"] == "pendiente"
    assert guardada["fecha_pago"] is None
    assert guardada["numero_recibo"] is None
    assert guardada["observaciones"] == "Falta la copia del acta"
    assert respuesta.headers["Location"].endswith(f"{URL}/{guardada['id']}")
    with app.app_context():
        id_usuario = db.session.scalar(
            select(Usuario.id).where(Usuario.nombre_usuario == "usuario_prueba")
        )
    assert guardada["id_usuario"] == id_usuario


def test_registrar_matricula_pagada(app, client, sesion, contexto):
    sesion()
    respuesta = client.post(
        f"{URL}/nueva/{contexto['estudiante']}", data=datos_pagado(contexto["niveles"][4])
    )
    assert respuesta.status_code == 302
    guardada = _leer(app, contexto["estudiante"])
    assert guardada["estado_pago"] == "pagado"
    assert guardada["numero_recibo"] == "R-1001"
    assert guardada["fecha_pago"] == HOY


def test_recibo_se_guarda_normalizado(app, client, sesion, contexto):
    sesion()
    client.post(
        f"{URL}/nueva/{contexto['estudiante']}",
        data=datos_pagado(contexto["niveles"][4], numero_recibo=" r-1001 "),
    )
    assert _leer(app, contexto["estudiante"])["numero_recibo"] == "R-1001"


def test_pagada_sin_recibo_se_rechaza(app, client, sesion, contexto):
    sesion()
    respuesta = client.post(
        f"{URL}/nueva/{contexto['estudiante']}",
        data=datos_pagado(contexto["niveles"][4], numero_recibo=""),
    )
    assert respuesta.status_code == 200
    assert "Ingrese el número de recibo" in respuesta.get_data(as_text=True)
    assert _contar(app) == 0


def test_pagada_sin_fecha_de_pago_se_rechaza(app, client, sesion, contexto):
    sesion()
    respuesta = client.post(
        f"{URL}/nueva/{contexto['estudiante']}",
        data=datos_pagado(contexto["niveles"][4], fecha_pago=""),
    )
    assert respuesta.status_code == 200
    assert "Ingrese la fecha de pago" in respuesta.get_data(as_text=True)
    assert _contar(app) == 0


def test_pendiente_ignora_recibo_y_fecha_de_pago(app, client, sesion, contexto):
    sesion()
    client.post(
        f"{URL}/nueva/{contexto['estudiante']}",
        data=datos(contexto["niveles"][4], numero_recibo="R-9", fecha_pago=HOY.isoformat()),
    )
    guardada = _leer(app, contexto["estudiante"])
    assert guardada["estado_pago"] == "pendiente"
    assert guardada["numero_recibo"] is None
    assert guardada["fecha_pago"] is None


def test_recibo_duplicado_en_otra_matricula_se_rechaza(
    app, client, sesion, contexto, crear_estudiante, crear_matricula
):
    otro = crear_estudiante(contexto["acudiente"], numero="E-8-1001", nombres="Luis")
    crear_matricula(
        otro, contexto["niveles"][4], anio=HOY.year - 1,
        estado="pagado", recibo="R-1001", fecha_pago=HOY,
    )
    sesion()
    respuesta = client.post(
        f"{URL}/nueva/{contexto['estudiante']}", data=datos_pagado(contexto["niveles"][4])
    )
    assert respuesta.status_code == 200
    assert "ya está registrado" in respuesta.get_data(as_text=True)
    assert _contar(app) == 1


def test_recibo_con_formato_invalido_se_rechaza(app, client, sesion, contexto):
    sesion()
    respuesta = client.post(
        f"{URL}/nueva/{contexto['estudiante']}",
        data=datos_pagado(contexto["niveles"][4], numero_recibo="R#1"),
    )
    assert respuesta.status_code == 200
    assert _contar(app) == 0


def test_rechaza_fecha_de_matricula_futura(app, client, sesion, contexto):
    sesion()
    futura = (HOY + timedelta(days=1)).isoformat()
    respuesta = client.post(
        f"{URL}/nueva/{contexto['estudiante']}",
        data=datos(contexto["niveles"][4], fecha_matricula=futura),
    )
    assert respuesta.status_code == 200
    assert "no puede ser futura" in respuesta.get_data(as_text=True)
    assert _contar(app) == 0


def test_rechaza_fecha_de_pago_futura(app, client, sesion, contexto):
    sesion()
    futura = (HOY + timedelta(days=1)).isoformat()
    respuesta = client.post(
        f"{URL}/nueva/{contexto['estudiante']}",
        data=datos_pagado(contexto["niveles"][4], fecha_pago=futura),
    )
    assert respuesta.status_code == 200
    assert _contar(app) == 0


def test_rechaza_matricula_anterior_al_nacimiento(app, client, sesion, contexto):
    sesion()
    respuesta = client.post(
        f"{URL}/nueva/{contexto['estudiante']}",
        data=datos(contexto["niveles"][4], fecha_matricula=fecha_hace(9).isoformat()),
    )
    assert respuesta.status_code == 200
    assert "anterior al nacimiento" in respuesta.get_data(as_text=True)
    assert _contar(app) == 0


def test_rechaza_nivel_vacio(app, client, sesion, contexto):
    sesion()
    respuesta = client.post(f"{URL}/nueva/{contexto['estudiante']}", data=datos(""))
    assert respuesta.status_code == 200
    assert "Seleccione el nivel" in respuesta.get_data(as_text=True)
    assert _contar(app) == 0


def test_rechaza_anio_fuera_de_la_lista(app, client, sesion, contexto):
    sesion()
    respuesta = client.post(
        f"{URL}/nueva/{contexto['estudiante']}",
        data=datos(contexto["niveles"][4], anio="1999"),
    )
    assert respuesta.status_code == 200
    assert _contar(app) == 0


def test_observaciones_limite_de_500_caracteres(app, client, sesion, contexto):
    sesion()
    nivel = contexto["niveles"][4]
    rechazada = client.post(
        f"{URL}/nueva/{contexto['estudiante']}", data=datos(nivel, observaciones="a" * 501)
    )
    assert rechazada.status_code == 200
    assert _contar(app) == 0
    aceptada = client.post(
        f"{URL}/nueva/{contexto['estudiante']}", data=datos(nivel, observaciones="a" * 500)
    )
    assert aceptada.status_code == 302


# ---------- Una matrícula por año; repetir grado ----------

def test_rechaza_segunda_matricula_del_mismo_anio(
    app, client, sesion, contexto, crear_matricula
):
    id_existente = crear_matricula(contexto["estudiante"], contexto["niveles"][4])
    sesion()
    respuesta = client.post(
        f"{URL}/nueva/{contexto['estudiante']}", data=datos(contexto["niveles"][5])
    )
    html = respuesta.get_data(as_text=True)
    assert respuesta.status_code == 200
    assert "ya tiene una matrícula" in html
    assert f"{URL}/{id_existente}" in html
    assert _contar(app) == 1


def test_permite_matriculas_en_anios_distintos(app, client, sesion, contexto, crear_matricula):
    crear_matricula(contexto["estudiante"], contexto["niveles"][4], anio=HOY.year - 1)
    sesion()
    respuesta = client.post(
        f"{URL}/nueva/{contexto['estudiante']}", data=datos(contexto["niveles"][5])
    )
    assert respuesta.status_code == 302
    assert _contar(app) == 2


def test_permite_repetir_el_mismo_grado_en_otro_anio(
    app, client, sesion, contexto, crear_matricula
):
    tercero = contexto["niveles"][4]
    crear_matricula(contexto["estudiante"], tercero, anio=HOY.year - 1)
    sesion()
    respuesta = client.post(f"{URL}/nueva/{contexto['estudiante']}", data=datos(tercero))
    assert respuesta.status_code == 302
    assert _leer(app, contexto["estudiante"], HOY.year - 1)["id_nivel"] == tercero
    assert _leer(app, contexto["estudiante"])["id_nivel"] == tercero


# ---------- Valores sugeridos ----------

@pytest.mark.parametrize(
    "hoy, esperado",
    [
        (date(2026, 9, 30), 2026),
        (date(2026, 10, 1), 2027),
        (date(2026, 12, 31), 2027),
        (date(2027, 3, 15), 2027),
    ],
)
def test_anio_sugerido(hoy, esperado):
    assert anio_sugerido(hoy) == esperado


def test_nivel_sugerido_es_el_siguiente(app, contexto, crear_matricula):
    niveles = contexto["niveles"]
    crear_matricula(contexto["estudiante"], niveles[4], anio=HOY.year - 1)
    with app.app_context():
        assert nivel_sugerido(contexto["estudiante"]) == niveles[5]


def test_nivel_sugerido_sin_historial_es_ninguno(app, contexto):
    with app.app_context():
        assert nivel_sugerido(contexto["estudiante"]) is None


def test_nivel_sugerido_tras_sexto_grado_es_ninguno(app, contexto, crear_matricula):
    crear_matricula(contexto["estudiante"], contexto["niveles"][7], anio=HOY.year - 1)
    with app.app_context():
        assert nivel_sugerido(contexto["estudiante"]) is None


def test_formulario_preselecciona_nivel_y_muestra_el_ultimo(
    client, sesion, contexto, crear_matricula
):
    crear_matricula(contexto["estudiante"], contexto["niveles"][4], anio=HOY.year - 1)
    sesion()
    html = client.get(f"{URL}/nueva/{contexto['estudiante']}").get_data(as_text=True)
    assert re.search(r"<option[^>]*selected[^>]*>\s*Cuarto Grado", html)
    assert "Último nivel cursado" in html
    assert "Tercer Grado" in html
    assert re.search(rf"<option[^>]*selected[^>]*>\s*{anio_sugerido()}\s*<", html)


def test_formulario_sin_historial_no_preselecciona_nivel(client, sesion, contexto):
    sesion()
    html = client.get(f"{URL}/nueva/{contexto['estudiante']}").get_data(as_text=True)
    assert "Seleccione un nivel" in html
    assert not re.search(r"<option[^>]*selected[^>]*>[^<]*(Jard|Grado)", html)


# ---------- Ficha y lista ----------

def test_detalle_muestra_los_datos(client, sesion, contexto, crear_matricula):
    id_matricula = crear_matricula(
        contexto["estudiante"], contexto["niveles"][4],
        estado="pagado", recibo="R-5000", fecha_pago=HOY, observaciones="Entregó la copia tarde",
    )
    sesion()
    html = client.get(f"{URL}/{id_matricula}").get_data(as_text=True)
    for texto in ["Ana Pérez", "Tercer Grado", "Pagado", "R-5000", "Entregó la copia tarde", "8 años"]:
        assert texto in html


def test_detalle_inexistente_devuelve_404(client, sesion):
    sesion()
    assert client.get(URL + "/99999").status_code == 404


def test_lista_muestra_las_matriculas(client, sesion, contexto, crear_matricula):
    crear_matricula(contexto["estudiante"], contexto["niveles"][4])
    sesion()
    html = client.get(URL + "/").get_data(as_text=True)
    assert "Pérez, Ana" in html
    assert "Pago pendiente" in html


def test_lista_vacia(client, sesion):
    sesion()
    assert "Aún no hay matrículas" in client.get(URL + "/").get_data(as_text=True)


def test_lista_paginada(client, sesion, contexto, crear_estudiante, crear_matricula):
    for i in range(16):
        id_estudiante = crear_estudiante(
            contexto["acudiente"], numero=f"E-8-{3000 + i}",
            nombres=f"Nombre{i:02d}", apellidos="Prueba",
        )
        crear_matricula(id_estudiante, contexto["niveles"][4])
    sesion()
    pagina1 = client.get(URL + "/").get_data(as_text=True)
    pagina2 = client.get(URL + "/?page=2").get_data(as_text=True)
    assert "16 matrícula(s)" in pagina1
    assert "Nombre15" not in pagina1
    assert "Nombre15" in pagina2


def test_ficha_del_estudiante_ofrece_nueva_matricula(client, sesion, contexto):
    sesion()
    html = client.get(f"/admin/estudiantes/{contexto['estudiante']}").get_data(as_text=True)
    assert f"{URL}/nueva/{contexto['estudiante']}" in html


# ---------- Edición ----------

def test_editar_corrige_el_anio(app, client, sesion, contexto, crear_matricula):
    nivel = contexto["niveles"][4]
    id_matricula = crear_matricula(contexto["estudiante"], nivel, anio=HOY.year)
    sesion()
    respuesta = client.post(
        f"{URL}/{id_matricula}/editar", data=datos(nivel, anio=str(HOY.year - 1))
    )
    assert respuesta.status_code == 302
    assert _leer(app, contexto["estudiante"], HOY.year - 1) is not None
    assert _leer(app, contexto["estudiante"], HOY.year) is None


def test_editar_cambia_el_nivel(app, client, sesion, contexto, crear_matricula):
    niveles = contexto["niveles"]
    id_matricula = crear_matricula(contexto["estudiante"], niveles[4])
    sesion()
    client.post(f"{URL}/{id_matricula}/editar", data=datos(niveles[5]))
    assert _leer(app, contexto["estudiante"])["id_nivel"] == niveles[5]


def test_editar_pasa_de_pendiente_a_pagado(app, client, sesion, contexto, crear_matricula):
    nivel = contexto["niveles"][4]
    id_matricula = crear_matricula(contexto["estudiante"], nivel)
    sesion()
    respuesta = client.post(f"{URL}/{id_matricula}/editar", data=datos_pagado(nivel))
    assert respuesta.status_code == 302
    guardada = _leer(app, contexto["estudiante"])
    assert guardada["estado_pago"] == "pagado"
    assert guardada["numero_recibo"] == "R-1001"


def test_editar_de_pagado_a_pendiente_borra_recibo_y_conserva_observaciones(
    app, client, sesion, contexto, crear_matricula
):
    nivel = contexto["niveles"][4]
    id_matricula = crear_matricula(
        contexto["estudiante"], nivel,
        estado="pagado", recibo="R-5000", fecha_pago=HOY, observaciones="Nota original",
    )
    sesion()
    client.post(
        f"{URL}/{id_matricula}/editar", data=datos(nivel, observaciones="Nota original")
    )
    guardada = _leer(app, contexto["estudiante"])
    assert guardada["estado_pago"] == "pendiente"
    assert guardada["numero_recibo"] is None
    assert guardada["fecha_pago"] is None
    assert guardada["observaciones"] == "Nota original"


def test_editar_permite_conservar_su_propio_recibo(client, sesion, contexto, crear_matricula):
    nivel = contexto["niveles"][4]
    id_matricula = crear_matricula(
        contexto["estudiante"], nivel, estado="pagado", recibo="R-5000", fecha_pago=HOY
    )
    sesion()
    respuesta = client.post(
        f"{URL}/{id_matricula}/editar", data=datos_pagado(nivel, numero_recibo="R-5000")
    )
    assert respuesta.status_code == 302


def test_editar_rechaza_el_recibo_de_otra_matricula(
    client, sesion, contexto, crear_estudiante, crear_matricula
):
    nivel = contexto["niveles"][4]
    otro = crear_estudiante(contexto["acudiente"], numero="E-8-1001", nombres="Luis")
    crear_matricula(otro, nivel, estado="pagado", recibo="R-5000", fecha_pago=HOY)
    id_matricula = crear_matricula(contexto["estudiante"], nivel)
    sesion()
    respuesta = client.post(
        f"{URL}/{id_matricula}/editar", data=datos_pagado(nivel, numero_recibo="R-5000")
    )
    assert respuesta.status_code == 200
    assert "ya está registrado" in respuesta.get_data(as_text=True)


def test_editar_rechaza_un_anio_ya_ocupado(client, sesion, contexto, crear_matricula):
    nivel = contexto["niveles"][4]
    id_actual = crear_matricula(contexto["estudiante"], nivel, anio=HOY.year)
    crear_matricula(contexto["estudiante"], nivel, anio=HOY.year - 1)
    sesion()
    respuesta = client.post(
        f"{URL}/{id_actual}/editar", data=datos(nivel, anio=str(HOY.year - 1))
    )
    assert respuesta.status_code == 200
    assert "ya tiene una matrícula" in respuesta.get_data(as_text=True)


def test_editar_no_cambia_quien_registro(app, client, sesion, contexto, crear_matricula):
    nivel = contexto["niveles"][4]
    id_matricula = crear_matricula(contexto["estudiante"], nivel)
    original = _leer(app, contexto["estudiante"])["id_usuario"]
    sesion()
    client.post(f"{URL}/{id_matricula}/editar", data=datos(nivel, observaciones="Cambio"))
    assert _leer(app, contexto["estudiante"])["id_usuario"] == original


# ---------- Eliminación ----------

def test_encargado_no_puede_eliminar(app, client, sesion, contexto, crear_matricula):
    id_matricula = crear_matricula(contexto["estudiante"], contexto["niveles"][4])
    sesion("encargado")
    assert client.post(f"{URL}/{id_matricula}/eliminar").status_code == 403
    assert _contar(app) == 1


def test_administrador_elimina_la_matricula_y_conserva_al_estudiante(
    app, client, sesion, contexto, crear_matricula
):
    id_matricula = crear_matricula(contexto["estudiante"], contexto["niveles"][4])
    sesion("administrador")
    assert client.post(f"{URL}/{id_matricula}/eliminar").status_code == 302
    assert _contar(app) == 0
    assert _contar(app, Estudiante) == 1


# ---------- Flujo: estudiante nuevo desde la matrícula ----------

def _datos_estudiante(numero):
    return {
        "tipo_documento": "cedula_juvenil",
        "numero_documento": numero,
        "nombres": "Luis",
        "apellidos": "Gómez",
        "fecha_nacimiento": fecha_hace(8).isoformat(),
    }


def _datos_acudiente():
    return {
        "tipo_documento": "cedula",
        "numero_documento": "4-111-222",
        "nombres": "Carla",
        "apellidos": "Gómez",
        "fecha_nacimiento": "1988-02-10",
        "telefono_principal": "6000-1111",
        "telefono_secundario": "",
    }


def test_registrar_estudiante_desde_matricula_continua_con_la_matricula(
    app, client, sesion, crear_acudiente
):
    id_acudiente = crear_acudiente()
    sesion()
    respuesta = client.post(
        f"/admin/estudiantes/nuevo?acudiente={id_acudiente}&despues=matricula",
        data=_datos_estudiante("E-8-3000"),
    )
    with app.app_context():
        id_estudiante = db.session.scalar(
            select(Estudiante.id).where(Estudiante.numero_documento == "E-8-3000")
        )
    assert respuesta.status_code == 302
    assert respuesta.headers["Location"].endswith(f"{URL}/nueva/{id_estudiante}")


def test_registrar_acudiente_desde_matricula_conserva_el_destino(client, sesion):
    sesion()
    respuesta = client.post(
        "/admin/acudientes/nuevo?siguiente=estudiante&despues=matricula",
        data=_datos_acudiente(),
    )
    assert respuesta.status_code == 302
    assert "/admin/estudiantes/nuevo?acudiente=" in respuesta.headers["Location"]
    assert "despues=matricula" in respuesta.headers["Location"]


def test_destino_no_permitido_se_ignora(client, sesion):
    sesion()
    respuesta = client.post(
        "/admin/acudientes/nuevo?siguiente=estudiante&despues=http://sitio-externo.example",
        data=_datos_acudiente(),
    )
    assert respuesta.status_code == 302
    assert "despues" not in respuesta.headers["Location"]
    assert "sitio-externo" not in respuesta.headers["Location"]


def test_seleccion_de_acudiente_conserva_el_destino(client, sesion, crear_acudiente):
    crear_acudiente()
    sesion()
    html = client.get(
        "/admin/estudiantes/seleccionar-acudiente?despues=matricula"
    ).get_data(as_text=True)
    assert "despues=matricula" in html