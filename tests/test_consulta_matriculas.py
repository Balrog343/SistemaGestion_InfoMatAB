import re
from datetime import date

import pytest

from app.services.consulta_matriculas import buscar_matriculas

URL = "/admin/matriculas/"
ANIO = date.today().year


@pytest.fixture
def conjunto(crear_acudiente, crear_estudiante, crear_niveles, crear_matricula):
    """Cuatro matrículas con distintos años, niveles y estados de pago."""
    id_acudiente = crear_acudiente()
    ana = crear_estudiante(id_acudiente, numero="E-8-1000", nombres="Ana", apellidos="Pérez")
    beto = crear_estudiante(id_acudiente, numero="E-8-1001", nombres="Beto", apellidos="Álvarez")
    carla = crear_estudiante(id_acudiente, numero="PE-12-345", nombres="Carla", apellidos="Zuñiga")
    n = crear_niveles
    hoy = date.today()
    crear_matricula(ana, n[4], anio=ANIO, estado="pagado", recibo="R-1001", fecha_pago=hoy)
    crear_matricula(beto, n[2], anio=ANIO, estado="pendiente")
    crear_matricula(carla, n[4], anio=ANIO - 1, estado="pagado", recibo="A-2002", fecha_pago=hoy)
    crear_matricula(carla, n[5], anio=ANIO, estado="pendiente")
    return {"niveles": n, "acudiente": id_acudiente}


def consultar(client, **parametros):
    return client.get(URL, query_string=parametros).get_data(as_text=True)


# ---------- Filtros ----------

def test_sin_filtros_lista_todas(client, sesion, conjunto):
    sesion()
    assert "4 matrícula(s)" in consultar(client)


def test_filtro_por_cedula_sin_guiones(client, sesion, conjunto):
    sesion()
    html = consultar(client, q="E81001")
    assert "Álvarez, Beto" in html
    assert "Pérez, Ana" not in html
    assert "1 matrícula(s)" in html


def test_filtro_por_cedula_con_guiones(client, sesion, conjunto):
    sesion()
    html = consultar(client, q="PE-12-345")
    assert "Zuñiga, Carla" in html
    assert "2 matrícula(s)" in html


def test_filtro_por_nombre_ignora_tildes_y_mayusculas(client, sesion, conjunto):
    sesion()
    html = consultar(client, q="ALVAREZ")
    assert "Álvarez, Beto" in html
    assert "1 matrícula(s)" in html


def test_filtro_por_nombre_y_apellido_juntos(client, sesion, conjunto):
    sesion()
    html = consultar(client, q="ana perez")
    assert "Pérez, Ana" in html
    assert "1 matrícula(s)" in html


def test_filtro_por_anio(client, sesion, conjunto):
    sesion()
    html = consultar(client, anio=ANIO - 1)
    assert "Zuñiga, Carla" in html
    assert "1 matrícula(s)" in html


def test_filtro_por_nivel(client, sesion, conjunto):
    sesion()
    html = consultar(client, nivel=conjunto["niveles"][4])
    assert "Pérez, Ana" in html
    assert "Zuñiga, Carla" in html
    assert "Álvarez" not in html
    assert "2 matrícula(s)" in html


def test_filtro_de_pendientes(client, sesion, conjunto):
    sesion()
    html = consultar(client, estado="pendiente")
    assert "Álvarez, Beto" in html
    assert "Zuñiga, Carla" in html
    assert "Pérez, Ana" not in html
    assert "2 matrícula(s)" in html


def test_filtro_de_pagadas(client, sesion, conjunto):
    sesion()
    html = consultar(client, estado="pagado")
    assert "Pérez, Ana" in html
    assert "Álvarez" not in html
    assert "2 matrícula(s)" in html


def test_filtro_por_recibo_parcial_y_en_minusculas(client, sesion, conjunto):
    sesion()
    html = consultar(client, recibo="r-100")
    assert "Pérez, Ana" in html
    assert "1 matrícula(s)" in html


def test_filtros_combinados(client, sesion, conjunto):
    sesion()
    html = consultar(client, anio=ANIO, estado="pendiente", nivel=conjunto["niveles"][5])
    assert "Zuñiga, Carla" in html
    assert "1 matrícula(s)" in html


def test_sin_resultados_muestra_mensaje(client, sesion, conjunto):
    sesion()
    assert "No se encontraron matrículas con esos filtros" in consultar(client, q="zzzz")


def test_parametros_invalidos_se_ignoran(client, sesion, conjunto):
    sesion()
    html = consultar(
        client, anio="abc", nivel="xyz", estado="otro", orden="zzz", direccion="arriba"
    )
    assert "4 matrícula(s)" in html


# ---------- Orden ----------

def test_orden_por_estudiante(client, sesion, conjunto):
    sesion()
    asc = consultar(client, orden="estudiante", direccion="asc")
    assert asc.index("Álvarez") < asc.index("Pérez") < asc.index("Zuñiga")
    desc = consultar(client, orden="estudiante", direccion="desc")
    assert desc.index("Zuñiga") < desc.index("Pérez") < desc.index("Álvarez")


def test_orden_por_anio(client, sesion, conjunto):
    sesion()
    asc = re.findall(r"<td>(\d{4})</td>", consultar(client, orden="anio", direccion="asc"))
    assert asc == sorted(asc)
    desc = re.findall(r"<td>(\d{4})</td>", consultar(client, orden="anio", direccion="desc"))
    assert desc == sorted(desc, reverse=True)


def test_orden_por_nivel_descendente(client, sesion, conjunto):
    sesion()
    html = consultar(client, orden="nivel", direccion="desc")
    # Cuarto (Zuñiga 2026), luego Tercero (Pérez), luego Primero (Álvarez).
    assert html.index("Zuñiga") < html.index("Pérez") < html.index("Álvarez")


def test_enlaces_de_orden_conservan_los_filtros(client, sesion, conjunto):
    sesion()
    html = consultar(client, estado="pendiente")
    enlaces = re.findall(r'href="([^"]*orden=estudiante[^"]*)"', html)
    assert enlaces
    assert all("estado=pendiente" in enlace for enlace in enlaces)


# ---------- Opciones de los filtros y paginación ----------

def test_desplegable_de_anios_incluye_los_anios_con_matriculas(client, sesion, conjunto):
    sesion()
    html = consultar(client)
    assert f'value="{ANIO}"' in html
    assert f'value="{ANIO - 1}"' in html


def test_desplegable_de_niveles(client, sesion, conjunto):
    sesion()
    html = consultar(client)
    assert "Tercer Grado" in html
    assert "Sexto Grado" in html


def test_boton_de_pendientes(client, sesion, conjunto):
    sesion()
    assert "estado=pendiente" in consultar(client)


def test_filtro_activo_muestra_limpiar(client, sesion, conjunto):
    sesion()
    assert "Limpiar filtros" in consultar(client, estado="pagado")
    assert "Limpiar filtros" not in consultar(client)


def test_paginacion_conserva_los_filtros(client, sesion, conjunto, crear_estudiante, crear_matricula):
    for i in range(16):
        id_estudiante = crear_estudiante(
            conjunto["acudiente"], numero=f"E-8-{4000 + i}",
            nombres=f"Nombre{i:02d}", apellidos="Prueba",
        )
        crear_matricula(id_estudiante, conjunto["niveles"][4], estado="pendiente")
    sesion()
    html = consultar(client, estado="pendiente")
    assert "18 matrícula(s)" in html
    enlaces = re.findall(r'href="([^"]*page=2[^"]*)"', html)
    assert enlaces
    assert all("estado=pendiente" in enlace for enlace in enlaces)
    assert "Nombre15" in consultar(client, estado="pendiente", page=2)


# ---------- Servicio y acceso ----------

def test_servicio_filtra_y_cuenta(app, conjunto):
    with app.app_context():
        assert buscar_matriculas({"estado_pago": "pendiente"}).total == 2
        assert buscar_matriculas({"anio": ANIO}).total == 3
        assert buscar_matriculas({"q": "carla", "estado_pago": "pagado"}).total == 1
        assert buscar_matriculas({}).total == 4


def test_encargado_puede_consultar(client, sesion, conjunto):
    sesion("encargado")
    assert client.get(URL).status_code == 200