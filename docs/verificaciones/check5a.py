# Script temporal de verificación del paso 5a (NO es parte de la aplicación ni una suite de tests).
# Lo preparó y ejecutó el asistente de apoyo (Claude, en un chat aparte, fuera de Claude Code)
# para comprobar ReservaService con BD SQLite en memoria; el alumno revisó la salida impresa.
# Los tests automatizados con pytest son el objeto de la Actividad 2.
# Ejecución desde la raíz del proyecto:  PYTHONPATH=. python docs/verificaciones/check5a.py

from datetime import datetime, time
from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.models import *
from app.services.reserva_service import ReservaService
a=create_app(TestConfig)
with a.app_context():
    db.create_all()
    u=Usuario(nombre='Ana',email='a@x.test'); u.establecer_password('x'*8); db.session.add(u)
    s=Sala(nombre='S1',aforo=6); db.session.add(s)
    for d in range(5): db.session.add(HorarioApertura(dia_semana=d,hora_apertura=time(8),hora_cierre=time(20),cerrado=False))
    db.session.add(HorarioApertura(dia_semana=5,hora_apertura=time(9),hora_cierre=time(14),cerrado=False))
    db.session.add(HorarioApertura(dia_semana=6,cerrado=True))
    db.session.commit()
    D=lambda h,m=0,day=15: datetime(2026,12,day,h,m)  # 15 dic martes
    db.session.add(Reserva(usuario_id=u.id,sala_id=s.id,inicio=D(10),fin=D(11),asistentes=2,motivo='abc'))
    db.session.add(Reserva(usuario_id=u.id,sala_id=s.id,inicio=D(14),fin=D(15),asistentes=2,motivo='abc',estado='cancelada'))
    db.session.commit()
    sv=ReservaService(ahora=datetime(2026,12,10,12))
    print('borde 11-12', sv._validar_solape(s,D(11),D(12)))
    print('borde 9-10', sv._validar_solape(s,D(9),D(10)))
    print('solapa 10:30', sv._validar_solape(s,D(10,30),D(11,30)))
    print('cancelada', sv._validar_solape(s,D(14),D(15)))
    print('excluida', sv._validar_solape(s,D(10),D(11),reserva_excluida_id=1))
    print('mar 18-20', sv._validar_horario(D(18),D(20)))
    print('mar 19-20:30', sv._validar_horario(D(19),D(20,30)))
    print('sab 13-15', sv._validar_horario(D(13,day=19),D(15,day=19)))
    print('dom', sv._validar_horario(D(10,day=20),D(11,day=20)))
    print('aforo 6/7/0', sv._validar_aforo(s,6), sv._validar_aforo(s,7), sv._validar_aforo(s,0))
    print('pasado', sv._validar_no_pasado(datetime(2026,12,10,12)), sv._validar_no_pasado(datetime(2026,12,10,12,30)))
    print('dur', sv._validar_duracion(D(9),D(13)), sv._validar_duracion(D(9),D(13,30)), sv._validar_duracion(D(9),D(10,15)), sv._validar_duracion(D(10),D(9)))
