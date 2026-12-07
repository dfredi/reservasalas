"""Fixtures de las pruebas de interfaz (E2E) con Playwright (Actividad 2).

Siguen docs/plan_pruebas.md, §4.5 y §4.6:

- La aplicación usa ConfigE2E, una subclase de TestConfig definida aquí: BD
  SQLite en un fichero de la carpeta temporal de pytest (el servidor y el
  test se ejecutan en hilos distintos, y una BD en memoria no se comparte
  entre ellos) y CSRF activado, para probar el flujo real. No se toca
  app/config.py.
- El servidor se arranca en un hilo con werkzeug.serving.make_server en
  127.0.0.1 y con el puerto 0, para que el sistema asigne uno libre.
- Las peticiones a cdn.jsdelivr.net se bloquean para no depender de
  Internet, y la ventana tiene tamaño de escritorio para que el menú no
  aparezca plegado.
- Los tests de esta carpeta se marcan automáticamente con
  pytest.mark.e2e, que pytest.ini excluye de la ejecución normal.

Los datos base salen de las fixtures de tests/conftest.py (horario, socio,
admin, sala y sala_pequena). No se usa seed.py.
"""

import re
import threading
from pathlib import Path

import pytest
from werkzeug.serving import make_server

from app import create_app
from app.config import TestConfig
from app.extensions import db

# Carpeta de este archivo: los tests que estén dentro se marcan como e2e.
CARPETA_E2E = Path(__file__).resolve().parent

# Peticiones al CDN de Bootstrap que se bloquean (§4.5, decisión del alumno).
PATRON_CDN = re.compile(r"^https?://cdn\.jsdelivr\.net/")

# Tamaño de ventana de escritorio. Bootstrap pliega el menú por debajo de
# 992 px de ancho (punto de corte lg), así que se usa uno mayor.
VENTANA_ESCRITORIO = {"width": 1280, "height": 800}

# Tiempo máximo, en segundos, que se espera a que termine el hilo del
# servidor al pararlo.
ESPERA_PARADA_SERVIDOR = 5


# ----------------------------------------------------------------------
# Marcador automático
# ----------------------------------------------------------------------


@pytest.hookimpl(tryfirst=True)
def pytest_collection_modifyitems(config, items):
    """Añade pytest.mark.e2e a los tests de la carpeta tests/e2e/.

    Este hook se llama con todos los tests recogidos, no solo con los de
    esta carpeta, por eso se filtra por ruta. Se ejecuta antes que el
    filtro -m de pytest (tryfirst), para que -m "not e2e" y -m e2e ya vean
    el marcador.
    """
    for item in items:
        if Path(item.path).resolve().is_relative_to(CARPETA_E2E):
            item.add_marker(pytest.mark.e2e)


# ----------------------------------------------------------------------
# Configuración y aplicación
# ----------------------------------------------------------------------


class ConfigE2E(TestConfig):
    """Configuración de las pruebas de interfaz.

    Hereda de TestConfig y cambia dos cosas:

    - SQLALCHEMY_DATABASE_URI: la fixture app la fija en cada test con un
      fichero de tmp_path. Aquí vale None para que, si alguien usa esta
      clase sin pasar por la fixture, Flask-SQLAlchemy dé error en lugar
      de usar otra BD sin avisar.
    - WTF_CSRF_ENABLED: se vuelve a activar para probar el flujo real.
    """

    SQLALCHEMY_DATABASE_URI = None
    WTF_CSRF_ENABLED = True


@pytest.fixture
def app(tmp_path, monkeypatch):
    """Aplicación E2E con una BD SQLite en un fichero temporal.

    Sustituye, solo en esta carpeta, a la fixture app de tests/conftest.py.
    Así las fixtures de datos de ese archivo (horario, socio, admin, sala,
    sala_pequena...) guardan sus datos en esta BD, que es la que verá el
    servidor.

    Fija la URI de ConfigE2E con monkeypatch (se restaura al terminar),
    crea la aplicación, abre un contexto de aplicación y crea las tablas.
    Al terminar, cierra la sesión, borra las tablas y libera las
    conexiones, para que el fichero quede libre (en Windows no se puede
    borrar un fichero abierto).
    """
    ruta_bd = tmp_path / "reservasalas_e2e.db"
    monkeypatch.setattr(
        ConfigE2E, "SQLALCHEMY_DATABASE_URI", f"sqlite:///{ruta_bd.as_posix()}"
    )
    aplicacion = create_app(ConfigE2E)

    with aplicacion.app_context():
        db.create_all()
        yield aplicacion
        db.session.remove()
        db.drop_all()
        db.engine.dispose()


# ----------------------------------------------------------------------
# Servidor local
# ----------------------------------------------------------------------


@pytest.fixture
def url_base(app, horario, socio, admin, sala, sala_pequena):
    """Arranca la aplicación en un servidor local y devuelve su URL base.

    Antes de arrancar se cargan los datos base que necesitan E2E-01 a
    E2E-03: horario de RN-02, la socia Ana López, el administrador, la
    sala de aforo 6 y la de aforo 2 (fixtures de tests/conftest.py).

    El servidor escucha en 127.0.0.1 con el puerto 0 (el sistema asigna
    uno libre) y atiende las peticiones en un hilo aparte. make_server ya
    deja el puerto abierto al crearse, así que el navegador puede
    conectarse en cuanto se devuelve la URL. Al terminar el test se para
    el servidor y se cierra el puerto; después, la fixture app libera la BD.

    Devuelve una URL del tipo "http://127.0.0.1:54321", sin barra final.
    """
    servidor = make_server("127.0.0.1", 0, app)
    hilo = threading.Thread(
        target=servidor.serve_forever, name="servidor-e2e", daemon=True
    )
    hilo.start()

    yield f"http://127.0.0.1:{servidor.server_port}"

    servidor.shutdown()
    servidor.server_close()
    hilo.join(timeout=ESPERA_PARADA_SERVIDOR)


# ----------------------------------------------------------------------
# Navegador
# ----------------------------------------------------------------------


@pytest.fixture
def pagina(page):
    """Página de Playwright preparada para las pruebas E2E.

    Parte de la fixture page de pytest-playwright y:

    - Bloquea las peticiones a cdn.jsdelivr.net (Bootstrap), para que los
      tests no dependan de Internet. Las páginas se ven sin estilos, lo
      cual es esperado (§4.5).
    - Fija un tamaño de ventana de escritorio, para que el menú no
      aparezca plegado.
    """
    page.route(PATRON_CDN, lambda ruta: ruta.abort())
    page.set_viewport_size(VENTANA_ESCRITORIO)
    return page
