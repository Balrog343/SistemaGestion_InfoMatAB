from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime

from sqlalchemy import case, func, select
from sqlalchemy.orm import joinedload

from app.extensions import db
from app.models import Estudiante, Matricula, Nivel
from app.services.consulta_matriculas import construir_consulta
from app.services.edad import calcular_edad
from app.services.normalizacion import compactar_documento, normalizar_documento

ETIQUETA_PAGO = {"pagado": "Pagado", "pendiente": "Pago pendiente"}


class ErrorReporte(Exception):
    """Parámetros incompletos o inválidos para generar un reporte."""


def texto(valor):
    """Valor listo para mostrar en pantalla o en el PDF."""
    if valor is None or valor == "":
        return "—"
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y %H:%M")
    if isinstance(valor, date):
        return valor.strftime("%d/%m/%Y")
    return str(valor)


@dataclass
class Reporte:
    """Contenido de un reporte, independiente del formato (pantalla, PDF o Excel)."""

    clave: str
    titulo: str
    columnas: list
    filas: list
    filtros: list = field(default_factory=list)  # [(etiqueta, valor)] criterios aplicados
    alineaciones: list = field(default_factory=list)  # "left" | "center" | "right"
    pesos: list = field(default_factory=list)  # anchos relativos de cada columna
    fila_total: list | None = None
    resumen: list = field(default_factory=list)  # [(etiqueta, valor)]
    notas: list = field(default_factory=list)

    def filas_texto(self):
        return [[texto(valor) for valor in fila] for fila in self.filas]

    def fila_total_texto(self):
        return [texto(valor) for valor in self.fila_total] if self.fila_total else None

    def filtros_texto(self):
        return [(etiqueta, texto(valor)) for etiqueta, valor in self.filtros]

    def resumen_texto(self):
        return [(etiqueta, texto(valor)) for etiqueta, valor in self.resumen]


# ---------- Utilidades ----------

def _anio_requerido(p):
    anio = p.get("anio")
    if not anio or not 2000 <= anio <= 2100:
        raise ErrorReporte("Seleccione el año lectivo.")
    return anio


def _nivel(p):
    """Devuelve (id, nombre) del nivel elegido, o (None, 'Todos')."""
    id_nivel = p.get("id_nivel")
    if not id_nivel:
        return None, "Todos"
    nivel = db.session.get(Nivel, id_nivel)
    if nivel is None:
        raise ErrorReporte("El nivel seleccionado no existe.")
    return nivel.id, nivel.nombre


def _matriculas(anio, id_nivel, estado=""):
    """Matrículas ordenadas por nivel y apellido, con los mismos filtros de la consulta."""
    filtros = {"anio": anio, "id_nivel": id_nivel, "estado_pago": estado}
    consulta = construir_consulta(filtros, orden="nivel", direccion="asc")
    return db.session.scalars(consulta).all()


def _nombre(estudiante):
    return f"{estudiante.apellidos}, {estudiante.nombres}"


def _porcentaje(cantidad, total):
    if not total:
        return "0 %"
    return f"{cantidad * 100 / total:.1f}".replace(".", ",") + " %"


# ---------- Reportes ----------

def matriculas_anio(p):
    anio = _anio_requerido(p)
    id_nivel, nombre_nivel = _nivel(p)
    estado = p.get("estado") or ""
    matriculas = _matriculas(anio, id_nivel, estado)
    filas = [
        [
            i,
            _nombre(m.estudiante),
            m.estudiante.numero_documento,
            m.nivel.nombre,
            m.fecha_matricula,
            ETIQUETA_PAGO[m.estado_pago],
            m.numero_recibo,
        ]
        for i, m in enumerate(matriculas, start=1)
    ]
    pagadas = sum(1 for m in matriculas if m.estado_pago == "pagado")
    return Reporte(
        clave="matriculas-anio",
        titulo="Matrículas de un año lectivo",
        filtros=[
            ("Año lectivo", anio),
            ("Nivel", nombre_nivel),
            ("Estado de pago", ETIQUETA_PAGO.get(estado, "Todos")),
        ],
        columnas=["N.º", "Estudiante", "Documento", "Nivel", "Fecha de matrícula", "Pago", "Recibo"],
        alineaciones=["center", "left", "left", "left", "center", "left", "left"],
        pesos=[0.6, 3, 1.6, 1.8, 1.5, 1.6, 1.3],
        filas=filas,
        resumen=[
            ("Total de matrículas", len(matriculas)),
            ("Pagadas", pagadas),
            ("Pendientes", len(matriculas) - pagadas),
        ],
    )


def estudiantes_por_nivel(p):
    anio = _anio_requerido(p)
    registros = db.session.execute(
        select(
            Nivel.nombre,
            func.count(Matricula.id),
            func.coalesce(func.sum(case((Matricula.estado_pago == "pagado", 1), else_=0)), 0),
        )
        .select_from(Nivel)
        .outerjoin(Matricula, (Matricula.id_nivel == Nivel.id) & (Matricula.anio == anio))
        .where(Nivel.activo.is_(True))
        .group_by(Nivel.id, Nivel.nombre, Nivel.orden)
        .order_by(Nivel.orden)
    ).all()
    filas = [[nombre, int(total), int(pagadas), int(total) - int(pagadas)] for nombre, total, pagadas in registros]
    total = sum(fila[1] for fila in filas)
    pagadas = sum(fila[2] for fila in filas)
    return Reporte(
        clave="estudiantes-por-nivel",
        titulo="Estudiantes por nivel escolar",
        filtros=[("Año lectivo", anio)],
        columnas=["Nivel", "Matriculados", "Pagadas", "Pendientes"],
        alineaciones=["left", "center", "center", "center"],
        pesos=[3, 1.5, 1.5, 1.5],
        filas=filas,
        fila_total=["Total", total, pagadas, total - pagadas],
    )


def estudiantes_por_edad(p):
    anio = _anio_requerido(p)
    id_nivel, nombre_nivel = _nivel(p)
    consulta = (
        select(Estudiante.fecha_nacimiento, Matricula.fecha_matricula)
        .join(Matricula, Matricula.id_estudiante == Estudiante.id)
        .where(Matricula.anio == anio)
    )
    if id_nivel:
        consulta = consulta.where(Matricula.id_nivel == id_nivel)
    conteo = Counter(
        calcular_edad(nacimiento, matricula) for nacimiento, matricula in db.session.execute(consulta).all()
    )
    total = sum(conteo.values())
    filas = [[edad, cantidad, _porcentaje(cantidad, total)] for edad, cantidad in sorted(conteo.items())]
    return Reporte(
        clave="estudiantes-por-edad",
        titulo="Estudiantes por edad",
        filtros=[("Año lectivo", anio), ("Nivel", nombre_nivel)],
        columnas=["Edad (años)", "Estudiantes", "Porcentaje"],
        alineaciones=["center", "center", "center"],
        pesos=[1.5, 1.5, 1.5],
        filas=filas,
        fila_total=["Total", total, _porcentaje(total, total)] if total else None,
        notas=["La edad se calcula a la fecha de matrícula de cada estudiante."],
    )


def matriculas_pagadas(p):
    anio = _anio_requerido(p)
    id_nivel, nombre_nivel = _nivel(p)
    matriculas = _matriculas(anio, id_nivel, "pagado")
    filas = [
        [i, _nombre(m.estudiante), m.estudiante.numero_documento, m.nivel.nombre, m.fecha_pago, m.numero_recibo]
        for i, m in enumerate(matriculas, start=1)
    ]
    return Reporte(
        clave="matriculas-pagadas",
        titulo="Matrículas pagadas",
        filtros=[("Año lectivo", anio), ("Nivel", nombre_nivel)],
        columnas=["N.º", "Estudiante", "Documento", "Nivel", "Fecha de pago", "Recibo"],
        alineaciones=["center", "left", "left", "left", "center", "left"],
        pesos=[0.6, 3, 1.6, 1.8, 1.5, 1.4],
        filas=filas,
        resumen=[("Total de matrículas pagadas", len(matriculas))],
    )


def matriculas_pendientes(p):
    anio = _anio_requerido(p)
    id_nivel, nombre_nivel = _nivel(p)
    matriculas = _matriculas(anio, id_nivel, "pendiente")
    filas = [
        [
            i,
            _nombre(m.estudiante),
            m.estudiante.numero_documento,
            m.nivel.nombre,
            m.fecha_matricula,
            m.estudiante.acudiente.nombre_completo,
            m.estudiante.acudiente.telefono_principal,
        ]
        for i, m in enumerate(matriculas, start=1)
    ]
    return Reporte(
        clave="matriculas-pendientes",
        titulo="Matrículas con pago pendiente",
        filtros=[("Año lectivo", anio), ("Nivel", nombre_nivel)],
        columnas=["N.º", "Estudiante", "Documento", "Nivel", "Fecha de matrícula", "Acudiente", "Teléfono"],
        alineaciones=["center", "left", "left", "left", "center", "left", "left"],
        pesos=[0.6, 2.6, 1.5, 1.6, 1.4, 2.4, 1.3],
        filas=filas,
        resumen=[("Total de matrículas pendientes", len(matriculas))],
    )


def listado_general(p):
    estudiantes = db.session.scalars(
        select(Estudiante)
        .options(joinedload(Estudiante.acudiente))
        .order_by(Estudiante.apellidos, Estudiante.nombres)
    ).all()
    filas = [
        [i, _nombre(e), e.numero_documento, e.edad, e.acudiente.nombre_completo, e.acudiente.telefono_principal]
        for i, e in enumerate(estudiantes, start=1)
    ]
    return Reporte(
        clave="listado-general",
        titulo="Listado general de estudiantes",
        filtros=[("Alcance", "Todos los estudiantes registrados")],
        columnas=["N.º", "Estudiante", "Documento", "Edad", "Acudiente", "Teléfono"],
        alineaciones=["center", "left", "left", "center", "left", "left"],
        pesos=[0.6, 3, 1.6, 0.8, 2.6, 1.4],
        filas=filas,
        resumen=[("Total de estudiantes", len(estudiantes))],
        notas=["La edad corresponde a la fecha en que se genera el reporte."],
    )


def historial_estudiante(p):
    documento = compactar_documento(normalizar_documento(p.get("documento") or ""))
    if not documento:
        raise ErrorReporte("Ingrese la cédula del estudiante.")
    estudiante = db.session.scalar(
        select(Estudiante)
        .where(func.replace(Estudiante.numero_documento, "-", "") == documento)
        .limit(1)
    )
    if estudiante is None:
        raise ErrorReporte("No se encontró ningún estudiante con esa cédula.")
    matriculas = sorted(estudiante.matriculas, key=lambda m: m.anio)
    filas = [
        [
            m.anio,
            m.nivel.nombre,
            m.fecha_matricula,
            estudiante.edad_en(m.fecha_matricula),
            ETIQUETA_PAGO[m.estado_pago],
            m.numero_recibo,
            m.fecha_pago,
        ]
        for m in matriculas
    ]
    return Reporte(
        clave="historial-estudiante",
        titulo="Historial de un estudiante",
        filtros=[
            ("Estudiante", estudiante.nombre_completo),
            ("Documento", f"{estudiante.tipo_documento_texto}: {estudiante.numero_documento}"),
            ("Fecha de nacimiento", estudiante.fecha_nacimiento),
            ("Acudiente actual", estudiante.acudiente.nombre_completo),
        ],
        columnas=["Año", "Nivel", "Fecha de matrícula", "Edad al matricularse", "Pago", "Recibo", "Fecha de pago"],
        alineaciones=["center", "left", "center", "center", "left", "left", "center"],
        pesos=[0.8, 2, 1.6, 1.5, 1.6, 1.4, 1.5],
        filas=filas,
        resumen=[("Total de matrículas", len(matriculas))],
        notas=[
            "El acudiente mostrado es el vigente"
        ],
    )


# ---------- Catálogo ----------

CATALOGO = [
    {
        "clave": "matriculas-anio",
        "titulo": "Matrículas de un año lectivo",
        "descripcion": "Listado de matrículas de un año, ordenado por nivel. Con el filtro de nivel se obtienen los estudiantes matriculados en un grado.",
        "parametros": ("anio", "nivel", "estado"),
    },
    {
        "clave": "estudiantes-por-nivel",
        "titulo": "Estudiantes por nivel escolar",
        "descripcion": "Cantidad de matriculados, pagadas y pendientes en cada nivel.",
        "parametros": ("anio",),
    },
    {
        "clave": "estudiantes-por-edad",
        "titulo": "Estudiantes por edad",
        "descripcion": "Cantidad y porcentaje de estudiantes matriculados por edad.",
        "parametros": ("anio", "nivel"),
    },
    {
        "clave": "matriculas-pagadas",
        "titulo": "Matrículas pagadas",
        "descripcion": "Listado de matrículas pagadas, con su fecha de pago y número de recibo.",
        "parametros": ("anio", "nivel"),
    },
    {
        "clave": "matriculas-pendientes",
        "titulo": "Matrículas con pago pendiente",
        "descripcion": "Listado de matrículas pendientes, con el acudiente y su teléfono para dar seguimiento.",
        "parametros": ("anio", "nivel"),
    },
    {
        "clave": "listado-general",
        "titulo": "Listado general de estudiantes",
        "descripcion": "Todos los estudiantes registrados en el sistema, con su acudiente.",
        "parametros": (),
    },
    {
        "clave": "historial-estudiante",
        "titulo": "Historial de un estudiante",
        "descripcion": "Todas las matrículas de un estudiante, de la más antigua a la más reciente.",
        "parametros": ("documento",),
    },
]

CONSTRUCTORES = {
    "matriculas-anio": matriculas_anio,
    "estudiantes-por-nivel": estudiantes_por_nivel,
    "estudiantes-por-edad": estudiantes_por_edad,
    "matriculas-pagadas": matriculas_pagadas,
    "matriculas-pendientes": matriculas_pendientes,
    "listado-general": listado_general,
    "historial-estudiante": historial_estudiante,
}


def construir_reporte(clave, parametros):
    """Genera un reporte. Lanza ErrorReporte si faltan o son inválidos sus parámetros."""
    return CONSTRUCTORES[clave](parametros)