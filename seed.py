"""Crea la base de datos de ReservaSalas y la carga con datos de ejemplo.

ATENCIÓN: borra todas las tablas y las vuelve a crear (decisión 22), así que
se pierden los datos que hubiera.

Uso, desde la raíz del proyecto:
    python seed.py

Datos que carga (docs/diseno.md, §11):
- Los 3 usuarios de prueba (decisión 13).
- 4 equipamientos y 5 salas de un coworking de Quito (decisión 14).
- Los 7 horarios de apertura de RN-02 (decisión 16).
- 8 reservas en días laborables de las próximas dos semanas, calculadas a
  partir de la fecha actual: 2 activas y 1 cancelada de Ana, 3 activas de
  Luis y 2 activas del administrador.
"""

from datetime import date, datetime, time, timedelta

from app import create_app
from app.extensions import db
from app.models import (
    ESTADO_CANCELADA,
    ROL_ADMIN,
    ROL_SOCIO,
    Equipamiento,
    HorarioApertura,
    Reserva,
    Sala,
    Usuario,
)

# (nombre, email, contraseña, rol) · decisión 13
USUARIOS = [
    ("Administración", "admin@coworking.test", "Admin123!", ROL_ADMIN),
    ("Ana López", "ana@coworking.test", "Socio123!", ROL_SOCIO),
    ("Luis Pérez", "luis@coworking.test", "Socio123!", ROL_SOCIO),
]

# Decisión 14
EQUIPAMIENTOS = ["Proyector", "Pizarra", "Videoconferencia", "Pantalla TV"]

# (nombre, aforo, descripción, equipamientos) · decisión 14
SALAS = [
    (
        "Cotopaxi",
        2,
        "Cabina para dos personas, ideal para llamadas y videollamadas.",
        ["Pantalla TV"],
    ),
    (
        "Pichincha",
        4,
        "Sala pequeña con vista al volcán Pichincha.",
        ["Pizarra", "Pantalla TV"],
    ),
    (
        "Chimborazo",
        6,
        "Sala de reuniones para equipos pequeños.",
        ["Pizarra", "Videoconferencia"],
    ),
    (
        "Cayambe",
        10,
        "Sala de reuniones mediana, preparada para formaciones.",
        ["Proyector", "Pizarra", "Videoconferencia"],
    ),
    (
        "Antisana",
        20,
        "Sala grande para presentaciones y eventos.",
        ["Proyector", "Pizarra", "Videoconferencia", "Pantalla TV"],
    ),
]

# (dia_semana, apertura, cierre, cerrado) · RN-02. 0 = lunes ... 6 = domingo,
# como date.weekday().
HORARIOS = [(dia, time(8, 0), time(20, 0), False) for dia in range(5)] + [
    (5, time(9, 0), time(14, 0), False),
    (6, None, None, True),
]


def _dias_laborables(desde, cantidad):
    """Devuelve los primeros días laborables (lunes a viernes) desde una fecha.

    Args:
        desde: primer día que se tiene en cuenta (incluido).
        cantidad: número de días laborables que se quieren.

    Returns:
        Lista de objetos date.
    """
    dias = []
    dia = desde
    while len(dias) < cantidad:
        if dia.weekday() < 5:
            dias.append(dia)
        dia += timedelta(days=1)
    return dias


def _momento(dia, hora, minuto):
    """Combina un día y una hora en un datetime naive (decisión 1)."""
    return datetime.combine(dia, time(hora, minuto))


def _crear_usuarios():
    """Crea los usuarios de prueba y los devuelve en un diccionario por email."""
    usuarios = {}
    for nombre, email, password, rol in USUARIOS:
        usuario = Usuario(nombre=nombre, email=email, rol=rol, activo=True)
        usuario.establecer_password(password)
        db.session.add(usuario)
        usuarios[email] = usuario
    return usuarios


def _crear_salas():
    """Crea los equipamientos y las salas y devuelve las salas por nombre."""
    equipamientos = {nombre: Equipamiento(nombre=nombre)
                     for nombre in EQUIPAMIENTOS}
    db.session.add_all(equipamientos.values())

    salas = {}
    for nombre, aforo, descripcion, nombres_equipamiento in SALAS:
        sala = Sala(
            nombre=nombre,
            aforo=aforo,
            descripcion=descripcion,
            activa=True,
            equipamientos=[equipamientos[n] for n in nombres_equipamiento],
        )
        db.session.add(sala)
        salas[nombre] = sala
    return salas


def _crear_horarios():
    """Crea los 7 horarios de apertura de RN-02."""
    for dia_semana, apertura, cierre, cerrado in HORARIOS:
        db.session.add(
            HorarioApertura(
                dia_semana=dia_semana,
                hora_apertura=apertura,
                hora_cierre=cierre,
                cerrado=cerrado,
            )
        )


def _crear_reservas(usuarios, salas):
    """Crea las 8 reservas de ejemplo a partir de la fecha actual.

    Se han elegido a mano para que cumplan RN-01 a RN-08:
    - RN-01: ninguna reserva activa solapa con otra en la misma sala.
    - RN-02 y RN-05: L-V entre 08:00 y 20:00, horas en :00 o :30 y
      duraciones de 30 min a 4 h.
    - RN-03: asistentes entre 1 y el aforo de la sala.
    - RN-04 y RN-07: empiezan como pronto pasado mañana, así que son futuras
      y quedan a más de 24 h, por lo que se pueden cancelar o modificar.
    - RN-06: Ana tiene 2 activas (puede crear una más y la siguiente debe
      fallar) y Luis 3; la cancelada de Ana no cuenta.
    - RN-08: todas las salas están activas.
    """
    ana = usuarios["ana@coworking.test"]
    luis = usuarios["luis@coworking.test"]
    admin = usuarios["admin@coworking.test"]

    dias = _dias_laborables(date.today() + timedelta(days=2), 6)

    # (usuario, sala, día, hora y minuto de inicio, de fin, asistentes, motivo)
    datos = [
        (ana, "Pichincha", dias[0], (10, 0), (11, 30), 3,
         "Reunión con cliente"),
        (ana, "Chimborazo", dias[2], (15, 0), (17, 0), 5,
         "Taller de diseño"),
        (luis, "Cayambe", dias[0], (9, 0), (12, 0), 8,
         "Formación del equipo"),
        (luis, "Pichincha", dias[1], (16, 0), (17, 0), 2,
         "Entrevista de trabajo"),
        (luis, "Cotopaxi", dias[3], (11, 0), (11, 30), 1,
         "Videollamada con proveedor"),
        (admin, "Antisana", dias[4], (8, 0), (12, 0), 18,
         "Presentación mensual a los socios"),
        (admin, "Cayambe", dias[5], (14, 0), (16, 30), 10,
         "Reunión de coordinación"),
    ]

    for usuario, sala, dia, ini, fin, asistentes, motivo in datos:
        db.session.add(
            Reserva(
                usuario=usuario,
                sala=salas[sala],
                inicio=_momento(dia, *ini),
                fin=_momento(dia, *fin),
                asistentes=asistentes,
                motivo=motivo,
            )
        )

    # Reserva cancelada por la propia Ana: sirve para probar la sección
    # "Canceladas" de "Mis reservas" (decisión 20).
    db.session.add(
        Reserva(
            usuario=ana,
            sala=salas["Cotopaxi"],
            inicio=_momento(dias[1], 9, 0),
            fin=_momento(dias[1], 10, 0),
            asistentes=2,
            motivo="Llamada de seguimiento",
            estado=ESTADO_CANCELADA,
            cancelada_en=datetime.now(),
            cancelada_por=ana,
        )
    )


def _imprimir_resumen():
    """Muestra por consola lo que se ha cargado en la base de datos."""
    print("\nBase de datos creada con estos datos:")
    print(f"  Usuarios: {Usuario.query.count()}")
    for usuario in Usuario.query.order_by(Usuario.id):
        print(f"    - {usuario.nombre} <{usuario.email}> ({usuario.rol})")
    print(f"  Equipamientos: {Equipamiento.query.count()}")
    print(f"  Salas: {Sala.query.count()}")
    for sala in Sala.query.order_by(Sala.aforo):
        equipos = ", ".join(e.nombre for e in sala.equipamientos)
        print(f"    - {sala.nombre} (aforo {sala.aforo}): {equipos}")
    print(f"  Horarios de apertura: {HorarioApertura.query.count()}")
    print(f"  Reservas: {Reserva.query.count()}")
    for reserva in Reserva.query.order_by(Reserva.inicio):
        print(
            f"    - {reserva.inicio:%a %d/%m %H:%M}-{reserva.fin:%H:%M} "
            f"{reserva.sala.nombre:<10} {reserva.usuario.nombre:<15} "
            f"[{reserva.estado}]"
        )
    print("\nCredenciales de prueba en docs/diseno.md (decisión 13).")


def main():
    """Borra y recrea la base de datos y carga los datos de ejemplo."""
    app = create_app()
    with app.app_context():
        print("AVISO: se va a borrar la base de datos y se perderán todos "
              f"sus datos ({app.config['SQLALCHEMY_DATABASE_URI']}).")
        db.drop_all()
        db.create_all()

        usuarios = _crear_usuarios()
        salas = _crear_salas()
        _crear_horarios()
        _crear_reservas(usuarios, salas)
        db.session.commit()

        _imprimir_resumen()


if __name__ == "__main__":
    main()
