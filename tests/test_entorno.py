"""Prueba del entorno de pruebas (docs/plan_pruebas.md, §4.1, T-ENT-01).

Comprueba que los tests usan una BD SQLite en memoria y nunca la BD real
instance/reservasalas.db, que los tests podrían borrar o ensuciar.
"""

import pytest

from app.config import Config, TestConfig
from app.extensions import db

URI_EN_MEMORIA = "sqlite:///:memory:"
NOMBRE_BD_REAL = "reservasalas.db"


@pytest.mark.alta
@pytest.mark.parametrize(
    "uri_esperada",
    [pytest.param(URI_EN_MEMORIA, id="T-ENT-01-testconfig-en-memoria")],
)
def test_t_ent_01_entorno_usa_bd_en_memoria(app, uri_esperada):
    """T-ENT-01: TestConfig y la app de pruebas usan SQLite en memoria.

    - TestConfig define la URI en memoria y TESTING = True.
    - La aplicación creada por la fixture app (create_app(TestConfig))
      tiene esa URI y TESTING activado, y su URI no apunta a la BD real.
    - El motor de SQLAlchemy de la aplicación usa la BD en memoria.
    """
    assert TestConfig.SQLALCHEMY_DATABASE_URI == uri_esperada
    assert TestConfig.TESTING is True

    uri_app = app.config["SQLALCHEMY_DATABASE_URI"]
    assert uri_app == uri_esperada
    assert app.config["TESTING"] is True
    assert NOMBRE_BD_REAL not in uri_app
    assert uri_app != Config.SQLALCHEMY_DATABASE_URI

    assert db.engine.url.database == ":memory:"
