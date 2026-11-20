from datetime import date, datetime

import pytest

from app.services.reportes import CATALOGO, CONSTRUCTORES, construir_reporte, texto
from tests.utilidades import fecha_hace

ANIO = date.today().year
URL = "/admin/reportes"

RUTAS = [
    f"{URL}/matriculas-anio?anio={ANIO}",
    f"{URL}/estudiantes-por-nivel?anio={ANIO}",
    f"{URL}/estudiantes-por-edad?anio={ANIO}",
    f"{URL}/matriculas-pagadas?anio={ANIO}",
    f"{URL}/matriculas-pendientes?anio={ANIO}",
    f"{URL}/listado-general",
    f"{URL}/historial-estudiante?documento=E-8-1000",
]


@pytest.fixture
def datos_reportes(crear_acudiente, crear_estudiante, crear_niveles, crear_matricula):
    """Año actual: Ana (3.º, pagada), Beto (1.º, pendiente) y Carla (3.º, pendiente).
    Año anterior: Ana (2.º, pagada) y Diego (3.º, pagado). Elena no tiene matrículas."""
    n = crear_niveles
    hoy = date.today()
    acudiente = crear_acudiente()
    ana = crear_estudiante(acudiente, numero="E-8-1000", nombres="Ana", apellidos="Pérez", fecha=fecha_hace(8))
    beto = crear_estudiante(acudiente, numero="E-8-1001", nombres="Beto", apellidos="Álvarez", fecha=fecha_hace(9))
    carla = crear_estudiante(acudiente, numero="E-8-1002", nombres="Carla", apellidos="Zuñiga", fecha=fecha_hace(8))
    diego = crear_estudiante(acudiente, numero="E-8-1003", nombres="Diego", apellidos="Mora", fecha=fecha_hace(10))
    crear_estudiante(acudiente, numero="E-8-1004", nombres="Elena", apellidos="Ríos", fecha=fecha_hace(7))
    crear_matricula(ana, n[3], anio=ANIO - 1, estado="pagado", recibo="R-0", fecha_pago=hoy)
    crear_matricula(ana, n[4], anio=ANIO, estado="pagado", recibo="R-1", fecha_pago=hoy)
    crear_matricula(beto, n[2], anio=ANIO, estado="pendiente")
    crear_matricula(carla, n[4], anio=ANIO, estado="pendiente")
    crear_matricula(diego, n[4], anio=ANIO - 1, estado="pagado", recibo="R-3", fecha_pago=hoy)
    return {"niveles": n}


def pagina(client, ruta, **parametros):
    return client.get(ruta, query_string=parametros).get_data(as_text=True)


def generar(app, clave, **parametros):
    with app.app_context():
        return construir_reporte(clave, parametros)


# ---------- Acceso ----------

@pytest.mark.parametrize("ruta", [URL] + RUTAS)
def test_rutas_exigen_sesion(client, ruta):
    respuesta = client.get(ruta)
    assert respuesta.status_code == 302
    assert "/auth/login" in respuesta.headers["Location"]


@pytest.mark.parametrize("ruta", [URL] + RUTAS)
def test_encargado_recibe_403(client, sesion, datos_reportes, ruta):
    sesion("encargado")
    assert client.get(ruta).status_code == 403


@pytest.mark.parametrize("ruta", RUTAS)
def test_administrador_accede_a_cada_reporte(client, sesion, datos_reportes, ruta):
    sesion("administrador")
    assert client.get(ruta).status_code == 200


def test_clave_desconocida_devuelve_404(client, sesion):
    sesion("administrador")
    assert client.get(f"{URL}/no-existe").status_code == 404


def test_catalogo_y_constructores_coinciden():
    assert {r["clave"] for r in CATALOGO} == set(CONSTRUCTORES)
    assert len(CATALOGO) == 7


# ---------- Índice ----------

def test_indice_lista_los_siete_reportes(client, sesion, datos_reportes):
    sesion("administrador")
    html = client.get(URL).get_data(as_text=True)
    for titulo in [
        "Matrículas de un año lectivo",
        "Estudiantes por nivel escolar",
        "Estudiantes por edad",
        "Matrículas pagadas",
        "Matrículas con pago pendiente",
        "Listado general de estudiantes",
        "Historial de un estudiante",
    ]:
        assert titulo in html
    assert "Tercer Grado" in html
    assert f'value="{ANIO}"' in html


# ---------- Matrículas de un año ----------

def test_matriculas_anio_ordena_por_nivel_y_apellido(client, sesion, datos_reportes):
    sesion("administrador")
    html = pagina(client, f"{URL}/matriculas-anio", anio=ANIO)
    assert html.index("Álvarez, Beto") < html.index("Pérez, Ana") < html.index("Zuñiga, Carla")
    assert "Mora, Diego" not in html
    assert "Generado el" in html


def test_matriculas_anio_filtra_por_nivel(client, sesion, datos_reportes):
    sesion("administrador")
    html = pagina(client, f"{URL}/matriculas-anio", anio=ANIO, nivel=datos_reportes["niveles"][4])
    assert "Pérez, Ana" in html
    assert "Zuñiga, Carla" in html
    assert "Álvarez" not in html
    assert "Tercer Grado" in html  # el criterio aplicado aparece en el reporte


def test_matriculas_anio_filtra_por_estado(client, sesion, datos_reportes):
    sesion("administrador")
    html = pagina(client, f"{URL}/matriculas-anio", anio=ANIO, estado="pendiente")
    assert "Álvarez, Beto" in html
    assert "Zuñiga, Carla" in html
    assert "Pérez, Ana" not in html


def test_estado_invalido_se_ignora(client, sesion, datos_reportes):
    sesion("administrador")
    html = pagina(client, f"{URL}/matriculas-anio", anio=ANIO, estado="otro")
    assert "Pérez, Ana" in html
    assert "Álvarez, Beto" in html


def test_reporte_sin_registros(client, sesion, datos_reportes):
    sesion("administrador")
    html = pagina(client, f"{URL}/matriculas-anio", anio=ANIO + 1)
    assert "No hay registros para los criterios elegidos" in html


# ---------- Pagadas y pendientes ----------

def test_pagadas_solo_incluye_las_pagadas_del_anio(client, sesion, datos_reportes):
    sesion("administrador")
    html = pagina(client, f"{URL}/matriculas-pagadas", anio=ANIO)
    assert "Pérez, Ana" in html
    assert "R-1" in html
    assert "R-3" not in html
    assert "Álvarez" not in html


def test_pendientes_muestra_acudiente_y_telefono(client, sesion, datos_reportes):
    sesion("administrador")
    html = pagina(client, f"{URL}/matriculas-pendientes", anio=ANIO)
    assert "Álvarez, Beto" in html
    assert "María Pérez" in html
    assert "6000-0000" in html
    assert "Pérez, Ana" not in html


# ---------- Por nivel y por edad ----------

def test_por_nivel_en_pantalla(client, sesion, datos_reportes):
    sesion("administrador")
    html = pagina(client, f"{URL}/estudiantes-por-nivel", anio=ANIO)
    assert "Pre-Jardín" in html
    assert "Sexto Grado" in html
    assert "Total" in html


def test_por_edad_en_pantalla(client, sesion, datos_reportes):
    sesion("administrador")
    html = pagina(client, f"{URL}/estudiantes-por-edad", anio=ANIO)
    assert "66,7 %" in html
    assert "33,3 %" in html


# ---------- Listado general e historial ----------

def test_listado_general_incluye_a_todos_ordenados(client, sesion, datos_reportes):
    sesion("administrador")
    html = pagina(client, f"{URL}/listado-general")
    posiciones = [
        html.index(nombre)
        for nombre in ["Álvarez, Beto", "Mora, Diego", "Pérez, Ana", "Ríos, Elena", "Zuñiga, Carla"]
    ]
    assert posiciones == sorted(posiciones)


@pytest.mark.parametrize("documento", ["E-8-1000", "e81000", " E 8 1000 "])
def test_historial_acepta_la_cedula_en_distintos_formatos(client, sesion, datos_reportes, documento):
    sesion("administrador")
    html = pagina(client, f"{URL}/historial-estudiante", documento=documento)
    assert "Ana Pérez" in html
    assert html.index("Segundo Grado") < html.index("Tercer Grado")


# ---------- Parámetros inválidos ----------

@pytest.mark.parametrize(
    "ruta, mensaje",
    [
        (f"{URL}/matriculas-anio", "Seleccione el año lectivo"),
        (f"{URL}/matriculas-anio?anio=1999", "Seleccione el año lectivo"),
        (f"{URL}/matriculas-anio?anio=abc", "Seleccione el año lectivo"),
        (f"{URL}/matriculas-anio?anio={ANIO}&nivel=9999", "El nivel seleccionado no existe"),
        (f"{URL}/historial-estudiante", "Ingrese la cédula"),
        (f"{URL}/historial-estudiante?documento=E-9-9999", "No se encontró ningún estudiante"),
    ],
)
def test_parametros_invalidos_vuelven_al_indice_con_mensaje(client, sesion, datos_reportes, ruta, mensaje):
    sesion("administrador")
    respuesta = client.get(ruta)
    assert respuesta.status_code == 302
    assert respuesta.headers["Location"].endswith(URL)
    assert mensaje in client.get(ruta, follow_redirects=True).get_data(as_text=True)


# ---------- Contenido de los reportes (servicio) ----------

def test_servicio_matriculas_anio_resumen(app, datos_reportes):
    r = generar(app, "matriculas-anio", anio=ANIO)
    assert r.resumen == [("Total de matrículas", 3), ("Pagadas", 1), ("Pendientes", 2)]
    assert [fila[1] for fila in r.filas] == ["Álvarez, Beto", "Pérez, Ana", "Zuñiga, Carla"]
    assert r.filtros[0] == ("Año lectivo", ANIO)


def test_servicio_por_nivel_cuenta_pagadas_y_pendientes(app, datos_reportes):
    r = generar(app, "estudiantes-por-nivel", anio=ANIO)
    por_nombre = {fila[0]: fila[1:] for fila in r.filas}
    assert len(r.filas) == 8
    assert por_nombre["Tercer Grado"] == [2, 1, 1]
    assert por_nombre["Primer Grado"] == [1, 0, 1]
    assert por_nombre["Pre-Jardín"] == [0, 0, 0]
    assert r.fila_total == ["Total", 3, 1, 2]


def test_servicio_por_edad_usa_la_edad_a_la_fecha_de_matricula(app, datos_reportes):
    r = generar(app, "estudiantes-por-edad", anio=ANIO)
    assert r.filas == [[8, 2, "66,7 %"], [9, 1, "33,3 %"]]
    assert r.fila_total == ["Total", 3, "100,0 %"]


def test_servicio_por_edad_filtra_por_nivel(app, datos_reportes):
    r = generar(app, "estudiantes-por-edad", anio=ANIO, id_nivel=datos_reportes["niveles"][4])
    assert r.filas == [[8, 2, "100,0 %"]]


def test_servicio_por_edad_sin_matriculas(app, datos_reportes):
    r = generar(app, "estudiantes-por-edad", anio=ANIO + 1)
    assert r.filas == []
    assert r.fila_total is None


def test_servicio_pagadas(app, datos_reportes):
    r = generar(app, "matriculas-pagadas", anio=ANIO)
    assert [fila[5] for fila in r.filas] == ["R-1"]


def test_servicio_pendientes(app, datos_reportes):
    r = generar(app, "matriculas-pendientes", anio=ANIO)
    assert [fila[1] for fila in r.filas] == ["Álvarez, Beto", "Zuñiga, Carla"]
    assert r.filas[0][5] == "María Pérez"
    assert r.filas[0][6] == "6000-0000"


def test_servicio_listado_general(app, datos_reportes):
    r = generar(app, "listado-general")
    assert len(r.filas) == 5
    edades = {fila[1]: fila[3] for fila in r.filas}
    assert edades["Pérez, Ana"] == 8
    assert r.resumen == [("Total de estudiantes", 5)]


def test_servicio_historial_en_orden_cronologico(app, datos_reportes):
    r = generar(app, "historial-estudiante", documento="E-8-1000")
    assert [fila[0] for fila in r.filas] == [ANIO - 1, ANIO]
    assert [fila[1] for fila in r.filas] == ["Segundo Grado", "Tercer Grado"]
    assert [fila[5] for fila in r.filas] == ["R-0", "R-1"]
    assert [fila[3] for fila in r.filas] == [8, 8]


# ---------- Formato y privacidad ----------

def test_texto():
    assert texto(None) == "—"
    assert texto("") == "—"
    assert texto(0) == "0"
    assert texto(7) == "7"
    assert texto(date(2026, 3, 5)) == "05/03/2026"
    assert texto(datetime(2026, 3, 5, 14, 7)) == "05/03/2026 14:07"


def test_los_reportes_no_incluyen_observaciones(
    client, sesion, crear_acudiente, crear_estudiante, crear_niveles, crear_matricula
):
    id_estudiante = crear_estudiante(crear_acudiente(), numero="E-8-1000")
    crear_matricula(id_estudiante, crear_niveles[4], anio=ANIO, observaciones="Nota interna reservada")
    sesion("administrador")
    for ruta in RUTAS:
        assert "Nota interna reservada" not in client.get(ruta).get_data(as_text=True)