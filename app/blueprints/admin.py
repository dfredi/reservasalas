"""Blueprint admin: gestión de salas y de todas las reservas (RF-08 a RF-10).

Todas sus rutas exigen sesión y rol de administrador; un socio recibe 403.
Contiene la gestión de salas (RF-08) y el listado de todas las reservas
con cancelación por el administrador (RF-10).
"""

from datetime import date, datetime, time, timedelta
from functools import wraps

from flask import (
    Blueprint,
    abort,
    flash,
    redirect,
    render_template,
    render_template_string,
    request,
    url_for,
)
from flask_login import current_user, login_required
from sqlalchemy import func
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import selectinload

from app.extensions import db
from app.forms import SalaForm
from app.models import ESTADO_ACTIVA, Equipamiento, Reserva, Sala
from app.services.reserva_service import ErrorReserva, ReservaService

bp = Blueprint("admin", __name__, url_prefix="/admin")

MENSAJE_NOMBRE_REPETIDO = "Ya existe una sala con ese nombre."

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


def _cargar_opciones_equipamiento(form):
    """Rellena las casillas de equipamiento del formulario con el catálogo."""
    equipamientos = db.session.scalars(
        db.select(Equipamiento).order_by(Equipamiento.nombre)
    ).all()
    form.equipamientos.choices = [(e.id, e.nombre) for e in equipamientos]


def _nombre_repetido(nombre, sala_id=None):
    """Indica si ya hay otra sala con ese nombre (sin distinguir mayúsculas).

    sala_id es la sala que se está editando, que se excluye de la búsqueda.
    """
    consulta = db.select(Sala.id).where(
        func.lower(Sala.nombre) == nombre.lower()
    )
    if sala_id is not None:
        consulta = consulta.where(Sala.id != sala_id)
    return db.session.scalars(consulta).first() is not None


def _guardar_sala(form, sala):
    """Copia los datos del formulario en la sala y la guarda.

    Devuelve True si se ha guardado. Si el nombre está repetido, añade el
    error al campo nombre y devuelve False.
    """
    if _nombre_repetido(form.nombre.data, sala.id):
        form.nombre.errors.append(MENSAJE_NOMBRE_REPETIDO)
        return False

    sala.nombre = form.nombre.data
    sala.aforo = form.aforo.data
    sala.descripcion = form.descripcion.data or None
    ids = form.equipamientos.data or []
    sala.equipamientos = (
        db.session.scalars(
            db.select(Equipamiento).where(Equipamiento.id.in_(ids))
        ).all()
        if ids
        else []
    )

    db.session.add(sala)
    try:
        db.session.commit()
    except IntegrityError:
        # Otra petición ha creado el mismo nombre entre la comprobación y
        # el guardado: lo trata igual que un nombre repetido.
        db.session.rollback()
        form.nombre.errors.append(MENSAJE_NOMBRE_REPETIDO)
        return False
    return True


@bp.route("/salas")
@login_required
@admin_requerido
def salas():
    """Listado de todas las salas, activas e inactivas (RF-08)."""
    todas = db.session.scalars(
        db.select(Sala)
        .options(selectinload(Sala.equipamientos))
        .order_by(Sala.activa.desc(), Sala.nombre)
    ).all()
    return render_template("admin/salas.html", salas=todas)


@bp.route("/salas/nueva", methods=["GET", "POST"])
@login_required
@admin_requerido
def nueva_sala():
    """Alta de una sala con SalaForm (RF-08). La sala se crea activa."""
    form = SalaForm()
    _cargar_opciones_equipamiento(form)

    if form.validate_on_submit():
        sala = Sala(activa=True)
        if _guardar_sala(form, sala):
            flash(f"Sala «{sala.nombre}» creada correctamente.", "success")
            return redirect(url_for("admin.salas"))

    return render_template("admin/sala_form.html", form=form, sala=None)


@bp.route("/salas/<int:sala_id>/editar", methods=["GET", "POST"])
@login_required
@admin_requerido
def editar_sala(sala_id):
    """Edición de una sala existente, activa o no (RF-08)."""
    sala = db.get_or_404(Sala, sala_id)
    form = SalaForm(obj=sala)
    _cargar_opciones_equipamiento(form)

    if not form.is_submitted():
        # obj=sala carga objetos Equipamiento; las casillas necesitan ids.
        form.equipamientos.data = [e.id for e in sala.equipamientos]

    if form.validate_on_submit():
        if _guardar_sala(form, sala):
            flash(f"Sala «{sala.nombre}» actualizada correctamente.", "success")
            return redirect(url_for("admin.salas"))

    return render_template("admin/sala_form.html", form=form, sala=sala)


@bp.route("/salas/<int:sala_id>/desactivar", methods=["POST"])
@login_required
@admin_requerido
def desactivar_sala(sala_id):
    """Desactiva una sala; nunca se borra (decisión 11).

    Sus reservas futuras se mantienen y RN-08 impide crear otras nuevas.
    """
    sala = db.get_or_404(Sala, sala_id)
    if not sala.activa:
        flash(f"La sala «{sala.nombre}» ya estaba desactivada.", "info")
    else:
        sala.activa = False
        db.session.commit()
        flash(
            f"Sala «{sala.nombre}» desactivada. Sus reservas futuras se "
            "mantienen; puedes cancelarlas desde «Todas las reservas».",
            "success",
        )
    return redirect(url_for("admin.salas"))


@bp.route("/salas/<int:sala_id>/reactivar", methods=["POST"])
@login_required
@admin_requerido
def reactivar_sala(sala_id):
    """Vuelve a activar una sala desactivada (decisión 11)."""
    sala = db.get_or_404(Sala, sala_id)
    if sala.activa:
        flash(f"La sala «{sala.nombre}» ya estaba activa.", "info")
    else:
        sala.activa = True
        db.session.commit()
        flash(f"Sala «{sala.nombre}» reactivada.", "success")
    return redirect(url_for("admin.salas"))


def _leer_filtro_reservas(parametros):
    """Lee el filtro de RF-10 (decisión 21) de un diccionario de parámetros.

    - dia (AAAA-MM-DD): hoy si falta; si no es válido, avisa y usa hoy.
    - sala_id: opcional; si no es un número o la sala no existe, avisa y
      no filtra por sala.
    Devuelve la tupla (dia, sala), donde sala puede ser None.
    """
    texto_dia = parametros.get("dia", "")
    dia = date.today()
    if texto_dia:
        try:
            dia = date.fromisoformat(texto_dia)
        except ValueError:
            flash(
                "La fecha no es válida; se muestra el día de hoy.", "warning"
            )

    texto_sala = parametros.get("sala_id", "")
    sala = None
    if texto_sala:
        if texto_sala.isdigit():
            sala = db.session.get(Sala, int(texto_sala))
        if sala is None:
            flash("La sala indicada no existe; se muestran todas.", "warning")

    return dia, sala


def _url_listado_reservas(dia, sala):
    """URL del listado de reservas conservando el filtro."""
    if sala is None:
        return url_for("admin.reservas", dia=dia.isoformat())
    return url_for("admin.reservas", dia=dia.isoformat(), sala_id=sala.id)


@bp.route("/reservas")
@login_required
@admin_requerido
def reservas():
    """Todas las reservas de un día, con filtro opcional por sala (RF-10).

    El filtro llega por GET (?dia=AAAA-MM-DD&sala_id=N, decisión 21). Se
    muestran activas y canceladas, con titular, sala, horas, estado y
    quién canceló, ordenadas por hora de inicio y sala.
    """
    dia, sala = _leer_filtro_reservas(request.args)
    inicio_dia = datetime.combine(dia, time.min)
    fin_dia = inicio_dia + timedelta(days=1)

    consulta = (
        db.select(Reserva)
        .join(Reserva.sala)
        .where(Reserva.inicio < fin_dia, Reserva.fin > inicio_dia)
        .options(
            selectinload(Reserva.usuario),
            selectinload(Reserva.sala),
            selectinload(Reserva.cancelada_por),
        )
        .order_by(Reserva.inicio, Sala.nombre)
    )
    if sala is not None:
        consulta = consulta.where(Reserva.sala_id == sala.id)

    lista = db.session.scalars(consulta).all()
    salas_filtro = db.session.scalars(
        db.select(Sala).order_by(Sala.nombre)
    ).all()

    return render_template(
        "admin/reservas.html",
        reservas=lista,
        dia=dia,
        dia_anterior=dia - timedelta(days=1),
        dia_siguiente=dia + timedelta(days=1),
        sala=sala,
        salas=salas_filtro,
        ahora=datetime.now(),
        estado_activa=ESTADO_ACTIVA,
    )


@bp.route("/reservas/<int:reserva_id>/cancelar", methods=["POST"])
@login_required
@admin_requerido
def cancelar_reserva(reserva_id):
    """Cancela cualquier reserva como administrador (RF-10).

    Sin el límite de 24 h de RN-07; ReservaService solo impide cancelar
    reservas ya canceladas o terminadas (decisión 9). Vuelve al listado
    con el mismo filtro, que llega en campos ocultos del formulario.
    """
    reserva = db.get_or_404(Reserva, reserva_id)
    dia, sala = _leer_filtro_reservas(request.form)

    try:
        ReservaService().cancelar_reserva(reserva, current_user)
    except ErrorReserva as error:
        for mensaje in error.mensajes:
            flash(mensaje, "danger")
    else:
        flash("Reserva cancelada correctamente.", "success")

    return redirect(_url_listado_reservas(dia, sala))
