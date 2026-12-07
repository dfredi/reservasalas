"""Pruebas de integración de las rutas de administración (RF-08, RF-10).

Siguen docs/plan_pruebas.md, fila de test_admin.py en §6.2:

- SEG-02: un socio recibe 403 en las rutas de /admin/ (GET y POST).
- SEG-13: regresión del XSS del confirm() de admin/salas.html (§5.11.1).
- RN08-02 y RN08-03: desactivar una sala con reservas futuras (siguen
  activas) y reactivarla (se vuelve a poder reservar).
- FRM-07: nombre de sala repetido con otras mayúsculas.
- Alta y edición de salas (RF-08), listado de reservas del admin con filtro
  por día y sala, y cancelación por el admin (RF-10). El plan no les da
  ids; aquí se usan ids que empiezan por RF-08 o RF-10.

Prioridades (plan, §2): SEG-02 (autorización) y SEG-13 (regresión XSS) son
de prioridad alta. El resto son de prioridad media: §2 pone en media la
gestión de salas de RF-08 (nombre repetido, desactivar y reactivar) y RF-10.

Reloj (plan, §4.3): las rutas usan datetime.now(), así que no se usa AHORA.
Las reservas futuras van en proximo_dia_semana(MARTES), a 30 días o más, y
el listado se pide siempre con ?dia= explícito. La reserva que cancela el
admin se inserta con crear_reserva_bd a datetime.now() + 12 h: siempre es
futura y está a menos de 24 h, lo que demuestra que el admin no tiene el
límite de RN-07.

Casos añadidos tras medir la cobertura (paso 5 del plan, §8):
- El admin intenta cancelar una reserva terminada o ya cancelada: se ve el
  mensaje del servicio y la reserva no cambia (RN-07, decisión 9).
  Prioridad alta.
- La edición precarga las casillas de equipamiento de la sala; nombre
  repetido al editar y guardar conservando el propio nombre (RF-08,
  FRM-07); cancelación del admin sin filtro de sala (RF-10). Prioridad
  media.
- Filtro del listado no válido (?dia= o sala_id): aviso y valor por
  defecto (RF-10, decisión 21). Prioridad baja.
"""

import re
from datetime import datetime, time, timedelta
from urllib.parse import parse_qs, urlsplit

import pytest

from app.extensions import db
from app.models import ESTADO_ACTIVA, ESTADO_CANCELADA, Reserva, Sala
from conftest import (
    EMAIL_ADMIN,
    EMAIL_SOCIO,
    NOMBRE_SALA,
    NOMBRE_SALA_PEQUENA,
    PASSWORD_ADMIN,
    PASSWORD_SOCIO,
    crear_reserva_bd,
    login,
    logout,
    proximo_dia_semana,
)

# ----------------------------------------------------------------------
# Constantes
# ----------------------------------------------------------------------

MARTES = 1  # date.weekday(): 0 = lunes ... 6 = domingo

RUTA_ADMIN_SALAS = "/admin/salas"
RUTA_ADMIN_NUEVA_SALA = "/admin/salas/nueva"
RUTA_ADMIN_RESERVAS = "/admin/reservas"
RUTA_MIS_RESERVAS = "/reservas/mis-reservas"

MSG_NOMBRE_REPETIDO = "Ya existe una sala con ese nombre."
MSG_SALA_NO_DISPONIBLE = "La sala no está disponible"
MSG_RESERVA_TERMINADA = "No se puede cancelar una reserva que ya ha terminado"
MSG_RESERVA_YA_CANCELADA = "La reserva ya está cancelada"
MSG_CANCELADA_OK = "Reserva cancelada correctamente."
MSG_FECHA_NO_VALIDA = "La fecha no es válida; se muestra el día de hoy."
MSG_SALA_NO_EXISTE = "La sala indicada no existe; se muestran todas."

# SEG-13 (plan, §5.11.1).
# tojson convierte cada comilla simple en una barra invertida seguida de
# "u0027". Esa secuencia no se escribe literalmente en este archivo: la
# herramienta que genera el código la convertía en una comilla, y el test
# acababa buscando el nombre sin escapar. Por eso la barra se construye con
# chr(92) y el assert de abajo comprueba, al cargar el módulo, que la
# constante la contiene.
BARRA_INVERTIDA = chr(92)
NOMBRE_XSS = "x')||alert(1)||('"
XSS_ESCAPADO_TOJSON = NOMBRE_XSS.replace("'", BARRA_INVERTIDA + "u0027")
XSS_ESCAPADO_HTML = NOMBRE_XSS.replace("'", "&#39;")

assert BARRA_INVERTIDA in XSS_ESCAPADO_TOJSON, (
    "XSS_ESCAPADO_TOJSON debe contener una barra invertida"
)


# ----------------------------------------------------------------------
# Funciones auxiliares
# ----------------------------------------------------------------------


def en(dia, hora, minuto=0):
    """Devuelve el datetime del día indicado a la hora indicada."""
    return datetime.combine(dia, time(hora, minuto))


def ruta_editar_sala(sala_id):
    """Ruta de edición de la sala."""
    return f"/admin/salas/{sala_id}/editar"


def ruta_desactivar_sala(sala_id):
    """Ruta para desactivar la sala."""
    return f"/admin/salas/{sala_id}/desactivar"


def ruta_reactivar_sala(sala_id):
    """Ruta para reactivar la sala."""
    return f"/admin/salas/{sala_id}/reactivar"


def ruta_cancelar_reserva_admin(reserva_id):
    """Ruta de cancelación de una reserva por el admin."""
    return f"/admin/reservas/{reserva_id}/cancelar"


def destino_de_redireccion(respuesta):
    """Devuelve la cabecera Location de la respuesta separada en partes."""
    return urlsplit(respuesta.headers["Location"])


def leer_sala(sala_id):
    """Vuelve a leer la sala de la BD, sin usar valores en caché."""
    db.session.expire_all()
    return db.session.get(Sala, sala_id)


def leer_reserva(reserva_id):
    """Vuelve a leer la reserva de la BD, sin usar valores en caché."""
    db.session.expire_all()
    return db.session.get(Reserva, reserva_id)


def todas_las_salas():
    """Devuelve todas las salas de la BD."""
    db.session.expire_all()
    return db.session.scalars(db.select(Sala)).all()


def datos_sala(nombre, aforo, descripcion="", equipamientos=()):
    """Datos del formulario de sala (equipamientos es una lista de ids)."""
    return {
        "nombre": nombre,
        "aforo": str(aforo),
        "descripcion": descripcion,
        "equipamientos": list(equipamientos),
    }


def casillas_de_equipamiento(pagina):
    """Devuelve {id de equipamiento: marcada} de las casillas del formulario.

    Busca las etiquetas <input> con name="equipamientos" y comprueba si
    llevan el atributo checked.
    """
    casillas = {}
    for etiqueta in re.findall(r"<input[^>]*>", pagina):
        if 'name="equipamientos"' not in etiqueta:
            continue
        valor = re.search(r'value="([^"]*)"', etiqueta)
        casillas[int(valor.group(1))] = (
            re.search(r"\schecked\b", etiqueta) is not None
        )
    return casillas


def datos_reserva(dia, hora_inicio, hora_fin, motivo="Reunión de equipo"):
    """Datos del formulario de alta de reservas ("HH:MM")."""
    return {
        "fecha": dia.isoformat(),
        "hora_inicio": hora_inicio,
        "hora_fin": hora_fin,
        "asistentes": "2",
        "motivo": motivo,
    }


# ----------------------------------------------------------------------
# SEG-02: un socio recibe 403 en /admin/ (prioridad alta)
# ----------------------------------------------------------------------


@pytest.mark.alta
@pytest.mark.parametrize(
    ("metodo", "plantilla_ruta"),
    [
        pytest.param("GET", "/admin/salas", id="SEG-02-get-salas"),
        pytest.param("GET", "/admin/salas/nueva", id="SEG-02-get-nueva-sala"),
        pytest.param(
            "GET", "/admin/salas/{sala_id}/editar", id="SEG-02-get-editar-sala"
        ),
        pytest.param("GET", "/admin/reservas", id="SEG-02-get-reservas"),
        pytest.param(
            "POST", "/admin/salas/nueva", id="SEG-02-post-nueva-sala"
        ),
        pytest.param(
            "POST", "/admin/salas/{sala_id}/editar",
            id="SEG-02-post-editar-sala",
        ),
        pytest.param(
            "POST", "/admin/salas/{sala_id}/desactivar",
            id="SEG-02-post-desactivar-sala",
        ),
        pytest.param(
            "POST", "/admin/salas/{sala_id}/reactivar",
            id="SEG-02-post-reactivar-sala",
        ),
        pytest.param(
            "POST", "/admin/reservas/{reserva_id}/cancelar",
            id="SEG-02-post-cancelar-reserva",
        ),
    ],
)
def test_seg02_socio_recibe_403_en_admin(
    client, socio, sala, metodo, plantilla_ruta
):
    """SEG-02: cualquier ruta de /admin/ devuelve 403 a un socio.

    Las rutas con id usan una sala y una reserva que existen, para que el
    403 no se confunda con un 404. Después se comprueba que la sala y la
    reserva no han cambiado.
    """
    dia = proximo_dia_semana(MARTES)
    reserva = crear_reserva_bd(socio, sala, en(dia, 10), en(dia, 11))
    sala_id, reserva_id = sala.id, reserva.id
    ruta = plantilla_ruta.format(sala_id=sala_id, reserva_id=reserva_id)
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    respuesta = client.open(ruta, method=metodo)

    assert respuesta.status_code == 403
    assert leer_sala(sala_id).activa is True
    assert leer_reserva(reserva_id).estado == ESTADO_ACTIVA


# ----------------------------------------------------------------------
# SEG-13: regresión XSS en admin/salas.html (prioridad alta)
# ----------------------------------------------------------------------


@pytest.mark.alta
@pytest.mark.parametrize(
    ("nombre", "escapado_tojson", "escapado_html"),
    [
        pytest.param(
            NOMBRE_XSS, XSS_ESCAPADO_TOJSON, XSS_ESCAPADO_HTML,
            id="SEG-13-xss-confirm-salas",
        ),
    ],
)
def test_seg13_regresion_xss_en_confirm(
    client, admin, nombre, escapado_tojson, escapado_html
):
    """SEG-13: el nombre de la sala sale escapado y no rompe el confirm().

    La sala se inserta directamente en la BD (sin pasar por el formulario).
    Las tres condiciones de §5.11.1:

    1. El nombre literal, con comillas simples sin escapar, no aparece.
    2. En el atributo onsubmit, tojson convierte cada ' en \\u0027.
    3. En el texto del enlace, Jinja convierte cada ' en &#39;.
    """
    db.session.add(Sala(nombre=nombre, aforo=4, activa=True))
    db.session.commit()
    login(client, EMAIL_ADMIN, PASSWORD_ADMIN)

    respuesta = client.get(RUTA_ADMIN_SALAS)

    assert respuesta.status_code == 200
    pagina = respuesta.get_data(as_text=True)
    assert nombre not in pagina
    assert escapado_tojson in pagina
    assert escapado_html in pagina


# ----------------------------------------------------------------------
# RN08-02 y RN08-03: desactivar y reactivar salas (prioridad media)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    "hora",
    [pytest.param(10, id="RN08-02-desactivar-mantiene-reservas")],
)
def test_rn08_02_desactivar_mantiene_reservas(
    client, socio, admin, sala, hora
):
    """RN08-02: al desactivar una sala, sus reservas futuras siguen activas."""
    dia = proximo_dia_semana(MARTES)
    reserva = crear_reserva_bd(socio, sala, en(dia, hora), en(dia, hora + 1))
    sala_id, reserva_id = sala.id, reserva.id
    login(client, EMAIL_ADMIN, PASSWORD_ADMIN)

    respuesta = client.post(ruta_desactivar_sala(sala_id))

    assert respuesta.status_code == 302
    assert destino_de_redireccion(respuesta).path == RUTA_ADMIN_SALAS
    assert leer_sala(sala_id).activa is False
    assert leer_reserva(reserva_id).estado == ESTADO_ACTIVA


@pytest.mark.media
@pytest.mark.parametrize(
    ("hora_inicio", "hora_fin"),
    [pytest.param("10:00", "11:00", id="RN08-03-reactivar-y-reservar")],
)
def test_rn08_03_reactivar_y_reservar(
    client, horario, socio, admin, sala_inactiva, hora_inicio, hora_fin
):
    """RN08-03: tras reactivar la sala, el socio vuelve a poder reservar.

    Primero se comprueba que, desactivada, la reserva se rechaza con el
    mensaje de RN-08. Después el admin la reactiva y el socio reserva.
    """
    dia = proximo_dia_semana(MARTES)
    sala_id = sala_inactiva.id
    ruta_nueva = f"/reservas/nueva/{sala_id}"

    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)
    rechazada = client.post(
        ruta_nueva, data=datos_reserva(dia, hora_inicio, hora_fin)
    )
    assert rechazada.status_code == 200
    assert MSG_SALA_NO_DISPONIBLE in rechazada.get_data(as_text=True)
    logout(client)

    login(client, EMAIL_ADMIN, PASSWORD_ADMIN)
    respuesta = client.post(ruta_reactivar_sala(sala_id))
    assert respuesta.status_code == 302
    assert leer_sala(sala_id).activa is True
    logout(client)

    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)
    aceptada = client.post(
        ruta_nueva, data=datos_reserva(dia, hora_inicio, hora_fin)
    )

    assert aceptada.status_code == 302
    assert destino_de_redireccion(aceptada).path == RUTA_MIS_RESERVAS
    reservas = db.session.scalars(
        db.select(Reserva).where(Reserva.sala_id == sala_id)
    ).all()
    assert len(reservas) == 1
    assert reservas[0].estado == ESTADO_ACTIVA


# ----------------------------------------------------------------------
# RF-08 y FRM-07: alta y edición de salas (prioridad media)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    ("nombre", "aforo", "descripcion", "con_equipamiento"),
    [
        pytest.param(
            "Sala Nueva", 8, "Sala luminosa", ["Pizarra"],
            id="RF-08-alta-de-sala",
        ),
    ],
)
def test_rf08_alta_de_sala(
    client, admin, equipamientos, nombre, aforo, descripcion, con_equipamiento
):
    """RF-08: el admin crea una sala, que queda activa y con su equipamiento."""
    ids = [equipamientos[e].id for e in con_equipamiento]
    login(client, EMAIL_ADMIN, PASSWORD_ADMIN)

    respuesta = client.post(
        RUTA_ADMIN_NUEVA_SALA,
        data=datos_sala(nombre, aforo, descripcion, ids),
    )

    assert respuesta.status_code == 302
    assert destino_de_redireccion(respuesta).path == RUTA_ADMIN_SALAS
    db.session.expire_all()
    nueva = db.session.scalars(
        db.select(Sala).where(Sala.nombre == nombre)
    ).one()
    assert nueva.aforo == aforo
    assert nueva.descripcion == descripcion
    assert nueva.activa is True
    assert sorted(e.nombre for e in nueva.equipamientos) == sorted(
        con_equipamiento
    )


@pytest.mark.media
@pytest.mark.parametrize(
    ("nombre", "aforo", "descripcion"),
    [
        pytest.param(
            "Sala Mediana Renovada", 10, "Con ventanas",
            id="RF-08-edicion-de-sala",
        ),
    ],
)
def test_rf08_edicion_de_sala(client, admin, sala, nombre, aforo, descripcion):
    """RF-08: el admin edita el nombre, el aforo y la descripción."""
    sala_id = sala.id
    login(client, EMAIL_ADMIN, PASSWORD_ADMIN)

    respuesta = client.post(
        ruta_editar_sala(sala_id), data=datos_sala(nombre, aforo, descripcion)
    )

    assert respuesta.status_code == 302
    assert destino_de_redireccion(respuesta).path == RUTA_ADMIN_SALAS
    editada = leer_sala(sala_id)
    assert editada.nombre == nombre
    assert editada.aforo == aforo
    assert editada.descripcion == descripcion


@pytest.mark.media
@pytest.mark.parametrize(
    "nombre_repetido",
    [
        pytest.param(
            NOMBRE_SALA.swapcase(), id="FRM-07-nombre-con-otras-mayusculas"
        ),
    ],
)
def test_frm07_nombre_repetido(client, admin, sala, nombre_repetido):
    """FRM-07: no se crea una sala con un nombre que ya existe.

    El nombre repetido difiere solo en mayúsculas ("sALA mEDIANA").
    """
    login(client, EMAIL_ADMIN, PASSWORD_ADMIN)

    respuesta = client.post(
        RUTA_ADMIN_NUEVA_SALA, data=datos_sala(nombre_repetido, 4)
    )

    assert respuesta.status_code == 200
    assert MSG_NOMBRE_REPETIDO in respuesta.get_data(as_text=True)
    assert len(todas_las_salas()) == 1


@pytest.mark.media
@pytest.mark.parametrize(
    ("con_equipamiento", "sin_equipamiento"),
    [
        pytest.param(
            ["Proyector"], ["Pizarra"],
            id="RF-08-editar-precarga-equipamiento",
        ),
    ],
)
def test_rf08_editar_precarga_equipamiento(
    client, admin, sala_pequena, equipamientos,
    con_equipamiento, sin_equipamiento,
):
    """RF-08: al abrir la edición, las casillas reflejan el equipamiento.

    sala_pequena solo tiene Proyector (fixture equipamientos). Si la
    precarga fallara, las casillas saldrían sin marcar y, al guardar sin
    tocarlas, la sala perdería su equipamiento.
    """
    sala_id = sala_pequena.id
    ids_con = [equipamientos[nombre].id for nombre in con_equipamiento]
    ids_sin = [equipamientos[nombre].id for nombre in sin_equipamiento]
    login(client, EMAIL_ADMIN, PASSWORD_ADMIN)

    respuesta = client.get(ruta_editar_sala(sala_id))

    assert respuesta.status_code == 200
    casillas = casillas_de_equipamiento(respuesta.get_data(as_text=True))
    for equipamiento_id in ids_con:
        assert casillas[equipamiento_id] is True
    for equipamiento_id in ids_sin:
        assert casillas[equipamiento_id] is False


@pytest.mark.media
@pytest.mark.parametrize(
    "nombre_repetido",
    [
        pytest.param(
            NOMBRE_SALA_PEQUENA.swapcase(),
            id="FRM-07-editar-con-nombre-de-otra-sala",
        ),
    ],
)
def test_frm07_editar_con_nombre_de_otra_sala(
    client, admin, sala, sala_pequena, nombre_repetido
):
    """FRM-07 al editar: no se puede usar el nombre de otra sala.

    Se vuelve a mostrar el formulario con el error y la sala conserva su
    nombre.
    """
    sala_id = sala.id
    login(client, EMAIL_ADMIN, PASSWORD_ADMIN)

    respuesta = client.post(
        ruta_editar_sala(sala_id), data=datos_sala(nombre_repetido, 4)
    )

    assert respuesta.status_code == 200
    assert MSG_NOMBRE_REPETIDO in respuesta.get_data(as_text=True)
    assert leer_sala(sala_id).nombre == NOMBRE_SALA


@pytest.mark.media
@pytest.mark.parametrize(
    ("nombre", "aforo"),
    [
        pytest.param(
            NOMBRE_SALA, 8, id="FRM-07-editar-conservando-su-propio-nombre"
        ),
    ],
)
def test_frm07_editar_conservando_su_nombre(
    client, admin, sala, nombre, aforo
):
    """FRM-07 al editar: conservar el propio nombre no cuenta como repetido.

    La sala que se edita se excluye de la búsqueda de nombres repetidos, así
    que se guarda el cambio de aforo.
    """
    sala_id = sala.id
    login(client, EMAIL_ADMIN, PASSWORD_ADMIN)

    respuesta = client.post(
        ruta_editar_sala(sala_id), data=datos_sala(nombre, aforo)
    )

    assert respuesta.status_code == 302
    assert destino_de_redireccion(respuesta).path == RUTA_ADMIN_SALAS
    editada = leer_sala(sala_id)
    assert editada.nombre == nombre
    assert editada.aforo == aforo


# ----------------------------------------------------------------------
# RF-10: listado y cancelación de reservas por el admin (prioridad media)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    ("filtrar_por_sala", "esperados", "no_esperados"),
    [
        pytest.param(
            False,
            ["Motivo sala mediana", "Motivo sala pequeña"],
            ["Motivo otro día"],
            id="RF-10-filtro-por-dia",
        ),
        pytest.param(
            True,
            ["Motivo sala mediana"],
            ["Motivo sala pequeña", "Motivo otro día"],
            id="RF-10-filtro-por-dia-y-sala",
        ),
    ],
)
def test_rf10_listado_con_filtro(
    client, socio, admin, sala, sala_pequena,
    filtrar_por_sala, esperados, no_esperados,
):
    """RF-10: el listado muestra solo las reservas del día (y de la sala).

    Las reservas se distinguen por el motivo, porque los nombres de las
    salas también aparecen en el desplegable del filtro.
    """
    dia = proximo_dia_semana(MARTES)
    otro_dia = dia + timedelta(days=1)
    crear_reserva_bd(
        socio, sala, en(dia, 10), en(dia, 11), motivo="Motivo sala mediana"
    )
    crear_reserva_bd(
        socio, sala_pequena, en(dia, 12), en(dia, 13),
        motivo="Motivo sala pequeña",
    )
    crear_reserva_bd(
        socio, sala, en(otro_dia, 10), en(otro_dia, 11),
        motivo="Motivo otro día",
    )
    parametros = {"dia": dia.isoformat()}
    if filtrar_por_sala:
        parametros["sala_id"] = sala.id
    login(client, EMAIL_ADMIN, PASSWORD_ADMIN)

    respuesta = client.get(RUTA_ADMIN_RESERVAS, query_string=parametros)

    assert respuesta.status_code == 200
    pagina = respuesta.get_data(as_text=True)
    for motivo in esperados:
        assert motivo in pagina
    for motivo in no_esperados:
        assert motivo not in pagina


@pytest.mark.media
@pytest.mark.parametrize(
    ("horas_hasta_el_inicio", "con_filtro_sala"),
    [
        pytest.param(12, True, id="RF-10-admin-cancela-a-menos-de-24h"),
        pytest.param(
            12, False, id="RF-10-admin-cancela-sin-filtro-de-sala"
        ),
    ],
)
def test_rf10_cancelacion_por_el_admin(
    client, socio, admin, sala, horas_hasta_el_inicio, con_filtro_sala
):
    """RF-10: el admin cancela una reserva ajena a menos de 24 h.

    Vuelve al listado conservando el filtro: dia siempre y sala_id solo si
    se filtraba por sala (decisión 21, el filtro de sala es opcional). La
    reserva queda cancelada por el admin, sin borrarse.
    """
    inicio = datetime.now().replace(second=0, microsecond=0) + timedelta(
        hours=horas_hasta_el_inicio
    )
    reserva = crear_reserva_bd(
        socio, sala, inicio, inicio + timedelta(hours=1)
    )
    reserva_id, sala_id, admin_id = reserva.id, sala.id, admin.id
    dia_filtro = inicio.date().isoformat()
    filtro = {"dia": dia_filtro}
    if con_filtro_sala:
        filtro["sala_id"] = str(sala_id)
    login(client, EMAIL_ADMIN, PASSWORD_ADMIN)

    respuesta = client.post(
        ruta_cancelar_reserva_admin(reserva_id), data=filtro
    )

    assert respuesta.status_code == 302
    destino = destino_de_redireccion(respuesta)
    assert destino.path == RUTA_ADMIN_RESERVAS
    assert parse_qs(destino.query) == {
        clave: [valor] for clave, valor in filtro.items()
    }
    cancelada = leer_reserva(reserva_id)
    assert cancelada is not None
    assert cancelada.estado == ESTADO_CANCELADA
    assert cancelada.cancelada_por_id == admin_id


@pytest.mark.alta
@pytest.mark.parametrize(
    ("horas_hasta_el_inicio", "estado", "mensaje"),
    [
        pytest.param(
            -2, ESTADO_ACTIVA, MSG_RESERVA_TERMINADA,
            id="RF-10-admin-no-cancela-reserva-terminada",
        ),
        pytest.param(
            48, ESTADO_CANCELADA, MSG_RESERVA_YA_CANCELADA,
            id="RF-10-admin-no-cancela-reserva-ya-cancelada",
        ),
    ],
)
def test_rf10_cancelacion_rechazada_por_el_admin(
    client, socio, admin, sala, horas_hasta_el_inicio, estado, mensaje
):
    """RF-10 y decisión 9: el admin no cancela reservas terminadas ni ya
    canceladas.

    La reserva dura 1 h: con inicio hace 2 h ya ha terminado. La ruta
    vuelve al listado, muestra el mensaje del servicio (se sigue la
    redirección para ver el flash) y la reserva no cambia.
    """
    inicio = datetime.now().replace(second=0, microsecond=0) + timedelta(
        hours=horas_hasta_el_inicio
    )
    ya_cancelada = estado == ESTADO_CANCELADA
    reserva = crear_reserva_bd(
        socio, sala, inicio, inicio + timedelta(hours=1),
        estado=estado,
        cancelada_en=datetime.now() if ya_cancelada else None,
        cancelada_por=socio if ya_cancelada else None,
    )
    reserva_id = reserva.id
    cancelada_por_id = socio.id if ya_cancelada else None
    login(client, EMAIL_ADMIN, PASSWORD_ADMIN)

    respuesta = client.post(
        ruta_cancelar_reserva_admin(reserva_id),
        data={"dia": inicio.date().isoformat()},
        follow_redirects=True,
    )

    assert respuesta.status_code == 200
    pagina = respuesta.get_data(as_text=True)
    assert mensaje in pagina
    assert MSG_CANCELADA_OK not in pagina
    sin_cambios = leer_reserva(reserva_id)
    assert sin_cambios.estado == estado
    assert sin_cambios.cancelada_por_id == cancelada_por_id


@pytest.mark.baja
@pytest.mark.parametrize(
    "dia_texto",
    [pytest.param("no-es-fecha", id="RF-10-listado-dia-no-valido")],
)
def test_rf10_listado_dia_no_valido(client, admin, dia_texto):
    """RF-10: con ?dia= no válido, el listado avisa y muestra el día de hoy.

    Solo se comprueba el aviso, para no depender de la fecha de hoy
    (plan, §4.3).
    """
    login(client, EMAIL_ADMIN, PASSWORD_ADMIN)

    respuesta = client.get(
        RUTA_ADMIN_RESERVAS, query_string={"dia": dia_texto}
    )

    assert respuesta.status_code == 200
    assert MSG_FECHA_NO_VALIDA in respuesta.get_data(as_text=True)


@pytest.mark.baja
@pytest.mark.parametrize(
    "sala_id_texto",
    [
        pytest.param("abc", id="RF-10-listado-sala-id-no-numerico"),
        pytest.param("9999", id="RF-10-listado-sala-inexistente"),
    ],
)
def test_rf10_listado_sala_no_valida(
    client, socio, admin, sala, sala_pequena, sala_id_texto
):
    """RF-10: con un sala_id no válido, el listado avisa y no filtra por sala.

    El día va explícito; se ven las reservas de las dos salas.
    """
    dia = proximo_dia_semana(MARTES)
    crear_reserva_bd(
        socio, sala, en(dia, 10), en(dia, 11), motivo="Motivo sala mediana"
    )
    crear_reserva_bd(
        socio, sala_pequena, en(dia, 12), en(dia, 13),
        motivo="Motivo sala pequeña",
    )
    login(client, EMAIL_ADMIN, PASSWORD_ADMIN)

    respuesta = client.get(
        RUTA_ADMIN_RESERVAS,
        query_string={"dia": dia.isoformat(), "sala_id": sala_id_texto},
    )

    assert respuesta.status_code == 200
    pagina = respuesta.get_data(as_text=True)
    assert MSG_SALA_NO_EXISTE in pagina
    assert "Motivo sala mediana" in pagina
    assert "Motivo sala pequeña" in pagina
