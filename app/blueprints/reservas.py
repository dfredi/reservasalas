"""Blueprint reservas: alta, modificación, cancelación y consulta de las
reservas del usuario (RF-04 a RF-07).

De momento contiene el alta (RF-04), la cancelación (RF-07) y "Mis
reservas" (RF-06).
"""

from datetime import datetime

from flask import Blueprint, abort, flash, redirect, render_template, url_for
from flask_login import current_user, login_required
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.forms import ReservaForm
from app.models import ESTADO_ACTIVA, ESTADO_CANCELADA, Reserva, Sala
from app.services.reserva_service import ErrorReserva, ReservaService

bp = Blueprint("reservas", __name__, url_prefix="/reservas")


@bp.route("/nueva/<int:sala_id>", methods=["GET", "POST"])
@login_required
def nueva(sala_id):
    """Alta de una reserva en la sala indicada (RF-04).

    El formulario solo valida el formato. Al enviarlo, se combinan la fecha
    y las horas en datetime naive y ReservaService aplica las reglas RN.
    Si alguna falla, se muestran todos sus mensajes en una alerta y el
    formulario conserva lo escrito; si va bien, se redirige a "Mis reservas".
    """
    sala = db.get_or_404(Sala, sala_id)
    form = ReservaForm()
    errores = []

    if form.validate_on_submit():
        inicio = datetime.combine(form.fecha.data, form.hora_inicio.data)
        fin = datetime.combine(form.fecha.data, form.hora_fin.data)
        try:
            ReservaService().crear_reserva(
                usuario=current_user,
                sala=sala,
                inicio=inicio,
                fin=fin,
                asistentes=form.asistentes.data,
                motivo=form.motivo.data,
            )
        except ErrorReserva as error:
            errores = error.mensajes
        else:
            flash("Reserva creada correctamente.", "success")
            return redirect(url_for("reservas.mis_reservas"))

    return render_template(
        "reservas/nueva.html", form=form, sala=sala, errores=errores
    )


@bp.route("/mis-reservas")
@login_required
def mis_reservas():
    """Reservas del usuario actual en tres secciones (RF-06, decisión 20).

    - Próximas: activas cuyo fin es futuro (incluye las que están en curso),
      de la más cercana a la más lejana.
    - Pasadas: activas que ya han terminado, de la más reciente a la más
      antigua.
    - Canceladas: de la más reciente a la más antigua.
    """
    reservas = db.session.scalars(
        db.select(Reserva)
        .where(Reserva.usuario_id == current_user.id)
        .options(selectinload(Reserva.sala))
        .order_by(Reserva.inicio)
    ).all()

    ahora = datetime.now()
    proximas = [
        r for r in reservas if r.estado == ESTADO_ACTIVA and r.fin > ahora
    ]
    pasadas = [
        r for r in reservas if r.estado == ESTADO_ACTIVA and r.fin <= ahora
    ]
    canceladas = [r for r in reservas if r.estado == ESTADO_CANCELADA]

    return render_template(
        "reservas/mis_reservas.html",
        proximas=proximas,
        pasadas=list(reversed(pasadas)),
        canceladas=list(reversed(canceladas)),
        ahora=ahora,
    )


@bp.route("/<int:reserva_id>/cancelar", methods=["POST"])
@login_required
def cancelar(reserva_id):
    """Cancela una reserva (RF-07) y vuelve a "Mis reservas".

    Solo admite POST; el token CSRF lo comprueba CSRFProtect. Si un socio
    intenta cancelar una reserva ajena se devuelve 404, para no revelar que
    existe. Las reglas (RN-07, reserva ya cancelada...) las aplica
    ReservaService y sus mensajes se muestran como flash.
    """
    reserva = db.get_or_404(Reserva, reserva_id)
    if not current_user.es_admin and reserva.usuario_id != current_user.id:
        abort(404)

    try:
        ReservaService().cancelar_reserva(reserva, current_user)
    except ErrorReserva as error:
        for mensaje in error.mensajes:
            flash(mensaje, "danger")
    else:
        flash("Reserva cancelada correctamente.", "success")

    return redirect(url_for("reservas.mis_reservas"))
