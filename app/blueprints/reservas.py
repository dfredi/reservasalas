"""Blueprint reservas: alta, modificación, cancelación y consulta de las
reservas del usuario (RF-04 a RF-07).

De momento solo contiene la ruta provisional que enlaza base.html.
"""

from flask import Blueprint, render_template_string
from flask_login import login_required

bp = Blueprint("reservas", __name__, url_prefix="/reservas")

# Plantilla provisional mientras no exista la pantalla definitiva.
PLANTILLA_EN_CONSTRUCCION = """
{% extends "base.html" %}
{% block title %}{{ titulo }} · ReservaSalas{% endblock %}
{% block content %}
<h1 class="h3">{{ titulo }}</h1>
<p class="text-muted">En construcción</p>
{% endblock %}
"""


@bp.route("/mis-reservas")
@login_required
def mis_reservas():
    """Reservas del usuario actual (provisional)."""
    return render_template_string(
        PLANTILLA_EN_CONSTRUCCION, titulo="Mis reservas"
    )
