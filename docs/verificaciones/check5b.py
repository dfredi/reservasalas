# Script temporal de verificación del paso 5b (NO es parte de la aplicación ni una suite de tests).
# Lo preparó y ejecutó el asistente de apoyo (Claude, en un chat aparte, fuera de Claude Code)
# para comprobar ReservaService con BD SQLite en memoria; el alumno revisó la salida impresa.
# Los tests automatizados con pytest son el objeto de la Actividad 2.
# Ejecución desde la raíz del proyecto:  PYTHONPATH=. python docs/verificaciones/check5b.py

from datetime import datetime, time, timedelta, date
from app import create_app
from app.config import TestConfig
from app.extensions import db
from app.models import *
from app.services.reserva_service import ReservaService, ErrorReserva
a=create_app(TestConfig)
def intenta(f,*args):
    try: r=f(*args); return 'OK'
    except ErrorReserva as e: return e.mensajes
with a.app_context():
    db.create_all()
    ana=Usuario(nombre='Ana',email='a@x.test',rol='socio'); ana.establecer_password('x'*8)
    luis=Usuario(nombre='Luis',email='l@x.test',rol='socio'); luis.establecer_password('x'*8)
    adm=Usuario(nombre='Adm',email='ad@x.test',rol='admin'); adm.establecer_password('x'*8)
    s=Sala(nombre='S1',aforo=6); s2=Sala(nombre='S2',aforo=4,activa=False)
    db.session.add_all([ana,luis,adm,s,s2])
    for d in range(5): db.session.add(HorarioApertura(dia_semana=d,hora_apertura=time(8),hora_cierre=time(20),cerrado=False))
    db.session.add(HorarioApertura(dia_semana=5,hora_apertura=time(9),hora_cierre=time(14),cerrado=False))
    db.session.add(HorarioApertura(dia_semana=6,cerrado=True)); db.session.commit()
    ahora=datetime(2026,12,10,12); sv=ReservaService(ahora=ahora)
    D=lambda day,h,m=0: datetime(2026,12,day,h,m)
    for i,day in enumerate([14,15,16]): print('ana',i+1, intenta(sv.crear_reserva,ana,s,D(day,9),D(day,10),2,'reunion'))
    print('ana 4a', intenta(sv.crear_reserva,ana,s,D(17,9),D(17,10),2,'reunion'))
    for day in [14,15,16,17]: print('adm', intenta(sv.crear_reserva,adm,s,D(day,11),D(day,12),2,'reunion'))
    print('fin<inicio+aforo', intenta(sv.crear_reserva,luis,s,D(14,10),D(14,9),9,'reunion'))
    print('varios', intenta(sv.crear_reserva,luis,s,D(13,10),D(13,11),9,'reunion'))
    print('sala inactiva', intenta(sv.crear_reserva,luis,s2,D(14,10),D(14,11),2,'reunion'))
    # antelacion: reserva ana a 24h exactas
    r=Reserva(usuario_id=ana.id,sala_id=s.id,inicio=ahora+timedelta(hours=24),fin=ahora+timedelta(hours=25),asistentes=1,motivo='x'); 
    r2=Reserva(usuario_id=ana.id,sala_id=s.id,inicio=ahora+timedelta(hours=23,minutes=59),fin=ahora+timedelta(hours=25),asistentes=1,motivo='x')
    db.session.add_all([r,r2]); db.session.commit()
    print('cancel 24h', intenta(sv.cancelar_reserva,r,ana), r.estado, r.cancelada_por_id, r.cancelada_en)
    print('cancel 23:59', intenta(sv.cancelar_reserva,r2,ana))
    print('luis cancela de ana', intenta(sv.cancelar_reserva,r2,luis))
    print('admin cancela 23:59', intenta(sv.cancelar_reserva,r2,adm), r2.estado)
    print('ocupacion 14', [(x.inicio.time(),x.fin.time()) for x in sv.consultar_ocupacion(s,date(2026,12,14))])
    print('total reservas', Reserva.query.count())
