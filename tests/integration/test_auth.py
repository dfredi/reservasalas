"""Pruebas de integración de la autenticación (RF-01, RNF-05).

Siguen los casos de docs/plan_pruebas.md, §5.11, que el plan asigna a este
archivo (§6.2): SEG-01, SEG-03, SEG-04 y SEG-07 a SEG-11. SEG-05 y SEG-06
van en tests/unit/test_formularios_auth.py, y SEG-02 y SEG-13 en
tests/integration/test_admin.py.

Las peticiones se hacen con el cliente de pruebas de Flask y las fixtures y
funciones de tests/conftest.py. Las redirecciones no se siguen, para poder
comprobar el código 302 y la cabecera Location. Los mensajes esperados se
escriben aquí a partir del plan y no se importan de app/.

Prioridades (plan, §2): SEG-01 (login_required) y SEG-10 (cuenta
desactivada) son de autorización, prioridad alta. El resto (login, logout,
redirección abierta y CSRF) son de prioridad media.

Casos añadidos tras medir la cobertura (paso 5 del plan, §8):
- Cuenta desactivada con la sesión ya abierta (decisión 15): la sesión se
  pierde en la siguiente petición. Prioridad alta.
- Login con un next interno válido: redirige a esa ruta. Prioridad media.
- Formulario de login por GET y usuario con sesión que entra en /login.
  Prioridad baja.
"""

from urllib.parse import parse_qs, urlsplit

import pytest

from app import create_app
from app.config import TestConfig
from app.extensions import db
from conftest import EMAIL_INACTIVO, EMAIL_SOCIO, PASSWORD_INACTIVO
from conftest import PASSWORD_SOCIO, login, logout

# ----------------------------------------------------------------------
# Rutas y mensajes (docs/plan_pruebas.md, §5.11)
# ----------------------------------------------------------------------

RUTA_LOGIN = "/login"
RUTA_LOGOUT = "/logout"
RUTA_LISTADO_SALAS = "/salas/"
RUTA_MIS_RESERVAS = "/reservas/mis-reservas"

WEB_EXTERNA = "https://otro.com"

MSG_CREDENCIALES_INCORRECTAS = "Email o contraseña incorrectos"
MSG_CUENTA_DESACTIVADA = "Cuenta desactivada"


class TestConfigConCsrf(TestConfig):
    """TestConfig con la protección CSRF activada (solo para SEG-11)."""

    WTF_CSRF_ENABLED = True


# ----------------------------------------------------------------------
# Funciones auxiliares y fixtures
# ----------------------------------------------------------------------


def destino_de_redireccion(respuesta):
    """Devuelve la cabecera Location de la respuesta separada en partes.

    Usa urlsplit para poder comparar la ruta, el dominio y los parámetros
    sin depender de si Location es relativa o absoluta.
    """
    return urlsplit(respuesta.headers["Location"])


def es_redireccion_al_login(respuesta):
    """Indica si la respuesta es un 302 a la página de login."""
    return (
        respuesta.status_code == 302
        and destino_de_redireccion(respuesta).path == RUTA_LOGIN
    )


def hay_sesion_iniciada(client):
    """Indica si el cliente tiene una sesión iniciada.

    Pide el listado de salas, que exige login: con sesión devuelve 200 y
    sin ella redirige al login.
    """
    respuesta = client.get(RUTA_LISTADO_SALAS)
    if es_redireccion_al_login(respuesta):
        return False
    assert respuesta.status_code == 200
    return True


@pytest.fixture
def app_con_csrf():
    """Aplicación de pruebas con CSRF activado y su propia BD en memoria.

    Hace lo mismo que la fixture app de tests/conftest.py, pero con
    TestConfigConCsrf.
    """
    aplicacion = create_app(TestConfigConCsrf)

    with aplicacion.app_context():
        db.create_all()
        yield aplicacion
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


# ----------------------------------------------------------------------
# SEG-01: rutas protegidas sin sesión (prioridad alta)
# ----------------------------------------------------------------------


@pytest.mark.alta
@pytest.mark.parametrize(
    "ruta",
    [
        pytest.param(RUTA_LISTADO_SALAS, id="SEG-01-listado-de-salas"),
        pytest.param(RUTA_MIS_RESERVAS, id="SEG-01-mis-reservas"),
    ],
)
def test_seg01_ruta_protegida_sin_sesion(client, ruta):
    """SEG-01: sin sesión, una ruta protegida redirige (302) al login.

    El parámetro next guarda la ruta pedida, para volver a ella al iniciar
    sesión.
    """
    respuesta = client.get(ruta)

    assert respuesta.status_code == 302
    destino = destino_de_redireccion(respuesta)
    assert destino.path == RUTA_LOGIN
    assert parse_qs(destino.query).get("next") == [ruta]


# ----------------------------------------------------------------------
# SEG-03 y SEG-04: cierre de sesión (prioridad media)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    "metodo",
    [pytest.param("GET", id="SEG-03-get-logout")],
)
def test_seg03_logout_solo_por_post(client, socio, metodo):
    """SEG-03: /logout no admite GET (405), aunque haya sesión."""
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    respuesta = client.open(RUTA_LOGOUT, method=metodo)

    assert respuesta.status_code == 405
    assert hay_sesion_iniciada(client)


@pytest.mark.media
@pytest.mark.parametrize(
    "metodo",
    [pytest.param("POST", id="SEG-04-post-logout")],
)
def test_seg04_logout_cierra_la_sesion(client, socio, metodo):
    """SEG-04: POST /logout con sesión la cierra y redirige al login."""
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)
    assert hay_sesion_iniciada(client)

    respuesta = logout(client)

    assert es_redireccion_al_login(respuesta)
    assert not hay_sesion_iniciada(client)


# ----------------------------------------------------------------------
# SEG-07 y SEG-08: inicio de sesión correcto (prioridad media)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    "siguiente",
    [pytest.param(WEB_EXTERNA, id="SEG-07-next-web-externa")],
)
def test_seg07_next_externo_no_redirige_fuera(client, socio, siguiente):
    """SEG-07: con next a una web externa, redirige al listado de salas."""
    respuesta = client.post(
        RUTA_LOGIN,
        query_string={"next": siguiente},
        data={"email": EMAIL_SOCIO, "password": PASSWORD_SOCIO},
    )

    assert respuesta.status_code == 302
    destino = destino_de_redireccion(respuesta)
    assert destino.netloc in ("", "localhost")
    assert destino.path == RUTA_LISTADO_SALAS
    assert "otro.com" not in respuesta.headers["Location"]


@pytest.mark.media
@pytest.mark.parametrize(
    "siguiente",
    [pytest.param(RUTA_MIS_RESERVAS, id="RF-01-next-interno-mis-reservas")],
)
def test_rf01_next_interno_redirige_a_la_ruta(client, socio, siguiente):
    """RF-01: con next a una ruta interna, tras el login redirige a ella.

    Es la otra cara de SEG-07: el filtro contra la redirección abierta no
    debe bloquear las rutas propias de la aplicación.
    """
    respuesta = client.post(
        RUTA_LOGIN,
        query_string={"next": siguiente},
        data={"email": EMAIL_SOCIO, "password": PASSWORD_SOCIO},
    )

    assert respuesta.status_code == 302
    destino = destino_de_redireccion(respuesta)
    assert destino.netloc in ("", "localhost")
    assert destino.path == siguiente
    assert hay_sesion_iniciada(client)


@pytest.mark.media
@pytest.mark.parametrize(
    "email",
    [pytest.param("  ANA@Coworking.TEST ", id="SEG-08-mayusculas-y-espacios")],
)
def test_seg08_email_sin_distinguir_mayusculas(client, socio, email):
    """SEG-08: el email con mayúsculas y espacios inicia sesión."""
    respuesta = login(client, email, PASSWORD_SOCIO)

    assert respuesta.status_code == 302
    assert destino_de_redireccion(respuesta).path == RUTA_LISTADO_SALAS
    assert hay_sesion_iniciada(client)


# ----------------------------------------------------------------------
# SEG-09 y SEG-10: inicio de sesión rechazado
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    ("email", "password"),
    [
        pytest.param(
            EMAIL_SOCIO, "Incorrecta123!", id="SEG-09-password-incorrecta"
        ),
        pytest.param(
            "nadie@coworking.test", PASSWORD_SOCIO,
            id="SEG-09-email-inexistente",
        ),
    ],
)
def test_seg09_credenciales_incorrectas(client, socio, email, password):
    """SEG-09: el mismo mensaje para contraseña incorrecta y email inexistente.

    Así no se revela qué emails están registrados.
    """
    respuesta = login(client, email, password)

    assert respuesta.status_code == 200
    assert MSG_CREDENCIALES_INCORRECTAS in respuesta.get_data(as_text=True)
    assert not hay_sesion_iniciada(client)


@pytest.mark.alta
@pytest.mark.parametrize(
    ("email", "password"),
    [
        pytest.param(
            EMAIL_INACTIVO, PASSWORD_INACTIVO,
            id="SEG-10-cuenta-desactivada",
        ),
    ],
)
def test_seg10_cuenta_desactivada(client, inactivo, email, password):
    """SEG-10: con activo = False y contraseña correcta no inicia sesión."""
    respuesta = login(client, email, password)

    assert respuesta.status_code == 200
    assert MSG_CUENTA_DESACTIVADA in respuesta.get_data(as_text=True)
    assert not hay_sesion_iniciada(client)


@pytest.mark.alta
@pytest.mark.parametrize(
    "ruta",
    [
        pytest.param(
            RUTA_LISTADO_SALAS,
            id="dec15-sesion-abierta-cuenta-desactivada-listado",
        ),
        pytest.param(
            RUTA_MIS_RESERVAS,
            id="dec15-sesion-abierta-cuenta-desactivada-mis-reservas",
        ),
    ],
)
def test_dec15_cuenta_desactivada_con_sesion_abierta(client, socio, ruta):
    """Decisión 15: desactivar una cuenta cierra también su sesión abierta.

    El socio inicia sesión y después se desactiva su cuenta en la BD. En la
    siguiente petición, cargar_usuario devuelve None y la ruta protegida
    redirige al login, igual que sin sesión (SEG-01).
    """
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)
    assert hay_sesion_iniciada(client)

    socio.activo = False
    db.session.commit()

    respuesta = client.get(ruta)

    assert es_redireccion_al_login(respuesta)
    assert not hay_sesion_iniciada(client)


# ----------------------------------------------------------------------
# RF-01: página de login (prioridad baja)
# ----------------------------------------------------------------------


@pytest.mark.baja
@pytest.mark.parametrize(
    "campos",
    [pytest.param(("email", "password"), id="RF-01-get-formulario-de-login")],
)
def test_rf01_formulario_de_login(client, campos):
    """RF-01: sin sesión, GET /login muestra el formulario de acceso."""
    respuesta = client.get(RUTA_LOGIN)

    assert respuesta.status_code == 200
    pagina = respuesta.get_data(as_text=True)
    assert "Iniciar sesión" in pagina
    for campo in campos:
        assert f'name="{campo}"' in pagina


@pytest.mark.baja
@pytest.mark.parametrize(
    "metodo",
    [pytest.param("GET", id="RF-01-login-con-sesion-redirige-al-listado")],
)
def test_rf01_login_con_sesion_redirige(client, socio, metodo):
    """RF-01: un usuario con sesión que entra en /login va al listado."""
    login(client, EMAIL_SOCIO, PASSWORD_SOCIO)

    respuesta = client.open(RUTA_LOGIN, method=metodo)

    assert respuesta.status_code == 302
    assert destino_de_redireccion(respuesta).path == RUTA_LISTADO_SALAS
    assert hay_sesion_iniciada(client)


# ----------------------------------------------------------------------
# SEG-11: CSRF activado (prioridad media)
# ----------------------------------------------------------------------


@pytest.mark.media
@pytest.mark.parametrize(
    "ruta",
    [pytest.param(RUTA_LOGIN, id="SEG-11-login-sin-token")],
)
def test_seg11_post_sin_token_csrf(app_con_csrf, ruta):
    """SEG-11: con CSRF activado, un POST sin token se rechaza (400).

    CSRFProtect comprueba el token antes de llegar a la vista, así que no
    hace falta que el usuario exista.
    """
    assert app_con_csrf.config["WTF_CSRF_ENABLED"] is True
    client = app_con_csrf.test_client()

    respuesta = client.post(
        ruta, data={"email": EMAIL_SOCIO, "password": PASSWORD_SOCIO}
    )

    assert respuesta.status_code == 400
