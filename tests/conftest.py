"""Fixtures y funciones auxiliares comunes de los tests (Actividad 2).

Siguen docs/plan_pruebas.md, §4.1 a §4.3:

- Cada test usa una aplicación creada con create_app(TestConfig) y una BD
  SQLite en memoria vacía, que se crea al empezar el test y se borra al
  terminar.
- Los datos son propios y salen de docs/diseno.md (RN-02, decisiones 13 y
  14). No se usa seed.py, porque borra y vuelve a crear la BD real de
  instance/.
- El reloj se controla con la constante AHORA en las pruebas unitarias y con
  proximo_dia_semana() en las de integración.
"""

from datetime import date, datetime, time, timedelta

import pytest
from flask import g

from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.models import (
    ESTADO_ACTIVA,
    ROL_ADMIN,
    ROL_SOCIO,
    Equipamiento,
    HorarioApertura,
    Reserva,
    Sala,
    Usuario,
)
from app.services.reserva_service import ReservaService

# ----------------------------------------------------------------------
# Constantes
# ----------------------------------------------------------------------

# Momento actual fijo de las pruebas unitarias: lunes 1 de marzo de 2027,
# 15:00 (docs/plan_pruebas.md, §4.3).
AHORA = datetime(2027, 3, 1, 15, 0)

# Usuarios de docs/diseno.md, §11, decisión 13.
NOMBRE_SOCIO = "Ana López"
EMAIL_SOCIO = "ana@coworking.test"
NOMBRE_OTRO_SOCIO = "Luis Pérez"
EMAIL_OTRO_SOCIO = "luis@coworking.test"
PASSWORD_SOCIO = "Socio123!"

NOMBRE_ADMIN = "Administración"
EMAIL_ADMIN = "admin@coworking.test"
PASSWORD_ADMIN = "Admin123!"

# Usuario desactivado para probar la decisión 15. No está en el diseño: se
# crea solo para los tests, con la misma contraseña que los socios.
NOMBRE_INACTIVO = "Socio Inactivo"
EMAIL_INACTIVO = "inactivo@coworking.test"
PASSWORD_INACTIVO = PASSWORD_SOCIO

# Salas con aforos de la decisión 14.
NOMBRE_SALA = "Sala Mediana"
AFORO_SALA = 6
NOMBRE_SALA_PEQUENA = "Sala Pequeña"
AFORO_SALA_PEQUENA = 2
NOMBRE_SALA_INACTIVA = "Sala Cerrada"
AFORO_SALA_INACTIVA = 4

# Horario de apertura de RN-02: (dia_semana, apertura, cierre), con
# 0 = lunes ... 6 = domingo. El domingo está cerrado y no tiene horas.
HORARIO_RN02 = (
    (0, time(8, 0), time(20, 0)),
    (1, time(8, 0), time(20, 0)),
    (2, time(8, 0), time(20, 0)),
    (3, time(8, 0), time(20, 0)),
    (4, time(8, 0), time(20, 0)),
    (5, time(9, 0), time(14, 0)),
    (6, None, None),
)


# ----------------------------------------------------------------------
# Aplicación, base de datos y cliente
# ----------------------------------------------------------------------


def _olvidar_usuario_en_g(_error=None):
    """Borra de g el usuario que Flask-Login guarda en cada petición.

    La fixture app mantiene abierto un contexto de aplicación durante todo
    el test. En Flask 3.1, las peticiones del cliente de pruebas reutilizan
    ese contexto y, con él, el objeto g, donde Flask-Login guarda el usuario
    actual (g._login_user). Sin esta limpieza, una petición podría ver el
    usuario de la petición anterior aunque se haya cerrado la sesión o la
    cuenta se haya desactivado. Al borrarlo, cada petición vuelve a cargar
    el usuario a partir de la cookie de sesión, igual que en la aplicación
    real.
    """
    g.pop("_login_user", None)


@pytest.fixture
def app():
    """Aplicación de pruebas con una BD en memoria limpia en cada test.

    Crea la aplicación con TestConfig, abre un contexto de aplicación, crea
    las tablas y entrega la aplicación al test. Al terminar, cierra la
    sesión, borra las tablas y libera la conexión.
    """
    aplicacion = create_app(TestConfig)
    aplicacion.teardown_request(_olvidar_usuario_en_g)

    with aplicacion.app_context():
        db.create_all()
        yield aplicacion
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


@pytest.fixture
def client(app):
    """Cliente de pruebas de Flask para las pruebas de integración."""
    return app.test_client()


@pytest.fixture
def servicio(app):
    """ReservaService con el momento actual fijado en AHORA."""
    return ReservaService(ahora=AHORA)


# ----------------------------------------------------------------------
# Datos de prueba
# ----------------------------------------------------------------------


@pytest.fixture
def horario(app):
    """Las 7 filas de HorarioApertura de RN-02.

    Lunes a viernes de 08:00 a 20:00, sábado de 09:00 a 14:00 y domingo
    cerrado. Sin esta fixture, RN-02 considera cerrado cualquier día.
    Devuelve la lista de filas, de lunes a domingo.
    """
    filas = [
        HorarioApertura(
            dia_semana=dia,
            hora_apertura=apertura,
            hora_cierre=cierre,
            cerrado=apertura is None,
        )
        for dia, apertura, cierre in HORARIO_RN02
    ]
    db.session.add_all(filas)
    db.session.commit()
    return filas


def _crear_usuario(nombre, email, password, rol=ROL_SOCIO, activo=True):
    """Crea y guarda un usuario con la contraseña indicada (con hash)."""
    usuario = Usuario(nombre=nombre, email=email, rol=rol, activo=activo)
    usuario.establecer_password(password)
    db.session.add(usuario)
    db.session.commit()
    return usuario


@pytest.fixture
def socio(app):
    """Socia activa Ana López (contraseña PASSWORD_SOCIO)."""
    return _crear_usuario(NOMBRE_SOCIO, EMAIL_SOCIO, PASSWORD_SOCIO)


@pytest.fixture
def otro_socio(app):
    """Socio activo Luis Pérez (contraseña PASSWORD_SOCIO)."""
    return _crear_usuario(NOMBRE_OTRO_SOCIO, EMAIL_OTRO_SOCIO, PASSWORD_SOCIO)


@pytest.fixture
def admin(app):
    """Administrador activo (contraseña PASSWORD_ADMIN)."""
    return _crear_usuario(
        NOMBRE_ADMIN, EMAIL_ADMIN, PASSWORD_ADMIN, rol=ROL_ADMIN
    )


@pytest.fixture
def inactivo(app):
    """Socio con activo = False (contraseña PASSWORD_INACTIVO)."""
    return _crear_usuario(
        NOMBRE_INACTIVO, EMAIL_INACTIVO, PASSWORD_INACTIVO, activo=False
    )


def _crear_sala(nombre, aforo, activa=True):
    """Crea y guarda una sala sin equipamiento."""
    sala = Sala(nombre=nombre, aforo=aforo, activa=activa)
    db.session.add(sala)
    db.session.commit()
    return sala


@pytest.fixture
def sala(app):
    """Sala activa de aforo 6 (el ejemplo de RN-03)."""
    return _crear_sala(NOMBRE_SALA, AFORO_SALA)


@pytest.fixture
def sala_pequena(app):
    """Sala activa de aforo 2."""
    return _crear_sala(NOMBRE_SALA_PEQUENA, AFORO_SALA_PEQUENA)


@pytest.fixture
def sala_inactiva(app):
    """Sala desactivada de aforo 4 (RN-08)."""
    return _crear_sala(NOMBRE_SALA_INACTIVA, AFORO_SALA_INACTIVA, activa=False)


@pytest.fixture
def equipamientos(sala, sala_pequena):
    """Proyector y Pizarra, repartidos para distinguir el filtro Y del O.

    - sala (aforo 6): Proyector y Pizarra.
    - sala_pequena (aforo 2): solo Proyector.

    Al filtrar por Proyector y Pizarra, la lógica Y de la decisión 18
    devuelve solo sala; una lógica O devolvería también sala_pequena.
    Devuelve un diccionario {nombre: Equipamiento}.
    """
    proyector = Equipamiento(nombre="Proyector")
    pizarra = Equipamiento(nombre="Pizarra")
    sala.equipamientos.extend([proyector, pizarra])
    sala_pequena.equipamientos.append(proyector)
    db.session.add_all([proyector, pizarra])
    db.session.commit()
    return {"Proyector": proyector, "Pizarra": pizarra}


# ----------------------------------------------------------------------
# Funciones auxiliares
# ----------------------------------------------------------------------


def crear_reserva_bd(
    usuario,
    sala,
    inicio,
    fin,
    asistentes=1,
    motivo="Reserva de prueba",
    estado=ESTADO_ACTIVA,
    creada_en=None,
    cancelada_en=None,
    cancelada_por=None,
):
    """Inserta una reserva directamente en la BD, sin pasar por el servicio.

    No aplica ninguna regla RN: sirve para preparar reservas pasadas, en
    curso, a menos de 24 h o canceladas (docs/plan_pruebas.md, §4.2). Si
    creada_en es None, se usa el valor por defecto del modelo. Devuelve la
    reserva guardada.
    """
    reserva = Reserva(
        usuario_id=usuario.id,
        sala_id=sala.id,
        inicio=inicio,
        fin=fin,
        asistentes=asistentes,
        motivo=motivo,
        estado=estado,
        cancelada_en=cancelada_en,
        cancelada_por_id=cancelada_por.id if cancelada_por else None,
    )
    if creada_en is not None:
        reserva.creada_en = creada_en
    db.session.add(reserva)
    db.session.commit()
    return reserva


def proximo_dia_semana(dia_semana, dias_minimos=30):
    """Devuelve la primera fecha del día de la semana pedido a partir de
    hoy + dias_minimos.

    dia_semana sigue date.weekday(): 0 = lunes ... 6 = domingo. Así las
    pruebas de integración usan siempre un día futuro, a más de 24 h y con
    el horario esperado, sin depender del día en que se ejecuten
    (docs/plan_pruebas.md, §4.3).
    """
    if not 0 <= dia_semana <= 6:
        raise ValueError(
            "dia_semana debe estar entre 0 (lunes) y 6 (domingo)"
        )
    dia = date.today() + timedelta(days=dias_minimos)
    return dia + timedelta(days=(dia_semana - dia.weekday()) % 7)


def login(client, email, password, seguir_redirecciones=False):
    """Inicia sesión con un POST a /login y devuelve la respuesta.

    Por defecto no sigue la redirección, para poder comprobar a dónde
    redirige; con seguir_redirecciones=True devuelve la página final.
    """
    return client.post(
        "/login",
        data={"email": email, "password": password},
        follow_redirects=seguir_redirecciones,
    )


def logout(client, seguir_redirecciones=False):
    """Cierra la sesión con un POST a /logout y devuelve la respuesta."""
    return client.post("/logout", follow_redirects=seguir_redirecciones)
