# Actividad 1 · Fase 3: planificación de ReservaSalas

**Fecha:** 6 de diciembre de 2026 · **Entrega:** 14 de diciembre de 2026, 23:59
**Etiquetas de fuente:** las mismas de la Fase 1. Todo el diseño concreto (requisitos, arquitectura, stack) es **[Inferencia]** razonada a partir de los materiales, salvo donde se indica otra fuente.

> Este documento es el **diseño previo** que el profesor exige antes de pedir código: requisitos funcionales, diagrama de clases y esquema de BD [Doc-T1.3] [Clase S03 00:49:22]. Es también el **contexto que se le dará a la IA** en cada prompt [Doc-T1.3] [Vídeo T03 02:57]. Cuando lo valides, se convierte en `docs/` dentro del repositorio.

---

## 1. Descripción funcional

**ReservaSalas** es una aplicación web para un coworking ficticio ("Coworking Núcleo"). Los socios consultan las salas de reuniones y las reservan por franjas horarias. El sistema impide automáticamente las reservas incompatibles: solapes, fuera de horario, aforo superado, fechas pasadas o cancelaciones tardías. Un administrador gestiona las salas, su equipamiento y todas las reservas.

**Necesidad que resuelve:** evitar dobles reservas y conflictos que hoy, en el coworking ficticio, se gestionan con una hoja compartida.

---

## 2. Objetivos

| # | Objetivo | Cómo se comprueba |
|---|---|---|
| O1 | Que un socio pueda reservar una sala libre en menos de 1 minuto | Flujo "buscar sala → reservar" en 3 pantallas como máximo |
| O2 | Garantizar que **no existan reservas incompatibles** | Las reglas RN-01 a RN-08 se cumplen con sus criterios de aceptación |
| O3 | Que el administrador mantenga salas y reservas sin tocar la BD | CRUD de salas y equipamiento, y gestión de reservas desde la web |
| O4 | **Objetivo académico:** construir el 100 % del código mediante interacciones supervisadas con un asistente de IA en modo chat, documentando prompts, revisiones y correcciones | Registro de prompts + conversación exportada + historial de commits [Enunciado] [Foro] |
| O5 | Dejar una base con reglas verificables para generar los tests de la Actividad 2 | Lógica de negocio aislada en una capa de servicio [Act2] |

---

## 3. Alcance del MVP

**Dentro del alcance:** autenticación con roles, catálogo de salas con filtros, disponibilidad, crear, modificar y cancelar reservas, "Mis reservas", administración de salas, equipamiento y reservas.

**Fuera del alcance** (para no caer en el "¿Has pedido todo esto?" [Doc-T1.3]): pagos, notificaciones por correo, recuperación de contraseña, reservas recurrentes, calendario externo (Google/Outlook), API REST pública, despliegue en la nube obligatorio, multilenguaje.

---

## 4. Actores

| Actor | Descripción |
|---|---|
| **Socio** | Usuario registrado del coworking. Reserva y gestiona sus propias reservas |
| **Administrador** | Gestiona salas, equipamiento y cualquier reserva |
| Visitante (no autenticado) | Solo ve la pantalla de inicio de sesión |

---

## 5. Requisitos funcionales

Prioridad MoSCoW: **M** = imprescindible, **S** = debería, **C** = podría (solo si sobra tiempo).

| ID | Requisito | Actor | Prioridad |
|---|---|---|---|
| RF-01 | Iniciar y cerrar sesión con email y contraseña | Todos | M |
| RF-02 | Listar las salas activas con nombre, aforo y equipamiento, y filtrar por aforo mínimo y equipamiento | Socio | M |
| RF-03 | Ver el detalle de una sala y su ocupación en un día elegido (franjas ocupadas y libres) | Socio | M |
| RF-04 | Crear una reserva indicando sala, fecha, hora de inicio, hora de fin, número de asistentes y motivo | Socio | M |
| RF-05 | Validar cada reserva nueva o modificada con las reglas RN-01 a RN-06 y RN-08, mostrando un mensaje claro por cada regla incumplida | Sistema | M |
| RF-06 | Ver "Mis reservas", separadas en próximas y pasadas | Socio | M |
| RF-07 | Cancelar una reserva propia respetando RN-07 | Socio | M |
| RF-08 | Alta, edición, desactivación y reactivación de salas (nombre, aforo, descripción, equipamiento). Las salas nunca se borran físicamente. Al desactivar una sala, sus reservas futuras se mantienen (el admin puede cancelarlas desde RF-10) y RN-08 impide crear nuevas (ver §11, decisión 11) | Admin | M |
| RF-09 | Alta y edición del catálogo de equipamiento (proyector, pizarra, videoconferencia…) | Admin | S |
| RF-10 | Ver todas las reservas, filtrar por sala y fecha, y cancelar cualquiera (sin el límite de RN-07) | Admin | M |
| RF-11 | Modificar una reserva propia futura (fecha, horas, asistentes), revalidando las reglas | Socio | S |
| RF-12 | Registro de nuevos socios | Visitante | C |
| RF-13 | Editar el horario de apertura desde la web | Admin | C |

### 5.1 Reglas de negocio con criterios de aceptación

Formato inspirado en el laboratorio de requisitos del profesor (objetivo, regla verificable, caso aceptado, criterio de aceptación) [Doc-T3.2]. Incluye los ejemplos de entrada y salida y los casos de error que pide el vídeo T03 [Vídeo T03 03:37] [Vídeo T03 04:39].

| ID | Regla | Ejemplo aceptado | Ejemplo rechazado → mensaje |
|---|---|---|---|
| **RN-01** | No puede haber dos reservas activas solapadas en la misma sala. Los intervalos son **semiabiertos [inicio, fin)**, de modo que terminar a las 11:00 y empezar a las 11:00 es compatible | Existe 10:00–11:00; nueva 11:00–12:00 ✅ | Existe 10:00–11:00; nueva 10:30–11:30 ❌ "La sala ya está reservada entre 10:00 y 11:00" |
| **RN-02** | La reserva debe estar íntegramente dentro del horario de apertura: L–V de 08:00 a 20:00, S de 09:00 a 14:00, D cerrado | Martes 18:00–20:00 ✅ | Martes 19:00–20:30 ❌ "Fuera del horario de apertura (08:00–20:00)"; domingo ❌ "El coworking está cerrado ese día" |
| **RN-03** | 1 ≤ asistentes ≤ aforo de la sala | Sala de aforo 6 y 6 asistentes ✅ | 7 asistentes ❌ "Supera el aforo máximo (6)"; 0 ❌ "Debe haber al menos 1 asistente" |
| **RN-04** | No se puede reservar en el pasado. El inicio debe ser posterior al momento actual | Hoy a las 16:00, siendo las 15:00 ✅ | Hoy a las 14:00, siendo las 15:00 ❌ "No se puede reservar en el pasado" |
| **RN-05** | Duración entre 30 min y 4 h y fin posterior al inicio. La hora de inicio y la de fin deben caer en :00 o :30, así que la duración siempre es múltiplo de 30 min (ver §11, decisión 2) | 09:00–10:30 ✅ | 09:00–10:15 ❌ "Las horas deben ser en punto o y media"; 09:00–14:00 ❌ "Duración máxima 4 h"; 10:00–09:00 ❌ "La hora de fin debe ser posterior a la de inicio" |
| **RN-06** | Un socio tiene como máximo **3 reservas activas futuras** (el administrador no tiene límite) | 3.ª reserva ✅ | 4.ª reserva ❌ "Has alcanzado el máximo de 3 reservas activas" |
| **RN-07** | Un socio puede cancelar **o modificar** una reserva hasta **24 h antes del inicio, inclusive** (exactamente 24 h sí se permite; ver §11, decisión 9). La reserva cancelada no se borra: pasa a estado `cancelada` | Inicio el lunes a las 10:00; cancela el domingo a las 10:00 ✅ | Cancela el domingo a las 10:01 ❌ "Solo se puede cancelar con 24 h de antelación"; modifica el domingo a las 10:01 ❌ "Solo se puede modificar con 24 h de antelación" |
| **RN-08** | No se puede reservar una sala desactivada | — | ❌ "La sala no está disponible" |

> Las reglas RN-01, RN-05 y RN-07 tienen **casos límite** que el profesor usa en clase (24 h exactas, reservas simultáneas) [Doc-T1.3]. Es donde más probable es que la IA falle, y esos fallos son material valioso para documentar iteraciones (C2) y el análisis crítico (C4). [Inferencia]

---

## 6. Requisitos no funcionales

| ID | Categoría | Requisito |
|---|---|---|
| RNF-01 | **Restricción académica** | El 100 % del código, plantillas, configuración y `requirements.txt` se genera con Claude Code en **modo Manual** (respaldo: claude.ai web). **Una petición cada vez**, y **cada respuesta o edición la revisa y la acepta o rechaza el alumno**. Nunca modo agente [Enunciado] [Foro] [Clase S03] (ver §8.2 y §8.3) |
| RNF-02 | Trazabilidad | Un commit de Git por cada paso aceptado, con un mensaje que cite el número de prompt del registro [Doc-T3.1: "trazabilidad"] |
| RNF-03 | Portabilidad | Se ejecuta en local con `pip install -r requirements.txt` + un comando de arranque, en Windows, macOS o Linux, sin servicios externos ni claves de API |
| RNF-04 | Reproducibilidad | Versiones fijadas en `requirements.txt`; script de datos de ejemplo (salas, equipamiento, 1 admin, 2 socios) |
| RNF-05 | Seguridad | Contraseñas con hash; protección CSRF en formularios; consultas con el ORM, sin SQL concatenado; escape automático de plantillas contra XSS; autorización por rol en cada ruta de administración [Temario-T4 §4.5] [Doc-T1.3 "contrapartidas: seguridad"] |
| RNF-06 | Usabilidad | Interfaz responsive (escritorio y móvil), en español, con mensajes de error junto al campo o regla que falla |
| RNF-07 | Mantenibilidad | Arquitectura en capas; la lógica de negocio en una clase de servicio independiente de Flask; PEP 8 y docstrings |
| RNF-08 | Testabilidad | Las reglas RN-xx se pueden probar sin servidor web, para la Actividad 2 [Act2] |
| RNF-09 | Rendimiento | Las pantallas responden en menos de 1 s con los datos de ejemplo del seed (ver §11, decisión 14) |
| RNF-10 | Fechas y horas | Se trabaja en la hora local del equipo donde se ejecuta (pensada para Quito, Ecuador) de forma coherente en toda la app, sin mezclar horas con y sin zona horaria |

---

## 7. Arquitectura

### 7.1 Estilo
**Monolito web en capas (MVC)** con *application factory* de Flask y *blueprints*. Es la opción más sencilla que cumple los requisitos y permite pedir el código a la IA por piezas pequeñas y revisables [Clase S03 00:51:29].

```
Navegador ──HTTP──▶ Rutas (Blueprints) ──▶ Servicio de reservas ──▶ Modelos (ORM) ──▶ SQLite
     ▲                    │                       (reglas RN-01..08)
     └── HTML (Jinja2 + Bootstrap) ◀──────────────┘
```

| Capa | Responsabilidad | Componentes |
|---|---|---|
| Presentación | HTML, formularios, mensajes | Plantillas Jinja2 + Bootstrap 5 |
| Controladores | Recibir peticiones, comprobar el login y el rol, llamar al servicio | Blueprints `auth`, `salas`, `reservas`, `admin` |
| **Servicio** | **Todas las reglas de negocio** RN-01 a RN-08; lanza errores de dominio con mensaje | `ReservaService` |
| Modelo | Entidades y relaciones | Modelos SQLAlchemy |
| Persistencia | Almacenamiento | Fichero SQLite local |

### 7.2 Modelo de datos (base para el diagrama de clases y el esquema de BD)

| Entidad | Atributos principales | Relaciones |
|---|---|---|
| **Usuario** | id, nombre, email (único), password_hash, rol (`socio`/`admin`), activo | 1 Usuario — N Reservas (como titular); 1 Usuario — N Reservas canceladas (como quien cancela, vía `cancelada_por_id`) |
| **Sala** | id, nombre (único), aforo (>0), descripcion, activa | 1 Sala — N Reservas; N Salas — M Equipamientos |
| **Equipamiento** | id, nombre (único) | N — M con Sala (tabla `sala_equipamiento`) |
| **Reserva** | id, usuario_id, sala_id, inicio (fecha y hora), fin (fecha y hora), asistentes, motivo, estado (`activa`/`cancelada`), creada_en, cancelada_en, cancelada_por_id (FK a Usuario, vacío mientras esté activa) | N — 1 Usuario (titular); N — 1 Usuario (quien cancela, opcional); N — 1 Sala |
| **HorarioApertura** | id, dia_semana (0–6), hora_apertura, hora_cierre, cerrado | Consultada por el servicio (RN-02) |
| **ReservaService** *(clase de lógica, no tabla)* | — | Usa Reserva, Sala, Usuario, HorarioApertura |

Son **5 entidades persistentes + 1 clase de servicio = 6 clases**, en línea con las "5 o 6 clases" del profesor [Clase S03 00:48:47]. Además están las clases de formulario y de error de dominio.

> El **diagrama de clases** y el **diagrama entidad-relación** **no los escribo yo**: los pedirás al asistente en el primer paso de la Fase 4, a partir de esta tabla, y los validarás tú. Así queda documentado como interacción con la IA, cosa que el profesor permite [Clase S03 00:50:53].

### 7.3 Estructura de carpetas prevista

```
reservasalas/
├── app/
│   ├── __init__.py          (application factory)
│   ├── config.py
│   ├── models.py
│   ├── services/reserva_service.py
│   ├── forms.py
│   ├── blueprints/ (auth, salas, reservas, admin)
│   ├── templates/  (base + una carpeta por blueprint)
│   └── static/
├── docs/                    (este diseño, diagramas, registro de prompts)
├── conversaciones/          (exportaciones del chat con la IA)
├── capturas/
├── seed.py                  (datos de ejemplo)
├── run.py
├── requirements.txt
└── README.md
```

---

## 8. Tecnologías recomendadas

| Elemento | Elección | Por qué encaja con la actividad |
|---|---|---|
| Lenguaje | **Python 3.12+** (tienes 3.14 instalado; la compatibilidad de las librerías se comprobará en el primer paso de la Fase 4) | Lenguaje libre [Enunciado]; `requirements.txt` es el formato que pide el enunciado; lo conocen muy bien los LLM [Inferencia] |
| Framework web | **Flask 3** | Ligero: cada archivo es pequeño, así que cada prompt genera una pieza revisable, y eso da **más iteraciones visibles** (C2). Django genera mucho código con comandos propios (`startproject`, admin automático), lo que reduce la interacción con la IA y difumina qué ha escrito la IA [Inferencia] |
| ORM y BD | **Flask-SQLAlchemy + SQLite** | BD local en un fichero, igual que el ejemplo oficial "persistencia en base de datos local" [Enunciado]; da un esquema de BD real (C1); no requiere servidor (C3, RNF-03) |
| Autenticación | **Flask-Login** + hash de Werkzeug | Roles socio/admin y contraseñas seguras (RNF-05) |
| Formularios | **Flask-WTF** | Validación de campos y CSRF (RNF-05) |
| Interfaz | **Jinja2 + Bootstrap 5** | Interfaz decente y responsive sin escribir CSS a mano; capturas vistosas para el informe (C3, C5) |
| **Asistente principal (decisión final)** | **Extensión Claude Code en VS Code, siempre en modo Manual**, con tu suscripción Claude (§8.3) | Ya la pagas y su cupo da para la interacción intensa que exige la actividad. En modo Manual cada edición se revisa en un diff y la aceptas o rechazas tú, que es el "petición → revisar → aceptar o pedir modificación" del foro [Foro]. Claude aparece en clase [Doc-T1.2] [Doc-T1.3] |
| Respaldo | **Claude en claude.ai (chat web)**, copiando el código a VS Code | Si el profesor respondiera en el foro que no admite Claude Code, se sigue con la misma conversación y el mismo modelo sin rehacer nada. Es puro chat [Clase S01 00:06:29] [Clase S03 00:49:01] |
| Descartado | GitHub Copilot Free | Su cupo de chat no alcanza para la actividad y no se renueva hasta el 1 de enero (§8.2) |
| Control de versiones | **Git + repositorio público en GitHub** | Entrega preferida por el profesor [Clase S01 00:07:17]; trazabilidad por commit (RNF-02) |
| Tests (Actividad 2) | pytest (+ Playwright opcional) | Recomendados en la Actividad 2 [Act2] [Clase S12]; la capa de servicio los facilita |

### 8.1 Cómo conservar las evidencias de la conversación
- **Registro de prompts** (`docs/registro_prompts.md`), que mantienes tú: n.º, objetivo, prompt literal, resumen de la respuesta, qué revisaste, aceptado/rechazado, ajuste pedido, captura, commit. Es lo que pide el vídeo T03 ("anotar cada prompt y cada ajuste") [Vídeo T03 05:43]. Es documentación, no código.
- **Exportación del chat** al terminar cada sesión de trabajo, guardada en `conversaciones/`. En Copilot, con el comando de VS Code *Chat: Export Chat…* (el nombre exacto lo comprobaremos en tu versión en el paso 0); en Claude Code, con `/export`. Es la "copia de la conversación" que pide el profesor [Clase S03 00:52:03].
- **Capturas** de cada prompt y respuesta importante, **de los diffs que aceptas o rechazas**, de los errores y de la app funcionando, en `capturas/`.

### 8.2 Copilot (descartado por cupo; se mantiene como referencia)

**Modo:** el selector del chat de Copilot debe estar en **Ask**. Edit se puede usar para aplicar un cambio en un archivo concreto revisando el diff antes de aceptarlo. **Agent nunca** [Foro]. Haz una captura del selector en Ask al empezar cada sesión.

**Cupo (el riesgo principal):**
- **Copilot Free** incluye las sugerencias de autocompletado y un cupo **limitado** de chat, solo con selección automática de modelo. Desde el 1 de junio de 2026 se mide en créditos y GitHub no publica la cantidad exacta del plan gratuito ([planes individuales](https://docs.github.com/en/copilot/concepts/billing/individual-plans), [cambio a facturación por uso](https://github.blog/news-insights/enterprise-news/github-copilot-is-moving-to-usage-based-billing/)).
- **El cupo se renueva el día 1 de cada mes**: si lo agotas, **no se recupera antes del 14 de diciembre**.
- **Copilot Student** (gratis para estudiantes verificados en GitHub Education) da más margen; una fuente secundaria habla de unos 200 créditos al mes. Las altas estuvieron pausadas en 2026 y la verificación puede tardar días, así que solicítalo ya, pero **no cuentes con ello** ([Copilot para estudiantes](https://docs.github.com/en/copilot/how-tos/copilot-on-github/set-up-copilot/enable-copilot/set-up-for-students), [cambios de marzo de 2026](https://github.blog/changelog/2026-03-13-updates-to-github-copilot-for-students)).
- **Cómo ahorrar cupo:** prompts completos con todo el contexto a la primera (diseño + archivo + restricciones), en vez de muchos mensajes cortos; no pedir explicaciones innecesarias; revisar a fondo antes de pedir correcciones. Esto coincide con lo que enseña el vídeo T03 [Vídeo T03 05:09].
- Si aparece el aviso de cupo agotado, **haz una captura** (es evidencia de una limitación real para el análisis crítico, C4) y continúa con el plan B (§8.3).

### 8.3 Asistente elegido: Claude Code respetando la regla del profesor

**Respaldo:** claude.ai en el navegador. Es puro chat: copias el código a VS Code y no hay ninguna duda sobre la regla.

**Opción principal:** la extensión Claude Code.

La regla del foro: en modo chat se hace la petición, se revisa el código y se acepta o se pide una modificación, "sin que planifique varias tareas o ediciones de archivos de una tirada" [Foro]. Para cumplirla con Claude Code (según la documentación oficial: [modos de permiso](https://code.claude.com/docs/en/permission-modes) y [VS Code](https://code.claude.com/docs/en/vs-code)):

| Modo de Claude Code (etiqueta en VS Code) | ¿Se usa? | Por qué |
|---|---|---|
| **Manual** | ✅ **Único modo permitido** | Pide permiso antes de cada edición de archivo y de cada comando; muestra el diff para aceptar ("Accept this change") o rechazar ("Reject this change"), o para decirle qué hacer en su lugar |
| Plan | ❌ | Genera un plan de varias tareas y luego lo ejecuta: es justo el "planificar varias tareas de una tirada" que prohíbe el profesor |
| Accept edits | ❌ | Edita archivos sin preguntar, así que no hay revisión previa |
| Auto | ❌ | Ejecuta todo con un clasificador automático, es decir, el modo agente autónomo. **Ojo: en versiones recientes es el modo con el que arranca por defecto** |
| Bypass permissions | ❌ | Sin ningún control |

**Configuración obligatoria** (paso 0 de la Fase 4):
1. Instalar la extensión "Claude Code" en VS Code e iniciar sesión con tu cuenta Claude.
2. En la configuración de usuario de VS Code, poner `claudeCode.initialPermissionMode` = `default` (Manual), para que **nunca arranque en Auto**.
3. Comprobar en el indicador inferior del cuadro de texto que pone **Manual** antes de cada sesión, y hacer una captura para el informe.
4. No tener definida la variable de entorno `ANTHROPIC_API_KEY`: si existe, Claude Code facturaría por API en vez de usar tu suscripción.

**Reglas de uso** (cada prompt las respetará, y se explican en la memoria como medida de control):
- **Una petición = una tarea concreta** (un archivo, una clase o una función), nunca "haz la app" ni "implementa todos los requisitos".
- Cada prompt termina con una restricción explícita: *"Modifica solo `<archivo>`. No crees otros archivos, no instales nada y no ejecutes comandos sin que te lo pida."*
- **Tú ejecutas** la app y los comandos en tu terminal (arrancar Flask o instalar dependencias no es escribir código) y le pasas los errores a Claude en un prompt nuevo, igual que en el vídeo de Junie [Clase S10]. Si Claude propone ejecutar un comando, lo rechazas o lo apruebas de forma consciente y lo anotas.
- Revisar → corregir → probar son **interacciones separadas**, nunca "genera, prueba y corrige tú solo" [Clase S08 00:51:05].
- Si rechazas un diff, lo anotas en el registro de prompts con el motivo: es una evidencia de supervisión muy valiosa para C2 y C4.
- Opcional, y recomendable para el informe: un archivo `CLAUDE.md` en la raíz con estas reglas ("una tarea por petición, pregunta antes de añadir dependencias o borrar código…"). Recoge la idea del profesor de definir reglas a los asistentes [Clase S02 00:41:50–00:42:37]. Es un archivo de instrucciones, no código de la aplicación.
- La suscripción Pro comparte el límite de uso entre claude.ai y Claude Code: prompts concretos y con buen contexto ahorran cupo.

> **Para la memoria** [Inferencia]: conviene justificar explícitamente que se ha usado Claude Code **en modo Manual como asistente conversacional**, con aprobación humana de cada edición, y no como agente autónomo, y aportar como evidencia la captura del modo y los diffs aceptados o rechazados. Si quieres eliminar cualquier ambigüedad, pregunta en el foro de la actividad si este uso es aceptable, igual que se aceptó Visual Studio Agent Mode "solo en modo chat" [Foro].

---

## 9. Plan de desarrollo por incrementos (lo detallaré en la Fase 4, paso a paso)

| Día | Incremento | Requisitos |
|---|---|---|
| 6–7 dic | 0. Preparación (Claude Code en modo Manual, repo, registro) · 1. Diagramas generados y validados · 2. Esqueleto Flask + configuración | Diseño |
| 7–8 dic | 3. Modelos + BD + seed · 4. Autenticación y roles | RF-01 |
| 8–9 dic | 5. Catálogo y detalle de salas | RF-02, RF-03 |
| 9–10 dic | 6. **ReservaService** regla a regla · 7. Crear reserva | RN-01..08, RF-04, RF-05 |
| 10–11 dic | 8. Mis reservas + cancelar · 9. Administración | RF-06, RF-07, RF-08..RF-10 |
| 11–12 dic | 10. Revisión de seguridad y calidad pedida a la IA · 11. README + requirements · (S/C si sobra tiempo) | RNF |
| 12–13 dic | Fase 5: informe PDF | — |
| 14 dic | Margen, entrega y aviso en el foro | — |

Cada incremento seguirá el ciclo **petición → revisión → aceptar o pedir corrección → probar contra el criterio de aceptación → commit** [Doc-T3.1] [Foro].

---

## 10. Trazabilidad con la rúbrica

| Criterio | Qué aporta este diseño |
|---|---|
| C1 Definición del proyecto (2 pt) | Descripción, objetivos, alcance y "fuera de alcance", RF priorizados, reglas con criterios de aceptación y ejemplos, RNF, modelo de datos y arquitectura |
| C2 Instrucciones a la IA (2,5 pt) | El diseño sirve de contexto reutilizable en los prompts; las reglas RN dan prompts con ejemplos y casos de error; los incrementos pequeños dan muchas iteraciones |
| C3 Calidad y funcionalidad (2,5 pt) | Alcance acotado y realizable; RNF de seguridad, portabilidad y usabilidad; reglas comprobables |
| C4 Documentación y análisis crítico (2 pt) | Registro de prompts, exportación del chat, commits por paso; casos límite previstos para analizar los fallos de la IA |
| C5 Organización (1 pt) | Estructura de repositorio con `docs/`, `conversaciones/`, `capturas/`, README y requirements |

---

**Siguiente paso:** cuando valides este diseño (o me digas qué cambiar), empezamos la **Fase 4, paso 0: preparación del entorno**. Te daré el primer prompt exacto, qué debe devolver la IA, qué revisar, qué captura guardar y qué evidencia conservar.

---

## 11. Decisiones tras la revisión de ambigüedades

Decisiones del alumno, del 6 de diciembre de 2026, sobre las ambigüedades que detectó el asistente al leer este diseño. Si contradicen algo de las secciones anteriores, **prevalecen estas decisiones**.

### Fechas y horas
1. **Zona horaria:** el coworking ficticio está en Quito (Ecuador). Las fechas y horas se guardan *naive*, en la hora local del equipo donde se ejecuta la app, sin `zoneinfo` ni `tzdata`. Ecuador no tiene cambio de hora, así que no hay que tratarlo. Si la app se ejecuta en otro país, se usa la hora local de ese equipo. *Limitación documentada.*
2. **Horas en punto o y media:** el inicio y el fin deben caer en :00 o :30, así que la duración es siempre múltiplo de 30 min. Para 09:00–10:15 el mensaje es: "Las horas deben ser en punto o y media".
3. **Sin margen mínimo (RN-04):** vale cualquier inicio posterior al momento actual.
4. **Festivos y mensaje de RN-02:** los festivos no se contemplan (fuera de alcance). El mensaje de RN-02 muestra el horario del día concreto (por ejemplo, el sábado: "09:00–14:00").
5. **Formulario de reserva:** campo de fecha y desplegables de hora en pasos de 30 min, de 08:00 a 20:00. El servidor vuelve a validar siempre todas las reglas.

### Reglas y validación
6. **Cómo se muestran los errores:** todos a la vez. Excepción: si hay errores de formato o el fin no es posterior al inicio, se muestra solo ese error y no se evalúan la duración ni los solapes.
7. **RN-01, solapes y concurrencia:** se muestra la primera reserva con la que solapa, con sus horas. Validar e insertar en la misma transacción basta para este prototipo. La concurrencia real queda como *limitación documentada*.
8. **RN-06, conteo:** cuentan las reservas activas cuyo fin es posterior al momento actual, incluidas las que están en curso. Al modificar una reserva, esta se excluye del conteo y de la comprobación de solapes.
9. **RN-07, alcance:** la regla de las 24 h también limita las modificaciones del socio. El socio no puede cancelar reservas en curso ni pasadas. El admin puede cancelar cualquier reserva activa que no haya terminado.
10. **Reservas del admin:** el admin solo puede crear reservas a su nombre, nunca en nombre de un socio, y se le aplican todas las reglas excepto RN-06.
11. **Desactivar salas:** las salas nunca se borran físicamente: solo se desactivan y se reactivan. Al desactivar una sala, sus reservas futuras se mantienen (el admin puede cancelarlas desde RF-10) y RN-08 impide crear nuevas.
12. **Quién cancela:** se añade a Reserva el campo `cancelada_por_id` (FK a Usuario), que guarda quién canceló la reserva.

### Usuarios y datos iniciales
13. **Usuarios del seed** (credenciales de prueba, que se documentarán en el README):
    - Admin: "Administración", `admin@coworking.test` / `Admin123!`
    - Socia: "Ana López", `ana@coworking.test` / `Socio123!`
    - Socio: "Luis Pérez", `luis@coworking.test` / `Socio123!`
14. **Datos de ejemplo pequeños:** 5 salas (aforos 2, 4, 6, 10 y 20), 4 equipamientos (Proyector, Pizarra, Videoconferencia, Pantalla TV) y unas 8 reservas de ejemplo en días futuros. RNF-09 pasa a: "respuesta en menos de 1 s con los datos de ejemplo".
15. **Usuarios:** solo existen los del seed (RF-12 sigue en prioridad C). Con `activo = False` no se puede iniciar sesión y se muestra "Cuenta desactivada".
16. **Horario:** el seed carga HorarioApertura con los valores de RN-02.

### Campos y pantallas
17. **Validación de campos:**

    | Campo | Regla |
    |---|---|
    | Nombre de usuario | 2–80 caracteres |
    | Email | ≤ 120 caracteres, validación de formato básica (sin el paquete `email-validator`) |
    | Contraseña | Mínimo 8 caracteres |
    | Nombre de sala | 2–60 caracteres, único |
    | Aforo | 1–50 |
    | Descripción de sala | Opcional, ≤ 500 caracteres |
    | Motivo de la reserva | Obligatorio, 3–200 caracteres |

18. **Filtro de equipamiento (RF-02):** la sala debe tener todos los equipamientos marcados (Y).
19. **Ocupación (RF-03):** rejilla con las franjas de 30 min del día elegido, marcadas como Libre u Ocupado. Por privacidad, el socio no ve quién hizo las reservas ajenas ni su motivo, y las suyas aparecen como "Tu reserva". El admin lo ve todo.
20. **"Mis reservas" (RF-06):** tres secciones: Próximas, Pasadas y Canceladas.
21. **Filtros del admin (RF-10):** por un solo día y, opcionalmente, por sala.

### Configuración técnica
22. **BD y configuración:** las tablas se crean con `db.create_all()` desde el script de seed, sin Flask-Migrate. La BD SQLite está en `instance/reservasalas.db`. `SECRET_KEY` se lee de una variable de entorno, con un valor por defecto solo para desarrollo (documentado).
23. **Diagramas:** en Mermaid, en `docs/diagramas.md`.
