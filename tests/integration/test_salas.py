"""Pruebas de integración de las rutas de salas (RF-02, RF-03).

Siguen docs/plan_pruebas.md, §5.10 (OCU-01 a OCU-09) y la fila de
test_salas.py en §6.2:

- Listado de salas con el filtro Y de equipamiento (decisión 18) y el aforo
  mínimo (RF-02). El plan no les da ids; aquí se usan ids que empiezan por
  RF-02.
- Rejilla de ocupación de /salas/<id>?dia=AAAA-MM-DD y su privacidad
  (RF-03, decisión 19).

Prioridades (plan, §2): la rejilla y la privacidad (OCU-01 a OCU-08) son de
prioridad media; el filtro Y, el aforo mínimo y ?dia= no válido (OCU-09)
son de prioridad baja.

Reloj: la ruta usa ?dia= y no el momento actual, así que los días se
calculan con proximo_dia_semana (martes, sábado y domingo a 30 días o más
de hoy) y se pasan siempre de forma explícita (plan, §4.3). No se usa
AHORA. La única excepción es OCU-09, que comprueba justamente que se
muestra hoy; ahí se acepta la fecha de hoy tomada antes o después de la
petición, por si el día cambia durante el test.

Franjas de la rejilla
---------------------
En app/templates/salas/detalle.html cada franja es una fila <tr> del
<tbody> de la tabla de ocupación:

    <tr class="table-success|table-primary|table-danger">
        <td class="text-nowrap">HH:MM–HH:MM</td>
        <td>texto</td>
    </tr>

La clase indica el estado (table-success = libre, table-primary = reserva
propia, table-danger = reserva ajena), la primera celda el intervalo y la
segunda el texto ("Libre", "Ocupado", "Tu reserva" o titular y motivo para
el admin). La fila de cabecera (<thead>) no lleva clase, así que no se
cuenta. leer_franjas() extrae estas filas con una expresión regular.
"""

import re
from datetime import date, datetime, time
from html import unescape

import pytest

from conftest import (
    EMAIL_ADMIN,
    EMAIL_SOCIO,
    NOMBRE_OTRO_SOCIO,
    NOMBRE_SALA,
    NOMBRE_SALA_INACTIVA,
    NOMBRE_SALA_PEQUENA,
    NOMBRE_SOCIO,
    PASSWORD_ADMIN,
    PASSWORD_SOCIO,
    crear_reserva_bd,
    login,
    proximo_dia_semana,
)

# ----------------------------------------------------------------------
# Constantes
# ----------------------------------------------------------------------

# date.weekday(): 0 = lunes ... 6 = domingo
MARTES = 1
SABADO = 5
DOMINGO = 6

RUTA_LISTADO = "/salas/"

CLASE_LIBRE = "table-success"
CLASE_PROPIA = "table-primary"
CLASE_AJENA = "table-danger"

TEXTO_LIBRE = "Libre"
TEXTO_OCUPADO = "Ocupado"
TEXTO_TU_RESERVA = "Tu reserva"

HTML_CERRADO = '<div class="alert alert-secondary">Cerrado</div>'
MSG_FECHA_NO_VALIDA = "La fecha no es válida"
MSG_SIN_SALAS = "No hay salas que cumplan el filtro."

MOTIVO_RESERVA = "Revisión trimestral confidencial"

PATRON_FRANJA = re.compile(
    r'<tr class="(table-success|table-primary|table-danger)">\s*'
    r'<td class="text-nowrap">\s*(\d{2}:\d{2})–(\d{2}:\d{2})\s*</td>\s*'
    r"<td>(.*?)</td>",
    re.DOTALL,
)
PATRON_NOMBRE_SALA = re.compile(r'<h2 class="card-title h5">(.*?)</h2>')
PATRON_VALOR_DIA = re.compile(r'name="dia"[^>]*value="(\d{4}-\d{2}-\d{2})"')


# ----------------------------------------------------------------------
# Funciones auxiliares
# ----------------------------------------------------------------------


def ruta_detalle(sala_id):
    """Devuelve la ruta del detalle (ocupación) de la sala."""
    return f"/salas/{sala_id}"


def en(dia, hora, minuto=0):
    """Devuelve el datetime del día indicado a la hora indicada."""
    return datetime.combine(dia, time(hora, minuto))


def leer_franjas(pagina):
    """Extrae las franjas de la rejilla de ocupación del HTML.

    Devuelve una lista, en el orden de la página, de diccionarios con
    clase, inicio ("HH:MM"), fin ("HH:MM") y texto (sin espacios de más y
    con las entidades HTML ya convertidas).
    """
    return [
        {
            "clase": clase,
            "inicio": inicio,
            "fin": fin,
            "texto": unescape(texto).strip(),
        }
        for clase, inicio, fin, texto in PATRON_FRANJA.findall(pagina)
    ]


def franjas_por_inicio(pagina):
    """Devuelve las franjas en un diccionario {"HH:MM" de inicio: franja}."""
    return {franja["inicio"]: franja for franja in leer_franjas(pagina)}


def ver_ocupacion(client, sala_id, dia):
    """Pide la ocupación de la sala en el día indicado y devuelve el HTML."""
    respuesta = client.get(
        ruta_detalle(sala_id), query_string={"dia": dia.isoformat()}
    )
    assert respuesta.status_code == 200
    return respuesta.get_data(as_text=True)


def nombres_de_salas(pagina):
    """Devuelve el conjunto de nombres de sala que muestra el listado."""
    return {
        unescape(nombre).strip()
        for nombre in PATRON_NOMBRE_SALA.findall(pagina)
    }


# ----------------------------------------------------------------------
# RF-02: listado con filtro Y y aforo mínimo (prioridad baja)
# ----------------------------------------------------------------------


@pytest.mark.baja
@pytest.mark.parametrize(
    ("marcados", "esperadas"),
    [
        pytest.param(
            [], {NOMBRE_SALA, NOMBRE_SALA_PEQUENA},
            id="RF-02-sin-filtro-solo-activas",
        ),
        pytest.param(
            ["Proyector"], {NOMBRE_SALA, NOMBRE_SALA_PEQUENA},
            id="RF-02-filtro-Y-solo-proyector",
        ),
        pytest.param(
            ["Proyector", "Pizarra"], {NOMBRE_SALA},
            id="RF-02-filtro-Y-proyector-y-pizarra",
        ),
    ],
)
def test_rf02_filtro_y_de_equipamiento(
    client, socio, sala_inactiva, equipamientos, marcados, esperadas
):
    """RF-02 y decisión 18: la sala debe tener todos los equipamientos.

    sala tiene Proyector y Pizarra; sala_pequena solo Proyector. Con los
    dos marcados, una lógica O mostraría también sala_pequena. La sala
    desactivada no aparece nunca.
    """
    ids_marcados = [equipamientos[nombre].id for nombre in marcados]
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    respuesta = client.get(
        RUTA_LISTADO, query_string={"equipamientos": ids_marcados}
    )

    assert respuesta.status_code == 200
    nombres = nombres_de_salas(respuesta.get_data(as_text=True))
    assert nombres == esperadas
    assert NOMBRE_SALA_INACTIVA not in nombres


@pytest.mark.baja
@pytest.mark.parametrize(
    ("aforo_minimo", "esperadas"),
    [
        pytest.param(
            2, {NOMBRE_SALA, NOMBRE_SALA_PEQUENA},
            id="RF-02-aforo-minimo-2-inclusive",
        ),
        pytest.param(3, {NOMBRE_SALA}, id="RF-02-aforo-minimo-3"),
        pytest.param(7, set(), id="RF-02-aforo-minimo-7-ninguna"),
    ],
)
def test_rf02_aforo_minimo(
    client, socio, sala, sala_pequena, sala_inactiva, aforo_minimo, esperadas
):
    """RF-02: solo aparecen las salas activas con aforo >= aforo mínimo.

    Aforos: sala 6, sala_pequena 2 y sala_inactiva 4 (no aparece nunca).
    """
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    respuesta = client.get(
        RUTA_LISTADO, query_string={"aforo_minimo": aforo_minimo}
    )

    assert respuesta.status_code == 200
    pagina = respuesta.get_data(as_text=True)
    assert nombres_de_salas(pagina) == esperadas
    if not esperadas:
        assert MSG_SIN_SALAS in pagina


# ----------------------------------------------------------------------
# RF-03: rejilla de ocupación (prioridad media)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    ("hora_inicio", "hora_fin"),
    [pytest.param(10, 11, id="OCU-01-reserva-10-a-11")],
)
def test_ocu01_franjas_ocupadas(
    client, horario, socio, otro_socio, sala, hora_inicio, hora_fin
):
    """OCU-01: 10:00–11:00 ocupa las franjas de 10:00 y 10:30, no la de 11:00.

    También se comprueba que la de 09:30 (la anterior) queda libre.
    """
    dia = proximo_dia_semana(MARTES)
    crear_reserva_bd(otro_socio, sala, en(dia, hora_inicio), en(dia, hora_fin))
    sala_id = sala.id
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    franjas = franjas_por_inicio(ver_ocupacion(client, sala_id, dia))

    for inicio in ("10:00", "10:30"):
        assert franjas[inicio]["clase"] == CLASE_AJENA
        assert franjas[inicio]["texto"] == TEXTO_OCUPADO
    for inicio in ("09:30", "11:00"):
        assert franjas[inicio]["clase"] == CLASE_LIBRE
        assert franjas[inicio]["texto"] == TEXTO_LIBRE


@pytest.mark.media
@pytest.mark.parametrize(
    ("dia_semana", "numero", "primera", "ultima"),
    [
        pytest.param(
            MARTES, 24, ("08:00", "08:30"), ("19:30", "20:00"),
            id="OCU-02-martes-24-franjas",
        ),
        pytest.param(
            SABADO, 10, ("09:00", "09:30"), ("13:30", "14:00"),
            id="OCU-03-sabado-10-franjas",
        ),
    ],
)
def test_ocu02_03_numero_de_franjas(
    client, horario, socio, sala, dia_semana, numero, primera, ultima
):
    """OCU-02 y OCU-03: número de franjas de 30 min según el horario del día."""
    dia = proximo_dia_semana(dia_semana)
    sala_id = sala.id
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    franjas = leer_franjas(ver_ocupacion(client, sala_id, dia))

    assert len(franjas) == numero
    assert (franjas[0]["inicio"], franjas[0]["fin"]) == primera
    assert (franjas[-1]["inicio"], franjas[-1]["fin"]) == ultima
    assert all(franja["clase"] == CLASE_LIBRE for franja in franjas)


@pytest.mark.media
@pytest.mark.parametrize(
    "dia_semana",
    [pytest.param(DOMINGO, id="OCU-04-domingo-cerrado")],
)
def test_ocu04_domingo_cerrado(client, horario, socio, sala, dia_semana):
    """OCU-04: el domingo se muestra "Cerrado" y no hay franjas."""
    dia = proximo_dia_semana(dia_semana)
    sala_id = sala.id
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    pagina = ver_ocupacion(client, sala_id, dia)

    assert HTML_CERRADO in pagina
    assert leer_franjas(pagina) == []


# ----------------------------------------------------------------------
# RF-03: privacidad de la rejilla (prioridad media)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    "motivo",
    [pytest.param(MOTIVO_RESERVA, id="OCU-05-socio-reserva-ajena")],
)
def test_ocu05_socio_ve_solo_ocupado(
    client, horario, socio, otro_socio, sala, motivo
):
    """OCU-05: el socio ve "Ocupado" y el HTML no contiene titular ni motivo."""
    dia = proximo_dia_semana(MARTES)
    crear_reserva_bd(otro_socio, sala, en(dia, 10), en(dia, 11), motivo=motivo)
    sala_id = sala.id
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    pagina = ver_ocupacion(client, sala_id, dia)
    franjas = franjas_por_inicio(pagina)

    assert franjas["10:00"]["texto"] == TEXTO_OCUPADO
    assert franjas["10:30"]["texto"] == TEXTO_OCUPADO
    assert NOMBRE_OTRO_SOCIO not in unescape(pagina)
    assert motivo not in unescape(pagina)


@pytest.mark.media
@pytest.mark.parametrize(
    "motivo",
    [pytest.param(MOTIVO_RESERVA, id="OCU-06-socio-reserva-propia")],
)
def test_ocu06_socio_ve_tu_reserva(client, horario, socio, sala, motivo):
    """OCU-06: en una reserva propia, el socio ve "Tu reserva"."""
    dia = proximo_dia_semana(MARTES)
    crear_reserva_bd(socio, sala, en(dia, 10), en(dia, 11), motivo=motivo)
    sala_id = sala.id
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    franjas = franjas_por_inicio(ver_ocupacion(client, sala_id, dia))

    for inicio in ("10:00", "10:30"):
        assert franjas[inicio]["clase"] == CLASE_PROPIA
        assert franjas[inicio]["texto"] == TEXTO_TU_RESERVA


@pytest.mark.media
@pytest.mark.parametrize(
    "motivo",
    [pytest.param(MOTIVO_RESERVA, id="OCU-07-admin-titular-y-motivo")],
)
def test_ocu07_admin_ve_titular_y_motivo(
    client, horario, socio, admin, sala, motivo
):
    """OCU-07: el admin ve el titular y el motivo de la reserva."""
    dia = proximo_dia_semana(MARTES)
    crear_reserva_bd(socio, sala, en(dia, 10), en(dia, 11), motivo=motivo)
    sala_id = sala.id
    login(client, EMAIL_ADMIN, PASSWORD_ADMIN)

    franjas = franjas_por_inicio(ver_ocupacion(client, sala_id, dia))

    for inicio in ("10:00", "10:30"):
        assert NOMBRE_SOCIO in franjas[inicio]["texto"]
        assert motivo in franjas[inicio]["texto"]


@pytest.mark.media
@pytest.mark.parametrize(
    ("usuario", "email", "password", "codigo"),
    [
        pytest.param(
            "socio", EMAIL_SOCIO, PASSWORD_SOCIO, 404, id="OCU-08-socio-404"
        ),
        pytest.param(
            "admin", EMAIL_ADMIN, PASSWORD_ADMIN, 200, id="OCU-08-admin-200"
        ),
    ],
)
def test_ocu08_sala_desactivada(
    request, client, horario, sala_inactiva, usuario, email, password, codigo
):
    """OCU-08: una sala desactivada da 404 al socio; el admin sí la ve."""
    request.getfixturevalue(usuario)
    dia = proximo_dia_semana(MARTES)
    sala_id = sala_inactiva.id
    login(client, email, password)

    respuesta = client.get(
        ruta_detalle(sala_id), query_string={"dia": dia.isoformat()}
    )

    assert respuesta.status_code == codigo


# ----------------------------------------------------------------------
# RF-03: ?dia= no válido (prioridad baja)
# ----------------------------------------------------------------------


@pytest.mark.baja
@pytest.mark.parametrize(
    "dia_texto",
    [pytest.param("no-es-fecha", id="OCU-09-dia-no-valido")],
)
def test_ocu09_dia_no_valido(client, horario, socio, sala, dia_texto):
    """OCU-09: con ?dia= no válido avisa y muestra el día de hoy.

    El día mostrado se lee del campo dia del formulario de la página. Se
    acepta la fecha de hoy tomada antes o después de la petición, por si el
    test se ejecuta justo a medianoche.
    """
    sala_id = sala.id
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    hoy_antes = date.today()
    respuesta = client.get(
        ruta_detalle(sala_id), query_string={"dia": dia_texto}
    )
    hoy_despues = date.today()

    assert respuesta.status_code == 200
    pagina = respuesta.get_data(as_text=True)
    assert MSG_FECHA_NO_VALIDA in pagina
    dia_mostrado = PATRON_VALOR_DIA.search(pagina)
    assert dia_mostrado is not None
    assert dia_mostrado.group(1) in (
        hoy_antes.isoformat(),
        hoy_despues.isoformat(),
    )
