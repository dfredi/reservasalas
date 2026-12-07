"""Pruebas de integración de las rutas de reservas (RF-04, RF-06, RF-07).

Siguen docs/plan_pruebas.md, §6.2 (fila de test_reservas.py) y SEG-12 de
§5.11:

- Alta por POST /reservas/nueva/<sala_id>: una reserva válida, un caso que
  incumple RN-01 y otro que incumple RN-06.
- "Mis reservas" con sus tres secciones: próximas, pasadas y canceladas.
- Cancelación por el socio con más de 24 h y con menos de 24 h.
- SEG-12: cancelar una reserva ajena devuelve 404.
- Añadido tras medir la cobertura (paso 5 del plan, §8): alta con un error
  de formato del formulario (motivo de 2 caracteres, decisión 17). El error
  sale junto al campo y no se llama al servicio. Prioridad media.

El plan no da ids a los flujos de RF-04, RF-06 y RF-07; aquí se usan ids
con el requisito y, si procede, la regla (por ejemplo RF-04-RN-01-solape).
Los mensajes esperados se escriben a partir de docs/diseno.md (§5.1) y no
se importan de app/.

Prioridades (plan, §2): SEG-12 es de autorización, prioridad alta. El resto
son flujos de RF-04, RF-06 y RF-07 de extremo a extremo, prioridad media.

Reloj (plan, §4.3 y §4.6)
-------------------------
Las rutas crean ReservaService() sin ahora, así que usan datetime.now().
No se usa AHORA y no se modifica app/. Para que el resultado no dependa del
día ni de la hora de ejecución:

- Las reservas futuras van en el martes que devuelve
  proximo_dia_semana(MARTES), a 30 días o más de hoy: siempre es futuro, a
  más de 24 h, y es un laborable con horario de 08:00 a 20:00 (fixture
  horario). Las horas (09:00 a 16:00) están lejos de la medianoche.
- La reserva pasada se inserta con crear_reserva_bd 30 días antes de hoy.
- La reserva a menos de 24 h se inserta con crear_reserva_bd a
  datetime.now() + 12 h: siempre es futura y siempre está a menos de 24 h,
  sea cual sea la hora. Puede caer fuera del horario de apertura, pero
  crear_reserva_bd no aplica las reglas y la cancelación solo comprueba la
  antelación (RN-07).
"""

import re
from datetime import date, datetime, time, timedelta

import pytest

from app.extensions import db
from app.models import ESTADO_ACTIVA, ESTADO_CANCELADA, Reserva
from conftest import EMAIL_SOCIO, PASSWORD_SOCIO, crear_reserva_bd, login
from conftest import proximo_dia_semana

# ----------------------------------------------------------------------
# Constantes
# ----------------------------------------------------------------------

MARTES = 1  # date.weekday(): 0 = lunes ... 6 = domingo

RUTA_MIS_RESERVAS = "/reservas/mis-reservas"

# Mensajes exactos de docs/diseno.md (§5.1).
MSG_SOLAPE = "La sala ya está reservada entre 10:00 y 11:00"
MSG_MAXIMO_RESERVAS = "Has alcanzado el máximo de 3 reservas activas"
MSG_ANTELACION_CANCELAR = "Solo se puede cancelar con 24 h de antelación"

# Mensaje de ReservaForm para la longitud del motivo. La decisión 17 fija
# el rango (3-200) pero no el texto, que se toma de app/forms.py.
MSG_MOTIVO_LONGITUD = "El motivo debe tener entre 3 y 200 caracteres."
# Cabecera de la alerta con los errores de ReservaService (reglas RN).
CABECERA_ERRORES_RN = "No se ha podido crear la reserva"


# ----------------------------------------------------------------------
# Funciones auxiliares
# ----------------------------------------------------------------------


def ruta_nueva_reserva(sala_id):
    """Devuelve la ruta del alta de reservas de la sala."""
    return f"/reservas/nueva/{sala_id}"


def ruta_cancelar(reserva_id):
    """Devuelve la ruta de cancelación de la reserva."""
    return f"/reservas/{reserva_id}/cancelar"


def en(dia, hora, minuto=0):
    """Devuelve el datetime del día indicado a la hora indicada."""
    return datetime.combine(dia, time(hora, minuto))


def datos_reserva(dia, hora_inicio, hora_fin, motivo="Reunión de equipo"):
    """Datos del formulario de alta para el día y las horas "HH:MM"."""
    return {
        "fecha": dia.isoformat(),
        "hora_inicio": hora_inicio,
        "hora_fin": hora_fin,
        "asistentes": "2",
        "motivo": motivo,
    }


def contar_reservas():
    """Devuelve el número de filas de la tabla de reservas."""
    return len(db.session.scalars(db.select(Reserva)).all())


def leer_reserva(reserva_id):
    """Vuelve a leer la reserva de la BD, sin usar valores en caché."""
    db.session.expire_all()
    return db.session.get(Reserva, reserva_id)


def seccion(html, titulo):
    """Devuelve el trozo de HTML de la sección de "Mis reservas" indicada.

    Va desde el <h2> con ese título hasta el siguiente <h2> (o hasta el
    final), para comprobar en qué sección aparece cada reserva.
    """
    inicio = re.search(rf"<h2[^>]*>\s*{titulo}\b", html)
    assert inicio is not None, f"No se encuentra la sección {titulo}"
    siguiente = html.find("<h2", inicio.end())
    if siguiente == -1:
        return html[inicio.start():]
    return html[inicio.start():siguiente]


def abrir_mis_reservas(client):
    """Abre "Mis reservas" y devuelve su HTML (con los mensajes flash)."""
    respuesta = client.get(RUTA_MIS_RESERVAS)
    assert respuesta.status_code == 200
    return respuesta.get_data(as_text=True)


# ----------------------------------------------------------------------
# RF-04: alta de una reserva por la ruta (prioridad media)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    ("hora_inicio", "hora_fin"),
    [pytest.param("10:00", "11:00", id="RF-04-reserva-valida")],
)
def test_rf04_crear_reserva_valida(
    client, horario, socio, sala, hora_inicio, hora_fin
):
    """RF-04: una reserva válida se guarda y redirige a "Mis reservas"."""
    dia = proximo_dia_semana(MARTES)
    socio_id, sala_id = socio.id, sala.id
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    respuesta = client.post(
        ruta_nueva_reserva(sala_id),
        data=datos_reserva(dia, hora_inicio, hora_fin),
    )

    assert respuesta.status_code == 302
    assert respuesta.headers["Location"].endswith(RUTA_MIS_RESERVAS)

    reservas = db.session.scalars(db.select(Reserva)).all()
    assert len(reservas) == 1
    reserva = reservas[0]
    assert reserva.usuario_id == socio_id
    assert reserva.sala_id == sala_id
    assert reserva.inicio == en(dia, 10)
    assert reserva.fin == en(dia, 11)
    assert reserva.estado == ESTADO_ACTIVA


@pytest.mark.media
@pytest.mark.parametrize(
    ("hora_inicio", "hora_fin", "esperado"),
    [
        pytest.param(
            "10:30", "11:30", MSG_SOLAPE, id="RF-04-RN-01-solape"
        ),
    ],
)
def test_rf04_rn01_solape_por_la_ruta(
    client, horario, socio, otro_socio, sala, hora_inicio, hora_fin, esperado
):
    """RF-04 y RN-01: si solapa con otra reserva, no se guarda.

    La reserva existente es de otro socio, de 10:00 a 11:00, para que solo
    falle RN-01 (el socio no tiene reservas que cuenten para RN-06).
    """
    dia = proximo_dia_semana(MARTES)
    crear_reserva_bd(otro_socio, sala, en(dia, 10), en(dia, 11))
    sala_id = sala.id
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    respuesta = client.post(
        ruta_nueva_reserva(sala_id),
        data=datos_reserva(dia, hora_inicio, hora_fin),
    )

    assert respuesta.status_code == 200
    assert esperado in respuesta.get_data(as_text=True)
    assert contar_reservas() == 1


@pytest.mark.media
@pytest.mark.parametrize(
    ("hora_inicio", "hora_fin", "esperado"),
    [
        pytest.param(
            "15:00", "16:00", MSG_MAXIMO_RESERVAS, id="RF-04-RN-06-maximo-3"
        ),
    ],
)
def test_rf04_rn06_maximo_por_la_ruta(
    client, horario, socio, sala, hora_inicio, hora_fin, esperado
):
    """RF-04 y RN-06: con 3 reservas activas futuras, la 4.ª no se guarda.

    Las 3 existentes (09:00, 11:00 y 13:00) no solapan con la nueva
    (15:00), para que solo falle RN-06.
    """
    dia = proximo_dia_semana(MARTES)
    for hora in (9, 11, 13):
        crear_reserva_bd(socio, sala, en(dia, hora), en(dia, hora + 1))
    sala_id = sala.id
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    respuesta = client.post(
        ruta_nueva_reserva(sala_id),
        data=datos_reserva(dia, hora_inicio, hora_fin),
    )

    assert respuesta.status_code == 200
    assert esperado in respuesta.get_data(as_text=True)
    assert contar_reservas() == 3


@pytest.mark.media
@pytest.mark.parametrize(
    ("motivo", "esperado"),
    [
        pytest.param(
            "ab", MSG_MOTIVO_LONGITUD, id="RF-04-formulario-motivo-de-2"
        ),
    ],
)
def test_rf04_formulario_con_error_de_formato(
    client, horario, socio, sala, motivo, esperado
):
    """RF-04 y decisión 17: un error de formato se muestra junto al campo.

    El resto de los datos es válido. El formulario se vuelve a mostrar
    (200) con el campo motivo marcado como no válido, su mensaje debajo y
    lo escrito conservado. No se llega a ReservaService (no aparece la
    alerta de reglas RN) y no se guarda ninguna reserva.
    """
    dia = proximo_dia_semana(MARTES)
    sala_id = sala.id
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    respuesta = client.post(
        ruta_nueva_reserva(sala_id),
        data=datos_reserva(dia, "10:00", "11:00", motivo=motivo),
    )

    assert respuesta.status_code == 200
    pagina = respuesta.get_data(as_text=True)
    assert f'<div class="invalid-feedback">{esperado}</div>' in pagina
    campo_motivo = re.search(r'<input[^>]*name="motivo"[^>]*>', pagina)
    assert campo_motivo is not None
    assert "is-invalid" in campo_motivo.group(0)
    assert f'value="{motivo}"' in campo_motivo.group(0)
    assert CABECERA_ERRORES_RN not in pagina
    assert contar_reservas() == 0


# ----------------------------------------------------------------------
# RF-06: "Mis reservas" (prioridad media)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    ("motivo_proxima", "motivo_pasada", "motivo_cancelada"),
    [
        pytest.param(
            "Reserva próxima de prueba",
            "Reserva pasada de prueba",
            "Reserva cancelada de prueba",
            id="RF-06-proximas-pasadas-canceladas",
        ),
    ],
)
def test_rf06_mis_reservas_por_secciones(
    client, socio, sala, motivo_proxima, motivo_pasada, motivo_cancelada
):
    """RF-06: cada reserva aparece solo en su sección.

    Las tres se insertan directamente en la BD: la próxima a 30 días o más,
    la pasada 30 días antes de hoy y la cancelada en el futuro.
    """
    futuro = proximo_dia_semana(MARTES)
    pasado = date.today() - timedelta(days=30)
    crear_reserva_bd(
        socio, sala, en(futuro, 10), en(futuro, 11), motivo=motivo_proxima
    )
    crear_reserva_bd(
        socio, sala, en(pasado, 10), en(pasado, 11), motivo=motivo_pasada
    )
    crear_reserva_bd(
        socio, sala, en(futuro, 12), en(futuro, 13),
        motivo=motivo_cancelada,
        estado=ESTADO_CANCELADA,
        cancelada_en=datetime.now(),
        cancelada_por=socio,
    )
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    html = abrir_mis_reservas(client)

    proximas = seccion(html, "Próximas")
    pasadas = seccion(html, "Pasadas")
    canceladas = seccion(html, "Canceladas")

    assert motivo_proxima in proximas
    assert motivo_pasada not in proximas
    assert motivo_cancelada not in proximas

    assert motivo_pasada in pasadas
    assert motivo_proxima not in pasadas
    assert motivo_cancelada not in pasadas

    assert motivo_cancelada in canceladas
    assert motivo_proxima not in canceladas
    assert motivo_pasada not in canceladas


# ----------------------------------------------------------------------
# RF-07: cancelación por el socio (prioridad media)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    "hora",
    [pytest.param(10, id="RF-07-cancelar-con-mas-de-24h")],
)
def test_rf07_cancelar_con_mas_de_24h(client, socio, sala, hora):
    """RF-07: con más de 24 h, la reserva pasa a cancelada (sin borrarse)."""
    dia = proximo_dia_semana(MARTES)
    reserva = crear_reserva_bd(socio, sala, en(dia, hora), en(dia, hora + 1))
    reserva_id, socio_id = reserva.id, socio.id
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    respuesta = client.post(ruta_cancelar(reserva_id))

    assert respuesta.status_code == 302
    assert respuesta.headers["Location"].endswith(RUTA_MIS_RESERVAS)
    reserva = leer_reserva(reserva_id)
    assert reserva is not None
    assert reserva.estado == ESTADO_CANCELADA
    assert reserva.cancelada_por_id == socio_id


@pytest.mark.media
@pytest.mark.parametrize(
    "horas_hasta_el_inicio",
    [pytest.param(12, id="RF-07-cancelar-con-menos-de-24h")],
)
def test_rf07_cancelar_con_menos_de_24h(
    client, socio, sala, horas_hasta_el_inicio
):
    """RF-07 y RN-07: con menos de 24 h se rechaza y sigue activa.

    La reserva se inserta directamente en la BD a datetime.now() + 12 h.
    """
    inicio = datetime.now().replace(second=0, microsecond=0) + timedelta(
        hours=horas_hasta_el_inicio
    )
    reserva = crear_reserva_bd(socio, sala, inicio, inicio + timedelta(hours=1))
    reserva_id = reserva.id
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    respuesta = client.post(ruta_cancelar(reserva_id))

    assert respuesta.status_code == 302
    assert respuesta.headers["Location"].endswith(RUTA_MIS_RESERVAS)
    assert MSG_ANTELACION_CANCELAR in abrir_mis_reservas(client)
    assert leer_reserva(reserva_id).estado == ESTADO_ACTIVA


# ----------------------------------------------------------------------
# SEG-12: reserva ajena (prioridad alta)
# ----------------------------------------------------------------------


@pytest.mark.alta
@pytest.mark.parametrize(
    "hora",
    [pytest.param(10, id="SEG-12-cancelar-reserva-ajena")],
)
def test_seg12_cancelar_reserva_ajena(client, socio, otro_socio, sala, hora):
    """SEG-12: cancelar una reserva ajena devuelve 404 y sigue activa."""
    dia = proximo_dia_semana(MARTES)
    reserva = crear_reserva_bd(
        otro_socio, sala, en(dia, hora), en(dia, hora + 1)
    )
    reserva_id = reserva.id
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    respuesta = client.post(ruta_cancelar(reserva_id))

    assert respuesta.status_code == 404
    assert leer_reserva(reserva_id).estado == ESTADO_ACTIVA
