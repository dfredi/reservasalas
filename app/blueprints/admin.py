"""Blueprint admin: gestión de salas y de todas las reservas (RF-08 a RF-10).

Todas sus rutas exigen sesión y rol de administrador; un socio recibe 403.
De momento solo contiene las rutas provisionales que enlaza base.html.
"""

from functools import wraps

from flask import Blueprint, abort, render_template_string
from flask_login import current_user, login_required

bp = Blueprint("admin", __name__, url_prefix="/admin")

# Plantilla provisional mientras no existan las pantallas definitivas.
PLANTILLA_EN_CONSTRUCCION = """
{% extends "base.html" %}
{% block title %}{{ titulo }} · ReservaSalas{% endblock %}
{% block content %}
<h1 class="h3">{{ titulo }}</h1>
<p class="text-muted">En construcción</p>
{% endblock %}
"""


def admin_requerido(vista):
    """Decorador: devuelve 403 si el usuario no es administrador.

    Debe ir debajo de @login_required, que ya garantiza que hay sesión.
    """

    @wraps(vista)
    def envoltura(*args, **kwargs):
        if not current_user.es_admin:
            abort(403)
        return vista(*args, **kwargs)

    return envoltura


@bp.route("/salas")
@login_required
@admin_requerido
def salas():
    """Gestión de salas (provisional)."""
    return render_template_string(
        PLANTILLA_EN_CONSTRUCCION, titulo="Gestionar salas"
    )


@bp.route("/reservas")
@login_required
@admin_requerido
def reservas():
    """Listado de todas las reservas (provisional)."""
    return render_template_string(
        PLANTILLA_EN_CONSTRUCCION, titulo="Todas las reservas"
    )
