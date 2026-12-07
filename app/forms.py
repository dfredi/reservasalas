"""Formularios Flask-WTF de ReservaSalas.

Los formularios solo validan el formato de los datos (obligatorios, longitudes
y rangos de docs/diseno.md, §11, decisión 17). Las reglas de negocio
(RN-01..RN-08) las comprueba ReservaService.

Las opciones de equipamiento no se cargan aquí: la vista debe rellenar
``form.equipamientos.choices`` con pares ``(id, nombre)`` antes de validar
o mostrar el formulario.
"""

from datetime import time

from flask_wtf import FlaskForm
from wtforms import (
    DateField,
    IntegerField,
    PasswordField,
    SelectField,
    SelectMultipleField,
    StringField,
    SubmitField,
    TextAreaField,
)
from wtforms.meta import DefaultMeta
from wtforms.validators import (
    DataRequired,
    InputRequired,
    Length,
    NumberRange,
    Optional,
    Regexp,
)
from wtforms.widgets import CheckboxInput, ListWidget

# Formato básico de email: algo@algo.algo, sin espacios. No se usa el
# validador Email() porque requiere el paquete email-validator.
PATRON_EMAIL = r"^[^@\s]+@[^@\s]+\.[^@\s]+$"


def _limpiar(valor):
    """Quita los espacios del principio y del final de un texto."""
    return valor.strip() if isinstance(valor, str) else valor


def _limpiar_email(valor):
    """Quita espacios y pasa el email a minúsculas."""
    return valor.strip().lower() if isinstance(valor, str) else valor


def _a_hora(valor):
    """Convierte "HH:MM" (o "HH:MM:SS") en un objeto time.

    Si ya recibe un time, lo devuelve sin cambios.
    """
    if isinstance(valor, time):
        return valor
    return time.fromisoformat(valor)


def _opciones_hora():
    """Devuelve las horas de 08:00 a 20:00 en pasos de 30 min (decisión 5)."""
    opciones = []
    for hora in range(8, 21):
        for minuto in (0, 30):
            if hora == 20 and minuto == 30:
                break
            valor = time(hora, minuto)
            opciones.append((valor, valor.strftime("%H:%M")))
    return opciones


class FormularioBase(FlaskForm):
    """Formulario base con los mensajes internos de WTForms en español.

    Flask-WTF solo traduce los mensajes si está instalado Flask-Babel. Para
    no añadir dependencias, se usan las traducciones que ya incluye WTForms
    (por ejemplo, "No es un valor entero válido").
    """

    class Meta:
        locales = ["es"]

        def get_translations(self, form):
            """Usa las traducciones propias de WTForms."""
            return DefaultMeta.get_translations(self, form)


class CasillasMultiplesField(SelectMultipleField):
    """Selección múltiple que se muestra como una lista de casillas."""

    widget = ListWidget(prefix_label=False)
    option_widget = CheckboxInput()


class LoginForm(FormularioBase):
    """Inicio de sesión con email y contraseña (RF-01)."""

    email = StringField(
        "Email",
        filters=[_limpiar_email],
        validators=[
            DataRequired(message="El email es obligatorio."),
            Length(max=120, message="El email no puede superar 120 caracteres."),
            Regexp(PATRON_EMAIL, message="El email no tiene un formato válido."),
        ],
    )
    password = PasswordField(
        "Contraseña",
        validators=[DataRequired(message="La contraseña es obligatoria.")],
    )
    enviar = SubmitField("Iniciar sesión")


class FiltroSalasForm(FormularioBase):
    """Filtro del listado de salas (RF-02). Se envía por GET, sin CSRF.

    Como se envía por GET, la vista debe crearlo con
    ``FiltroSalasForm(formdata=request.args)``.
    """

    class Meta:
        csrf = False

    aforo_minimo = IntegerField(
        "Aforo mínimo",
        validators=[
            Optional(),
            NumberRange(
                min=1, max=50, message="El aforo mínimo debe estar entre 1 y 50."
            ),
        ],
    )
    equipamientos = CasillasMultiplesField("Equipamiento", coerce=int)
    enviar = SubmitField("Filtrar")


class ReservaForm(FormularioBase):
    """Alta o modificación de una reserva (RF-04, RF-11).

    Solo valida el formato. Las reglas RN (horario, duración, solapes,
    aforo...) las comprueba ReservaService.
    """

    fecha = DateField(
        "Fecha",
        format="%Y-%m-%d",
        validators=[DataRequired(message="La fecha es obligatoria.")],
    )
    hora_inicio = SelectField(
        "Hora de inicio",
        choices=_opciones_hora(),
        coerce=_a_hora,
        validators=[InputRequired(message="La hora de inicio es obligatoria.")],
    )
    hora_fin = SelectField(
        "Hora de fin",
        choices=_opciones_hora(),
        coerce=_a_hora,
        validators=[InputRequired(message="La hora de fin es obligatoria.")],
    )
    asistentes = IntegerField(
        "Asistentes",
        validators=[
            InputRequired(message="El número de asistentes es obligatorio."),
            NumberRange(min=1, message="Debe haber al menos 1 asistente."),
        ],
    )
    motivo = StringField(
        "Motivo",
        filters=[_limpiar],
        validators=[
            DataRequired(message="El motivo es obligatorio."),
            Length(
                min=3,
                max=200,
                message="El motivo debe tener entre 3 y 200 caracteres.",
            ),
        ],
    )
    enviar = SubmitField("Guardar reserva")


class SalaForm(FormularioBase):
    """Alta o edición de una sala por el administrador (RF-08).

    La unicidad del nombre no se comprueba aquí: requiere consultar la BD.
    """

    nombre = StringField(
        "Nombre",
        filters=[_limpiar],
        validators=[
            DataRequired(message="El nombre es obligatorio."),
            Length(
                min=2,
                max=60,
                message="El nombre debe tener entre 2 y 60 caracteres.",
            ),
        ],
    )
    aforo = IntegerField(
        "Aforo",
        validators=[
            InputRequired(message="El aforo es obligatorio."),
            NumberRange(min=1, max=50, message="El aforo debe estar entre 1 y 50."),
        ],
    )
    descripcion = TextAreaField(
        "Descripción",
        filters=[_limpiar],
        validators=[
            Optional(),
            Length(
                max=500,
                message="La descripción no puede superar 500 caracteres.",
            ),
        ],
    )
    equipamientos = CasillasMultiplesField("Equipamiento", coerce=int)
    enviar = SubmitField("Guardar sala")
