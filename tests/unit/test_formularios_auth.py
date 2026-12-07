"""Pruebas unitarias de los formularios y de _es_ruta_interna.

Siguen los casos de docs/plan_pruebas.md que el plan asigna a este archivo
(§6.2): FRM-01 a FRM-06 (§5.12) y SEG-05 y SEG-06 (§5.11). FRM-07 necesita
la BD y una ruta, así que va en tests/integration/test_admin.py.

Los formularios se validan dentro de un contexto de petición POST creado a
partir de la fixture app. TestConfig desactiva CSRF, así que los datos se
envían sin token. Cada caso parte de unos datos válidos y cambia un solo
campo, para que un fallo solo pueda deberse a ese campo.

Todos los casos son de prioridad media (plan, §2: "Formularios" y
"_es_ruta_interna (redirección abierta)").
"""

from datetime import date, datetime, time, timedelta

import pytest

from app.blueprints.auth import _es_ruta_interna
from app.forms import LoginForm, ReservaForm, SalaForm, _a_hora, _opciones_hora
from conftest import EMAIL_SOCIO, PASSWORD_SOCIO

# ----------------------------------------------------------------------
# Mensajes exactos de docs/diseno.md (decisión 17)
# ----------------------------------------------------------------------

MSG_MINIMO_ASISTENTES = "Debe haber al menos 1 asistente."

# ----------------------------------------------------------------------
# Datos válidos de partida
# ----------------------------------------------------------------------

DATOS_RESERVA = {
    "fecha": "2027-03-02",
    "hora_inicio": "09:00",
    "hora_fin": "10:00",
    "asistentes": "2",
    "motivo": "Reunión de equipo",
}

DATOS_SALA = {
    "nombre": "Sala de Pruebas",
    "aforo": "6",
    "descripcion": "",
}

DATOS_LOGIN = {
    "email": EMAIL_SOCIO,
    "password": PASSWORD_SOCIO,
}

DOMINIO_EMAIL = "@coworking.test"


def email_de_longitud(longitud):
    """Devuelve un email con formato válido de exactamente `longitud` caracteres."""
    return "a" * (longitud - len(DOMINIO_EMAIL)) + DOMINIO_EMAIL


def validar_formulario(app, clase_formulario, datos_base, cambios):
    """Valida un formulario con los datos base modificados por `cambios`.

    Crea un contexto de petición POST con esos datos, construye el
    formulario (que lee request.form) y llama a validate(). Si el
    formulario tiene equipamientos, rellena sus opciones con una lista
    vacía, como haría la vista (ver el docstring de app/forms.py).
    Devuelve una tupla (es_valido, errores).
    """
    datos = {**datos_base, **cambios}
    with app.test_request_context("/", method="POST", data=datos):
        formulario = clase_formulario()
        if "equipamientos" in formulario:
            formulario.equipamientos.choices = []
        es_valido = formulario.validate()
        return es_valido, dict(formulario.errors)


# ----------------------------------------------------------------------
# FRM-01: opciones de hora (plan, §5.12)
# ----------------------------------------------------------------------


@pytest.mark.media
def test_frm01_opciones_hora():
    """FRM-01: de 08:00 a 20:00 en pasos de 30 min, 25 opciones."""
    opciones = _opciones_hora()
    valores = [valor for valor, _etiqueta in opciones]

    assert len(opciones) == 25
    assert opciones[0] == (time(8, 0), "08:00")
    assert opciones[-1] == (time(20, 0), "20:00")

    hoy = date.today()
    for anterior, siguiente in zip(valores, valores[1:]):
        diferencia = datetime.combine(hoy, siguiente) - datetime.combine(
            hoy, anterior
        )
        assert diferencia == timedelta(minutes=30)


# ----------------------------------------------------------------------
# FRM-02 y FRM-03: ReservaForm (plan, §5.12)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    ("motivo", "esperado"),
    [
        pytest.param("a" * 2, False, id="FRM-02-motivo-2-caracteres"),
        pytest.param("a" * 201, False, id="FRM-02-motivo-201-caracteres"),
        pytest.param("     ", False, id="FRM-02-motivo-solo-espacios"),
        pytest.param("a" * 3, True, id="FRM-02-motivo-3-caracteres"),
        pytest.param("a" * 200, True, id="FRM-02-motivo-200-caracteres"),
    ],
)
def test_frm02_longitud_del_motivo(app, motivo, esperado):
    """FRM-02: el motivo debe tener entre 3 y 200 caracteres sin espacios."""
    es_valido, errores = validar_formulario(
        app, ReservaForm, DATOS_RESERVA, {"motivo": motivo}
    )

    assert es_valido is esperado
    if esperado:
        assert errores == {}
    else:
        assert set(errores) == {"motivo"}


@pytest.mark.media
@pytest.mark.parametrize(
    "asistentes",
    [pytest.param("0", id="FRM-03-asistentes-0")],
)
def test_frm03_asistentes_minimo(app, asistentes):
    """FRM-03: con 0 asistentes el formulario no es válido."""
    es_valido, errores = validar_formulario(
        app, ReservaForm, DATOS_RESERVA, {"asistentes": asistentes}
    )

    assert es_valido is False
    assert errores == {"asistentes": [MSG_MINIMO_ASISTENTES]}


# ----------------------------------------------------------------------
# FRM-04: SalaForm (plan, §5.12)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    ("campo", "valor", "esperado"),
    [
        pytest.param("nombre", "S", False, id="FRM-04-nombre-1-caracter"),
        pytest.param("nombre", "S" * 61, False, id="FRM-04-nombre-61-caracteres"),
        pytest.param("aforo", "0", False, id="FRM-04-aforo-0"),
        pytest.param("aforo", "51", False, id="FRM-04-aforo-51"),
        pytest.param(
            "descripcion", "d" * 501, False,
            id="FRM-04-descripcion-501-caracteres",
        ),
        pytest.param("nombre", "S" * 2, True, id="FRM-04-nombre-2-caracteres"),
        pytest.param("nombre", "S" * 60, True, id="FRM-04-nombre-60-caracteres"),
        pytest.param("aforo", "1", True, id="FRM-04-aforo-1"),
        pytest.param("aforo", "50", True, id="FRM-04-aforo-50"),
        pytest.param(
            "descripcion", "d" * 500, True,
            id="FRM-04-descripcion-500-caracteres",
        ),
    ],
)
def test_frm04_limites_de_sala(app, campo, valor, esperado):
    """FRM-04: nombre de 2 a 60, aforo de 1 a 50, descripción hasta 500."""
    es_valido, errores = validar_formulario(
        app, SalaForm, DATOS_SALA, {campo: valor}
    )

    assert es_valido is esperado
    if esperado:
        assert errores == {}
    else:
        assert set(errores) == {campo}


# ----------------------------------------------------------------------
# FRM-05: LoginForm (plan, §5.12)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    ("email", "esperado"),
    [
        pytest.param("anacoworking.test", False, id="FRM-05-email-sin-arroba"),
        pytest.param(
            email_de_longitud(121), False, id="FRM-05-email-121-caracteres"
        ),
        pytest.param(EMAIL_SOCIO, True, id="FRM-05-control-email-valido"),
    ],
)
def test_frm05_formato_del_email(app, email, esperado):
    """FRM-05: el email necesita @ y no puede superar 120 caracteres."""
    es_valido, errores = validar_formulario(
        app, LoginForm, DATOS_LOGIN, {"email": email}
    )

    assert es_valido is esperado
    if esperado:
        assert errores == {}
    else:
        assert set(errores) == {"email"}


# ----------------------------------------------------------------------
# FRM-06: conversión a hora (plan, §5.12)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    "valor",
    [
        pytest.param("09:30", id="FRM-06-texto"),
        pytest.param(time(9, 30), id="FRM-06-objeto-time"),
    ],
)
def test_frm06_a_hora(valor):
    """FRM-06: _a_hora acepta "HH:MM" o un time y devuelve un time."""
    assert _a_hora(valor) == time(9, 30)


# ----------------------------------------------------------------------
# SEG-05 y SEG-06: _es_ruta_interna (plan, §5.11)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    "destino",
    [
        pytest.param("//otro.com", id="SEG-05-doble-barra"),
        pytest.param("https://otro.com", id="SEG-05-url-absoluta"),
        pytest.param("/\\otro.com", id="SEG-05-barra-invertida"),
        pytest.param("", id="SEG-05-vacio"),
        pytest.param(None, id="SEG-05-none"),
    ],
)
def test_seg05_rutas_externas_no_son_internas(destino):
    """SEG-05: las URLs externas, vacías o None no son rutas internas."""
    assert _es_ruta_interna(destino) is False


@pytest.mark.media
@pytest.mark.parametrize(
    "destino",
    [pytest.param("/salas/", id="SEG-06-ruta-relativa")],
)
def test_seg06_ruta_interna(destino):
    """SEG-06: una ruta relativa de la aplicación es interna."""
    assert _es_ruta_interna(destino) is True
