"""Extensiones de Flask compartidas por toda la aplicación.

Se crean aquí sin asociarlas a ninguna aplicación y se inicializan en
create_app() con init_app(). Así los modelos y blueprints pueden importar
db o login_manager sin provocar importaciones circulares con app/__init__.py.
"""

from flask_login import LoginManager
from flask_sqlalchemy import SQLAlchemy
from flask_wtf import CSRFProtect

db = SQLAlchemy()
login_manager = LoginManager()
csrf = CSRFProtect()
