"""Pruebas unitarias de las reglas RN-06 a RN-08 de ReservaService.

Siguen los casos de docs/plan_pruebas.md, §5.6 a §5.8, que el plan asigna
a este archivo (§6.2): RN06-01 a RN06-09, RN07-01 a RN07-05 y RN08-01. Los
casos RN07-06 a RN07-11 (cancelar_reserva) van en tests/unit/test_servicio.py
y RN08-02 y RN08-03 en las pruebas de integración.

Cada test llama directamente a la validación de la regla
(_validar_limite_reservas, _validar_antelacion y _validar_sala_activa) y
comprueba el mensaje exacto de docs/diseno.md (§5.1 y §11) o None si la
regla se cumple. Los mensajes esperados se escriben aquí a partir del
diseño y no se importan de app/.

El servicio usa el momento fijo AHORA = lunes 1 de marzo de 2027, 15:00
(fixture servicio de tests/conftest.py). Los casos que necesitan otro
momento crean su propio ReservaService(ahora=...).
"""

from datetime import date, datetime, timedelta

import pytest

from app.models import ESTADO_ACTIVA, ESTADO_CANCELADA
from app.services.reserva_service import ReservaService
from conftest import AHORA, crear_reserva_bd

# ----------------------------------------------------------------------
# Días de referencia (docs/plan_pruebas.md, §4.3)
# ----------------------------------------------------------------------

LUNES = date(2027, 3, 1)
MARTES = date(2027, 3, 2)
MIERCOLES = date(2027, 3, 3)

# ----------------------------------------------------------------------
# Mensajes exactos de docs/diseno.md (§5.1)
# ----------------------------------------------------------------------

MSG_MAXIMO_RESERVAS = "Has alcanzado el máximo de 3 reservas activas"
MSG_ANTELACION_CANCELAR = "Solo se puede cancelar con 24 h de antelación"
MSG_ANTELACION_MODIFICAR = "Solo se puede modificar con 24 h de antelación"
MSG_SALA_NO_DISPONIBLE = "La sala no está disponible"


def en(dia, hora, minuto=0, segundo=0):
    """Devuelve el datetime del día indicado a la hora indicada."""
    return datetime(dia.year, dia.month, dia.day, hora, minuto, segundo)


def crear_reservas_futuras(usuario, sala, cantidad):
    """Crea `cantidad` reservas activas futuras de 1 h para el usuario.

    Empiezan el martes a las 09:00, 10:00, 11:00..., sin solaparse.
    Devuelve la lista de reservas.
    """
    return [
        crear_reserva_bd(
            usuario, sala, en(MARTES, 9 + i), en(MARTES, 10 + i)
        )
        for i in range(cantidad)
    ]


# ----------------------------------------------------------------------
# RN-06: máximo de 3 reservas activas futuras (plan, §5.6)
# ----------------------------------------------------------------------


@pytest.mark.alta
@pytest.mark.parametrize(
    ("reservas_previas", "esperado"),
    [
        pytest.param(2, None, id="RN06-01-con-2-crea-la-3a"),
        pytest.param(3, MSG_MAXIMO_RESERVAS, id="RN06-02-con-3-crea-la-4a"),
    ],
)
def test_rn06_limite_de_reservas(
    servicio, socio, sala, reservas_previas, esperado
):
    """RN-06: el socio puede tener 3 reservas activas futuras, no 4."""
    crear_reservas_futuras(socio, sala, reservas_previas)
    assert servicio._validar_limite_reservas(socio) == esperado


@pytest.mark.alta
@pytest.mark.parametrize(
    ("inicio", "fin", "estado", "esperado"),
    [
        pytest.param(
            en(LUNES, 14), en(LUNES, 16), ESTADO_ACTIVA, MSG_MAXIMO_RESERVAS,
            id="RN06-03-en-curso-cuenta",
        ),
        pytest.param(
            en(LUNES, 14), AHORA, ESTADO_ACTIVA, None,
            id="RN06-04-fin-igual-a-AHORA-no-cuenta",
        ),
        pytest.param(
            en(MIERCOLES, 10), en(MIERCOLES, 11), ESTADO_CANCELADA, None,
            id="RN06-05-cancelada-no-cuenta",
        ),
        pytest.param(
            en(LUNES, 10), en(LUNES, 11), ESTADO_ACTIVA, None,
            id="RN06-06-pasada-no-cuenta",
        ),
    ],
)
def test_rn06_que_reservas_cuentan(
    servicio, socio, sala, inicio, fin, estado, esperado
):
    """RN-06 y decisión 8: cuentan las activas con fin posterior a AHORA.

    El socio tiene 2 reservas activas futuras y una tercera del tipo
    indicado. Solo se alcanza el máximo si esa tercera cuenta.
    """
    crear_reservas_futuras(socio, sala, 2)
    cancelada = estado == ESTADO_CANCELADA
    crear_reserva_bd(
        socio,
        sala,
        inicio,
        fin,
        estado=estado,
        cancelada_en=AHORA if cancelada else None,
        cancelada_por=socio if cancelada else None,
    )
    assert servicio._validar_limite_reservas(socio) == esperado


@pytest.mark.alta
@pytest.mark.parametrize(
    ("reservas_previas", "esperado"),
    [
        pytest.param(3, None, id="RN06-07-admin-con-3"),
        pytest.param(4, None, id="RN06-07-admin-con-4"),
    ],
)
def test_rn06_admin_sin_limite(
    servicio, admin, sala, reservas_previas, esperado
):
    """RN-06: el administrador no tiene límite de reservas."""
    crear_reservas_futuras(admin, sala, reservas_previas)
    assert servicio._validar_limite_reservas(admin) == esperado


@pytest.mark.alta
@pytest.mark.parametrize(
    "esperado",
    [pytest.param(None, id="RN06-08-con-3-excluyendo-una")],
)
def test_rn06_reserva_excluida_no_cuenta(servicio, socio, sala, esperado):
    """RN-06 y decisión 8: la reserva que se modifica no cuenta."""
    reservas = crear_reservas_futuras(socio, sala, 3)
    resultado = servicio._validar_limite_reservas(
        socio, reserva_excluida_id=reservas[0].id
    )
    assert resultado == esperado


@pytest.mark.alta
@pytest.mark.parametrize(
    "esperado",
    [pytest.param(None, id="RN06-09-reservas-de-otro-socio-no-cuentan")],
)
def test_rn06_reservas_de_otro_socio_no_cuentan(
    servicio, socio, otro_socio, sala, sala_pequena, esperado
):
    """RN-06: solo cuentan las reservas del propio socio.

    El socio tiene 2 y el otro socio 1: si se contaran todas, serían 3 y
    se alcanzaría el máximo.
    """
    crear_reservas_futuras(socio, sala, 2)
    crear_reserva_bd(
        otro_socio, sala_pequena, en(MARTES, 9), en(MARTES, 10)
    )
    assert servicio._validar_limite_reservas(socio) == esperado


# ----------------------------------------------------------------------
# RN-07: antelación de 24 h, inclusive (plan, §5.7, casos 01 a 05)
# ----------------------------------------------------------------------


@pytest.fixture
def reserva_martes_15(socio, sala):
    """Reserva activa del socio el martes de 15:00 a 16:00.

    Con AHORA = lunes 15:00, faltan exactamente 24 h para su inicio.
    """
    return crear_reserva_bd(socio, sala, en(MARTES, 15), en(MARTES, 16))


@pytest.mark.alta
@pytest.mark.parametrize(
    ("ahora", "accion", "esperado"),
    [
        pytest.param(
            AHORA, "cancelar", None,
            id="RN07-01-exactamente-24-h",
        ),
        pytest.param(
            AHORA + timedelta(seconds=1), "cancelar",
            MSG_ANTELACION_CANCELAR,
            id="RN07-02-24-h-menos-1-s",
        ),
        pytest.param(
            AHORA + timedelta(minutes=1), "cancelar",
            MSG_ANTELACION_CANCELAR,
            id="RN07-02-24-h-menos-1-min-ejemplo-del-diseno",
        ),
        pytest.param(
            AHORA + timedelta(seconds=1), "modificar",
            MSG_ANTELACION_MODIFICAR,
            id="RN07-05-modificar-con-menos-de-24-h",
        ),
    ],
)
def test_rn07_antelacion_24_h(
    app, reserva_martes_15, ahora, accion, esperado
):
    """RN-07 y decisión 9: hasta 24 h antes del inicio, inclusive."""
    servicio = ReservaService(ahora=ahora)
    resultado = servicio._validar_antelacion(reserva_martes_15, accion=accion)
    assert resultado == esperado


@pytest.mark.alta
@pytest.mark.parametrize(
    ("inicio", "fin", "esperado"),
    [
        pytest.param(
            en(LUNES, 14), en(LUNES, 16), MSG_ANTELACION_CANCELAR,
            id="RN07-03-reserva-en-curso",
        ),
        pytest.param(
            en(LUNES, 10), en(LUNES, 11), MSG_ANTELACION_CANCELAR,
            id="RN07-04-reserva-pasada",
        ),
    ],
)
def test_rn07_socio_no_cancela_en_curso_ni_pasada(
    servicio, socio, sala, inicio, fin, esperado
):
    """RN-07 y decisión 9: el socio no cancela reservas en curso ni pasadas."""
    reserva = crear_reserva_bd(socio, sala, inicio, fin)
    resultado = servicio._validar_antelacion(reserva, accion="cancelar")
    assert resultado == esperado


# ----------------------------------------------------------------------
# RN-08: sala desactivada (plan, §5.8, caso 01)
# ----------------------------------------------------------------------


@pytest.mark.alta
@pytest.mark.parametrize(
    ("nombre_fixture_sala", "esperado"),
    [
        pytest.param(
            "sala_inactiva", MSG_SALA_NO_DISPONIBLE,
            id="RN08-01-sala-desactivada",
        ),
        pytest.param(
            "sala", None,
            id="RN08-01-contraste-sala-activa",
        ),
    ],
)
def test_rn08_sala_activa(servicio, request, nombre_fixture_sala, esperado):
    """RN-08: no se puede reservar una sala desactivada."""
    sala = request.getfixturevalue(nombre_fixture_sala)
    assert servicio._validar_sala_activa(sala) == esperado
