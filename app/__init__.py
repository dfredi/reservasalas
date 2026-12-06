"""Paquete principal de ReservaSalas: contiene la application factory."""

import os

from flask import Flask

from app.config import RUTA_BD, Config
from app.extensions import csrf, db, login_manager


def create_app(config_class=Config):
    """Crea y configura una instancia de la aplicación Flask.

    Args:
        config_class: clase de configuración que se carga en la aplicación
            (Config por defecto; TestConfig en los tests).

    Returns:
        La aplicación Flask lista para usarse.
    """
    # instance/ en la raíz del proyecto, la misma carpeta que usa la URI de
    # la base de datos definida en config.py.
    app = Flask(__name__, instance_path=str(RUTA_BD.parent))
    app.config.from_object(config_class)

    # SQLite no crea carpetas: aseguramos que instance/ existe antes de
    # usar la base de datos.
    os.makedirs(app.instance_path, exist_ok=True)

    _inicializar_extensiones(app)

    # Ruta temporal: se sustituirá cuando existan los blueprints.
    @app.route("/")
    def inicio():
        """Comprueba que el esqueleto de la aplicación funciona."""
        return "ReservaSalas: esqueleto funcionando"

    return app


def _inicializar_extensiones(app):
    """Asocia las extensiones de Flask a la aplicación."""
    db.init_app(app)
    csrf.init_app(app)

    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Inicia sesión para acceder a esta página."
    login_manager.login_message_category = "warning"
