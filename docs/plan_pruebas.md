# Actividad 2 · Plan de pruebas de ReservaSalas

**Fecha:** 7 de diciembre de 2026
**Base:** `docs/diseno.md` (§5, §5.1 y §11), el código actual de `app/` y las decisiones del alumno sobre el análisis previo del asistente.
**Regla general:** si este plan y `docs/diseno.md` no coinciden, manda el diseño. Cualquier cambio del diseño se propone y se confirma antes de tocar tests o código.

---

## 1. Objetivo y alcance

### 1.1 Objetivo

Crear un entorno de pruebas automatizadas que compruebe que ReservaSalas cumple los requisitos funcionales (RF) y las reglas de negocio (RN) del diseño, y que detecte regresiones en los cambios futuros. La prioridad es demostrar el objetivo O2 del diseño: que **no existan reservas incompatibles**.

### 1.2 Dentro del alcance

- Reglas de negocio RN-01 a RN-08 en `ReservaService`, incluidos sus casos límite.
- Métodos públicos del servicio: `crear_reserva`, `cancelar_reserva` y `consultar_ocupacion`.
- RF-01 a RF-08 y RF-10 a través de las rutas de los blueprints `auth`, `salas`, `reservas` y `admin`.
- Seguridad (RNF-05): autenticación, autorización por rol, CSRF, redirección abierta y la **regresión del XSS** corregido en `admin/salas.html` (paso 9a-1 de la Actividad 1).
- Validación de formato de los formularios (`app/forms.py`, decisión 17).
- Tres flujos de interfaz de extremo a extremo con Playwright.

### 1.3 Fuera del alcance

| Elemento | Motivo |
|---|---|
| Concurrencia y reservas simultáneas (decisión 7) | Es una limitación documentada del prototipo. Con SQLite en memoria una prueba de concurrencia no sería fiable |
| RF-11 (modificar reserva) | No está implementado. Solo se prueba el mensaje de `_validar_antelacion(..., accion="modificar")` |
| Rendimiento (RNF-09) | No forma parte de esta actividad |
| RF-09 (catálogo de equipamiento), RF-12 (registro), RF-13 (editar horario) | Prioridad S/C del diseño; no se han implementado |
| `seed.py` y `run.py` | Son scripts auxiliares, no lógica de la aplicación. Los tests no los usan |

---

## 2. Riesgos y prioridades

Riesgo = impacto si falla × probabilidad de que falle. Las prioridades sirven para ordenar el trabajo y para el criterio de aceptación (§7): **todos los tests de prioridad alta deben pasar**.

| Prioridad | Funcionalidad | Por qué |
|---|---|---|
| **Alta** | **RN-01**: solapes con intervalos semiabiertos `[inicio, fin)` | Es el núcleo de la aplicación. Un `<` cambiado por `<=` produce dobles reservas |
| **Alta** | **RN-07** (24 h inclusive) y `cancelar_reserva`: propietario, reserva ya cancelada, el admin no puede cancelar una reserva terminada | Es una frontera exacta y tiene permisos distintos para socio y admin |
| **Alta** | **RN-05** (fin > inicio, :00/:30, máximo 4 h) y **RN-04** (pasado) | Son comparaciones de tiempo, donde son fáciles los errores por uno |
| **Alta** | **RN-02**: horario por día, domingo cerrado, sábado de 09:00 a 14:00 | Depende de los datos de `HorarioApertura` y del día de la semana |
| **Alta** | **RN-06** (máximo 3, el admin sin límite, cuentan las reservas en curso), **RN-03** y **RN-08** | Son reglas sencillas, pero con condiciones de conteo y de rol |
| **Alta** | `crear_reserva`: cómo se juntan los errores (decisión 6) | Es lógica propia del proyecto y el usuario la ve directamente |
| **Alta** | **Autorización**: `login_required`, 403 de `admin_requerido`, 404 al cancelar una reserva ajena, cuenta desactivada | Seguridad (RNF-05): un fallo expone datos o acciones |
| **Alta** | **Regresión del XSS** en el `confirm()` de `admin/salas.html` | Ya falló una vez (paso 9a-1). Una regresión permitiría ejecutar JavaScript en el navegador del admin |
| **Alta** | `TestConfig` usa una BD en memoria | Si fallara, los tests podrían borrar o ensuciar `instance/reservasalas.db` |
| **Media** | RF-01: login (email sin distinguir mayúsculas, credenciales incorrectas), logout solo por POST, `_es_ruta_interna` (redirección abierta), CSRF activo | Seguridad ya revisada en el paso 9, pero con impacto alto si vuelve a fallar |
| **Media** | RF-03: rejilla de ocupación y **privacidad** ("Ocupado", "Tu reserva", titular y motivo solo para el admin) | Fuga de datos personales si falla |
| **Media** | RF-04 de extremo a extremo por la ruta, RF-06 (próximas, pasadas y canceladas), RF-10 (listado y cancelación del admin con filtro), RF-08 (nombre repetido sin distinguir mayúsculas, desactivar y reactivar) | Integración entre capas |
| **Media** | Formularios: rangos y longitudes de la decisión 17, `_opciones_hora` (08:00–20:00) | Validan solo el formato. El servicio vuelve a validar las reglas |
| **Baja** | RF-02 (filtro Y de equipamiento, aforo mínimo), parámetro `?dia=` no válido (se vuelve a hoy con un aviso), páginas que se renderizan sin error | Impacto visual o de usabilidad |
| **Baja** | Los tres flujos de interfaz con Playwright | Duplican lo que ya cubren las pruebas de integración. Son los más lentos y los más frágiles |

---

## 3. Niveles de prueba y herramientas

### 3.1 Niveles

| Nivel | Carpeta | Qué cubre | Cómo |
|---|---|---|---|
| **Unitarias** | `tests/unit/` | Cada `_validar_*`, los métodos públicos de `ReservaService`, `ErrorReserva`, los formularios y `_es_ruta_interna`. Aparte, en la raíz de `tests/`, `test_entorno.py` comprueba la configuración de pruebas | `ReservaService(ahora=...)` con un momento fijo. Un contexto de aplicación con SQLite en memoria (el servicio consulta con `db.session`, así que estas pruebas tocan la BD, aunque sin servidor web) |
| **Integración** | `tests/integration/` | Rutas: login y logout, permisos (302, 403, 404, 405), alta y cancelación de reservas, "Mis reservas", ocupación, administración y XSS | Cliente de pruebas de Flask (`app.test_client()`). `TestConfig` desactiva CSRF, así que los formularios se envían sin token. Un test aparte vuelve a activar CSRF para comprobar la protección |
| **Interfaz (E2E)** | `tests/e2e/` | Tres flujos en un navegador real (§4.5) | pytest-playwright con Chromium sin interfaz (*headless*) contra un servidor local |

### 3.2 Herramientas

| Herramienta | Uso | Estado |
|---|---|---|
| **pytest** | Ejecutar los tests, fixtures y marcadores | Ya está en `requirements.txt` (`pytest==9.0.1`) |
| **pytest-cov** | Cobertura de líneas y **ramas** (`--cov-branch`) | Aprobada. Se añadirá a `requirements.txt` con la versión fijada en un paso posterior |
| **pytest-playwright** | Pruebas de interfaz | Aprobada. Se añadirá a `requirements.txt` con la versión fijada. El navegador se instala aparte con `playwright install chromium` (lo ejecuta el alumno). Hay que comprobar que es compatible con Python 3.14 |
| Cliente de pruebas de Flask | Pruebas de integración | Viene con Flask; no es una dependencia nueva |
| `threading` y `werkzeug.serving` | Servidor local para las pruebas E2E | Biblioteca estándar y Werkzeug (ya instalado con Flask) |
| freezegun, pytest-randomly | — | **No se usan** (decisión del alumno) |

### 3.3 Marcadores de pytest

Cada test llevará un marcador de prioridad, para poder ejecutar solo los de prioridad alta (criterio de §7):

- `@pytest.mark.alta`, `@pytest.mark.media`, `@pytest.mark.baja`
- `@pytest.mark.e2e` para los tests de Playwright, que se excluyen de la ejecución normal y del cálculo de cobertura.

**Decisión del alumno:** se aceptan los marcadores `alta`, `media`, `baja` y `e2e`. Se registrarán en un archivo de configuración de pytest (`pytest.ini` o la sección equivalente), que se pedirá en su propio paso.

---

## 4. Entorno de pruebas

### 4.1 Aplicación y base de datos

- La aplicación se crea siempre con `create_app(TestConfig)`; nunca con `Config`.
- **BD nueva en cada test:** una fixture abre el contexto de aplicación, ejecuta `db.create_all()`, entrega la aplicación al test y al terminar ejecuta `db.session.remove()` y `db.drop_all()`. Ningún test depende de otro ni del orden en que se ejecuten.
- **Test del entorno** (`T-ENT-01`, prioridad alta, en el archivo propio `tests/test_entorno.py`): comprueba que `TestConfig.SQLALCHEMY_DATABASE_URI == "sqlite:///:memory:"`, que `TESTING` es `True` y que la URI de la aplicación creada no apunta a `instance/reservasalas.db`.

### 4.2 Datos propios (sin `seed.py`)

Las fixtures de `tests/conftest.py` crean sus propios datos, pequeños y conocidos:

| Fixture | Contenido |
|---|---|
| `horario` | Las 7 filas de `HorarioApertura` según RN-02: lunes a viernes de 08:00 a 20:00, sábado de 09:00 a 14:00, domingo cerrado. **Sin esta fixture, RN-02 responde "cerrado" a todo** |
| `socio`, `otro_socio`, `admin` | Usuarios activos con contraseña conocida. Un usuario `inactivo` para RF-01 |
| `sala` | Sala activa de aforo 6 (cuadra con el ejemplo de RN-03) |
| `sala_pequena`, `sala_inactiva` | Sala de aforo 2 y sala desactivada (RN-08) |
| `equipamientos` | Proyector y Pizarra, asignados de forma que el filtro Y de RF-02 se pueda distinguir de un filtro O |
| `crear_reserva_bd(...)` | Función auxiliar que inserta una reserva **directamente en la BD**, sin pasar por el servicio. Se usa para reservas pasadas, en curso o a menos de 24 h |

### 4.3 Control del reloj

**Pruebas unitarias.** El servicio se crea con un momento fijo:

```python
AHORA = datetime(2027, 3, 1, 15, 0)   # lunes 1 de marzo de 2027, 15:00
servicio = ReservaService(ahora=AHORA)
```

Días de referencia derivados de `AHORA`:

| Día | Fecha | Uso |
|---|---|---|
| Lunes (hoy) | 2027-03-01 | RN-04 ("hoy a las 14:00 / 16:00") |
| Martes | 2027-03-02 | Laborable de 08:00 a 20:00. Exactamente 24 h = martes a las 15:00 |
| Sábado | 2027-03-06 | Horario de 09:00 a 14:00 |
| Domingo | 2027-03-07 | Cerrado |

**Pruebas de integración.** Las rutas crean `ReservaService()` sin `ahora` y usan `datetime.now()` y `date.today()`. **No se modifican las rutas de `app/`.** En su lugar:

- Una función auxiliar `proximo_dia_semana(dia_semana, dias_minimos=30)` devuelve la primera fecha que cae en ese día de la semana (0 = lunes … 6 = domingo) y está al menos a `dias_minimos` días de hoy. Así la reserva queda siempre en el futuro, a más de 24 h, y en un día con el horario esperado, con independencia de cuándo se ejecute el test.
- Las reservas pasadas, en curso o a menos de 24 h se insertan directamente en la BD con `crear_reserva_bd(...)`.
- Las rutas que aceptan `?dia=` reciben siempre una fecha explícita. Así ninguna comprobación depende de "hoy" y un test que se ejecute cerca de medianoche no cambia de resultado.

### 4.4 Estructura de carpetas

```
tests/
├── conftest.py                  (app, cliente, BD por test, datos, funciones auxiliares)
├── test_entorno.py              (T-ENT-01: TestConfig usa una BD en memoria)
├── unit/
│   ├── test_rn_01_05.py
│   ├── test_rn_06_08.py
│   ├── test_servicio.py
│   └── test_formularios_auth.py
├── integration/
│   ├── test_auth.py
│   ├── test_reservas.py
│   ├── test_salas.py
│   └── test_admin.py
└── e2e/
    ├── conftest.py              (servidor local y BD en fichero temporal)
    └── test_flujos.py
```

### 4.5 Entorno de las pruebas de interfaz (E2E)

- **Servidor:** la aplicación se arranca en un hilo con `werkzeug.serving.make_server` en `127.0.0.1`, con el puerto `0` para que el sistema asigne uno libre. Así no hay conflictos si otro programa usa el 5000.
- **BD:** una subclase de `TestConfig` **definida dentro de `tests/e2e/conftest.py`** usa un fichero SQLite en la carpeta temporal de pytest (`tmp_path`), porque el servidor y el test se ejecutan en hilos distintos. Esa subclase **reactiva CSRF**, para probar el flujo real. No se toca `app/config.py`.
- **Navegador:** Chromium sin interfaz. Se usan las esperas automáticas de Playwright (`expect(...)`), nunca `sleep`.
- **Red:** `base.html` carga Bootstrap desde `cdn.jsdelivr.net`. Para que los tests no dependan de Internet, las peticiones a ese CDN se bloquean con `page.route(...)` (decisión del alumno). Por eso las páginas se ven sin estilos en estas pruebas, lo cual es esperado. Los flujos no dependen del JavaScript de Bootstrap. El tamaño de la ventana es de escritorio, para que el menú no aparezca plegado.
- **Diálogo `confirm()`:** al desactivar una sala, el test acepta el diálogo con `page.on("dialog", ...)` y comprueba su texto.

### 4.6 Fuentes de inestabilidad y cómo se controlan

| Fuente | Control |
|---|---|
| Reloj del sistema | `ahora` fijo en las unitarias. Fechas relativas y lejanas, e inserción directa en la BD, en las de integración (§4.3) |
| Día de la semana (domingo cerrado, sábado corto) | `proximo_dia_semana(...)` devuelve siempre un día concreto |
| Cambio de día durante la ejecución | `?dia=` explícito y fechas a 30 días o más |
| Zona horaria (decisión 1, horas *naive*) | Las unitarias no dependen de ella. En integración no se usan horas cercanas a la medianoche |
| BD real `instance/reservasalas.db` | `create_app(TestConfig)` siempre, más el test `T-ENT-01` |
| Estado compartido entre tests | BD nueva por test, cliente nuevo por test, sin variables globales |
| Datos del seed | Datos propios en las fixtures (§4.2) |
| Sesión de Flask-Login | Una función auxiliar `iniciar_sesion(cliente, email, password)` en cada test que la necesite |
| Playwright: navegador, puertos, red y tiempos | §4.5 |

### 4.7 Comandos (los ejecuta el alumno)

```bash
pip install -r requirements.txt
playwright install chromium

# Unitarias e integración con cobertura de ramas (sin E2E)
pytest -m "not e2e" --cov=app --cov-branch --cov-report=term-missing

# Solo los de prioridad alta (criterio de aceptación)
pytest -m alta

# Pruebas de interfaz
pytest -m e2e
```

---

## 5. Casos límite imprescindibles

Las horas de las pruebas unitarias se refieren a los días de §4.3. "Mensaje" es el texto exacto de `docs/diseno.md` §5.1.

> **Casos añadidos tras medir la cobertura (paso 5 de §8).** Son 15 casos, repartidos en §5.7, §5.11, §5.12 y §5.14. Su ID es el id de pytest que usa el test, que es descriptivo, en vez de una numeración nueva (decisión del alumno). Entre paréntesis se indican el archivo de test y la prioridad.
>
> **Mensajes que no están en `docs/diseno.md`.** El diseño no da el texto de estos mensajes, así que los tests los toman del código:
> - **`ReservaService.cancelar_reserva`** (`app/services/reserva_service.py`): "Solo puedes cancelar tus propias reservas", "La reserva ya está cancelada" y "No se puede cancelar una reserva que ya ha terminado" (RN07-06, RN07-07, RN07-10 y `RF-10-admin-no-cancela-*`).
> - **Avisos del listado de reservas del admin** (`app/blueprints/admin.py`): "La fecha no es válida; se muestra el día de hoy." y "La sala indicada no existe; se muestran todas." (§5.14).
> - **Motivo de la reserva** (`app/forms.py`): "El motivo debe tener entre 3 y 200 caracteres." La decisión 17 solo fija el rango (`RF-04-formulario-motivo-de-2`).

### 5.1 RN-01: solapes (`tests/unit/test_rn_01_05.py`)

Existe una reserva activa el martes de 10:00 a 11:00 en la sala.

| ID | Nueva reserva | Esperado |
|---|---|---|
| RN01-01 | 11:00–12:00 (empieza cuando termina la otra) | ✅ |
| RN01-02 | 09:00–10:00 (termina cuando empieza la otra) | ✅ |
| RN01-03 | 10:30–11:30 | ❌ "La sala ya está reservada entre 10:00 y 11:00" |
| RN01-04 | 09:30–10:30 | ❌ mismo mensaje |
| RN01-05 | 09:00–12:00 (contiene a la otra) | ❌ mismo mensaje |
| RN01-06 | 10:00–11:00 (idéntica) | ❌ mismo mensaje |
| RN01-07 | 10:00–11:00 cuando la existente está **cancelada** | ✅ |
| RN01-08 | 10:00–11:00 en **otra sala** | ✅ |
| RN01-09 | Hay dos reservas que solapan (10:00–11:00 y 11:30–12:30); nueva 10:30–12:00 | ❌ el mensaje cita la **primera** por hora de inicio (10:00–11:00) |
| RN01-10 | Con `reserva_excluida_id` igual a la reserva existente | ✅ (decisión 8) |

### 5.2 RN-02: horario (`tests/unit/test_rn_01_05.py`)

| ID | Caso | Esperado |
|---|---|---|
| RN02-01 | Martes 08:00–10:00 | ✅ |
| RN02-02 | Martes 18:00–20:00 | ✅ |
| RN02-03 | Martes 07:30–08:30 | ❌ "Fuera del horario de apertura (08:00–20:00)" |
| RN02-04 | Martes 19:30–20:30 | ❌ mismo mensaje |
| RN02-05 | Sábado 12:00–14:00 | ✅ |
| RN02-06 | Sábado 13:30–14:30 | ❌ "Fuera del horario de apertura (09:00–14:00)" |
| RN02-07 | Domingo, cualquier hora | ❌ "El coworking está cerrado ese día" |
| RN02-08 | Reserva que empieza el martes y termina el miércoles (cruza la medianoche) | ❌ fuera de horario |
| RN02-09 | Día sin fila en `HorarioApertura` | ❌ "El coworking está cerrado ese día" |

### 5.3 RN-03: aforo (`tests/unit/test_rn_01_05.py`)

Sala de aforo 6.

| ID | Asistentes | Esperado |
|---|---|---|
| RN03-01 | 6 | ✅ |
| RN03-02 | 1 | ✅ |
| RN03-03 | 7 | ❌ "Supera el aforo máximo (6)" |
| RN03-04 | 0 | ❌ "Debe haber al menos 1 asistente" |
| RN03-05 | −1 | ❌ "Debe haber al menos 1 asistente" |

### 5.4 RN-04: pasado (`tests/unit/test_rn_01_05.py`)

`AHORA` = lunes 15:00.

| ID | Inicio | Esperado |
|---|---|---|
| RN04-01 | Lunes 16:00 | ✅ |
| RN04-02 | Lunes 14:00 | ❌ "No se puede reservar en el pasado" |
| RN04-03 | Exactamente `AHORA` (lunes 15:00) | ❌ (decisión 3: debe ser **posterior**) |
| RN04-04 | `AHORA` + 1 minuto | ✅ en `_validar_no_pasado` |

### 5.5 RN-05: duración y minutos (`tests/unit/test_rn_01_05.py`)

| ID | Caso | Esperado |
|---|---|---|
| RN05-01 | 09:00–09:30 (mínimo) | ✅ |
| RN05-02 | 09:00–13:00 (exactamente 4 h) | ✅ |
| RN05-03 | 09:00–10:30 | ✅ |
| RN05-04 | 09:00–13:30 (4 h 30 min) | ❌ "Duración máxima 4 h" |
| RN05-05 | 09:00–14:00 (ejemplo del diseño) | ❌ "Duración máxima 4 h" |
| RN05-06 | 10:00–10:00 (fin igual al inicio) | ❌ "La hora de fin debe ser posterior a la de inicio" |
| RN05-07 | 10:00–09:00 | ❌ mismo mensaje |
| RN05-08 | 09:00–10:15 | ❌ "Las horas deben ser en punto o y media" |
| RN05-09 | Inicio con segundos (09:00:01) | ❌ "Las horas deben ser en punto o y media" |

### 5.6 RN-06: límite de reservas (`tests/unit/test_rn_06_08.py`)

| ID | Caso | Esperado |
|---|---|---|
| RN06-01 | Socio con 2 reservas activas futuras crea la 3.ª | ✅ |
| RN06-02 | Socio con 3 crea la 4.ª | ❌ "Has alcanzado el máximo de 3 reservas activas" |
| RN06-03 | Una de las 3 está **en curso** (fin posterior a `AHORA`) | Cuenta → ❌ |
| RN06-04 | Una de las 3 tiene `fin == AHORA` | No cuenta → ✅ |
| RN06-05 | Una de las 3 está **cancelada** | No cuenta → ✅ |
| RN06-06 | Una de las 3 es **pasada** | No cuenta → ✅ |
| RN06-07 | Admin con 3 o más reservas | ✅ (sin límite) |
| RN06-08 | Socio con 3, excluyendo una con `reserva_excluida_id` | ✅ (decisión 8) |
| RN06-09 | Las reservas de **otro socio** no cuentan | ✅ |

### 5.7 RN-07: antelación y cancelación (`tests/unit/test_rn_06_08.py`, `tests/unit/test_servicio.py` y `tests/integration/test_admin.py`)

Reserva del socio el martes a las 15:00 (`AHORA` = lunes 15:00).

| ID | Caso | Esperado |
|---|---|---|
| RN07-01 | Socio cancela con exactamente 24 h | ✅ (decisión 9: inclusive) |
| RN07-02 | Socio cancela con 24 h − 1 s (`AHORA` = lunes 15:00:01) | ❌ "Solo se puede cancelar con 24 h de antelación" |
| RN07-03 | Socio cancela una reserva **en curso** | ❌ mismo mensaje |
| RN07-04 | Socio cancela una reserva **pasada** | ❌ mismo mensaje |
| RN07-05 | `_validar_antelacion(..., accion="modificar")` con menos de 24 h | ❌ "Solo se puede modificar con 24 h de antelación" (único caso de RF-11) |
| RN07-06 | Socio cancela una reserva **ajena** | ❌ "Solo puedes cancelar tus propias reservas" |
| RN07-07 | Cancelar una reserva ya cancelada (socio o admin) | ❌ "La reserva ya está cancelada" |
| RN07-08 | Admin cancela una reserva a menos de 24 h | ✅ |
| RN07-09 | Admin cancela una reserva **en curso** | ✅ |
| RN07-10 | Admin cancela una reserva con `fin == AHORA` | ❌ "No se puede cancelar una reserva que ya ha terminado" |
| RN07-11 | Tras cancelar: `estado == "cancelada"`, `cancelada_en == AHORA`, `cancelada_por_id` = quien cancela y la fila **sigue en la BD** | ✅ |
| `RF-10-admin-no-cancela-reserva-terminada` | El admin cancela por la ruta una reserva que terminó hace 1 h (`test_admin.py`, alta) | ❌ "No se puede cancelar una reserva que ya ha terminado"; la reserva sigue activa y sin `cancelada_por_id` |
| `RF-10-admin-no-cancela-reserva-ya-cancelada` | El admin cancela por la ruta una reserva que ya canceló el socio (`test_admin.py`, alta) | ❌ "La reserva ya está cancelada"; no cambian ni el estado ni `cancelada_por_id` |

### 5.8 RN-08: sala desactivada (`tests/unit/test_rn_06_08.py` y `tests/integration/test_admin.py`)

| ID | Caso | Esperado |
|---|---|---|
| RN08-01 | Reservar en una sala desactivada | ❌ "La sala no está disponible" |
| RN08-02 | Desactivar una sala con reservas futuras | Las reservas siguen activas (decisión 11) |
| RN08-03 | Reactivar la sala y reservar | ✅ |

### 5.9 `crear_reserva` y decisión 6 (`tests/unit/test_servicio.py`)

| ID | Caso | Esperado |
|---|---|---|
| SRV-01 | Reserva válida | Se guarda y se devuelve con `estado == "activa"` y `creada_en == AHORA` |
| SRV-02 | Error de minutos y además sala inactiva y aforo superado | `ErrorReserva` con **solo** "Las horas deben ser en punto o y media" |
| SRV-03 | Fin no posterior al inicio y además otras reglas incumplidas | **Solo** el mensaje del fin |
| SRV-04 | Sala inactiva, en el pasado y aforo superado (formato correcto) | **Los tres** mensajes juntos |
| SRV-05 | Cualquier error | La reserva **no** se guarda (la tabla no cambia) |
| SRV-06 | `ErrorReserva("texto")` y `ErrorReserva([...])` | `mensajes` es siempre una lista |
| SRV-07 | `consultar_ocupacion`: excluye canceladas y otras salas; ordena por inicio; incluye una reserva que cruza la medianoche en ambos días; acepta `date` y `datetime` | ✅ |

### 5.10 Ocupación (RF-03) (`tests/integration/test_salas.py`)

| ID | Caso | Esperado |
|---|---|---|
| OCU-01 | Reserva 10:00–11:00 | Ocupa las franjas de 10:00 y 10:30, **no** la de 11:00 |
| OCU-02 | Rejilla de un martes | 24 franjas (08:00–20:00) |
| OCU-03 | Rejilla de un sábado | 10 franjas (09:00–14:00) |
| OCU-04 | Domingo | Se muestra "Cerrado" |
| OCU-05 | Socio, reserva ajena | Solo "Ocupado"; ni el nombre del titular ni el motivo aparecen en el HTML |
| OCU-06 | Socio, reserva propia | "Tu reserva" |
| OCU-07 | Admin | Titular y motivo |
| OCU-08 | Socio accede a una sala desactivada | 404; el admin sí puede verla |
| OCU-09 | `?dia=no-es-fecha` | Aviso "La fecha no es válida…" y se muestra hoy |

### 5.11 Seguridad (`tests/integration/test_auth.py`, `tests/integration/test_admin.py` y `tests/unit/test_formularios_auth.py`)

| ID | Caso | Esperado |
|---|---|---|
| SEG-01 | Ruta protegida sin sesión | Redirección (302) al login |
| SEG-02 | Socio en cualquier ruta de `/admin/` | 403 |
| SEG-03 | `GET /logout` | 405 |
| SEG-04 | `POST /logout` con sesión | Cierra la sesión y redirige al login |
| SEG-05 | `_es_ruta_interna`: `//otro.com`, `https://otro.com`, `/\otro.com`, vacío y `None` | `False` |
| SEG-06 | `_es_ruta_interna("/salas/")` | `True` |
| SEG-07 | Login con `next=https://otro.com` | Redirige al listado de salas, no a la web externa |
| SEG-08 | Email con mayúsculas y espacios (`  ANA@Coworking.TEST `) | Inicia sesión |
| SEG-09 | Contraseña incorrecta o email inexistente | "Email o contraseña incorrectos" (el mismo mensaje en los dos casos) |
| SEG-10 | Usuario con `activo = False` y contraseña correcta | "Cuenta desactivada" y no inicia sesión |
| SEG-11 | POST sin token con CSRF **activado** (subclase de `TestConfig` con `WTF_CSRF_ENABLED = True`) | Rechazado (400) |
| SEG-12 | Socio cancela por la ruta una reserva ajena | 404 (no revela que existe) |
| **SEG-13** | **Regresión XSS (paso 9a-1):** el admin abre `/admin/salas` con una sala cuyo nombre intenta romper el `confirm()` (detalle en §5.11.1) | El nombre sale escapado y no ejecuta código. **Prioridad alta** |
| `dec15-sesion-abierta-cuenta-desactivada-listado`, `dec15-sesion-abierta-cuenta-desactivada-mis-reservas` | Decisión 15: el socio inicia sesión y después se desactiva su cuenta; pide el listado de salas o "Mis reservas" (`test_auth.py`, alta) | Redirige (302) al login y la sesión queda cerrada |
| `RF-01-next-interno-mis-reservas` | Login con `next=/reservas/mis-reservas` (`test_auth.py`, media) | Redirige a esa ruta (la otra cara de SEG-07) |
| `RF-01-get-formulario-de-login` | `GET /login` sin sesión (`test_auth.py`, baja) | 200 con el formulario (campos `email` y `password`) |
| `RF-01-login-con-sesion-redirige-al-listado` | Usuario con sesión que entra en `/login` (`test_auth.py`, baja) | Redirige (302) al listado de salas |

#### 5.11.1 Detalle de SEG-13

Los valores van en un bloque de código porque las barras verticales `|` del nombre romperían una tabla de Markdown.

```text
Nombre de la sala (insertada directamente en la BD):
    x')||alert(1)||('

NO debe aparecer en ninguna parte del HTML (texto literal, con comillas simples sin escapar):
    x')||alert(1)||('

Dentro del atributo onsubmit, tojson convierte cada comilla simple en \u0027:
    x\u0027)||alert(1)||(\u0027

En el texto del enlace, el escape automático de Jinja convierte cada comilla simple en &#39;:
    x&#39;)||alert(1)||(&#39;
```

La comprobación se hace sobre el texto de la respuesta (`respuesta.get_data(as_text=True)`). En el código del test conviene escribir la cadena esperada como cadena *raw* (`r"x\u0027)||alert(1)||(\u0027"`) para que Python no convierta `\u0027` en una comilla.

### 5.12 Formularios (`tests/unit/test_formularios_auth.py`)

| ID | Caso | Esperado |
|---|---|---|
| FRM-01 | `_opciones_hora()` | Empieza en 08:00, termina en 20:00, pasos de 30 min, 25 opciones |
| FRM-02 | `ReservaForm`: motivo de 2 y de 201 caracteres; motivo solo con espacios | ❌. Con 3 y con 200 caracteres ✅ |
| FRM-03 | `ReservaForm`: asistentes 0 | ❌ "Debe haber al menos 1 asistente." |
| FRM-04 | `SalaForm`: nombre de 1 y de 61 caracteres; aforo 0 y 51; descripción de 501 caracteres | ❌. Valores límite válidos (2, 60, 1, 50, 500) ✅ |
| FRM-05 | `LoginForm`: email sin `@`, email de 121 caracteres | ❌ |
| FRM-06 | `_a_hora("09:30")` y `_a_hora(time(9, 30))` | `time(9, 30)` |
| FRM-07 | Admin crea una sala con un nombre que ya existe con otras mayúsculas | "Ya existe una sala con ese nombre." (en `tests/integration/test_admin.py`) |
| `FRM-07-editar-con-nombre-de-otra-sala` | Admin edita una sala y le pone el nombre de otra con otras mayúsculas (`test_admin.py`, media) | "Ya existe una sala con ese nombre." y la sala conserva su nombre |
| `FRM-07-editar-conservando-su-propio-nombre` | Admin edita una sala sin cambiarle el nombre (`test_admin.py`, media) | Se guarda (302): la sala que se edita no cuenta como repetida |
| `RF-04-formulario-motivo-de-2` | Alta de reserva por la ruta con un motivo de 2 caracteres y el resto de datos válidos (`test_reservas.py`, media) | 200; "El motivo debe tener entre 3 y 200 caracteres." junto al campo, que conserva lo escrito; no se llega al servicio y no se guarda ninguna reserva |

### 5.13 Flujos de interfaz (`tests/e2e/test_flujos.py`, prioridad baja)

| ID | Flujo | Esperado |
|---|---|---|
| E2E-01 | El socio inicia sesión → abre una sala → "Reservar" → rellena un día laborable lejano → guarda | Aparece "Reserva creada correctamente." y la reserva figura en "Próximas" de "Mis reservas" |
| E2E-02 | El socio intenta reservar en una sala de aforo 2 con 5 asistentes | El formulario se vuelve a mostrar con "Supera el aforo máximo (2)" y conserva lo escrito |
| E2E-03 | El admin inicia sesión → "Gestionar salas" → "Desactivar" → acepta el `confirm()` | El texto del diálogo cita la sala, aparece el mensaje de desactivación y la sala figura como "Inactiva" |

### 5.14 Administración de salas y reservas (RF-08, RF-10) (`tests/integration/test_admin.py`)

Casos añadidos tras medir la cobertura. El listado de reservas se pide con un `?dia=` explícito, salvo en el caso del día no válido, que solo comprueba el aviso para no depender de la fecha de hoy (§4.3).

| ID | Caso | Esperado |
|---|---|---|
| `RF-08-editar-precarga-equipamiento` | El admin abre la edición de una sala que solo tiene Proyector (media) | La casilla del Proyector sale marcada y la de la Pizarra no |
| `RF-10-admin-cancela-sin-filtro-de-sala` | El admin cancela una reserva sin `sala_id` en el filtro (media) | Vuelve al listado solo con `dia` |
| `RF-10-listado-dia-no-valido` | `?dia=no-es-fecha` (baja) | Aviso "La fecha no es válida; se muestra el día de hoy." |
| `RF-10-listado-sala-id-no-numerico`, `RF-10-listado-sala-inexistente` | `sala_id=abc` o `sala_id=9999`, con un día explícito (baja) | Aviso "La sala indicada no existe; se muestran todas." y se ven las reservas de todas las salas |

---

## 6. Matriz de trazabilidad

### 6.1 Requisitos y reglas → archivos de test

| Requisito / regla | Prioridad | Unitarias | Integración | E2E |
|---|---|---|---|---|
| RF-01 Login y logout (y decisión 15: cuenta desactivada, también con la sesión abierta) | Alta / media / baja | `test_formularios_auth.py` | `test_auth.py` | `test_flujos.py` (como paso previo) |
| RF-02 Listado y filtros | Baja | — | `test_salas.py` | — |
| RF-03 Ocupación | Media | `test_servicio.py` (`consultar_ocupacion`) | `test_salas.py` | `test_flujos.py` (E2E-01) |
| RF-04 Crear reserva | Media | `test_servicio.py` | `test_reservas.py` | `test_flujos.py` (E2E-01, E2E-02) |
| RF-05 Validar con RN y mensajes | Alta | `test_rn_01_05.py`, `test_rn_06_08.py`, `test_servicio.py` | `test_reservas.py` | `test_flujos.py` (E2E-02) |
| RF-06 Mis reservas | Media | — | `test_reservas.py` | `test_flujos.py` (E2E-01) |
| RF-07 Cancelar (socio) | Alta | `test_rn_06_08.py`, `test_servicio.py` | `test_reservas.py` | — |
| RF-08 Gestión de salas | Media | — | `test_admin.py` (incluida la edición: precarga de equipamiento y nombre repetido) | `test_flujos.py` (E2E-03) |
| RF-10 Reservas (admin) | Alta / media / baja | `test_servicio.py` | `test_admin.py` (incluidas la cancelación rechazada y el filtro no válido) | — |
| RF-11 Modificar | Fuera de alcance | `test_rn_06_08.py` (solo RN07-05) | — | — |
| RN-01 Solapes | Alta | `test_rn_01_05.py` | `test_reservas.py` | — |
| RN-02 Horario | Alta | `test_rn_01_05.py` | — | — |
| RN-03 Aforo | Alta | `test_rn_01_05.py` | — | `test_flujos.py` (E2E-02) |
| RN-04 Pasado | Alta | `test_rn_01_05.py` | — | — |
| RN-05 Duración | Alta | `test_rn_01_05.py` | — | — |
| RN-06 Máximo 3 | Alta | `test_rn_06_08.py` | `test_reservas.py` | — |
| RN-07 24 h | Alta | `test_rn_06_08.py`, `test_servicio.py` | `test_reservas.py`, `test_admin.py` (`RF-10-admin-no-cancela-*`) | — |
| RN-08 Sala desactivada | Alta | `test_rn_06_08.py` | `test_admin.py` | `test_flujos.py` (E2E-03) |
| RNF-05 Seguridad (roles, CSRF, redirección, XSS) | Alta / media | `test_formularios_auth.py` | `test_auth.py`, `test_admin.py`, `test_reservas.py` | — |
| Entorno (`TestConfig` en memoria) | Alta | `tests/test_entorno.py` (T-ENT-01) | — | — |

### 6.2 Archivos de test → contenido

| Archivo | Contenido | Casos |
|---|---|---|
| `tests/unit/test_rn_01_05.py` | `_validar_solape`, `_validar_horario`, `_validar_aforo`, `_validar_no_pasado`, `_validar_duracion` | RN01-*, RN02-*, RN03-*, RN04-*, RN05-* |
| `tests/unit/test_rn_06_08.py` | `_validar_limite_reservas`, `_validar_antelacion`, `_validar_sala_activa` | RN06-*, RN07-01 a 05, RN08-01 |
| `tests/test_entorno.py` | Configuración de pruebas (`TestConfig`) | T-ENT-01 |
| `tests/unit/test_servicio.py` | `crear_reserva`, `cancelar_reserva`, `consultar_ocupacion` y `ErrorReserva` | SRV-*, RN07-06 a 11 |
| `tests/unit/test_formularios_auth.py` | Formularios y `_es_ruta_interna` | FRM-01 a 06, SEG-05, SEG-06 |
| `tests/integration/test_auth.py` | Login, logout, `next` externo e interno, cuenta desactivada (al iniciar sesión y con la sesión abierta), página de login, CSRF activado | SEG-01, 03, 04, 07 a 11; `dec15-sesion-abierta-cuenta-desactivada-listado`, `dec15-sesion-abierta-cuenta-desactivada-mis-reservas`, `RF-01-next-interno-mis-reservas`, `RF-01-get-formulario-de-login`, `RF-01-login-con-sesion-redirige-al-listado` |
| `tests/integration/test_reservas.py` | Alta por la ruta (con un caso de RN-01, otro de RN-06 y un error de formato del formulario), "Mis reservas", cancelación del socio (a menos de 24 h, insertada en la BD), reserva ajena | SEG-12, los flujos de RF-04, RF-06 y RF-07, y `RF-04-formulario-motivo-de-2` |
| `tests/integration/test_salas.py` | Listado y filtro Y, ocupación y privacidad, `?dia=` no válido | OCU-* |
| `tests/integration/test_admin.py` | 403 al socio, salas (alta, edición con precarga del equipamiento, nombre repetido al crear y al editar, desactivar, reactivar), listado de reservas con filtro (también no válido), cancelación por el admin (con y sin filtro de sala, y rechazada si la reserva terminó o ya estaba cancelada), regresión XSS | SEG-02, **SEG-13**, RN08-02, RN08-03, FRM-07; `RF-10-admin-no-cancela-reserva-terminada`, `RF-10-admin-no-cancela-reserva-ya-cancelada`, `RF-08-editar-precarga-equipamiento`, `FRM-07-editar-con-nombre-de-otra-sala`, `FRM-07-editar-conservando-su-propio-nombre`, `RF-10-admin-cancela-sin-filtro-de-sala`, `RF-10-listado-dia-no-valido`, `RF-10-listado-sala-id-no-numerico`, `RF-10-listado-sala-inexistente` |
| `tests/e2e/test_flujos.py` | Tres flujos en el navegador | E2E-01 a 03 |

---

## 7. Criterios de aceptación

1. **Pasan todos los tests de prioridad alta** (`pytest -m alta`).
2. **Cobertura con ramas** (`--cov-branch`). Por decisión del alumno se mide **sin E2E**, solo con `tests/test_entorno.py`, las unitarias y las de integración (`pytest -m "not e2e"`):
   - **≥ 90 %** en `app/services/reserva_service.py`;
   - **≥ 80 %** en el conjunto de `app/`.
3. Los tests de prioridad media y baja, y los E2E, se ejecutan y sus fallos se documentan. Si alguno falla, no bloquea la aceptación, pero se analiza con el procedimiento de §7.1.

### 7.1 Qué hacer cuando un test falla

Antes de corregir nada se decide **si el error es del test o de la aplicación**, contrastándolo con `docs/diseno.md`:

1. Se localiza la regla o el requisito del diseño (sección, RN o RF, decisión de §11).
2. Se compara el resultado esperado por el test con lo que dice el diseño:
   - Si el **test** no coincide con el diseño → se corrige el test.
   - Si la **aplicación** no coincide con el diseño → se corrige la aplicación, en una petición aparte y solo en el archivo afectado.
   - Si el **diseño** es ambiguo o no contempla el caso → se pregunta al alumno y, si procede, se añade una decisión a §11 antes de tocar código.
3. Se anota en el registro de prompts de la Actividad 2: test, resultado esperado, resultado obtenido, referencia al diseño, veredicto (test, aplicación o diseño) y corrección aplicada.

---

## 8. Orden de trabajo previsto

Cada punto es una petición independiente, que el alumno revisa y aprueba antes de pasar al siguiente:

1. Añadir `pytest-cov` y `pytest-playwright` con versión fijada a `requirements.txt` y registrar los marcadores de pytest.
2. `tests/conftest.py` (fixtures y funciones auxiliares de §4) y, en otra petición, `tests/test_entorno.py` (T-ENT-01).
3. Pruebas unitarias, un archivo por petición, empezando por `test_rn_01_05.py`.
4. Pruebas de integración, un archivo por petición.
5. Medir la cobertura y completar los huecos que falten para llegar a los umbrales de §7.
6. `tests/e2e/conftest.py` y `tests/e2e/test_flujos.py`.
