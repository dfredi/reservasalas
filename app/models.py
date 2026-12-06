"""Modelos de datos de ReservaSalas.

Reflejan el diagrama entidad-relación de docs/diagramas.md (§2). Los modelos
solo describen datos y relaciones: las reglas de negocio (RN-01..RN-08) se
validan en ReservaService, no aquí.

Las fechas y horas se guardan naive, en la hora local del equipo
(docs/diseno.md, §11, decisión 1).
"""

from datetime import datetime

from flask_login import UserMixin
from werkzeug.security import check_password_hash, generate_password_hash

from app.extensions import db, login_manager

# Valores fijos de los campos de texto con dominio cerrado.
ROL_SOCIO = "socio"
ROL_ADMIN = "admin"
ESTADO_ACTIVA = "activa"
ESTADO_CANCELADA = "cancelada"


# Tabla de asociación N:M entre Sala y Equipamiento. La clave primaria
# compuesta impide que una sala tenga dos veces el mismo equipamiento.
sala_equipamiento = db.Table(
    "sala_equipamiento",
    db.Column(
        "sala_id", db.Integer, db.ForeignKey("sala.id"), primary_key=True
    ),
    db.Column(
        "equipamiento_id",
        db.Integer,
        db.ForeignKey("equipamiento.id"),
        primary_key=True,
    ),
)


class Usuario(UserMixin, db.Model):
    """Persona registrada en el sistema: socio o administrador."""

    __tablename__ = "usuario"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(80), nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    rol = db.Column(db.String(10), nullable=False, default=ROL_SOCIO)
    activo = db.Column(db.Boolean, nullable=False, default=True)

    reservas = db.relationship(
        "Reserva",
        back_populates="usuario",
        foreign_keys="Reserva.usuario_id",
    )
    reservas_canceladas = db.relationship(
        "Reserva",
        back_populates="cancelada_por",
        foreign_keys="Reserva.cancelada_por_id",
    )

    def establecer_password(self, password):
        """Guarda el hash de la contraseña recibida, nunca la contraseña."""
        self.password_hash = generate_password_hash(password)

    def comprobar_password(self, password):
        """Devuelve True si la contraseña coincide con el hash guardado."""
        return check_password_hash(self.password_hash, password)

    @property
    def es_admin(self):
        """Indica si el usuario tiene el rol de administrador."""
        return self.rol == ROL_ADMIN

    @property
    def is_active(self):
        """Flask-Login: un usuario desactivado no puede iniciar sesión
        (decisión 15)."""
        return self.activo

    def __repr__(self):
        return f"<Usuario {self.email}>"


class Sala(db.Model):
    """Sala del coworking que se puede reservar."""

    __tablename__ = "sala"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(60), unique=True, nullable=False)
    aforo = db.Column(db.Integer, nullable=False)
    descripcion = db.Column(db.String(500), nullable=True)
    activa = db.Column(db.Boolean, nullable=False, default=True)

    reservas = db.relationship("Reserva", back_populates="sala")
    equipamientos = db.relationship(
        "Equipamiento",
        secondary=sala_equipamiento,
        back_populates="salas",
    )

    def __repr__(self):
        return f"<Sala {self.nombre}>"


class Equipamiento(db.Model):
    """Elemento de equipamiento que puede tener una sala (proyector...)."""

    __tablename__ = "equipamiento"

    id = db.Column(db.Integer, primary_key=True)
    nombre = db.Column(db.String(50), unique=True, nullable=False)

    salas = db.relationship(
        "Sala",
        secondary=sala_equipamiento,
        back_populates="equipamientos",
    )

    def __repr__(self):
        return f"<Equipamiento {self.nombre}>"


class Reserva(db.Model):
    """Reserva de una sala por un usuario en un intervalo [inicio, fin)."""

    __tablename__ = "reserva"

    id = db.Column(db.Integer, primary_key=True)
    usuario_id = db.Column(
        db.Integer, db.ForeignKey("usuario.id"), nullable=False
    )
    sala_id = db.Column(db.Integer, db.ForeignKey("sala.id"), nullable=False)
    inicio = db.Column(db.DateTime, nullable=False)
    fin = db.Column(db.DateTime, nullable=False)
    asistentes = db.Column(db.Integer, nullable=False)
    motivo = db.Column(db.String(200), nullable=False)
    estado = db.Column(db.String(10), nullable=False, default=ESTADO_ACTIVA)
    creada_en = db.Column(db.DateTime, nullable=False, default=datetime.now)
    cancelada_en = db.Column(db.DateTime, nullable=True)
    cancelada_por_id = db.Column(
        db.Integer, db.ForeignKey("usuario.id"), nullable=True
    )

    usuario = db.relationship(
        "Usuario",
        back_populates="reservas",
        foreign_keys=[usuario_id],
    )
    cancelada_por = db.relationship(
        "Usuario",
        back_populates="reservas_canceladas",
        foreign_keys=[cancelada_por_id],
    )
    sala = db.relationship("Sala", back_populates="reservas")

    def __repr__(self):
        return f"<Reserva {self.id} sala={self.sala_id} {self.inicio}>"


class HorarioApertura(db.Model):
    """Horario de apertura de un día de la semana.

    dia_semana sigue el criterio de date.weekday(): 0 = lunes ... 6 = domingo.
    Si cerrado es True, ese día no se puede reservar.
    """

    __tablename__ = "horario_apertura"

    id = db.Column(db.Integer, primary_key=True)
    dia_semana = db.Column(db.Integer, unique=True, nullable=False)
    hora_apertura = db.Column(db.Time, nullable=True)
    hora_cierre = db.Column(db.Time, nullable=True)
    cerrado = db.Column(db.Boolean, nullable=False, default=False)

    def __repr__(self):
        return f"<HorarioApertura dia={self.dia_semana}>"


@login_manager.user_loader
def cargar_usuario(user_id):
    """Flask-Login: recupera el usuario de la sesión a partir de su id.

    Devuelve None si el usuario no existe o está desactivado, de modo que
    una cuenta desactivada pierde también la sesión que ya tenía abierta
    (decisión 15).
    """
    usuario = db.session.get(Usuario, int(user_id))
    if usuario is None or not usuario.activo:
        return None
    return usuario
