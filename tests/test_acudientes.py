from datetime import date, timedelta

import pytest
from sqlalchemy import func, select

from app.extensions import db
from app.models import Acudiente, Estudiante

URL = "/admin/acudientes"


def datos_validos(**cambios):
    datos = {
        "tipo_documento": "cedula",
        "numero_documento": "8-123-456",
        "nombres": "María",
        "apellidos": "Pérez",
        "fecha_nacimiento": "1985-05-20",
        "telefono_principal": "6000-0000",
        "telefono_secundario": "",
    }
    datos.update(cambios)
    return datos


def _leer(app, numero):
    with app.app_context():
        a = db.session.scalar(select(Acudiente).where(Acudiente.numero_documento == numero))
        if a is None:
            return None
        return {
            "id": a.id,
            "fecha_nacimiento": a.fecha_nacimiento,
            "telefono_secundario": a.telefono_secundario,
        }


def _contar(app):
    with app.app_context():
        return db.session.scalar(select(func.count()).select_from(Acudiente))


# ---------- Acceso ----------

@pytest.mark.parametrize("ruta", [URL + "/", URL + "/nuevo"])
def test_rutas_exigen_sesion(client, ruta):
    respuesta = client.get(ruta)
    assert respuesta.status_code == 302
    assert "/auth/login" in respuesta.headers["Location"]


# ---------- Registro ----------

def test_registrar_acudiente_valido(app, client, sesion):
    sesion()
    respuesta = client.post(URL + "/nuevo", data=datos_validos())
    assert respuesta.status_code == 302
    guardado = _leer(app, "8-123-456")
    assert guardado is not None
    assert guardado["telefono_secundario"] is None
    assert respuesta.headers["Location"].endswith(f"{URL}/{guardado['id']}")


def test_documento_se_guarda_normalizado(app, client, sesion):
    sesion()
    client.post(URL + "/nuevo", data=datos_validos(numero_documento=" pe - 12 - 345 "))
    assert _leer(app, "PE-12-345") is not None


def test_telefono_secundario_se_guarda(app, client, sesion):
    sesion()
    client.post(URL + "/nuevo", data=datos_validos(telefono_secundario="6111-2222"))
    assert _leer(app, "8-123-456")["telefono_secundario"] == "6111-2222"


def test_rechaza_documento_duplicado_con_otro_formato(app, client, sesion, crear_acudiente):
    crear_acudiente(numero="8-123-456")
    sesion()
    respuesta = client.post(URL + "/nuevo", data=datos_validos(numero_documento="8123456"))
    assert respuesta.status_code == 200
    assert "Ya existe un acudiente" in respuesta.get_data(as_text=True)
    assert _contar(app) == 1


@pytest.mark.parametrize("numero", ["12", "12#45", "8--123", "N/A"])
def test_rechaza_documento_invalido(app, client, sesion, numero):
    sesion()
    respuesta = client.post(URL + "/nuevo", data=datos_validos(numero_documento=numero))
    assert respuesta.status_code == 200
    assert _contar(app) == 0


def test_rechaza_fecha_futura(app, client, sesion):
    sesion()
    futura = (date.today() + timedelta(days=1)).isoformat()
    respuesta = client.post(URL + "/nuevo", data=datos_validos(fecha_nacimiento=futura))
    assert respuesta.status_code == 200
    assert "no puede ser futura" in respuesta.get_data(as_text=True)
    assert _contar(app) == 0


def test_rechaza_acudiente_menor_de_edad(app, client, sesion):
    sesion()
    fecha = (date.today() - timedelta(days=365 * 10)).isoformat()
    respuesta = client.post(URL + "/nuevo", data=datos_validos(fecha_nacimiento=fecha))
    assert respuesta.status_code == 200
    assert "mayor de edad" in respuesta.get_data(as_text=True)
    assert _contar(app) == 0


def test_rechaza_telefono_invalido(app, client, sesion):
    sesion()
    respuesta = client.post(URL + "/nuevo", data=datos_validos(telefono_principal="abc"))
    assert respuesta.status_code == 200
    assert _contar(app) == 0


# ---------- Edición ----------

def test_editar_corrige_fecha_de_nacimiento(app, client, sesion, crear_acudiente):
    id_acudiente = crear_acudiente()
    sesion()
    respuesta = client.post(
        f"{URL}/{id_acudiente}/editar", data=datos_validos(fecha_nacimiento="1990-01-01")
    )
    assert respuesta.status_code == 302
    assert _leer(app, "8-123-456")["fecha_nacimiento"] == date(1990, 1, 1)


def test_editar_rechaza_documento_de_otro_acudiente(client, sesion, crear_acudiente):
    crear_acudiente(numero="8-123-456")
    id_segundo = crear_acudiente(numero="4-111-222", nombres="Luis", apellidos="Gómez")
    sesion()
    respuesta = client.post(
        f"{URL}/{id_segundo}/editar", data=datos_validos(numero_documento="8-123-456")
    )
    assert respuesta.status_code == 200
    assert "Ya existe un acudiente" in respuesta.get_data(as_text=True)


# ---------- Consulta y búsqueda ----------

def test_detalle_muestra_datos_y_estudiantes(app, client, sesion, crear_acudiente):
    id_acudiente = crear_acudiente()
    with app.app_context():
        db.session.add(
            Estudiante(
                tipo_documento="cedula_juvenil",
                numero_documento="E-8-1000",
                nombres="Ana",
                apellidos="Pérez",
                fecha_nacimiento=date(2018, 3, 10),
                id_acudiente=id_acudiente,
            )
        )
        db.session.commit()
    sesion()
    html = client.get(f"{URL}/{id_acudiente}").get_data(as_text=True)
    assert "María Pérez" in html
    assert "Pérez, Ana" in html


def test_detalle_inexistente_devuelve_404(client, sesion):
    sesion()
    assert client.get(f"{URL}/99999").status_code == 404


def test_busqueda_ignora_tildes_y_mayusculas(client, sesion, crear_acudiente):
    crear_acudiente()
    sesion()
    assert "Pérez" in client.get(URL + "/?q=perez").get_data(as_text=True)
    assert "Pérez" in client.get(URL + "/?q=MARIA").get_data(as_text=True)


def test_busqueda_por_documento_sin_guiones(client, sesion, crear_acudiente):
    crear_acudiente()
    sesion()
    assert "Pérez" in client.get(URL + "/?q=8123456").get_data(as_text=True)


def test_busqueda_sin_resultados(client, sesion, crear_acudiente):
    crear_acudiente()
    sesion()
    html = client.get(URL + "/?q=zzzz").get_data(as_text=True)
    assert "No se encontraron acudientes" in html


def test_paginacion(client, sesion, crear_acudiente):
    for i in range(16):
        crear_acudiente(numero=f"8-100-{i:03d}", nombres=f"Nombre{i:02d}", apellidos="Prueba")
    sesion()
    pagina1 = client.get(URL + "/").get_data(as_text=True)
    pagina2 = client.get(URL + "/?page=2").get_data(as_text=True)
    assert "16 resultado(s)" in pagina1
    assert "Nombre15" not in pagina1
    assert "Nombre15" in pagina2


# ---------- Eliminación ----------

def test_encargado_no_puede_eliminar(app, client, sesion, crear_acudiente):
    id_acudiente = crear_acudiente()
    sesion("encargado")
    assert client.post(f"{URL}/{id_acudiente}/eliminar").status_code == 403
    assert _contar(app) == 1


def test_administrador_elimina_acudiente_sin_estudiantes(app, client, sesion, crear_acudiente):
    id_acudiente = crear_acudiente()
    sesion("administrador")
    assert client.post(f"{URL}/{id_acudiente}/eliminar").status_code == 302
    assert _contar(app) == 0


def test_no_se_elimina_acudiente_con_estudiantes(app, client, sesion, crear_acudiente):
    id_acudiente = crear_acudiente()
    with app.app_context():
        db.session.add(
            Estudiante(
                tipo_documento="cedula_juvenil",
                numero_documento="E-8-1000",
                nombres="Ana",
                apellidos="Pérez",
                fecha_nacimiento=date(2018, 3, 10),
                id_acudiente=id_acudiente,
            )
        )
        db.session.commit()
    sesion("administrador")
    assert client.post(f"{URL}/{id_acudiente}/eliminar").status_code == 302
    assert _contar(app) == 1