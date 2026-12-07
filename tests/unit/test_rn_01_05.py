"""Pruebas unitarias de las reglas RN-01 a RN-05 de ReservaService.

Siguen los casos de docs/plan_pruebas.md, §5.1 a §5.5 (RN01-01 a
RN05-09). Cada test llama directamente a la validación de la regla
(_validar_solape, _validar_horario, _validar_aforo, _validar_no_pasado y
_validar_duracion) y comprueba el mensaje exacto de docs/diseno.md (§5.1 y
§11) o None si la regla se cumple.

Los mensajes esperados se escriben aquí a partir del diseño y no se importan
de app/, para que un cambio de texto en el código se detecte como fallo.

El servicio usa el momento fijo AHORA = lunes 1 de marzo de 2027, 15:00
(fixture servicio de tests/conftest.py). Días de referencia (plan, §4.3):
lunes 2027-03-01 (hoy), martes 2027-03-02, sábado 2027-03-06 y domingo
2027-03-07.
"""

from datetime import date, datetime, timedelta

import pytest

from app.extensions import db
from app.models import ESTADO_CANCELADA
from conftest import AHORA, crear_reserva_bd

# ----------------------------------------------------------------------
# Días de referencia (docs/plan_pruebas.md, §4.3)
# ----------------------------------------------------------------------

LUNES = date(2027, 3, 1)
MARTES = date(2027, 3, 2)
MIERCOLES = date(2027, 3, 3)
SABADO = date(2027, 3, 6)
DOMINGO = date(2027, 3, 7)

# ----------------------------------------------------------------------
# Mensajes exactos de docs/diseno.md (§5.1 y §11, decisiones 2 y 4)
# ----------------------------------------------------------------------

MSG_SOLAPE_10_11 = "La sala ya está reservada entre 10:00 y 11:00"
MSG_FUERA_HORARIO_LABORABLE = "Fuera del horario de apertura (08:00–20:00)"
MSG_FUERA_HORARIO_SABADO = "Fuera del horario de apertura (09:00–14:00)"
MSG_CERRADO = "El coworking está cerrado ese día"
MSG_AFORO_6 = "Supera el aforo máximo (6)"
MSG_MIN_ASISTENTES = "Debe haber al menos 1 asistente"
MSG_PASADO = "No se puede reservar en el pasado"
MSG_DURACION_MAXIMA = "Duración máxima 4 h"
MSG_FIN_NO_POSTERIOR = "La hora de fin debe ser posterior a la de inicio"
MSG_MINUTOS = "Las horas deben ser en punto o y media"


def en(dia, hora, minuto=0, segundo=0):
    """Devuelve el datetime del día indicado a la hora indicada."""
    return datetime(dia.year, dia.month, dia.day, hora, minuto, segundo)


# ----------------------------------------------------------------------
# RN-01: solapes (plan, §5.1)
# ----------------------------------------------------------------------


@pytest.fixture
def reserva_existente(socio, sala):
    """Reserva activa del martes de 10:00 a 11:00 en la sala."""
    return crear_reserva_bd(socio, sala, en(MARTES, 10), en(MARTES, 11))


@pytest.mark.alta
@pytest.mark.parametrize(
    ("inicio", "fin", "esperado"),
    [
        pytest.param(
            en(MARTES, 11), en(MARTES, 12), None,
            id="RN01-01-empieza-cuando-termina-la-otra",
        ),
        pytest.param(
            en(MARTES, 9), en(MARTES, 10), None,
            id="RN01-02-termina-cuando-empieza-la-otra",
        ),
        pytest.param(
            en(MARTES, 10, 30), en(MARTES, 11, 30), MSG_SOLAPE_10_11,
            id="RN01-03-solapa-por-el-final",
        ),
        pytest.param(
            en(MARTES, 9, 30), en(MARTES, 10, 30), MSG_SOLAPE_10_11,
            id="RN01-04-solapa-por-el-inicio",
        ),
        pytest.param(
            en(MARTES, 9), en(MARTES, 12), MSG_SOLAPE_10_11,
            id="RN01-05-contiene-a-la-otra",
        ),
        pytest.param(
            en(MARTES, 10), en(MARTES, 11), MSG_SOLAPE_10_11,
            id="RN01-06-identica",
        ),
    ],
)
def test_rn01_solape_con_reserva_existente(
    servicio, sala, reserva_existente, inicio, fin, esperado
):
    """RN-01: intervalos semiabiertos [inicio, fin) frente a 10:00–11:00."""
    assert servicio._validar_solape(sala, inicio, fin) == esperado


@pytest.mark.alta
@pytest.mark.parametrize(
    ("inicio", "fin", "esperado"),
    [
        pytest.param(
            en(MARTES, 10), en(MARTES, 11), None,
            id="RN01-07-existente-cancelada",
        ),
    ],
)
def test_rn01_reserva_cancelada_no_cuenta(
    servicio, socio, sala, inicio, fin, esperado
):
    """RN-01: solo cuentan las reservas activas."""
    crear_reserva_bd(
        socio,
        sala,
        en(MARTES, 10),
        en(MARTES, 11),
        estado=ESTADO_CANCELADA,
        cancelada_en=AHORA,
        cancelada_por=socio,
    )
    assert servicio._validar_solape(sala, inicio, fin) == esperado


@pytest.mark.alta
@pytest.mark.parametrize(
    ("inicio", "fin", "esperado"),
    [
        pytest.param(
            en(MARTES, 10), en(MARTES, 11), None,
            id="RN01-08-otra-sala",
        ),
    ],
)
def test_rn01_reserva_en_otra_sala_no_cuenta(
    servicio, sala_pequena, reserva_existente, inicio, fin, esperado
):
    """RN-01: solo se comparan reservas de la misma sala."""
    assert servicio._validar_solape(sala_pequena, inicio, fin) == esperado


@pytest.mark.alta
@pytest.mark.parametrize(
    ("inicio", "fin", "esperado"),
    [
        pytest.param(
            en(MARTES, 10, 30), en(MARTES, 12), MSG_SOLAPE_10_11,
            id="RN01-09-cita-la-primera-por-hora-de-inicio",
        ),
    ],
)
def test_rn01_varios_solapes_cita_la_primera(
    servicio, socio, sala, inicio, fin, esperado
):
    """RN-01 y decisión 7: se cita la primera reserva que solapa.

    La reserva de 11:30–12:30 se inserta antes que la de 10:00–11:00, para
    que el resultado no dependa del orden de inserción sino de la hora de
    inicio.
    """
    crear_reserva_bd(socio, sala, en(MARTES, 11, 30), en(MARTES, 12, 30))
    crear_reserva_bd(socio, sala, en(MARTES, 10), en(MARTES, 11))
    assert servicio._validar_solape(sala, inicio, fin) == esperado


@pytest.mark.alta
@pytest.mark.parametrize(
    ("inicio", "fin", "esperado"),
    [
        pytest.param(
            en(MARTES, 10), en(MARTES, 11), None,
            id="RN01-10-reserva-excluida",
        ),
    ],
)
def test_rn01_reserva_excluida_no_cuenta(
    servicio, sala, reserva_existente, inicio, fin, esperado
):
    """RN-01 y decisión 8: la reserva que se modifica no solapa consigo."""
    resultado = servicio._validar_solape(
        sala, inicio, fin, reserva_excluida_id=reserva_existente.id
    )
    assert resultado == esperado


# ----------------------------------------------------------------------
# RN-02: horario de apertura (plan, §5.2)
# ----------------------------------------------------------------------


@pytest.mark.alta
@pytest.mark.parametrize(
    ("inicio", "fin", "esperado"),
    [
        pytest.param(
            en(MARTES, 8), en(MARTES, 10), None,
            id="RN02-01-martes-desde-la-apertura",
        ),
        pytest.param(
            en(MARTES, 18), en(MARTES, 20), None,
            id="RN02-02-martes-hasta-el-cierre",
        ),
        pytest.param(
            en(MARTES, 7, 30), en(MARTES, 8, 30), MSG_FUERA_HORARIO_LABORABLE,
            id="RN02-03-martes-empieza-antes-de-abrir",
        ),
        pytest.param(
            en(MARTES, 19, 30), en(MARTES, 20, 30),
            MSG_FUERA_HORARIO_LABORABLE,
            id="RN02-04-martes-termina-despues-de-cerrar",
        ),
        pytest.param(
            en(SABADO, 12), en(SABADO, 14), None,
            id="RN02-05-sabado-hasta-el-cierre",
        ),
        pytest.param(
            en(SABADO, 13, 30), en(SABADO, 14, 30), MSG_FUERA_HORARIO_SABADO,
            id="RN02-06-sabado-termina-despues-de-cerrar",
        ),
        pytest.param(
            en(DOMINGO, 10), en(DOMINGO, 11), MSG_CERRADO,
            id="RN02-07-domingo-manana",
        ),
        pytest.param(
            en(DOMINGO, 16), en(DOMINGO, 17), MSG_CERRADO,
            id="RN02-07-domingo-tarde",
        ),
        pytest.param(
            en(MARTES, 19), en(MIERCOLES, 9), MSG_FUERA_HORARIO_LABORABLE,
            id="RN02-08-cruza-la-medianoche",
        ),
    ],
)
def test_rn02_horario(servicio, horario, inicio, fin, esperado):
    """RN-02: la reserva debe estar íntegramente dentro del horario.

    En RN02-08 las dos horas (19:00 y 09:00) están dentro del horario por
    separado, pero la reserva termina otro día, así que no está
    íntegramente dentro.
    """
    assert servicio._validar_horario(inicio, fin) == esperado


@pytest.mark.alta
@pytest.mark.parametrize(
    ("inicio", "fin", "esperado"),
    [
        pytest.param(
            en(MARTES, 10), en(MARTES, 11), MSG_CERRADO,
            id="RN02-09-dia-sin-fila-en-HorarioApertura",
        ),
    ],
)
def test_rn02_dia_sin_horario_se_considera_cerrado(
    servicio, horario, inicio, fin, esperado
):
    """RN-02: un día sin fila en HorarioApertura se trata como cerrado.

    Se borra solo la fila del martes; el resto del horario sigue cargado.
    """
    db.session.delete(horario[MARTES.weekday()])
    db.session.commit()
    assert servicio._validar_horario(inicio, fin) == esperado


# ----------------------------------------------------------------------
# RN-03: aforo (plan, §5.3)
# ----------------------------------------------------------------------


@pytest.mark.alta
@pytest.mark.parametrize(
    ("asistentes", "esperado"),
    [
        pytest.param(6, None, id="RN03-01-igual-al-aforo"),
        pytest.param(1, None, id="RN03-02-un-asistente"),
        pytest.param(7, MSG_AFORO_6, id="RN03-03-supera-el-aforo"),
        pytest.param(0, MSG_MIN_ASISTENTES, id="RN03-04-cero-asistentes"),
        pytest.param(-1, MSG_MIN_ASISTENTES, id="RN03-05-asistentes-negativo"),
    ],
)
def test_rn03_aforo(servicio, sala, asistentes, esperado):
    """RN-03: 1 <= asistentes <= aforo (sala de aforo 6)."""
    assert servicio._validar_aforo(sala, asistentes) == esperado


# ----------------------------------------------------------------------
# RN-04: no reservar en el pasado (plan, §5.4)
# ----------------------------------------------------------------------


@pytest.mark.alta
@pytest.mark.parametrize(
    ("inicio", "esperado"),
    [
        pytest.param(en(LUNES, 16), None, id="RN04-01-hoy-mas-tarde"),
        pytest.param(en(LUNES, 14), MSG_PASADO, id="RN04-02-hoy-mas-temprano"),
        pytest.param(AHORA, MSG_PASADO, id="RN04-03-exactamente-ahora"),
        pytest.param(
            AHORA + timedelta(minutes=1), None,
            id="RN04-04-ahora-mas-un-minuto",
        ),
    ],
)
def test_rn04_no_pasado(servicio, inicio, esperado):
    """RN-04 y decisión 3: el inicio debe ser posterior a AHORA."""
    assert servicio._validar_no_pasado(inicio) == esperado


# ----------------------------------------------------------------------
# RN-05: duración y minutos (plan, §5.5)
# ----------------------------------------------------------------------


@pytest.mark.alta
@pytest.mark.parametrize(
    ("inicio", "fin", "esperado"),
    [
        pytest.param(
            en(MARTES, 9), en(MARTES, 9, 30), None,
            id="RN05-01-duracion-minima-30-min",
        ),
        pytest.param(
            en(MARTES, 9), en(MARTES, 13), None,
            id="RN05-02-exactamente-4-h",
        ),
        pytest.param(
            en(MARTES, 9), en(MARTES, 10, 30), None,
            id="RN05-03-hora-y-media",
        ),
        pytest.param(
            en(MARTES, 9), en(MARTES, 13, 30), MSG_DURACION_MAXIMA,
            id="RN05-04-4-h-30-min",
        ),
        pytest.param(
            en(MARTES, 9), en(MARTES, 14), MSG_DURACION_MAXIMA,
            id="RN05-05-5-h-ejemplo-del-diseno",
        ),
        pytest.param(
            en(MARTES, 10), en(MARTES, 10), MSG_FIN_NO_POSTERIOR,
            id="RN05-06-fin-igual-al-inicio",
        ),
        pytest.param(
            en(MARTES, 10), en(MARTES, 9), MSG_FIN_NO_POSTERIOR,
            id="RN05-07-fin-anterior-al-inicio",
        ),
        pytest.param(
            en(MARTES, 9), en(MARTES, 10, 15), MSG_MINUTOS,
            id="RN05-08-fin-a-y-cuarto",
        ),
        pytest.param(
            en(MARTES, 9, 0, 1), en(MARTES, 10), MSG_MINUTOS,
            id="RN05-09-inicio-con-segundos",
        ),
    ],
)
def test_rn05_duracion(servicio, inicio, fin, esperado):
    """RN-05 y decisión 2: fin > inicio, horas en :00 o :30 y máximo 4 h."""
    assert servicio._validar_duracion(inicio, fin) == esperado
