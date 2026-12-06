"""Blueprint salas: listado, filtro y ocupación de salas (RF-02, RF-03).

De momento solo contiene la ruta provisional que enlaza base.html.
"""

from flask import Blueprint, render_template_string
from flask_login import login_required

bp = Blueprint("salas", __name__, url_prefix="/salas")

# Plantilla provisional mientras no exista la pantalla definitiva.
PLANTILLA_EN_CONSTRUCCION = """
{% extends "base.html" %}
{% block title %}{{ titulo }} · ReservaSalas{% endblock %}
{% block content %}
<h1 class="h3">{{ titulo }}</h1>
<p class="text-muted">En construcción</p>
{% endblock %}
"""


@bp.route("/")
@login_required
def listado():
    """Listado de salas (provisional)."""
    return render_template_string(PLANTILLA_EN_CONSTRUCCION, titulo="Salas")
