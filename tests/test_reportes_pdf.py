import re
from datetime import date, datetime
from io import BytesIO

import pytest
from pypdf import PdfReader

from app.services.exportar_pdf import generar_pdf
from app.services.reportes import Reporte
from tests.test_reportes import datos_reportes  # noqa: F401  (se reutiliza esa fixture)

ANIO = date.today().year
URL = "/admin/reportes"
GENERADO = datetime(2026, 11, 20, 15, 30)

RUTAS_PDF = [
    f"{URL}/matriculas-anio/pdf?anio={ANIO}",
    f"{URL}/estudiantes-por-nivel/pdf?anio={ANIO}",
    f"{URL}/estudiantes-por-edad/pdf?anio={ANIO}",
    f"{URL}/matriculas-pagadas/pdf?anio={ANIO}",
    f"{URL}/matriculas-pendientes/pdf?anio={ANIO}",
    f"{URL}/listado-general/pdf",
    f"{URL}/historial-estudiante/pdf?documento=E-8-1000",
]


def lector(contenido):
    return PdfReader(BytesIO(contenido))


def texto_pdf(contenido):
    """Texto de todo el PDF, con los espacios y saltos de línea normalizados."""
    return " ".join(" ".join(pagina.extract_text().split()) for pagina in lector(contenido).pages)


def reporte_de_prueba(filas, **cambios):
    datos = dict(
        clave="prueba",
        titulo="Reporte de prueba",
        filtros=[("Año lectivo", 2026)],
        columnas=["N.º", "Estudiante"],
        alineaciones=["center", "left"],
        pesos=[1, 4],
        filas=filas,
        resumen=[("Total", len(filas))],
        notas=["Nota de prueba"],
    )
    datos.update(cambios)
    return Reporte(**datos)


# ---------- Acceso ----------

@pytest.mark.parametrize("ruta", RUTAS_PDF)
def test_rutas_pdf_exigen_sesion(client, ruta):
    respuesta = client.get(ruta)
    assert respuesta.status_code == 302
    assert "/auth/login" in respuesta.headers["Location"]


@pytest.mark.parametrize("ruta", RUTAS_PDF)
def test_encargado_recibe_403_en_pdf(client, sesion, datos_reportes, ruta):
    sesion("encargado")
    assert client.get(ruta).status_code == 403


def test_clave_desconocida_en_pdf_devuelve_404(client, sesion):
    sesion("administrador")
    assert client.get(f"{URL}/no-existe/pdf").status_code == 404


@pytest.mark.parametrize(
    "ruta",
    [f"{URL}/matriculas-anio/pdf", f"{URL}/historial-estudiante/pdf?documento=E-9-9999"],
)
def test_parametros_invalidos_en_pdf_vuelven_al_indice(client, sesion, datos_reportes, ruta):
    sesion("administrador")
    respuesta = client.get(ruta)
    assert respuesta.status_code == 302
    assert respuesta.headers["Location"].endswith(URL)


# ---------- Archivo generado ----------

@pytest.mark.parametrize("ruta", RUTAS_PDF)
def test_pdf_de_cada_reporte_es_valido(client, sesion, datos_reportes, ruta):
    sesion("administrador")
    respuesta = client.get(ruta)
    assert respuesta.status_code == 200
    assert respuesta.mimetype == "application/pdf"
    assert respuesta.headers["Content-Disposition"].startswith("attachment")
    assert respuesta.data.startswith(b"%PDF-")
    assert len(lector(respuesta.data).pages) >= 1


def test_nombre_del_archivo_no_incluye_datos_personales(client, sesion, datos_reportes):
    sesion("administrador")
    anio = client.get(f"{URL}/matriculas-anio/pdf?anio={ANIO}")
    assert f"matriculas-anio_{date.today():%Y-%m-%d}.pdf" in anio.headers["Content-Disposition"]
    historial = client.get(f"{URL}/historial-estudiante/pdf?documento=E-8-1000")
    assert "E-8-1000" not in historial.headers["Content-Disposition"]


def test_pdf_contiene_institucion_titulo_criterios_y_datos(app, client, sesion, datos_reportes):
    sesion("administrador")
    texto = texto_pdf(client.get(f"{URL}/matriculas-anio/pdf?anio={ANIO}").data)
    assert app.config["INSTITUCION_NOMBRE"] in texto
    for esperado in [
        "Matrículas de un año lectivo",
        "Año lectivo",
        str(ANIO),
        "Estado de pago",
        "Generado el",
        "Álvarez, Beto",
        "Pérez, Ana",
        "Total de matrículas",
    ]:
        assert esperado in texto


def test_pdf_usa_el_nombre_configurado(app, client, sesion, datos_reportes, monkeypatch):
    monkeypatch.setitem(app.config, "INSTITUCION_NOMBRE", "Escuela de Prueba")
    sesion("administrador")
    assert "Escuela de Prueba" in texto_pdf(client.get(f"{URL}/listado-general/pdf").data)


def test_pdf_sin_registros_muestra_un_mensaje(client, sesion, datos_reportes):
    sesion("administrador")
    texto = texto_pdf(client.get(f"{URL}/matriculas-anio/pdf?anio={ANIO + 1}").data)
    assert "No hay registros para los criterios elegidos" in texto


def test_el_pdf_filtra_igual_que_la_pantalla(client, sesion, datos_reportes):
    sesion("administrador")
    texto = texto_pdf(client.get(f"{URL}/matriculas-pendientes/pdf?anio={ANIO}").data)
    assert "Álvarez, Beto" in texto
    assert "Zuñiga, Carla" in texto
    assert "Pérez, Ana" not in texto


def test_orientacion_segun_el_numero_de_columnas(client, sesion, datos_reportes):
    sesion("administrador")
    ancha = lector(client.get(f"{URL}/matriculas-anio/pdf?anio={ANIO}").data).pages[0]
    estrecha = lector(client.get(f"{URL}/estudiantes-por-nivel/pdf?anio={ANIO}").data).pages[0]
    assert ancha.mediabox.width > ancha.mediabox.height
    assert estrecha.mediabox.width < estrecha.mediabox.height


def test_el_pdf_no_incluye_observaciones(
    client, sesion, crear_acudiente, crear_estudiante, crear_niveles, crear_matricula
):
    id_estudiante = crear_estudiante(crear_acudiente(), numero="E-8-1000")
    crear_matricula(id_estudiante, crear_niveles[4], anio=ANIO, observaciones="Nota interna reservada")
    sesion("administrador")
    for ruta in RUTAS_PDF:
        assert "Nota interna reservada" not in texto_pdf(client.get(ruta).data)


# ---------- Pantalla del reporte ----------

def test_la_pantalla_del_reporte_ofrece_el_pdf(app, client, sesion, datos_reportes):
    sesion("administrador")
    html = client.get(f"{URL}/matriculas-anio?anio={ANIO}").get_data(as_text=True)
    assert "Descargar PDF" in html
    assert "/admin/reportes/matriculas-anio/pdf" in html
    assert app.config["INSTITUCION_NOMBRE"] in html


def test_el_enlace_al_pdf_conserva_los_criterios(client, sesion, datos_reportes):
    sesion("administrador")
    nivel = datos_reportes["niveles"][4]
    html = client.get(
        f"{URL}/matriculas-anio?anio={ANIO}&nivel={nivel}&estado=pendiente"
    ).get_data(as_text=True)
    enlace = re.search(r'href="([^"]*/matriculas-anio/pdf[^"]*)"', html).group(1)
    assert f"anio={ANIO}" in enlace
    assert f"nivel={nivel}" in enlace
    assert "estado=pendiente" in enlace


# ---------- Generación directa ----------

def test_generar_pdf_escapa_caracteres_especiales():
    reporte = reporte_de_prueba([[1, "Pérez & <Hijos>"]])
    texto = texto_pdf(generar_pdf(reporte, "Escuela <Prueba> & Co", GENERADO))
    assert "Pérez & <Hijos>" in texto
    assert "Escuela <Prueba> & Co" in texto


def test_generar_pdf_repite_el_encabezado_y_numera_las_paginas():
    filas = [[i, f"Estudiante {i:03d}"] for i in range(1, 121)]
    contenido = generar_pdf(reporte_de_prueba(filas), "Escuela de Prueba", GENERADO)
    paginas = lector(contenido).pages
    total = len(paginas)
    assert total >= 2
    segunda = " ".join(paginas[1].extract_text().split())
    ultima = " ".join(paginas[-1].extract_text().split())
    assert f"Página 2 de {total}" in segunda
    assert "N.º" in segunda  # encabezado de la tabla repetido
    assert "Reporte de prueba" not in segunda  # el título solo va en la primera página
    assert "Total: 120" in ultima
    assert "Nota de prueba" in ultima


def test_generar_pdf_de_una_pagina_indica_pagina_1_de_1():
    reporte = reporte_de_prueba([[1, "Ana"]], fila_total=["Total", 1])
    texto = texto_pdf(generar_pdf(reporte, "Escuela de Prueba", GENERADO))
    assert "Página 1 de 1" in texto
    assert "Uso interno" in texto
    assert "20/11/2026" in texto
    assert "Total" in texto