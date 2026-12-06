"""Blueprint auth: inicio y cierre de sesión (RF-01)."""

from urllib.parse import urlsplit

from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required, login_user, logout_user
from sqlalchemy import func

from app.extensions import db
from app.forms import LoginForm
from app.models import Usuario

bp = Blueprint("auth", __name__)


def _es_ruta_interna(destino):
    """Indica si destino es una ruta relativa de esta misma aplicación.

    Evita las redirecciones abiertas: rechaza URLs con esquema o dominio
    ("https://otro.com", "//otro.com") y las que usan barras invertidas,
    que algunos navegadores interpretan como "//".
    """
    if not destino or not destino.startswith("/") or destino.startswith("//"):
        return False
    if "\\" in destino:
        return False
    partes = urlsplit(destino)
    return not partes.scheme and not partes.netloc


@bp.route("/login", methods=["GET", "POST"])
def login():
    """Muestra el formulario de acceso y autentica al usuario."""
    if current_user.is_authenticated:
        return redirect(url_for("salas.listado"))

    form = LoginForm()
    if form.validate_on_submit():
        # El formulario ya pasa el email a minúsculas; se compara también
        # en minúsculas el valor guardado para no distinguir mayúsculas.
        usuario = db.session.execute(
            db.select(Usuario).where(func.lower(Usuario.email) == form.email.data)
        ).scalar_one_or_none()

        if usuario is None or not usuario.comprobar_password(form.password.data):
            flash("Email o contraseña incorrectos", "danger")
        elif not usuario.activo:
            flash("Cuenta desactivada", "danger")
        else:
            login_user(usuario)
            destino = request.args.get("next")
            if _es_ruta_interna(destino):
                return redirect(destino)
            return redirect(url_for("salas.listado"))

    return render_template("auth/login.html", form=form)


@bp.route("/logout", methods=["POST"])
@login_required
def logout():
    """Cierra la sesión del usuario actual.

    Solo admite POST; el token CSRF lo comprueba CSRFProtect. Así otra web
    no puede cerrar la sesión con un simple enlace o imagen.
    """
    logout_user()
    flash("Sesión cerrada", "info")
    return redirect(url_for("auth.login"))
