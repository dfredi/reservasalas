
> Lee CLAUDE.md, requirements.txt y pytest.ini.
  Crea .github/workflows/pruebas.yml con un workflow de GitHub Actions que, en
  cada push y pull request a main, en ubuntu-latest con Python 3.14: instale
  requirements.txt, ejecute pytest con cobertura de ramas (pytest --cov=app
  --cov-branch --cov-report=term-missing; los E2E ya quedan excluidos por
  pytest.ini) y, en un segundo job, instale Chromium con playwright install
  --with-deps chromium y ejecute pytest -m e2e. Usa versiones actuales de
  actions/checkout y actions/setup-python. Modifica solo ese archivo. No
  ejecutes comandos.

  Read 2 files (ctrl+o to expand)

● Write(.github\workflows\pruebas.yml)
  ⎿  Wrote 62 lines to .github\workflows\pruebas.yml
       1 # Integración continua de ReservaSalas (Actividad 2).
       2 # Ejecuta las pruebas en cada push y pull request a main:
       3 #   - unitarias-integracion: pytest con cobertura de ramas (los
         E2E quedan
       4 #     excluidos por addopts = -m "not e2e" en pytest.ini).
       5 #   - e2e: pruebas de interfaz con Playwright (pytest -m e2e) en
          Chromium.
       6
       7 name: Pruebas
       8
     … +54 lines (ctrl+o to expand)

● He creado .github/workflows/pruebas.yml. Tiene dos jobs independientes en
  ubuntu-latest con Python 3.14 que se lanzan en cada push y pull request a
  main:
  - unitarias-integracion: instala requirements.txt y ejecuta pytest --cov=app
    --cov-branch --cov-report=term-missing. Los E2E quedan fuera por el addopts
    de pytest.ini.
  - e2e: instala requirements.txt, luego playwright install --with-deps
    chromium, y ejecuta pytest -m e2e.

  Además de lo que pediste, he añadido tres cosas:
  - actions/checkout@v6 y actions/setup-python@v6: son las últimas versiones que
    conozco, pero no he comprobado si ya hay otras más nuevas.
  - cache: pip, para que las dependencias se instalen más rápido en las
    siguientes ejecuciones.
  - permissions: contents: read, para que el workflow solo pueda leer el
    repositorio.

  No he ejecutado ningún comando.

  Qué revisar o probar: comprueba en GitHub si hay versiones más nuevas de las
  dos actions. Después haz push y mira en la pestaña Actions que pasan los dos
  jobs. Fíjate sobre todo en el de e2e, por si los tests necesitan que se
  arranque el servidor de otra forma en CI.

> Añade a README.md una sección "## Pruebas" (antes de "Estructura de
  carpetas") con: qué se prueba y cómo está organizado (tests/unit,
  tests/integration, tests/e2e, test_entorno.py, marcadores
  alta/media/baja/e2e), los comandos para ejecutar la suite normal, solo
  prioridad alta, la cobertura con ramas (y dónde ver htmlcov) y los E2E
  (incluido playwright install chromium), los resultados actuales (172 tests
  más 3 E2E; cobertura con ramas 97 % en app/ y 100 % en reserva_service.py),
  la integración continua de .github/workflows/pruebas.yml, y enlaces a
  docs/plan_pruebas.md, docs/registro_prompts_act2.md y docs/evidencias_act2/.
  Actualiza también "Estructura de carpetas" con tests/ y .github/. Modifica
  solo README.md. No ejecutes comandos

  Searched for 3 patterns, read 4 files (ctrl+o to expand)

● Update(README.md)
  ⎿  Added 78 lines
      156  9. Si se baja el aforo de una sala por debajo de los asistente
           s de una
      157     reserva futura, esa reserva deja de cumplir RN-03 y no se a
           visa.
      158 
      159 +## Pruebas                                                    
      160 +                                                              
      161 +Suite automática con pytest (Actividad 2). El plan completo es
          +tá en                                                         
      162 +[docs/plan_pruebas.md](docs/plan_pruebas.md), los prompts usad
          +os para                                                       
      163 +generarla en [docs/registro_prompts_act2.md](docs/registro_pro
          +mpts_act2.md) y                                               
      164 +las salidas de cada ejecución en [docs/evidencias_act2/](docs/
          +evidencias_act2/).                                            
      165 +                                                              
      166 +### Qué se prueba y cómo está organizado                      
      167 +                                                              
      168 +| Ubicación | Nivel | Qué cubre |                             
      169 +|---|---|---|                                                 
      170 +| `tests/test_entorno.py` | Entorno | Que `TestConfig` usa una
          + BD SQLite en memoria y nunca `instance/reservasalas.db` |    
      171 +| `tests/unit/` | Unitarias | Reglas RN-01 a RN-08 y métodos p
          +úblicos de `ReservaService` con un reloj fijo (`ReservaService
          +(ahora=...)`), formularios y `_es_ruta_interna` |             
      172 +| `tests/integration/` | Integración | Rutas con el cliente de
          + pruebas de Flask: login y logout, permisos (302, 403, 404, 40
          +5), CSRF, reservas, "Mis reservas", ocupación y privacidad, ad
          +ministración y regresión del XSS |                            
      173 +| `tests/e2e/` | Interfaz (E2E) | Tres flujos con Playwright e
          +n Chromium sin interfaz contra un servidor local: crear una re
          +serva, rechazo por aforo y desactivar una sala |              
      174 +                                                              
      175 +Cada test usa una BD nueva y sus propios datos (fixtures de   
      176 +`tests/conftest.py`); no se usa `seed.py`. Las pruebas E2E blo
          +quean el CDN de                                               
      177 +Bootstrap, así que no necesitan Internet.                     
      178 +                                                              
      179 +Marcadores (registrados en [pytest.ini](pytest.ini)):         
      180 +                                                              
      181 +- `alta`, `media`, `baja`: prioridad del caso según el riesgo.
          + El criterio de                                               
      182 +  aceptación es que pasen todos los de prioridad alta.        
      183 +- `e2e`: pruebas de interfaz. Se añade automáticamente a los t
          +ests de                                                       
      184 +  `tests/e2e/` y `pytest.ini` las excluye de la ejecución norm
          +al.                                                           
      185 +                                                              
      186 +### Cómo ejecutarlas                                          
      187 +                                                              
      188 +Con el entorno virtual activado y las dependencias instaladas:
      189 +                                                              
      190 +```bash                                                       
      191 +# Suite normal: unitarias e integración (sin E2E)             
      192 +pytest                                                        
      193 +                                                              
      194 +# Solo los casos de prioridad alta                            
      195 +pytest -m alta                                                
      196 +                                                              
      197 +# Cobertura de líneas y ramas, en consola y en HTML           
      198 +pytest --cov=app --cov-branch --cov-report=term-missing --cov-
          +report=html                                                   
      199 +```                                                           
      200 +                                                              
      201 +El informe HTML se genera en `htmlcov/`; ábrelo con `htmlcov/i
          +ndex.html` en el                                              
      202 +navegador.                                                    
      203 +                                                              
      204 +Para las pruebas de interfaz hay que instalar antes el navegad
          +or (una sola                                                  
      205 +vez):                                                         
      206 +                                                              
      207 +```bash                                                       
      208 +playwright install chromium                                   
      209 +pytest -m e2e                                                 
      210 +```                                                           
      211 +                                                              
      212 +### Resultados actuales                                       
      213 +                                                              
      214 +- **172 tests** de unitarias, integración y entorno, más **3 E
          +2E**: todos                                                   
      215 +  pasan.                                                      
      216 +- **Cobertura con ramas:** 97 % en `app/` y 100 % en          
      217 +  `app/services/reserva_service.py`.                          
      218 +                                                              
      219 +Las salidas completas están en                                
      220 +[docs/evidencias_act2/cobertura_final.txt](docs/evidencias_act
          +2/cobertura_final.txt)                                        
      221 +y [docs/evidencias_act2/pytest_e2e.txt](docs/evidencias_act2/p
          +ytest_e2e.txt).                                               
      222 +                                                              
      223 +### Integración continua                                      
      224 +                                                              
      225 +El workflow [.github/workflows/pruebas.yml](.github/workflows/
          +pruebas.yml) se                                               
      226 +ejecuta en GitHub Actions en cada push y pull request a `main`
          +, en                                                          
      227 +`ubuntu-latest` con Python 3.14, con dos jobs:                
      228 +                                                              
      229 +1. **Unitarias e integración:** instala `requirements.txt` y e
          +jecuta                                                        
      230 +   `pytest --cov=app --cov-branch --cov-report=term-missing`. 
      231 +2. **Pruebas de interfaz:** instala además Chromium con       
      232 +   `playwright install --with-deps chromium` y ejecuta `pytest
          + -m e2e`.                                                     
      233 +                                                              
      234  ## Estructura de carpetas
      235 
      236  ```
      237  reservasalas/
      238 +├── .github/                                                  
      239 +│   └── workflows/                                            
      240 +│       └── pruebas.yml          integración continua (GitHub 
          +Actions)                                                      
      241  ├── app/
      242  │   ├── __init__.py              application factory
      243  │   ├── config.py                configuración (Config y TestC
           onfig)

● Update(README.md)
  ⎿  Added 8 lines, removed 1 line
      248  │   │   └── reserva_service.py   reglas de negocio RN-01..RN-0
           8
      249  │   ├── blueprints/              auth, salas, reservas y admin
      250  │   └── templates/               base.html y una carpeta por b
           lueprint
      251 -├── docs/                        diseño, diagramas y registro 
          -de prompts                                                    
      251 +├── tests/                                                    
      252 +│   ├── conftest.py              fixtures: app, cliente, BD po
          +r test y datos                                                
      253 +│   ├── test_entorno.py          la configuración de pruebas u
          +sa BD en memoria                                              
      254 +│   ├── unit/                    reglas de negocio, servicio y
          + formularios                                                  
      255 +│   ├── integration/             rutas con el cliente de prueb
          +as de Flask                                                   
      256 +│   └── e2e/                     flujos de interfaz con Playwr
          +ight                                                          
      257 +├── docs/                        diseño, diagramas, plan de pr
          +uebas, registros                                              
      258 +│                                de prompts y evidencias (evid
          +encias_act2/)                                                 
      259  ├── conversaciones/              exportaciones del chat con la
            IA
      260  ├── capturas/                    capturas de diffs, pruebas y
           app
      261  ├── instance/                    base de datos SQLite (se crea
            al ejecutar)

● Update(README.md)
  ⎿  Added 1 line
      262  ├── seed.py                      datos de ejemplo
      263  ├── run.py                       arranque en desarrollo
      264  ├── requirements.txt
      265 +├── pytest.ini                   configuración de pytest y mar
          +cadores                                                       
      266  └── README.md
      267  ```

  Searched for 1 pattern (ctrl+o to expand)

● Ya he añadido a README.md la sección "## Pruebas", justo antes de "Estructura
  de carpetas". Tiene cinco partes:
  - Qué se prueba y cómo está organizado: una tabla con test_entorno.py,
    tests/unit/, tests/integration/ y tests/e2e/, y los marcadores alta, media,
    baja y e2e.
  - Cómo ejecutarlas: la suite normal, pytest -m alta, la cobertura con ramas y
    los E2E con playwright install chromium. La cobertura no se queda en
    htmlcov/ con tu comando de siempre, así que el del README lleva también
    --cov-report=html.
  - Resultados actuales: 172 tests más 3 E2E, 97 % en app/ y 100 % en
    reserva_service.py. He comprobado las cifras en las evidencias
    cobertura_final.txt y pytest_e2e.txt, y la sección enlaza a las dos.
  - Integración continua: los dos jobs de pruebas.yml.
  - Enlaces al plan de pruebas, al registro de prompts de la Actividad 2 y a
    docs/evidencias_act2/.

  En "Estructura de carpetas" he añadido .github/workflows/pruebas.yml y tests/
  con sus subcarpetas. También he ampliado la descripción de docs/ y he incluido
  pytest.ini, que no pediste; si prefieres no tenerlo ahí, lo quito. No he
  ejecutado ningún comando.

  Qué revisar: que los enlaces y la tabla se vean bien en la vista previa de
  Markdown. Además, el punto 2 de "Limitaciones conocidas" dice que admin.py
  conserva código sin uso, pero en el paso 5 de la Actividad 2 limpiaste código
  sin uso. Si ya no está, dime y lo actualizo en otra petición.

> Sí, el código sin uso de admin.py se eliminó en el paso 5 de la Actividad 2
  (prompt T5-5). Actualiza el punto 2 de "Limitaciones conocidas" para indicar
  que está corregido, por ejemplo tachándolo o marcándolo como "Corregido en la
  Actividad 2", sin renumerar los demás puntos. Mantengo pytest.ini en la
  estructura. Modifica solo README.md. No ejecutes comandos.

  Searched for 1 pattern (ctrl+o to expand)

● Update(README.md)
  ⎿  Added 4 lines, removed 2 lines
      140 
      141  1. Las páginas de error (token CSRF caducado, 403 y 404) son l
           as de Werkzeug,
      142     en inglés.
      143 -2. `app/blueprints/admin.py` conserva código sin uso (`render_
          -template_string`                                              
      144 -   y `PLANTILLA_EN_CONSTRUCCION`). El texto es fijo, así que n
          -o es explotable.                                              
      143 +2. ~~`app/blueprints/admin.py` conserva código sin uso (`rende
          +r_template_string`                                            
      144 +   y `PLANTILLA_EN_CONSTRUCCION`). El texto es fijo, así que n
          +o es explotable.~~                                            
      145 +   **Corregido en la Actividad 2** (paso 5, prompt T5-5): se e
          +liminó ese                                                    
      146 +   código sin uso.                                            
      147  3. El login responde más rápido cuando el email no existe, lo
           que permite
      148     deducir qué emails están registrados midiendo el tiempo.
      149  4. Un socio que conoce la URL ve el formulario de reserva de u
           na sala

● He marcado el punto 2 de "Limitaciones conocidas" como corregido en README.md.
  El texto original queda tachado y debajo pone "Corregido en la Actividad 2"
  (paso 5, prompt T5-5). Los demás puntos mantienen su número. Busqué en app/ y
  ya no aparecen ni render_template_string ni PLANTILLA_EN_CONSTRUCCION.

  Qué revisar: el título del bloque sigue diciendo "Pendientes de la revisión de
  seguridad y calidad (no corregidos)", y ahora uno de sus puntos sí está
  corregido. Si quieres, en otra petición lo cambio, por ejemplo a "(salvo los
  marcados como corregidos)". Comprueba también en la vista previa que el
  tachado se ve bien en las dos líneas.

> Sí, cambia el título a "Pendientes de la revisión de seguridad y calidad
  (salvo los marcados como corregidos)". Modifica solo eso. No ejecutes
  comandos

● Update(README.md)
  ⎿  Added 1 line, removed 1 line
      136    sin estilos.
      137  - **Festivos:** no se contemplan.
      138 
      139 -**Pendientes de la revisión de seguridad y calidad (no corregi
          -dos)**                                                        
      139 +**Pendientes de la revisión de seguridad y calidad (salvo los 
          +marcados como corregidos)**                                   
      140 
      141  1. Las páginas de error (token CSRF caducado, 403 y 404) son l
           as de Werkzeug,
      142     en inglés.

● He cambiado el título del bloque en README.md a "Pendientes de la revisión de
  seguridad y calidad (salvo los marcados como corregidos)". No he tocado nada
  más ni he ejecutado ningún comando.

  Qué revisar: comprueba en la vista previa de Markdown que el título sigue en
  negrita y cabe bien en una línea.