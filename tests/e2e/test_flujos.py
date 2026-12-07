"""Pruebas de interfaz (E2E) de los flujos principales con Playwright.

Siguen docs/plan_pruebas.md, §5.13 (E2E-01 a E2E-03) y §4.5:

- E2E-01: el socio inicia sesión, abre una sala, pulsa "Reservar esta
  sala", rellena un día laborable lejano y guarda. Aparece "Reserva creada
  correctamente." y la reserva figura en "Próximas" de "Mis reservas".
- E2E-02: el socio intenta reservar en la sala de aforo 2 con 5
  asistentes. El formulario se vuelve a mostrar con "Supera el aforo
  máximo (2)" y conserva lo escrito.
- E2E-03: el admin inicia sesión, entra en "Gestionar salas", pulsa
  "Desactivar" y acepta el confirm(). El texto del diálogo cita la sala,
  aparece el mensaje de desactivación y la sala figura como "Inactiva".

Todos son de prioridad baja (plan, §5.13). El marcador e2e lo añade
tests/e2e/conftest.py a todos los tests de esta carpeta, así que pytest
los excluye por defecto; se ejecutan con "pytest -m e2e".

Entorno (plan, §4.5 y §4.6)
---------------------------
- url_base arranca la aplicación en un servidor local con CSRF activado y
  carga horario, socio, admin, sala (aforo 6) y sala_pequena (aforo 2).
- pagina es la fixture page de pytest-playwright con el CDN de Bootstrap
  bloqueado y una ventana de escritorio.
- Los elementos se buscan por rol, etiqueta o texto. La única excepción son
  las tarjetas del listado de salas, que no tienen un rol propio: se
  localizan con la clase .card y se filtran por el encabezado con el nombre
  de la sala.
- Solo se espera con expect(...), nunca con sleep.
- La reserva va en el martes que devuelve proximo_dia_semana(MARTES), a 30
  días o más de hoy: siempre es futuro, a más de 24 h y un laborable de
  08:00 a 20:00. Las horas (10:00 a 11:00) están lejos de la medianoche.

Los mensajes esperados se escriben a partir de docs/diseno.md y de las
plantillas, y no se importan de app/.
"""

import re

import pytest
from playwright.sync_api import expect

from conftest import (
    EMAIL_ADMIN,
    EMAIL_SOCIO,
    NOMBRE_SALA,
    NOMBRE_SALA_PEQUENA,
    PASSWORD_ADMIN,
    PASSWORD_SOCIO,
    proximo_dia_semana,
)

# ----------------------------------------------------------------------
# Constantes
# ----------------------------------------------------------------------

MARTES = 1  # date.weekday(): 0 = lunes ... 6 = domingo

RUTA_LOGIN = "/login"

MOTIVO = "Reunión de equipo E2E"

# Mensajes de la aplicación.
MSG_RESERVA_CREADA = "Reserva creada correctamente."
MSG_ERRORES_RESERVA = "No se ha podido crear la reserva"


def msg_supera_aforo(aforo):
    """Mensaje de RN-03 cuando los asistentes superan el aforo."""
    return f"Supera el aforo máximo ({aforo})"


def msg_confirmar_desactivar(nombre_sala):
    """Texto del confirm() al desactivar una sala (admin/salas.html)."""
    return (
        f"¿Desactivar la sala «{nombre_sala}»? "
        "Sus reservas futuras se mantendrán."
    )


def msg_sala_desactivada(nombre_sala):
    """Comienzo del mensaje flash tras desactivar una sala."""
    return f"Sala «{nombre_sala}» desactivada."


# ----------------------------------------------------------------------
# Funciones auxiliares
# ----------------------------------------------------------------------


def iniciar_sesion(pagina, url_base, email, password):
    """Inicia sesión desde el formulario de /login.

    Espera a que se muestre el listado de salas, que es la página a la que
    redirige el login.
    """
    pagina.goto(f"{url_base}{RUTA_LOGIN}")
    pagina.get_by_label("Email", exact=True).fill(email)
    pagina.get_by_label("Contraseña", exact=True).fill(password)
    pagina.get_by_role("button", name="Iniciar sesión").click()
    expect(
        pagina.get_by_role("heading", name="Salas", level=1)
    ).to_be_visible()


def abrir_nueva_reserva(pagina, nombre_sala):
    """Desde el listado de salas, abre la sala y pulsa "Reservar esta sala".

    Espera a que se muestre el formulario de "Nueva reserva" de esa sala.
    """
    tarjeta = pagina.locator(".card").filter(
        has=pagina.get_by_role("heading", name=nombre_sala, exact=True)
    )
    tarjeta.get_by_role("link", name="Ver ocupación").click()
    expect(
        pagina.get_by_role("heading", name=nombre_sala, level=1)
    ).to_be_visible()

    pagina.get_by_role("link", name="Reservar esta sala").click()
    expect(
        pagina.get_by_role("heading", name="Nueva reserva", level=1)
    ).to_be_visible()
    expect(pagina.get_by_text(f"Sala {nombre_sala}")).to_be_visible()


def rellenar_reserva(pagina, dia, hora_inicio, hora_fin, asistentes, motivo):
    """Rellena el formulario de "Nueva reserva" y pulsa "Guardar reserva".

    Las horas se eligen por el texto de la opción ("HH:MM").
    """
    pagina.get_by_label("Fecha", exact=True).fill(dia.isoformat())
    pagina.get_by_label("Hora de inicio", exact=True).select_option(
        label=hora_inicio
    )
    pagina.get_by_label("Hora de fin", exact=True).select_option(
        label=hora_fin
    )
    pagina.get_by_label("Asistentes", exact=True).fill(str(asistentes))
    pagina.get_by_label("Motivo", exact=True).fill(motivo)
    pagina.get_by_role("button", name="Guardar reserva").click()


def valor_opcion_hora(hora):
    """Valor del <option> de una hora "HH:MM" en los desplegables.

    WTForms escribe en el atributo value el str() del time de la opción,
    que incluye los segundos ("10:00" -> "10:00:00").
    """
    return f"{hora}:00"


# ----------------------------------------------------------------------
# E2E-01: reserva creada
# ----------------------------------------------------------------------


@pytest.mark.baja
@pytest.mark.parametrize(
    ("hora_inicio", "hora_fin"),
    [pytest.param("10:00", "11:00", id="E2E-01-reserva-creada")],
)
def test_e2e_01_socio_crea_reserva(pagina, url_base, hora_inicio, hora_fin):
    """E2E-01: el socio reserva una sala y la ve en "Próximas"."""
    dia = proximo_dia_semana(MARTES)
    iniciar_sesion(pagina, url_base, EMAIL_SOCIO, PASSWORD_SOCIO)
    abrir_nueva_reserva(pagina, NOMBRE_SALA)

    rellenar_reserva(pagina, dia, hora_inicio, hora_fin, 2, MOTIVO)

    # Redirige a "Mis reservas" con el mensaje de éxito.
    expect(
        pagina.get_by_role("heading", name="Mis reservas", level=1)
    ).to_be_visible()
    expect(pagina.get_by_role("alert")).to_contain_text(MSG_RESERVA_CREADA)

    # La reserva está en "Próximas": el contador vale 1, la fila tiene el
    # botón "Cancelar" (solo lo llevan las próximas) y las otras dos
    # secciones están vacías.
    expect(
        pagina.get_by_role("heading", name="Próximas", level=2)
    ).to_have_text(re.compile(r"Próximas\s+1"))
    fila = pagina.get_by_role("row").filter(has_text=NOMBRE_SALA)
    expect(fila).to_have_count(1)
    expect(fila).to_contain_text(dia.strftime("%d/%m/%Y"))
    expect(fila).to_contain_text(f"{hora_inicio}–{hora_fin}")
    expect(fila).to_contain_text(MOTIVO)
    expect(fila.get_by_role("button", name="Cancelar")).to_be_visible()
    expect(pagina.get_by_text("No tienes reservas pasadas.")).to_be_visible()
    expect(
        pagina.get_by_text("No tienes reservas canceladas.")
    ).to_be_visible()


# ----------------------------------------------------------------------
# E2E-02: supera el aforo
# ----------------------------------------------------------------------


@pytest.mark.baja
@pytest.mark.parametrize(
    "asistentes",
    [pytest.param(5, id="E2E-02-supera-aforo")],
)
def test_e2e_02_supera_aforo_conserva_datos(pagina, url_base, asistentes):
    """E2E-02: con más asistentes que el aforo (2), el formulario se vuelve
    a mostrar con el error de RN-03 y conserva lo escrito."""
    dia = proximo_dia_semana(MARTES)
    iniciar_sesion(pagina, url_base, EMAIL_SOCIO, PASSWORD_SOCIO)
    abrir_nueva_reserva(pagina, NOMBRE_SALA_PEQUENA)

    rellenar_reserva(pagina, dia, "10:00", "11:00", asistentes, MOTIVO)

    # Sigue en el formulario, con la alerta de errores de las reglas.
    expect(
        pagina.get_by_role("heading", name="Nueva reserva", level=1)
    ).to_be_visible()
    alerta = pagina.get_by_role("alert")
    expect(alerta).to_contain_text(MSG_ERRORES_RESERVA)
    expect(alerta).to_contain_text(msg_supera_aforo(2))

    # Conserva lo escrito.
    expect(pagina.get_by_label("Fecha", exact=True)).to_have_value(
        dia.isoformat()
    )
    expect(pagina.get_by_label("Hora de inicio", exact=True)).to_have_value(
        valor_opcion_hora("10:00")
    )
    expect(pagina.get_by_label("Hora de fin", exact=True)).to_have_value(
        valor_opcion_hora("11:00")
    )
    expect(pagina.get_by_label("Asistentes", exact=True)).to_have_value(
        str(asistentes)
    )
    expect(pagina.get_by_label("Motivo", exact=True)).to_have_value(MOTIVO)


# ----------------------------------------------------------------------
# E2E-03: desactivar una sala
# ----------------------------------------------------------------------


@pytest.mark.baja
@pytest.mark.parametrize(
    "nombre_sala",
    [pytest.param(NOMBRE_SALA, id="E2E-03-desactivar-sala")],
)
def test_e2e_03_admin_desactiva_sala(pagina, url_base, nombre_sala):
    """E2E-03: el admin desactiva una sala aceptando el confirm()."""
    dialogos = []

    def aceptar_dialogo(dialogo):
        """Guarda el tipo y el texto del diálogo y lo acepta."""
        dialogos.append((dialogo.type, dialogo.message))
        dialogo.accept()

    iniciar_sesion(pagina, url_base, EMAIL_ADMIN, PASSWORD_ADMIN)
    pagina.get_by_role("link", name="Gestionar salas").click()
    expect(
        pagina.get_by_role("heading", name="Gestionar salas", level=1)
    ).to_be_visible()

    # Sin manejador, Playwright cerraría el diálogo con "Cancelar" y el
    # formulario no se enviaría.
    pagina.on("dialog", aceptar_dialogo)
    fila = pagina.get_by_role("row").filter(has_text=nombre_sala)
    fila.get_by_role("button", name="Desactivar").click()

    # Mensaje de desactivación y sala como "Inactiva".
    expect(pagina.get_by_role("alert")).to_contain_text(
        msg_sala_desactivada(nombre_sala)
    )
    expect(fila).to_contain_text("Inactiva")
    expect(fila.get_by_role("button", name="Reactivar")).to_be_visible()
    expect(fila.get_by_role("button", name="Desactivar")).to_have_count(0)

    # Hubo un único confirm() y su texto cita la sala.
    assert dialogos == [("confirm", msg_confirmar_desactivar(nombre_sala))]
