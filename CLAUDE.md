# Reglas de trabajo para el asistente (Actividad 1 · UNIR)

Contexto: proyecto académico en el que TODO el código lo genera el asistente, pero
el alumno supervisa, revisa y aprueba cada cambio. El diseño está en docs/diseno.md.

1. Atiende UNA sola petición cada vez. No planifiques ni ejecutes varias tareas seguidas.
2. Modifica o crea únicamente los archivos que se indiquen en la petición.
3. No ejecutes comandos (pip, flask, git, pytest...) salvo que se te pida expresamente;
   el alumno los ejecuta y te pasa el resultado.
4. Pregunta antes de: añadir dependencias, borrar código o archivos, o cambiar algo
   que no se haya pedido (p. ej. la estructura de la base de datos).
5. Si un requisito es ambiguo o falta información, pregunta antes de generar código.
6. Respeta el diseño de docs/diseno.md (requisitos RF, reglas RN, arquitectura y stack).
   Si crees que algo del diseño debería cambiar, propónlo y espera confirmación.
7. Estilo: Python con PEP 8, nombres en español y snake_case, docstrings en español,
   mensajes al usuario en español.
8. Al terminar cada respuesta, resume en 2-3 líneas qué has hecho y qué debería
   revisar o probar el alumno.