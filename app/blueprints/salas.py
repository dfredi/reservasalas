"""Blueprint salas: listado, filtro y ocupación de salas (RF-02, RF-03)."""

from datetime import date, datetime, timedelta

from flask import Blueprint, abort, flash, render_template, request
from flask_login import current_user, login_required
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.forms import FiltroSalasForm
from app.models import Equipamiento, HorarioApertura, Sala
from app.services.reserva_service import ReservaService

bp = Blueprint("salas", __name__, url_prefix="/salas")

# Duración de cada franja de la rejilla de ocupación (decisión 19).
DURACION_FRANJA = timedelta(minutes=30)
NOMBRES_DIAS = (
    "lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"
)


@bp.route("/")
@login_required
def listado():
    """Lista las salas activas y aplica el filtro de RF-02.

    El filtro se envía por GET. El aforo mínimo es opcional y, si se marcan
    equipamientos, la sala debe tenerlos todos (lógica Y, decisión 18).
    Si el filtro no es válido, se muestran los errores y todas las salas
    activas sin filtrar.
    """
    form = FiltroSalasForm(formdata=request.args)
    equipamientos = db.session.scalars(
        db.select(Equipamiento).order_by(Equipamiento.nombre)
    ).all()
    form.equipamientos.choices = [(e.id, e.nombre) for e in equipamientos]

    consulta = (
        db.select(Sala)
        .where(Sala.activa.is_(True))
        .options(selectinload(Sala.equipamientos))
        .order_by(Sala.nombre)
    )

    if form.validate():
        if form.aforo_minimo.data is not None:
            consulta = consulta.where(Sala.aforo >= form.aforo_minimo.data)
        # Lógica Y: una condición por cada equipamiento marcado.
        for equipamiento_id in form.equipamientos.data or []:
            consulta = consulta.where(
                Sala.equipamientos.any(Equipamiento.id == equipamiento_id)
            )

    salas = db.session.scalars(consulta).all()
    return render_template("salas/listado.html", form=form, salas=salas)


def _leer_dia(texto):
    """Convierte el parámetro ?dia=AAAA-MM-DD en un date.

    Si no se indica, devuelve hoy. Si el formato no es válido, avisa con un
    mensaje flash y devuelve hoy.
    """
    if not texto:
        return date.today()
    try:
        return date.fromisoformat(texto)
    except ValueError:
        flash("La fecha no es válida; se muestra el día de hoy.", "warning")
        return date.today()


def _texto_franja(reserva):
    """Texto que ve el usuario actual en una franja ocupada (decisión 19).

    - Admin: titular y motivo de la reserva.
    - Socio: "Tu reserva" si es suya; si es ajena, solo "Ocupado".
    """
    if current_user.es_admin:
        return f"{reserva.usuario.nombre} · {reserva.motivo}"
    if reserva.usuario_id == current_user.id:
        return "Tu reserva"
    return "Ocupado"


def _construir_franjas(dia, horario, reservas):
    """Devuelve las franjas de 30 min del horario del día con su estado.

    Cada franja es un diccionario con inicio, fin, ocupada, propia y texto.
    Una franja [inicio, fin) está ocupada si alguna reserva la solapa. Solo
    se pasa al template el texto ya filtrado por privacidad, nunca la
    reserva completa.
    """
    franjas = []
    inicio = datetime.combine(dia, horario.hora_apertura)
    cierre = datetime.combine(dia, horario.hora_cierre)
    while inicio + DURACION_FRANJA <= cierre:
        fin = inicio + DURACION_FRANJA
        reserva = next(
            (r for r in reservas if r.inicio < fin and r.fin > inicio), None
        )
        franjas.append(
            {
                "inicio": inicio,
                "fin": fin,
                "ocupada": reserva is not None,
                "propia": (
                    reserva is not None
                    and reserva.usuario_id == current_user.id
                ),
                "texto": _texto_franja(reserva) if reserva else "Libre",
            }
        )
        inicio = fin
    return franjas


@bp.route("/<int:sala_id>")
@login_required
def detalle(sala_id):
    """Detalle de una sala y su ocupación en un día (RF-03).

    El día llega en ?dia=AAAA-MM-DD (hoy por defecto). Si ese día está
    cerrado o no tiene horario, la plantilla muestra "Cerrado". Una sala
    desactivada devuelve 404 a los socios; el admin sí puede verla.
    """
    sala = db.get_or_404(Sala, sala_id)
    if not sala.activa and not current_user.es_admin:
        abort(404)

    dia = _leer_dia(request.args.get("dia"))
    horario = db.session.scalars(
        db.select(HorarioApertura).where(
            HorarioApertura.dia_semana == dia.weekday()
        )
    ).first()
    cerrado = (
        horario is None
        or horario.cerrado
        or horario.hora_apertura is None
        or horario.hora_cierre is None
    )

    franjas = []
    if not cerrado:
        reservas = ReservaService().consultar_ocupacion(sala, dia)
        franjas = _construir_franjas(dia, horario, reservas)

    return render_template(
        "salas/detalle.html",
        sala=sala,
        dia=dia,
        nombre_dia=NOMBRES_DIAS[dia.weekday()],
        horario=horario,
        cerrado=cerrado,
        franjas=franjas,
    )
