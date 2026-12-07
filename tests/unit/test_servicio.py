"""Pruebas unitarias de los métodos públicos de ReservaService y de ErrorReserva.

Siguen los casos de docs/plan_pruebas.md que el plan asigna a este archivo
(§6.2):

- §5.7, RN07-06 a RN07-11: cancelar_reserva.
- §5.9, SRV-01 a SRV-07: crear_reserva (decisión 6), ErrorReserva y
  consultar_ocupacion.

Los mensajes esperados se escriben aquí y no se importan de app/. Salen de
docs/diseno.md (§5.1). Los tres mensajes de cancelar_reserva que el diseño
no recoge literalmente ("Solo puedes cancelar tus propias reservas", "La
reserva ya está cancelada" y "No se puede cancelar una reserva que ya ha
terminado") salen de docs/plan_pruebas.md, §5.7.

El servicio usa el momento fijo AHORA = lunes 1 de marzo de 2027, 15:00
(fixture servicio de tests/conftest.py).
"""

from datetime import date, datetime

import pytest

from app.extensions import db
from app.models import ESTADO_ACTIVA, ESTADO_CANCELADA, Reserva
from app.services.reserva_service import ErrorReserva
from conftest import AHORA, crear_reserva_bd

# ----------------------------------------------------------------------
# Días de referencia (docs/plan_pruebas.md, §4.3)
# ----------------------------------------------------------------------

LUNES = date(2027, 3, 1)
MARTES = date(2027, 3, 2)
MIERCOLES = date(2027, 3, 3)

# ----------------------------------------------------------------------
# Mensajes esperados
# ----------------------------------------------------------------------

# docs/diseno.md, §5.1 (RN-03 con el aforo 4 de sala_inactiva).
MSG_SALA_NO_DISPONIBLE = "La sala no está disponible"
MSG_PASADO = "No se puede reservar en el pasado"
MSG_AFORO_4 = "Supera el aforo máximo (4)"
MSG_FIN_NO_POSTERIOR = "La hora de fin debe ser posterior a la de inicio"
MSG_MINUTOS = "Las horas deben ser en punto o y media"

# docs/plan_pruebas.md, §5.7 (no aparecen literalmente en el diseño).
MSG_RESERVA_AJENA = "Solo puedes cancelar tus propias reservas"
MSG_YA_CANCELADA = "La reserva ya está cancelada"
MSG_YA_TERMINADA = "No se puede cancelar una reserva que ya ha terminado"

MOTIVO = "Reunión de equipo"


def en(dia, hora, minuto=0, segundo=0):
    """Devuelve el datetime del día indicado a la hora indicada."""
    return datetime(dia.year, dia.month, dia.day, hora, minuto, segundo)


def contar_reservas():
    """Devuelve el número de filas de la tabla de reservas."""
    return db.session.scalar(db.select(db.func.count(Reserva.id)))


# ----------------------------------------------------------------------
# cancelar_reserva (plan, §5.7, RN07-06 a RN07-11)
# ----------------------------------------------------------------------


@pytest.mark.alta
@pytest.mark.parametrize(
    "esperado",
    [pytest.param([MSG_RESERVA_AJENA], id="RN07-06-socio-cancela-reserva-ajena")],
)
def test_rn07_socio_no_cancela_reserva_ajena(
    servicio, socio, otro_socio, sala, esperado
):
    """Decisión 9: el socio solo cancela sus propias reservas.

    La reserva es del otro socio y empieza a más de 24 h, para que el único
    motivo de rechazo sea que es ajena. La reserva sigue activa.
    """
    reserva = crear_reserva_bd(
        otro_socio, sala, en(MIERCOLES, 10), en(MIERCOLES, 11)
    )
    with pytest.raises(ErrorReserva) as error:
        servicio.cancelar_reserva(reserva, socio)
    assert error.value.mensajes == esperado
    assert reserva.estado == ESTADO_ACTIVA


@pytest.mark.alta
@pytest.mark.parametrize(
    ("nombre_fixture_usuario", "esperado"),
    [
        pytest.param(
            "socio", [MSG_YA_CANCELADA], id="RN07-07-socio-ya-cancelada"
        ),
        pytest.param(
            "admin", [MSG_YA_CANCELADA], id="RN07-07-admin-ya-cancelada"
        ),
    ],
)
def test_rn07_no_se_cancela_dos_veces(
    servicio, request, socio, sala, nombre_fixture_usuario, esperado
):
    """Una reserva ya cancelada no se puede volver a cancelar."""
    reserva = crear_reserva_bd(
        socio,
        sala,
        en(MIERCOLES, 10),
        en(MIERCOLES, 11),
        estado=ESTADO_CANCELADA,
        cancelada_en=AHORA,
        cancelada_por=socio,
    )
    usuario = request.getfixturevalue(nombre_fixture_usuario)
    with pytest.raises(ErrorReserva) as error:
        servicio.cancelar_reserva(reserva, usuario)
    assert error.value.mensajes == esperado


@pytest.mark.alta
@pytest.mark.parametrize(
    ("inicio", "fin", "esperado"),
    [
        pytest.param(
            en(LUNES, 17), en(LUNES, 18), None,
            id="RN07-08-admin-cancela-a-menos-de-24-h",
        ),
        pytest.param(
            en(LUNES, 14), en(LUNES, 16), None,
            id="RN07-09-admin-cancela-en-curso",
        ),
        pytest.param(
            en(LUNES, 14), AHORA, [MSG_YA_TERMINADA],
            id="RN07-10-admin-cancela-con-fin-igual-a-AHORA",
        ),
    ],
)
def test_rn07_admin_cancela(
    servicio, socio, admin, sala, inicio, fin, esperado
):
    """Decisión 9: el admin cancela cualquier reserva activa no terminada.

    esperado es None si la cancelación debe funcionar, o la lista de
    mensajes de ErrorReserva si debe rechazarse (y la reserva sigue
    activa).
    """
    reserva = crear_reserva_bd(socio, sala, inicio, fin)
    if esperado is None:
        servicio.cancelar_reserva(reserva, admin)
        assert reserva.estado == ESTADO_CANCELADA
    else:
        with pytest.raises(ErrorReserva) as error:
            servicio.cancelar_reserva(reserva, admin)
        assert error.value.mensajes == esperado
        assert reserva.estado == ESTADO_ACTIVA


@pytest.mark.alta
@pytest.mark.parametrize(
    "nombre_fixture_usuario",
    [
        pytest.param("socio", id="RN07-11-cancela-el-socio-titular"),
        pytest.param("admin", id="RN07-11-cancela-el-admin"),
    ],
)
def test_rn07_cancelar_no_borra_y_guarda_quien_y_cuando(
    servicio, request, socio, sala, nombre_fixture_usuario
):
    """RN-07 y decisión 12: la reserva cancelada no se borra.

    Pasa a estado "cancelada" y guarda cancelada_en = AHORA y
    cancelada_por_id = quien cancela. La reserva empieza exactamente 24 h
    después de AHORA, así que el socio también puede cancelarla. Se vuelve
    a leer de la BD para comprobar lo que realmente se ha guardado.
    """
    reserva = crear_reserva_bd(socio, sala, en(MARTES, 15), en(MARTES, 16))
    usuario = request.getfixturevalue(nombre_fixture_usuario)
    reserva_id = reserva.id

    servicio.cancelar_reserva(reserva, usuario)

    db.session.expire_all()
    guardada = db.session.get(Reserva, reserva_id)
    assert guardada is not None
    assert contar_reservas() == 1
    assert guardada.estado == ESTADO_CANCELADA
    assert guardada.cancelada_en == AHORA
    assert guardada.cancelada_por_id == usuario.id


# ----------------------------------------------------------------------
# crear_reserva (plan, §5.9, SRV-01 a SRV-05)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    ("inicio", "fin", "asistentes"),
    [
        pytest.param(
            en(MARTES, 10), en(MARTES, 11), 4, id="SRV-01-reserva-valida"
        ),
    ],
)
def test_srv_crear_reserva_valida(
    servicio, horario, socio, sala, inicio, fin, asistentes
):
    """RF-04: una reserva válida se guarda activa y con creada_en = AHORA."""
    reserva = servicio.crear_reserva(
        socio, sala, inicio, fin, asistentes, MOTIVO
    )
    reserva_id = reserva.id

    assert reserva.estado == ESTADO_ACTIVA
    assert reserva.creada_en == AHORA

    db.session.expire_all()
    guardada = db.session.get(Reserva, reserva_id)
    assert guardada is not None
    assert guardada.usuario_id == socio.id
    assert guardada.sala_id == sala.id
    assert guardada.inicio == inicio
    assert guardada.fin == fin
    assert guardada.asistentes == asistentes
    assert guardada.motivo == MOTIVO
    assert guardada.estado == ESTADO_ACTIVA
    assert guardada.creada_en == AHORA


@pytest.mark.alta
@pytest.mark.parametrize(
    ("inicio", "fin", "esperado"),
    [
        pytest.param(
            en(MARTES, 10), en(MARTES, 10, 15), [MSG_MINUTOS],
            id="SRV-02-solo-error-de-minutos",
        ),
        pytest.param(
            en(LUNES, 14), en(LUNES, 13), [MSG_FIN_NO_POSTERIOR],
            id="SRV-03-solo-error-de-fin-no-posterior",
        ),
    ],
)
def test_srv_error_de_formato_se_muestra_solo(
    servicio, horario, socio, sala_inactiva, inicio, fin, esperado
):
    """Decisión 6: un error de formato o de fin se muestra solo.

    Además se incumplen otras reglas (sala desactivada y aforo superado con
    10 asistentes en una sala de aforo 4; en SRV-03 también el inicio está
    en el pasado), pero no deben aparecer.
    """
    with pytest.raises(ErrorReserva) as error:
        servicio.crear_reserva(socio, sala_inactiva, inicio, fin, 10, MOTIVO)
    assert error.value.mensajes == esperado


@pytest.mark.alta
@pytest.mark.parametrize(
    ("inicio", "fin", "asistentes", "esperado"),
    [
        pytest.param(
            en(LUNES, 13), en(LUNES, 14), 5,
            [MSG_SALA_NO_DISPONIBLE, MSG_PASADO, MSG_AFORO_4],
            id="SRV-04-sala-inactiva-pasado-y-aforo-juntos",
        ),
    ],
)
def test_srv_varios_errores_se_muestran_juntos(
    servicio, horario, socio, sala_inactiva, inicio, fin, asistentes, esperado
):
    """Decisión 6: sin errores de formato, se muestran todos a la vez.

    El diseño no fija el orden de los mensajes, así que se comparan sin
    tener en cuenta el orden, pero sí que no falte ni sobre ninguno.
    """
    with pytest.raises(ErrorReserva) as error:
        servicio.crear_reserva(
            socio, sala_inactiva, inicio, fin, asistentes, MOTIVO
        )
    assert sorted(error.value.mensajes) == sorted(esperado)


@pytest.mark.alta
@pytest.mark.parametrize(
    ("nombre_fixture_sala", "inicio", "fin", "asistentes"),
    [
        pytest.param(
            "sala_inactiva", en(MARTES, 10), en(MARTES, 10, 15), 10,
            id="SRV-05-error-de-formato",
        ),
        pytest.param(
            "sala_inactiva", en(LUNES, 13), en(LUNES, 14), 5,
            id="SRV-05-varios-errores",
        ),
        pytest.param(
            "sala", en(MARTES, 10, 30), en(MARTES, 11, 30), 4,
            id="SRV-05-solape",
        ),
    ],
)
def test_srv_con_error_no_se_guarda_nada(
    servicio,
    request,
    horario,
    socio,
    sala,
    nombre_fixture_sala,
    inicio,
    fin,
    asistentes,
):
    """Si crear_reserva lanza ErrorReserva, la tabla de reservas no cambia.

    Hay una reserva previa en la sala el martes de 10:00 a 11:00 (provoca
    el solape del tercer caso).
    """
    crear_reserva_bd(socio, sala, en(MARTES, 10), en(MARTES, 11))
    sala_reserva = request.getfixturevalue(nombre_fixture_sala)
    antes = contar_reservas()

    with pytest.raises(ErrorReserva):
        servicio.crear_reserva(
            socio, sala_reserva, inicio, fin, asistentes, MOTIVO
        )

    # Sin rollback: si el servicio hubiera añadido la reserva a la sesión
    # sin confirmarla, el autoflush de la consulta también la contaría.
    assert contar_reservas() == antes


# ----------------------------------------------------------------------
# ErrorReserva (plan, §5.9, SRV-06)
# ----------------------------------------------------------------------


@pytest.mark.alta
@pytest.mark.parametrize(
    ("argumento", "esperado"),
    [
        pytest.param(
            MSG_PASADO, [MSG_PASADO], id="SRV-06-con-un-texto"
        ),
        pytest.param(
            [MSG_SALA_NO_DISPONIBLE, MSG_PASADO],
            [MSG_SALA_NO_DISPONIBLE, MSG_PASADO],
            id="SRV-06-con-una-lista",
        ),
    ],
)
def test_srv_error_reserva_mensajes_es_lista(argumento, esperado):
    """ErrorReserva guarda siempre una lista de mensajes."""
    error = ErrorReserva(argumento)
    assert isinstance(error.mensajes, list)
    assert error.mensajes == esperado


# ----------------------------------------------------------------------
# consultar_ocupacion (plan, §5.9, SRV-07)
# ----------------------------------------------------------------------


@pytest.fixture
def reservas_ocupacion(socio, otro_socio, sala, sala_pequena):
    """Reservas para consultar la ocupación de la sala.

    Se insertan desordenadas, para comprobar que el resultado se ordena por
    hora de inicio y no por orden de inserción. Devuelve un diccionario con
    las reservas por nombre.
    """
    return {
        "tarde": crear_reserva_bd(
            otro_socio, sala, en(MARTES, 16), en(MARTES, 17)
        ),
        "manana": crear_reserva_bd(
            socio, sala, en(MARTES, 10), en(MARTES, 11)
        ),
        "cancelada": crear_reserva_bd(
            socio,
            sala,
            en(MARTES, 12),
            en(MARTES, 13),
            estado=ESTADO_CANCELADA,
            cancelada_en=AHORA,
            cancelada_por=socio,
        ),
        "otra_sala": crear_reserva_bd(
            socio, sala_pequena, en(MARTES, 10), en(MARTES, 11)
        ),
        "nocturna": crear_reserva_bd(
            otro_socio, sala, en(MARTES, 19), en(MIERCOLES, 9)
        ),
    }


@pytest.mark.media
@pytest.mark.parametrize(
    ("dia", "esperadas"),
    [
        pytest.param(
            MARTES, ["manana", "tarde", "nocturna"],
            id="SRV-07-sin-canceladas-ni-otras-salas-y-ordenadas",
        ),
        pytest.param(
            MIERCOLES, ["nocturna"],
            id="SRV-07-cruce-de-medianoche-tambien-al-dia-siguiente",
        ),
        pytest.param(
            en(MARTES, 18), ["manana", "tarde", "nocturna"],
            id="SRV-07-acepta-datetime",
        ),
        pytest.param(
            LUNES, [],
            id="SRV-07-dia-sin-reservas",
        ),
    ],
)
def test_srv_consultar_ocupacion(
    servicio, sala, reservas_ocupacion, dia, esperadas
):
    """RF-03: reservas activas de la sala que ocupan parte del día."""
    resultado = servicio.consultar_ocupacion(sala, dia)
    ids_obtenidos = [reserva.id for reserva in resultado]
    ids_esperados = [reservas_ocupacion[nombre].id for nombre in esperadas]
    assert ids_obtenidos == ids_esperados
