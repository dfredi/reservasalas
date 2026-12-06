"""Configuración de la aplicación ReservaSalas.

Define la configuración general (Config) y la configuración para los
tests automáticos (TestConfig).
"""

import os
from pathlib import Path

# Carpeta raíz del proyecto (la que contiene app/), calculada a partir de
# la ubicación de este archivo para que la ruta funcione desde cualquier
# directorio de trabajo.
DIRECTORIO_BASE = Path(__file__).resolve().parent.parent

# Ruta absoluta del fichero SQLite dentro de la carpeta instance/.
RUTA_BD = DIRECTORIO_BASE / "instance" / "reservasalas.db"


class Config:
    """Configuración general de la aplicación."""

    # Clave para firmar la sesión y los tokens CSRF. En producción debe
    # definirse en la variable de entorno SECRET_KEY.
    # AVISO: el valor por defecto es SOLO PARA DESARROLLO; no usarlo en
    # producción.
    SECRET_KEY = os.environ.get("SECRET_KEY", "clave-solo-para-desarrollo")

    # Base de datos SQLite local en instance/reservasalas.db.
    SQLALCHEMY_DATABASE_URI = f"sqlite:///{RUTA_BD.as_posix()}"

    # Desactiva el sistema de seguimiento de cambios de Flask-SQLAlchemy,
    # que no se necesita y consume memoria.
    SQLALCHEMY_TRACK_MODIFICATIONS = False


class TestConfig(Config):
    """Configuración para los tests automáticos (Actividad 2).

    Usa una base de datos SQLite en memoria, que se crea vacía en cada
    ejecución, y desactiva CSRF para poder enviar formularios desde los
    tests sin token.
    """

    TESTING = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    WTF_CSRF_ENABLED = False
