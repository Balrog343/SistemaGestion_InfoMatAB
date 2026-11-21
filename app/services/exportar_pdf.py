from io import BytesIO
from xml.sax.saxutils import escape

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_RIGHT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.pdfgen import canvas
from reportlab.platypus import (
    HRFlowable,
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

MARGEN = 1.5 * cm
COLUMNAS_PARA_HORIZONTAL = 6  # con 6 o más columnas la hoja se usa en horizontal

AZUL = colors.HexColor("#1f3a5f")
FRANJA = colors.HexColor("#f2f5f9")
LINEA = colors.HexColor("#c5ccd6")
TOTAL = colors.HexColor("#e6ebf2")
GRIS = colors.HexColor("#555555")

ALINEACION = {"left": TA_LEFT, "center": TA_CENTER, "right": TA_RIGHT}
_BASE = getSampleStyleSheet()["Normal"]


def _estilo(nombre, **opciones):
    return ParagraphStyle(nombre, parent=_BASE, **opciones)


ESTILO_INSTITUCION = _estilo("institucion", fontName="Helvetica-Bold", fontSize=13, leading=16)
ESTILO_TITULO = _estilo("titulo", fontName="Helvetica-Bold", fontSize=11, leading=14, textColor=AZUL)
ESTILO_TEXTO = _estilo("texto", fontSize=9, leading=12)
ESTILO_CRITERIO = _estilo("criterio", fontSize=8.5, leading=11)
ESTILO_NOTA = _estilo(
    "nota", fontName="Helvetica-Oblique", fontSize=8, leading=10, textColor=GRIS
)


def _estilo_celda(alineacion, encabezado=False, negrita=False):
    return _estilo(
        f"celda-{alineacion}-{int(encabezado)}-{int(negrita)}",
        fontName="Helvetica-Bold" if (encabezado or negrita) else "Helvetica",
        fontSize=8,
        leading=10,
        alignment=ALINEACION.get(alineacion, TA_LEFT),
        textColor=colors.white if encabezado else colors.black,
    )


def _p(valor, estilo):
    """Párrafo con el texto escapado: los datos nunca se interpretan como marcado."""
    return Paragraph(escape(str(valor)), estilo)


def _tabla_criterios(reporte, ancho):
    datos = [
        [Paragraph(f"<b>{escape(etiqueta)}:</b>", ESTILO_CRITERIO), _p(valor, ESTILO_CRITERIO)]
        for etiqueta, valor in reporte.filtros_texto()
    ]
    tabla = Table(datos, colWidths=[4 * cm, ancho - 4 * cm], hAlign="LEFT")
    tabla.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 1),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 1),
            ]
        )
    )
    return tabla


def _tabla_datos(reporte, ancho):
    columnas = len(reporte.columnas)
    alineaciones = reporte.alineaciones or ["left"] * columnas
    pesos = reporte.pesos or [1] * columnas
    anchos = [ancho * peso / sum(pesos) for peso in pesos]

    datos = [
        [
            _p(nombre, _estilo_celda(alineacion, encabezado=True))
            for nombre, alineacion in zip(reporte.columnas, alineaciones)
        ]
    ]
    for fila in reporte.filas_texto():
        datos.append([_p(v, _estilo_celda(a)) for v, a in zip(fila, alineaciones)])
    total = reporte.fila_total_texto()
    if total:
        datos.append([_p(v, _estilo_celda(a, negrita=True)) for v, a in zip(total, alineaciones)])

    estilos = [
        ("BACKGROUND", (0, 0), (-1, 0), AZUL),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, FRANJA]),
        ("LINEBELOW", (0, 0), (-1, -1), 0.25, LINEA),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    if total:
        estilos += [
            ("BACKGROUND", (0, -1), (-1, -1), TOTAL),
            ("LINEABOVE", (0, -1), (-1, -1), 1, colors.black),
        ]
    tabla = Table(datos, colWidths=anchos, repeatRows=1)  # el encabezado se repite en cada página
    tabla.setStyle(TableStyle(estilos))
    return tabla


def _canvas_con_pie(texto_pie):
    """Canvas que dibuja el pie de página con 'Página X de Y' (necesita dos pasadas)."""

    class CanvasConPie(canvas.Canvas):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs)
            self._estados_paginas = []

        def showPage(self):
            self._estados_paginas.append(dict(self.__dict__))
            self._startPage()

        def save(self):
            total = len(self._estados_paginas)
            for estado in self._estados_paginas:
                self.__dict__.update(estado)
                self._dibujar_pie(total)
                super().showPage()
            super().save()

        def _dibujar_pie(self, total):
            ancho, _ = self._pagesize
            self.setStrokeColor(LINEA)
            self.setLineWidth(0.5)
            self.line(MARGEN, 1.4 * cm, ancho - MARGEN, 1.4 * cm)
            self.setFont("Helvetica", 8)
            self.setFillColor(GRIS)
            self.drawString(MARGEN, 0.9 * cm, texto_pie)
            self.drawRightString(ancho - MARGEN, 0.9 * cm, f"Página {self._pageNumber} de {total}")

    return CanvasConPie


def generar_pdf(reporte, institucion, generado):
    """Convierte un Reporte en un PDF (bytes), con encabezado, criterios y pie de página."""
    tamano = landscape(A4) if len(reporte.columnas) >= COLUMNAS_PARA_HORIZONTAL else A4
    ancho_util = tamano[0] - 2 * MARGEN

    buffer = BytesIO()
    documento = SimpleDocTemplate(
        buffer,
        pagesize=tamano,
        leftMargin=MARGEN,
        rightMargin=MARGEN,
        topMargin=MARGEN,
        bottomMargin=2 * cm,
        title=f"{reporte.titulo} - {institucion}",
        author=institucion,
        subject=reporte.titulo,
        creator="Sistema de matrícula",
    )

    elementos = [
        _p(institucion, ESTILO_INSTITUCION),
        _p(reporte.titulo, ESTILO_TITULO),
        _p(f"Generado el {generado:%d/%m/%Y a las %H:%M}", ESTILO_NOTA),
        HRFlowable(width="100%", thickness=0.8, color=AZUL, spaceBefore=3, spaceAfter=6),
        _tabla_criterios(reporte, ancho_util),
        Spacer(1, 0.4 * cm),
    ]

    if reporte.filas:
        elementos.append(_tabla_datos(reporte, ancho_util))
    else:
        elementos.append(_p("No hay registros para los criterios elegidos.", ESTILO_TEXTO))

    if reporte.resumen:
        elementos.append(Spacer(1, 0.4 * cm))
        for etiqueta, valor in reporte.resumen_texto():
            elementos.append(Paragraph(f"<b>{escape(etiqueta)}:</b> {escape(valor)}", ESTILO_TEXTO))
    for nota in reporte.notas:
        elementos.append(Spacer(1, 0.2 * cm))
        elementos.append(_p(nota, ESTILO_NOTA))

    pie = f"Uso interno · {institucion} · Generado el {generado:%d/%m/%Y %H:%M}"
    documento.build(elementos, canvasmaker=_canvas_con_pie(pie))
    return buffer.getvalue()