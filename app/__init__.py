"""Paquete principal de ReservaSalas: contiene la application factory."""

import os

from flask import Flask, redirect, url_for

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
    _registrar_blueprints(app)

    @app.route("/")
    def inicio():
        """Página de inicio: redirige al listado de salas."""
        return redirect(url_for("salas.listado"))

    return app


def _registrar_blueprints(app):
    """Registra los blueprints de la aplicación.

    Se importan aquí dentro para evitar importaciones circulares con
    app/__init__.py.
    """
    from app.blueprints import admin, auth, reservas, salas

    app.register_blueprint(auth.bp)
    app.register_blueprint(salas.bp)
    app.register_blueprint(reservas.bp)
    app.register_blueprint(admin.bp)


def _inicializar_extensiones(app):
    """Asocia las extensiones de Flask a la aplicación."""
    db.init_app(app)
    csrf.init_app(app)

    login_manager.init_app(app)
    login_manager.login_view = "auth.login"
    login_manager.login_message = "Inicia sesión para acceder a esta página."
    login_manager.login_message_category = "warning"
