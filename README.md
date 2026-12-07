# ReservaSalas

Aplicación web para reservar las salas de reuniones de un coworking ficticio
("Coworking Núcleo", en Quito). Los socios consultan las salas, ven su
ocupación y las reservan por franjas de 30 minutos. El sistema rechaza
automáticamente las reservas incompatibles: solapes, fuera de horario, aforo
superado, fechas pasadas o cancelaciones tardías. Un administrador gestiona
las salas y todas las reservas.

Proyecto académico (Actividad 1, UNIR). Todo el código lo ha generado un
asistente de IA (Claude Code en modo Manual) bajo la supervisión del alumno.
El diseño completo está en [docs/diseno.md](docs/diseno.md), los diagramas en
[docs/diagramas.md](docs/diagramas.md) y el registro de prompts en
[docs/registro_prompts.md](docs/registro_prompts.md).

## Requisitos

- Python 3.12 o superior.
- Conexión a internet para cargar Bootstrap desde su CDN (ver
  [Limitaciones conocidas](#limitaciones-conocidas)).

No necesita servicios externos ni claves de API: la base de datos es un
fichero SQLite local.

## Instalación

Desde la raíz del proyecto:

```bash
python -m venv .venv
```

Activa el entorno virtual:

- Windows (PowerShell): `.venv\Scripts\Activate.ps1`
- Windows (cmd): `.venv\Scripts\activate.bat`
- macOS / Linux: `source .venv/bin/activate`

Instala las dependencias (versiones fijadas):

```bash
pip install -r requirements.txt
```

## Carga de datos de ejemplo

```bash
python seed.py
```

Crea la base de datos en `instance/reservasalas.db` y carga los usuarios de
prueba, 4 equipamientos, 5 salas (aforos 2, 4, 6, 10 y 20), el horario de
apertura y 8 reservas en días laborables de las próximas dos semanas.

> **Atención:** `seed.py` borra todas las tablas y las vuelve a crear, así que
> se pierden los datos que hubiera.

## Arranque

```bash
python run.py
```

Abre <http://127.0.0.1:5000> en el navegador.

`SECRET_KEY` se lee de la variable de entorno del mismo nombre. Si no está
definida, se usa un valor por defecto **solo para desarrollo**.

## Credenciales de prueba

| Rol | Nombre | Email | Contraseña |
|---|---|---|---|
| Administrador | Administración | `admin@coworking.test` | `Admin123!` |
| Socia | Ana López | `ana@coworking.test` | `Socio123!` |
| Socio | Luis Pérez | `luis@coworking.test` | `Socio123!` |

Con los datos del seed, Ana tiene 2 reservas activas (puede crear una más) y
Luis tiene 3 (ya ha alcanzado el máximo de RN-06).

## Funcionalidades implementadas

| ID | Funcionalidad |
|---|---|
| RF-01 | Inicio y cierre de sesión con email y contraseña. Las cuentas desactivadas no pueden entrar y pierden la sesión abierta |
| RF-02 | Listado de salas activas con aforo y equipamiento; filtro por aforo mínimo y por equipamiento (la sala debe tenerlos todos) |
| RF-03 | Detalle de sala con la ocupación de un día en franjas de 30 min. El socio solo ve "Tu reserva" u "Ocupado"; el admin ve titular y motivo |
| RF-04 | Crear una reserva (fecha, hora de inicio y fin, asistentes y motivo) |
| RF-05 | Validación de las reglas RN-01 a RN-06 y RN-08, con todos los mensajes a la vez |
| RF-06 | "Mis reservas" en tres secciones: Próximas, Pasadas y Canceladas |
| RF-07 | Cancelar una reserva propia hasta 24 h antes del inicio (RN-07) |
| RF-08 | Alta, edición, desactivación y reactivación de salas, con su equipamiento. Las salas nunca se borran |
| RF-10 | Listado de todas las reservas de un día, con filtro opcional por sala, y cancelación de cualquier reserva activa que no haya terminado |

Reglas de negocio aplicadas en `ReservaService` (independiente de Flask):

| ID | Regla |
|---|---|
| RN-01 | Sin solapes en la misma sala; intervalos semiabiertos [inicio, fin) |
| RN-02 | Dentro del horario: L–V 08:00–20:00, S 09:00–14:00, D cerrado |
| RN-03 | Entre 1 asistente y el aforo de la sala |
| RN-04 | No se puede reservar en el pasado |
| RN-05 | Horas en :00 o :30, duración entre 30 min y 4 h |
| RN-06 | Un socio tiene como máximo 3 reservas activas futuras (el admin no tiene límite) |
| RN-07 | El socio cancela hasta 24 h antes del inicio, inclusive |
| RN-08 | No se puede reservar una sala desactivada |

Seguridad: contraseñas con hash, protección CSRF en todos los formularios POST
(incluido el cierre de sesión), consultas mediante el ORM, escape automático
de plantillas y control de rol en todas las rutas de administración.

## Fuera de alcance

No implementados en esta versión (prioridad S o C del diseño):

- **RF-09:** alta y edición del catálogo de equipamiento desde la web (el
  catálogo lo carga el seed).
- **RF-11:** modificar una reserva propia.
- **RF-12:** registro de nuevos socios (solo existen los usuarios del seed).
- **RF-13:** editar el horario de apertura desde la web.

Tampoco forman parte del MVP: pagos, notificaciones por correo, recuperación
de contraseña, reservas recurrentes, calendarios externos, API REST,
despliegue en la nube ni multilenguaje.

## Limitaciones conocidas

**Diseño y funcionamiento**

- **Hora local sin zona horaria (decisión 1):** las fechas se guardan *naive*,
  en la hora local del equipo donde se ejecuta la app (pensada para Quito,
  sin cambio de hora). En otro país se usa la hora local de ese equipo.
- **Concurrencia (decisión 7):** la validación y el guardado se hacen en la
  misma transacción, pero dos peticiones simultáneas podrían crear reservas
  solapadas o superar el límite de RN-06. Basta para un prototipo.
- **Bootstrap desde CDN:** sin conexión a internet la app funciona, pero se ve
  sin estilos.
- **Festivos:** no se contemplan.

**Pendientes de la revisión de seguridad y calidad (salvo los marcados como corregidos)**

1. Las páginas de error (token CSRF caducado, 403 y 404) son las de Werkzeug,
   en inglés.
2. ~~`app/blueprints/admin.py` conserva código sin uso (`render_template_string`
   y `PLANTILLA_EN_CONSTRUCCION`). El texto es fijo, así que no es explotable.~~
   **Corregido en la Actividad 2** (paso 5, prompt T5-5): se eliminó ese
   código sin uso.
3. El login responde más rápido cuando el email no existe, lo que permite
   deducir qué emails están registrados midiendo el tiempo.
4. Un socio que conoce la URL ve el formulario de reserva de una sala
   desactivada; RN-08 rechaza la reserva al enviarla.
5. En "Mis reservas" el botón "Cancelar" aparece también en reservas en curso
   o a menos de 24 h; al pulsarlo se muestra el error de RN-07.
6. En el seed, la reserva cancelada tiene `cancelada_en` unos microsegundos
   anterior a `creada_en`.
7. `run.py` arranca en modo `debug=True`: no debe exponerse en red.
8. Bootstrap se carga desde un CDN, lo que choca con el requisito de no
   depender de servicios externos (RNF-03).
9. Si se baja el aforo de una sala por debajo de los asistentes de una
   reserva futura, esa reserva deja de cumplir RN-03 y no se avisa.

## Pruebas

Suite automática con pytest (Actividad 2). El plan completo está en
[docs/plan_pruebas.md](docs/plan_pruebas.md), los prompts usados para
generarla en [docs/registro_prompts_act2.md](docs/registro_prompts_act2.md) y
las salidas de cada ejecución en [docs/evidencias_act2/](docs/evidencias_act2/).

### Qué se prueba y cómo está organizado

| Ubicación | Nivel | Qué cubre |
|---|---|---|
| `tests/test_entorno.py` | Entorno | Que `TestConfig` usa una BD SQLite en memoria y nunca `instance/reservasalas.db` |
| `tests/unit/` | Unitarias | Reglas RN-01 a RN-08 y métodos públicos de `ReservaService` con un reloj fijo (`ReservaService(ahora=...)`), formularios y `_es_ruta_interna` |
| `tests/integration/` | Integración | Rutas con el cliente de pruebas de Flask: login y logout, permisos (302, 403, 404, 405), CSRF, reservas, "Mis reservas", ocupación y privacidad, administración y regresión del XSS |
| `tests/e2e/` | Interfaz (E2E) | Tres flujos con Playwright en Chromium sin interfaz contra un servidor local: crear una reserva, rechazo por aforo y desactivar una sala |

Cada test usa una BD nueva y sus propios datos (fixtures de
`tests/conftest.py`); no se usa `seed.py`. Las pruebas E2E bloquean el CDN de
Bootstrap, así que no necesitan Internet.

Marcadores (registrados en [pytest.ini](pytest.ini)):

- `alta`, `media`, `baja`: prioridad del caso según el riesgo. El criterio de
  aceptación es que pasen todos los de prioridad alta.
- `e2e`: pruebas de interfaz. Se añade automáticamente a los tests de
  `tests/e2e/` y `pytest.ini` las excluye de la ejecución normal.

### Cómo ejecutarlas

Con el entorno virtual activado y las dependencias instaladas:

```bash
# Suite normal: unitarias e integración (sin E2E)
pytest

# Solo los casos de prioridad alta
pytest -m alta

# Cobertura de líneas y ramas, en consola y en HTML
pytest --cov=app --cov-branch --cov-report=term-missing --cov-report=html
```

El informe HTML se genera en `htmlcov/`; ábrelo con `htmlcov/index.html` en el
navegador.

Para las pruebas de interfaz hay que instalar antes el navegador (una sola
vez):

```bash
playwright install chromium
pytest -m e2e
```

### Resultados actuales

- **172 tests** de unitarias, integración y entorno, más **3 E2E**: todos
  pasan.
- **Cobertura con ramas:** 97 % en `app/` y 100 % en
  `app/services/reserva_service.py`.

Las salidas completas están en
[docs/evidencias_act2/cobertura_final.txt](docs/evidencias_act2/cobertura_final.txt)
y [docs/evidencias_act2/pytest_e2e.txt](docs/evidencias_act2/pytest_e2e.txt).

### Integración continua

El workflow [.github/workflows/pruebas.yml](.github/workflows/pruebas.yml) se
ejecuta en GitHub Actions en cada push y pull request a `main`, en
`ubuntu-latest` con Python 3.14, con dos jobs:

1. **Unitarias e integración:** instala `requirements.txt` y ejecuta
   `pytest --cov=app --cov-branch --cov-report=term-missing`.
2. **Pruebas de interfaz:** instala además Chromium con
   `playwright install --with-deps chromium` y ejecuta `pytest -m e2e`.

## Estructura de carpetas

```
reservasalas/
├── .github/
│   └── workflows/
│       └── pruebas.yml          integración continua (GitHub Actions)
├── app/
│   ├── __init__.py              application factory
│   ├── config.py                configuración (Config y TestConfig)
│   ├── extensions.py            db, login_manager y csrf
│   ├── models.py                Usuario, Sala, Equipamiento, Reserva, HorarioApertura
│   ├── forms.py                 formularios Flask-WTF
│   ├── services/
│   │   └── reserva_service.py   reglas de negocio RN-01..RN-08
│   ├── blueprints/              auth, salas, reservas y admin
│   └── templates/               base.html y una carpeta por blueprint
├── tests/
│   ├── conftest.py              fixtures: app, cliente, BD por test y datos
│   ├── test_entorno.py          la configuración de pruebas usa BD en memoria
│   ├── unit/                    reglas de negocio, servicio y formularios
│   ├── integration/             rutas con el cliente de pruebas de Flask
│   └── e2e/                     flujos de interfaz con Playwright
├── docs/                        diseño, diagramas, plan de pruebas, registros
│                                de prompts y evidencias (evidencias_act2/)
├── conversaciones/              exportaciones del chat con la IA
├── capturas/                    capturas de diffs, pruebas y app
├── instance/                    base de datos SQLite (se crea al ejecutar)
├── seed.py                      datos de ejemplo
├── run.py                       arranque en desarrollo
├── requirements.txt
├── pytest.ini                   configuración de pytest y marcadores
└── README.md
```
