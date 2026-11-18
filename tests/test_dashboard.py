import re
from datetime import date

import pytest

from app.services.dashboard import resumen

URL = "/admin/"
ANIO = date.today().year


def indicador(html, nombre):
    return int(re.search(rf'id="indicador-{nombre}">\s*(\d+)\s*<', html).group(1))


@pytest.fixture
def datos_panel(crear_acudiente, crear_estudiante, crear_niveles, crear_matricula):
    """Año actual: 3 matrículas (2 pagadas, 1 pendiente). Año anterior: 1 pagada. 5 estudiantes."""
    id_acudiente = crear_acudiente()
    n = crear_niveles
    hoy = date.today()
    e1 = crear_estudiante(id_acudiente, numero="E-8-1000", nombres="Ana", apellidos="Pérez")
    e2 = crear_estudiante(id_acudiente, numero="E-8-1001", nombres="Beto", apellidos="Álvarez")
    e3 = crear_estudiante(id_acudiente, numero="E-8-1002", nombres="Carla", apellidos="Zuñiga")
    e4 = crear_estudiante(id_acudiente, numero="E-8-1003", nombres="Diego", apellidos="Mora")
    crear_estudiante(id_acudiente, numero="E-8-1004", nombres="Elena", apellidos="Ríos")  # sin matrícula
    crear_matricula(e1, n[4], anio=ANIO, estado="pagado", recibo="R-1", fecha_pago=hoy)
    crear_matricula(e2, n[4], anio=ANIO, estado="pagado", recibo="R-2", fecha_pago=hoy)
    crear_matricula(e3, n[2], anio=ANIO, estado="pendiente")
    crear_matricula(e4, n[4], anio=ANIO - 1, estado="pagado", recibo="R-3", fecha_pago=hoy)
    return {"niveles": n, "acudiente": id_acudiente}


# ---------- Indicadores ----------

def test_indicadores_del_anio_actual(client, sesion, datos_panel):
    sesion()
    html = client.get(URL).get_data(as_text=True)
    assert indicador(html, "matriculas") == 3
    assert indicador(html, "pagadas") == 2
    assert indicador(html, "pendientes") == 1
    assert indicador(html, "estudiantes") == 5


def test_el_selector_cambia_el_anio(client, sesion, datos_panel):
    sesion()
    html = client.get(URL, query_string={"anio": ANIO - 1}).get_data(as_text=True)
    assert indicador(html, "matriculas") == 1
    assert indicador(html, "pagadas") == 1
    assert indicador(html, "pendientes") == 0
    assert indicador(html, "estudiantes") == 5  # el total de estudiantes no depende del año


@pytest.mark.parametrize("valor", ["abc", "1900", ""])
def test_anio_invalido_usa_el_actual(client, sesion, datos_panel, valor):
    sesion()
    html = client.get(URL, query_string={"anio": valor}).get_data(as_text=True)
    assert indicador(html, "matriculas") == 3


def test_selector_ofrece_los_anios_con_matriculas(client, sesion, datos_panel):
    sesion()
    html = client.get(URL).get_data(as_text=True)
    assert f'value="{ANIO}"' in html
    assert f'value="{ANIO - 1}"' in html


def test_panel_vacio(client, sesion):
    sesion()
    html = client.get(URL).get_data(as_text=True)
    assert indicador(html, "matriculas") == 0
    assert indicador(html, "pagadas") == 0
    assert indicador(html, "pendientes") == 0
    assert indicador(html, "estudiantes") == 0
    assert f"Aún no hay matrículas en {ANIO}" in html


# ---------- Matrículas por nivel ----------

def test_por_nivel_incluye_los_niveles_en_cero(app, datos_panel):
    with app.app_context():
        por_nivel = dict(resumen(ANIO)["por_nivel"])
    assert len(por_nivel) == 8
    assert por_nivel["Tercer Grado"] == 2
    assert por_nivel["Primer Grado"] == 1
    assert por_nivel["Pre-Jardín"] == 0
    assert por_nivel["Sexto Grado"] == 0


def test_por_nivel_respeta_el_anio(app, datos_panel):
    with app.app_context():
        por_nivel = dict(resumen(ANIO - 1)["por_nivel"])
    assert por_nivel["Tercer Grado"] == 1
    assert sum(por_nivel.values()) == 1


def test_el_panel_muestra_los_niveles(client, sesion, datos_panel):
    sesion()
    html = client.get(URL).get_data(as_text=True)
    assert "Pre-Jardín" in html
    assert "Sexto Grado" in html
    assert 'role="progressbar"' in html


# ---------- Matrículas recientes ----------

def test_recientes_muestra_las_ultimas_ocho(
    client, sesion, crear_acudiente, crear_estudiante, crear_niveles, crear_matricula
):
    id_acudiente = crear_acudiente()
    for i in range(10):
        id_estudiante = crear_estudiante(
            id_acudiente, numero=f"E-8-{5000 + i}", nombres=f"Nombre{i:02d}", apellidos="Prueba"
        )
        crear_matricula(id_estudiante, crear_niveles[4])
    sesion()
    html = client.get(URL).get_data(as_text=True)
    assert "Nombre09" in html
    assert "Nombre02" in html
    assert "Nombre01" not in html
    assert "Nombre00" not in html
    assert html.index("Nombre09") < html.index("Nombre02")  # la más reciente primero


def test_recientes_solo_del_anio_seleccionado(client, sesion, datos_panel):
    sesion()
    actual = client.get(URL).get_data(as_text=True)
    anterior = client.get(URL, query_string={"anio": ANIO - 1}).get_data(as_text=True)
    assert "Mora, Diego" not in actual
    assert "Mora, Diego" in anterior
    assert "Pérez, Ana" not in anterior


def test_recientes_enlaza_a_la_ficha(client, sesion, datos_panel):
    sesion()
    assert "/admin/matriculas/" in client.get(URL).get_data(as_text=True)


# ---------- Enlaces y accesos ----------

def test_las_tarjetas_enlazan_a_la_lista_filtrada(client, sesion, datos_panel):
    sesion()
    html = client.get(URL).get_data(as_text=True)
    assert "estado=pendiente" in html
    assert "estado=pagado" in html
    assert f"anio={ANIO}" in html


def test_accesos_rapidos(client, sesion, datos_panel):
    sesion()
    html = client.get(URL).get_data(as_text=True)
    assert "/admin/matriculas/nueva" in html
    assert "/admin/estudiantes/seleccionar-acudiente" in html
    assert "/admin/acudientes/nuevo" in html


# ---------- Servicio y roles ----------

def test_servicio_devuelve_numeros_enteros(app, datos_panel):
    with app.app_context():
        r = resumen(ANIO)
    assert (r["total"], r["pagadas"], r["pendientes"], r["estudiantes"]) == (3, 2, 1, 5)
    assert all(isinstance(r[clave], int) for clave in ("total", "pagadas", "pendientes", "estudiantes"))
    assert r["maximo_nivel"] == 2


@pytest.mark.parametrize("rol", ["administrador", "encargado"])
def test_ambos_roles_ven_los_indicadores(client, sesion, datos_panel, rol):
    sesion(rol)
    html = client.get(URL).get_data(as_text=True)
    assert "Panel principal" in html
    assert indicador(html, "matriculas") == 3