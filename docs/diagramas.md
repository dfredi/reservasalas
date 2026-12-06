# Diagramas de ReservaSalas

Diagramas en Mermaid generados a partir de `docs/diseno.md` (§7.2, modelo de datos, y §11, decisiones tras la revisión de ambigüedades).

---

## 1. Diagrama de clases

```mermaid
classDiagram
    direction LR

    class Usuario {
        +int id
        +str nombre
        +str email
        +str password_hash
        +str rol
        +bool activo
    }

    class Sala {
        +int id
        +str nombre
        +int aforo
        +str descripcion
        +bool activa
    }

    class Equipamiento {
        +int id
        +str nombre
    }

    class Reserva {
        +int id
        +int usuario_id
        +int sala_id
        +datetime inicio
        +datetime fin
        +int asistentes
        +str motivo
        +str estado
        +datetime creada_en
        +datetime cancelada_en
        +int cancelada_por_id
    }

    class HorarioApertura {
        +int id
        +int dia_semana
        +time hora_apertura
        +time hora_cierre
        +bool cerrado
    }

    class ReservaService {
        <<servicio>>
        +crear_reserva(usuario, sala, inicio, fin, asistentes, motivo) Reserva
        +modificar_reserva(reserva, usuario, inicio, fin, asistentes) Reserva
        +cancelar_reserva(reserva, usuario) None
        +consultar_ocupacion(sala, dia) list~Reserva~
    }

    %% RN-01 · Sin solapes de reservas activas en la misma sala, intervalos [inicio, fin)
    ReservaService : -_validar_solape(sala, inicio, fin, reserva_excluida) str
    %% RN-02 · Dentro del horario de apertura del día
    ReservaService : -_validar_horario(inicio, fin) str
    %% RN-03 · 1 <= asistentes <= aforo de la sala
    ReservaService : -_validar_aforo(sala, asistentes) str
    %% RN-04 · No reservar en el pasado
    ReservaService : -_validar_no_pasado(inicio) str
    %% RN-05 · Duración 30 min-4 h, fin > inicio, horas en :00 o :30
    ReservaService : -_validar_duracion(inicio, fin) str
    %% RN-06 · Máximo 3 reservas activas futuras por socio (admin sin límite)
    ReservaService : -_validar_limite_reservas(usuario, reserva_excluida) str
    %% RN-07 · Cancelar o modificar hasta 24 h antes del inicio, inclusive
    ReservaService : -_validar_antelacion(reserva, usuario) str
    %% RN-08 · No reservar una sala desactivada
    ReservaService : -_validar_sala_activa(sala) str

    Usuario "1" -- "0..*" Reserva : titular
    Usuario "0..1" -- "0..*" Reserva : cancelada_por
    Sala "1" -- "0..*" Reserva : se reserva en
    Sala "0..*" -- "0..*" Equipamiento : dispone de

    ReservaService ..> Reserva : usa
    ReservaService ..> Sala : usa
    ReservaService ..> Usuario : usa
    ReservaService ..> HorarioApertura : consulta (RN-02)
```

**Decisiones de modelado:**
- Las cinco entidades son exactamente las de §7.2, con sus atributos; `rol` (`socio`/`admin`) y `estado` (`activa`/`cancelada`) se modelan como `str` con valores fijos, sin clases enumeradas que el diseño no recoge.
- Reserva tiene **dos asociaciones con Usuario**: la del titular (obligatoria, 1) y la de quien cancela (`cancelada_por_id`, opcional 0..1, vacía mientras la reserva esté activa; §11, decisión 12).
- ReservaService no es una entidad: se dibuja como estereotipo `<<servicio>>` con relaciones de **dependencia** (`..>`) hacia las clases que usa, no de asociación.
- Cada método privado de validación cubre una regla RN y devuelve el mensaje de error (o `None` si se cumple), para poder mostrar todos los errores a la vez (§11, decisión 6). `reserva_excluida` permite excluir la propia reserva al modificarla (§11, decisión 8).

---

## 2. Diagrama entidad-relación

```mermaid
erDiagram
    usuario {
        INTEGER id PK
        VARCHAR(80) nombre
        VARCHAR(120) email UK
        VARCHAR password_hash
        VARCHAR rol "socio | admin"
        BOOLEAN activo
    }

    sala {
        INTEGER id PK
        VARCHAR(60) nombre UK
        INTEGER aforo "1-50 (> 0)"
        VARCHAR(500) descripcion "opcional"
        BOOLEAN activa
    }

    equipamiento {
        INTEGER id PK
        VARCHAR nombre UK
    }

    sala_equipamiento {
        INTEGER sala_id PK, FK
        INTEGER equipamiento_id PK, FK
    }

    reserva {
        INTEGER id PK
        INTEGER usuario_id FK "titular"
        INTEGER sala_id FK
        DATETIME inicio
        DATETIME fin
        INTEGER asistentes
        VARCHAR(200) motivo
        VARCHAR estado "activa | cancelada"
        DATETIME creada_en
        DATETIME cancelada_en "NULL mientras esté activa"
        INTEGER cancelada_por_id FK "NULL mientras esté activa"
    }

    horario_apertura {
        INTEGER id PK
        INTEGER dia_semana UK "0-6"
        TIME hora_apertura
        TIME hora_cierre
        BOOLEAN cerrado
    }

    usuario ||--o{ reserva : "es titular de"
    usuario |o--o{ reserva : "cancela"
    sala ||--o{ reserva : "tiene"
    sala ||--o{ sala_equipamiento : "dispone de"
    equipamiento ||--o{ sala_equipamiento : "está en"
```

**Decisiones de modelado:**
- La relación N:M entre Sala y Equipamiento se resuelve con la tabla de asociación `sala_equipamiento`, cuya clave primaria es compuesta (`sala_id`, `equipamiento_id`), así una sala no puede tener dos veces el mismo equipamiento.
- `reserva` tiene dos FK a `usuario`: `usuario_id` (obligatoria) y `cancelada_por_id` (opcional, por eso la cardinalidad `|o` en el lado de usuario).
- Las longitudes de `VARCHAR` salen de la tabla de validación de campos (§11, decisión 17); donde el diseño no fija longitud (`password_hash`, `rol`, `estado`, nombre de equipamiento) se deja sin ella para concretarla en `models.py`.
- `horario_apertura` no tiene FK: el servicio la consulta por `dia_semana` para aplicar RN-02. Las fechas se guardan como `DATETIME` *naive* en hora local (§11, decisión 1).
- `dia_semana` es único (UK): solo puede haber un horario por día de la semana, así que la tabla tiene como máximo 7 filas.
