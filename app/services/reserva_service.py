"""Servicio de reservas: reglas de negocio RN-01 a RN-08.

ReservaService no depende de Flask: no usa request ni current_user. Recibe
objetos del modelo y datetime, de modo que se puede probar de forma aislada
(Actividad 2). Las consultas a la base de datos se hacen con db.session, por
lo que solo necesita un contexto de aplicación (p. ej. SQLite en memoria en
los tests).

Contiene las validaciones RN-01 a RN-08 (docs/diseno.md, §5.1 y §11) y los
métodos públicos crear_reserva, cancelar_reserva y consultar_ocupacion.
Cada validación devuelve el mensaje exacto de la tabla de reglas o None si
la regla se cumple.
"""

from datetime import datetime, time, timedelta

from app.extensions import db
from app.models import (
    ESTADO_ACTIVA,
    ESTADO_CANCELADA,
    HorarioApertura,
    Reserva,
)

# Límites de duración de una reserva (RN-05).
DURACION_MAXIMA = timedelta(hours=4)
MINUTOS_PERMITIDOS = (0, 30)

# Máximo de reservas activas futuras de un socio (RN-06).
MAX_RESERVAS_ACTIVAS = 3

# Antelación mínima para que un socio cancele o modifique (RN-07).
ANTELACION_MINIMA = timedelta(hours=24)

FORMATO_HORA = "%H:%M"

# Mensajes de formato de RN-05: si aparece uno de ellos, crear_reserva lo
# muestra solo, sin evaluar el resto de reglas (decisión 6).
MSG_FIN_NO_POSTERIOR = "La hora de fin debe ser posterior a la de inicio"
MSG_MINUTOS = "Las horas deben ser en punto o y media"


class ErrorReserva(Exception):
    """Error de dominio de las reservas. Guarda una lista de mensajes."""

    def __init__(self, mensajes):
        """Recibe un mensaje (str) o una lista de mensajes."""
        if isinstance(mensajes, str):
            mensajes = [mensajes]
        self.mensajes = list(mensajes)
        super().__init__("; ".join(self.mensajes))


class ReservaService:
    """Aplica las reglas de negocio de las reservas."""

    def __init__(self, ahora=None):
        """Crea el servicio.

        ahora: datetime fijo que se usará como momento actual (útil en los
        tests). Si es None, se usa datetime.now() en cada comprobación.
        """
        self._ahora_fijo = ahora

    def _ahora(self):
        """Devuelve el momento actual (el fijado o datetime.now())."""
        if self._ahora_fijo is not None:
            return self._ahora_fijo
        return datetime.now()

    # ------------------------------------------------------------------
    # Validaciones individuales (RN-01 a RN-05)
    # ------------------------------------------------------------------

    def _validar_solape(self, sala, inicio, fin, reserva_excluida_id=None):
        """RN-01: no puede haber dos reservas activas solapadas en la sala.

        Los intervalos son semiabiertos [inicio, fin): dos reservas solapan
        si existente.inicio < fin y existente.fin > inicio. Así, 10:00–11:00
        y 11:00–12:00 no solapan. Solo se comparan reservas activas de la
        misma sala; reserva_excluida_id permite excluir la reserva que se
        está modificando (decisión 8). Si hay solape, el mensaje muestra las
        horas de la primera reserva que solapa (decisión 7).
        """
        consulta = db.select(Reserva).where(
            Reserva.sala_id == sala.id,
            Reserva.estado == ESTADO_ACTIVA,
            Reserva.inicio < fin,
            Reserva.fin > inicio,
        )
        if reserva_excluida_id is not None:
            consulta = consulta.where(Reserva.id != reserva_excluida_id)
        consulta = consulta.order_by(Reserva.inicio)

        primera = db.session.scalars(consulta).first()
        if primera is None:
            return None
        return (
            "La sala ya está reservada entre "
            f"{primera.inicio.strftime(FORMATO_HORA)} y "
            f"{primera.fin.strftime(FORMATO_HORA)}"
        )

    def _validar_horario(self, inicio, fin):
        """RN-02: la reserva debe estar íntegramente dentro del horario.

        Lee HorarioApertura del día de inicio (0 = lunes ... 6 = domingo).
        Si el día está cerrado o no tiene horario cargado, se considera
        cerrado. Una reserva que termina otro día queda fuera de horario.
        El mensaje muestra el horario de ese día (decisión 4).
        """
        horario = db.session.scalars(
            db.select(HorarioApertura).where(
                HorarioApertura.dia_semana == inicio.weekday()
            )
        ).first()

        if (
            horario is None
            or horario.cerrado
            or horario.hora_apertura is None
            or horario.hora_cierre is None
        ):
            return "El coworking está cerrado ese día"

        dentro = (
            inicio.date() == fin.date()
            and inicio.time() >= horario.hora_apertura
            and fin.time() <= horario.hora_cierre
        )
        if dentro:
            return None
        return (
            "Fuera del horario de apertura ("
            f"{horario.hora_apertura.strftime(FORMATO_HORA)}–"
            f"{horario.hora_cierre.strftime(FORMATO_HORA)})"
        )

    def _validar_aforo(self, sala, asistentes):
        """RN-03: 1 <= asistentes <= aforo de la sala."""
        if asistentes < 1:
            return "Debe haber al menos 1 asistente"
        if asistentes > sala.aforo:
            return f"Supera el aforo máximo ({sala.aforo})"
        return None

    def _validar_no_pasado(self, inicio):
        """RN-04: el inicio debe ser posterior al momento actual.

        Sin margen mínimo (decisión 3): un inicio igual al momento actual
        no es posterior y se rechaza.
        """
        if inicio <= self._ahora():
            return "No se puede reservar en el pasado"
        return None

    def _validar_duracion(self, inicio, fin):
        """RN-05: fin posterior al inicio, horas en :00 o :30 y máximo 4 h.

        Al exigir minutos 00 o 30 (decisión 2) y fin > inicio, la duración
        es siempre múltiplo de 30 min y, por tanto, como mínimo 30 min.
        Se comprueba en este orden y se devuelve el primer error.
        """
        if fin <= inicio:
            return MSG_FIN_NO_POSTERIOR
        for momento in (inicio, fin):
            if (
                momento.minute not in MINUTOS_PERMITIDOS
                or momento.second != 0
                or momento.microsecond != 0
            ):
                return MSG_MINUTOS
        if fin - inicio > DURACION_MAXIMA:
            return "Duración máxima 4 h"
        return None

    # ------------------------------------------------------------------
    # Validaciones individuales (RN-06 a RN-08)
    # ------------------------------------------------------------------

    def _validar_limite_reservas(self, usuario, reserva_excluida_id=None):
        """RN-06: un socio tiene como máximo 3 reservas activas futuras.

        Cuentan las reservas activas cuyo fin es posterior al momento
        actual, incluidas las que están en curso. reserva_excluida_id
        permite excluir la reserva que se está modificando (decisión 8).
        El administrador no tiene límite.
        """
        if usuario.es_admin:
            return None

        consulta = db.select(db.func.count(Reserva.id)).where(
            Reserva.usuario_id == usuario.id,
            Reserva.estado == ESTADO_ACTIVA,
            Reserva.fin > self._ahora(),
        )
        if reserva_excluida_id is not None:
            consulta = consulta.where(Reserva.id != reserva_excluida_id)

        total = db.session.scalar(consulta)
        if total >= MAX_RESERVAS_ACTIVAS:
            return (
                f"Has alcanzado el máximo de {MAX_RESERVAS_ACTIVAS} "
                "reservas activas"
            )
        return None

    def _validar_antelacion(self, reserva, accion="cancelar"):
        """RN-07: el socio cancela o modifica hasta 24 h antes, inclusive.

        Se permite si inicio - ahora >= 24 h (exactamente 24 h sí vale,
        decisión 9). accion es "cancelar" o "modificar" y solo cambia el
        mensaje.
        """
        if reserva.inicio - self._ahora() >= ANTELACION_MINIMA:
            return None
        return f"Solo se puede {accion} con 24 h de antelación"

    def _validar_sala_activa(self, sala):
        """RN-08: no se puede reservar una sala desactivada."""
        if not sala.activa:
            return "La sala no está disponible"
        return None

    # ------------------------------------------------------------------
    # Métodos públicos
    # ------------------------------------------------------------------

    def crear_reserva(self, usuario, sala, inicio, fin, asistentes, motivo):
        """Valida y guarda una reserva nueva a nombre de usuario.

        Si el fin no es posterior al inicio o las horas no están en :00 o
        :30, lanza ErrorReserva solo con ese error. Si no, evalúa todas las
        reglas (RN-01 a RN-06 y RN-08) y lanza ErrorReserva con todos los
        mensajes juntos (decisión 6). Si no hay errores, guarda la reserva
        en la misma transacción (decisión 7) y la devuelve.
        """
        error_duracion = self._validar_duracion(inicio, fin)
        if error_duracion in (MSG_FIN_NO_POSTERIOR, MSG_MINUTOS):
            raise ErrorReserva([error_duracion])

        errores = [
            self._validar_sala_activa(sala),
            self._validar_no_pasado(inicio),
            error_duracion,
            self._validar_horario(inicio, fin),
            self._validar_aforo(sala, asistentes),
            self._validar_solape(sala, inicio, fin),
            self._validar_limite_reservas(usuario),
        ]
        errores = [mensaje for mensaje in errores if mensaje is not None]
        if errores:
            raise ErrorReserva(errores)

        reserva = Reserva(
            usuario_id=usuario.id,
            sala_id=sala.id,
            inicio=inicio,
            fin=fin,
            asistentes=asistentes,
            motivo=motivo,
            estado=ESTADO_ACTIVA,
            creada_en=self._ahora(),
        )
        db.session.add(reserva)
        db.session.commit()
        return reserva

    def cancelar_reserva(self, reserva, usuario):
        """Cancela una reserva sin borrarla (pasa a estado "cancelada").

        - El socio solo puede cancelar sus propias reservas y con al menos
          24 h de antelación (RN-07); así tampoco puede cancelar reservas
          en curso ni pasadas.
        - El admin puede cancelar cualquier reserva activa que no haya
          terminado (decisión 9).
        Guarda cancelada_en y cancelada_por_id, y devuelve la reserva.
        """
        if reserva.estado != ESTADO_ACTIVA:
            raise ErrorReserva(["La reserva ya está cancelada"])

        ahora = self._ahora()
        if usuario.es_admin:
            if reserva.fin <= ahora:
                raise ErrorReserva(
                    ["No se puede cancelar una reserva que ya ha terminado"]
                )
        else:
            if reserva.usuario_id != usuario.id:
                raise ErrorReserva(
                    ["Solo puedes cancelar tus propias reservas"]
                )
            error = self._validar_antelacion(reserva, accion="cancelar")
            if error is not None:
                raise ErrorReserva([error])

        reserva.estado = ESTADO_CANCELADA
        reserva.cancelada_en = ahora
        reserva.cancelada_por_id = usuario.id
        db.session.commit()
        return reserva

    def consultar_ocupacion(self, sala, dia):
        """Devuelve las reservas activas de la sala en el día indicado.

        dia es un date (o un datetime, del que se toma la fecha). Se
        incluyen las reservas que ocupan alguna parte de ese día, ordenadas
        por hora de inicio.
        """
        if isinstance(dia, datetime):
            dia = dia.date()
        inicio_dia = datetime.combine(dia, time.min)
        fin_dia = inicio_dia + timedelta(days=1)

        consulta = (
            db.select(Reserva)
            .where(
                Reserva.sala_id == sala.id,
                Reserva.estado == ESTADO_ACTIVA,
                Reserva.inicio < fin_dia,
                Reserva.fin > inicio_dia,
            )
            .order_by(Reserva.inicio)
        )
        return list(db.session.scalars(consulta))
