# Invariantes de la Ciudad (INV-CITY-xxx)

Propiedades de propiedad, población, emplazamiento y máquina de estados de presencia/protección de las ciudades.

Formato y severidades: [README.md](README.md). Presencia y protección: canon §9. Eras y población: canon §10.

---

## Contexto

Cada jugador tiene en MVP **una** ciudad, creada junto con él ([INV-PLAYER-003](player.md#inv-player-003)): un `TOWN_CENTER` más una zona urbana amurallada inicial. La ciudad es el ancla del jugador en el mundo: es donde se centra la vista al conectar (canon §13) y es el sujeto de la protección por desconexión.

### Máquina de estados de presencia

```mermaid
stateDiagram-v2
    [*] --> ONLINE: creación del jugador
    ONLINE --> OFFLINE_PENDING: sin ninguna sesión viva durante DisconnectGrace
    OFFLINE_PENDING --> PROTECTED: transcurre EO_CITY_OFFLINE_PROTECTION_COOLDOWN_SECONDS
    OFFLINE_PENDING --> ONLINE: reconexión
    PROTECTED --> ONLINE: reconexión
```

Parámetros canónicos que gobiernan la máquina:

| Variable | Valor por defecto | Rol |
|---|---|---|
| `EO_PRESENCE_TTL_SECONDS` | 30 | TTL de `presence:player:{playerId}` en Redis **y** valor de `DisconnectGrace` en el loop |
| `EO_PRESENCE_HEARTBEAT_SECONDS` | 10 | Periodicidad del heartbeat que renueva el TTL en Redis |
| `EO_CITY_OFFLINE_PROTECTION_COOLDOWN_SECONDS` | 300 | Espera en `OFFLINE_PENDING` antes de `PROTECTED` |

> **Quién decide la transición.** La decide el **game loop, con estado en RAM**: `Simulation` mantiene un contador de sesiones vivas por jugador y la marca `disconnectedAt` del instante en que cayó la última, y la fase 5 del tick (`ProcessTimers`) degrada a `OFFLINE_PENDING` cuando `now - disconnectedAt >= DisconnectGrace`, siendo `DisconnectGrace = EO_PRESENCE_TTL_SECONDS`. **No** se lee la expiración de la clave de Redis para decidirlo. Redis mantiene `presence:player:{playerId}` para observadores externos y para el futuro multiproceso, no como condición de esta transición. Un jugador con varias sesiones abiertas sigue `ONLINE` mientras le quede una: `handlePlayerDisconnected` sólo arma el margen cuando el contador llega a cero.

`protection_until` es `NULL` en MVP: la protección es indefinida mientras el jugador siga offline. `applyPresence` lo pone a `NULL` al volver a `ONLINE` y **nunca le asigna un valor** al entrar en `PROTECTED`. El campo existe para límites futuros; **no** se usa como temporizador en MVP. `city.update` lo emite como `protectionUntilMs`, que en MVP viaja siempre como `null`.

**El servidor es el único que decide el estado.** El cliente lo observa vía `city.update`. No existe ningún mensaje cliente→servidor v1 que altere `presence_state`.

> **Estado de estas fichas.** Reconciliadas con la suite por `EO-118`: cada fila `Cobertura` nombra tests que existen y pasan. La detección y la reparación **al arrancar** que prometen varias fichas las hace la validación de carga de `EO-119`: el paquete puro `internal/game/loadcheck` comprueba lo recién leído antes de `simulation.Hydrate`, y `postgres.LoadCheckRepo.CheckAndRepair` escribe lo reparable en una sola transacción, con un evento `InvariantRepaired` de auditoría por hallazgo. Un hallazgo `FAIL_FAST` aborta el arranque **sin escribir nada**, tampoco lo reparable. No se emite `city.update`: en el arranque no hay nadie conectado, y el snapshot de la primera conexión ya lleva el valor corregido.

---

<a id="inv-city-001"></a>
## INV-CITY-001 — Una ciudad tiene exactamente un owner

| Campo | Valor |
|---|---|
| Severidad | CRITICO |
| Aplicación | DB, TYPE, TEST |
| Milestone | M2 |
| Política ante violación | FAIL_FAST (constraint) |
| Cobertura | **Cubierto**: `DB` por `TestLasRestriccionesDeCiudadesRechazanFilasInvalidas`; el alta por `TestBootstrapCreaMundoCompletoDelJugador` (integration, `internal/persistence/postgres`) |

**Enunciado.** Toda fila de `cities` tiene una columna de owner no nula que referencia una fila existente de `players`, y esa columna es escalar: una ciudad nunca tiene cero ni dos propietarios simultáneos, ni siquiera durante una transferencia.

**Razón.** El owner de la ciudad determina quién recibe `city.update`, sobre quién se calcula la presencia que dispara la protección, y contra quién se evalúan las reglas de territorio y diplomacia. Una ciudad sin owner es una ciudad cuya presencia no es computable: quedaría permanentemente en el estado en que estuviera, protegida o expuesta, sin nadie que pudiera cambiarla. Una ciudad con dos owners hace ambiguo el resultado de cualquier chequeo de protección: dos jugadores con presencia distinta darían dos respuestas incompatibles a «¿está protegida?».

**Precisión (2026-11-23, [SPEC-CITY-FALL](../specs/city-fall.md), [ADR-050](../decisions/ADR-050-city-fall.md)).** Una ciudad caída (`fallen_at`) conserva su fila y su único dueño: la caída no transfiere la ciudad, la arrasa. Desde E31 tampoco hay transferencias.

El caso «durante una transferencia» merece énfasis: los cambios de ownership son **write-through inmediato y transaccional** (canon §12), de modo que el owner anterior y el nuevo nunca coexisten ni se ausentan; la transición es atómica.

**Cómo se garantiza.**

- `DB` — `cities.owner_player_id uuid NOT NULL REFERENCES players (id) ON DELETE CASCADE`, con la clave foránea declarada en línea. Al ser escalar y no nula, «exactamente uno» es estructural.
- `DOMAIN` — el límite MVP de **una ciudad por jugador** —lo que hace consistente el «centrar la vista en la ciudad del jugador» del canon §13— es una regla del **dominio**, no una constraint: la migración `000001` crea `cities_owner_idx` como índice **no único** sobre `owner_player_id`. La unicidad efectiva viene de que el único punto de alta es la transacción de bootstrap, y de que `State.CityOf(playerID)` indexa una sola ciudad por jugador en RAM. Convertirlo en índice único es un cambio de esquema y es **TBD (fuera de MVP)**.
- `DB` — la única unicidad declarada sobre `cities` es `cities_unique_center UNIQUE (center_x, center_y)`: dos ciudades no pueden compartir centro. Es lo que sostiene [INV-CITY-008](#inv-city-008).
- `DB` — `cities.version integer NOT NULL DEFAULT 0` habilita concurrencia optimista (canon §11): un cambio de ownership concurrente hace fallar al segundo escritor en vez de perder una escritura.
- `TYPE` — el agregado `city.City` en Go lleva `OwnerPlayerID uuid.UUID` como valor, no puntero; no existe representación de «sin owner» en memoria.

**Cómo se verifica.**

- `TestLasRestriccionesDeCiudadesRechazanFilasInvalidas` (integration) — un `INSERT` sin owner falla por `NOT NULL` (SQLSTATE `23502`) y uno con un `uuid` inexistente, por `cities_owner_player_id_fkey`.
- `TestBootstrapCreaMundoCompletoDelJugador` (integration) — la ciudad creada pertenece al jugador del alta y se encuentra por `GetByOwner`.
- No hay test de transferencia porque no existe ninguna ruta que cambie el owner de una ciudad: el único escritor de `owner_player_id` es el `INSERT` del alta.

**Violación en runtime.** Imposible en disco: la clave foránea y el `NOT NULL` la rechazan. Por eso `Hydrate` no comprueba el owner al cargar, y no lo necesita. No se asigna un owner por defecto bajo ninguna circunstancia.

---

<a id="inv-city-002"></a>
## INV-CITY-002 — Nada se crea por encima de `population_limit`

| Campo | Valor |
|---|---|
| Severidad | ALTO |
| Aplicación | DB, DOMAIN, TEST |
| Milestone | M2; reescrito en E8 por [ADR-029](../decisions/ADR-029-population-over-limit-and-house-destruction.md) |
| Política ante violación | REJECT |
| Cobertura | **Cubierto**: `DB` por `TestLasRestriccionesDeCiudadesRechazanFilasInvalidas`, `TestEntrenarSinPlazaSeRechazaSinDebitar`, `TestElTriggerDejaBajarElLimiteYNoSubirLaPoblacionPorEncima`, `TestSoloElRecuentoDeclaradoSubeLaPoblacionPorEncima` y `TestLaCargaRecuentaPorEncimaDelLimiteSinSubirlo` (integration); el predicado por `TestLimiteDePoblacion` (`internal/domain/city`), `TestCanTrainRespondeEnElOrdenDeLaSpec` (`internal/domain/production`), `TestRechazosDeEntrenamiento` y `TestUnaCiudadPorEncimaDeSuLimiteConservaYNoEntrena` (simulation); la carga por `TestUnaCiudadPorEncimaDelLimiteDeSuEraNoPierdeUnidades` y `TestUnaCiudadPorEncimaDeSuLimiteNoEsUnHallazgo` (`internal/game/loadcheck`) |

**Enunciado.** Para toda ciudad, `population >= 0`, y ninguna transacción que aumente `population` la deja por encima de `population_limit`.

**Precisión (2026-11-04, [ADR-029](../decisions/ADR-029-population-over-limit-and-house-destruction.md)).** Hasta E8 el enunciado era «en todo instante, `0 <= population <= population_limit`». El asedio ([SPEC-COMBAT-SIEGE](../specs/combat-siege.md)) destruye casas, y cada casa completa sumaba 5 al límite: una ciudad con la población al tope que pierde una casa queda por encima. Producto decidió (SPEC-COMBAT-SIEGE Q1) que sus unidades viven y que sólo deja de crear hasta volver bajo el límite. Lo que el invariante protege —que la era y las casas restrinjan cuánto se puede **crear**— sigue intacto.

**Razón.** El límite de población es el regulador económico y militar del juego: define cuántas unidades puede sostener un jugador y, por tanto, cuánta ventaja acumula. Si se pudiera crear por encima —aunque sea por una condición de carrera entre dos creaciones concurrentes— la progresión por eras dejaría de significar algo, porque la era ya no restringiría.

El fallo típico no es un olvido de comprobar, sino un **TOCTOU**: dos comandos leen `population = 19` con límite 20, ambos comprueban «cabe uno más» y ambos insertan, dejando 21.

**Cómo se garantiza.**

- `DB` — `population integer NOT NULL DEFAULT 0 CHECK (population >= 0)` en la columna (`000001`, nombre `cities_population_check`), y desde `000011` el trigger `cities_population_not_raised_over_limit`, que sustituye al `CHECK cities_population_within_limit`: rechaza un `INSERT` con `population > population_limit` y un `UPDATE` que sube `population` y la deja por encima, con `check_violation` y el nombre de restricción `cities_population_within_limit`. Bajar el límite o la población siempre pasa. Es la última línea de defensa de la reserva al entrenar.
- `DB` — la única escritura exenta es el recuento de la validación de carga, que declara `SET LOCAL eo.population_recount = 'on'`: recuenta unidades que ya existen, no crea ninguna (ADR-029 §3).
- `DOMAIN` — **escritores de `population`** (desde E1): el alta, que la recalcula con `CityRepo.UpdatePopulation` como recuento de unidades vivas en la transacción que crea los tres aldeanos; el encargo de `city.train`, que la sube en el coste de la unidad en la transacción del encargo (la reserva de `RN-ECON-010`, `postgres/economy.go`); la muerte de una unidad, que la baja (`postgres/combat.go`); y la validación de carga, que la recuenta ([INV-CITY-017](#inv-city-017)). Después del alta, sólo el encargo la sube. Desde E8, la destrucción de una casa baja `population_limit` sin tocar `population`.
- `DOMAIN` — `City.HasPopulationRoom(n int32) bool` (`internal/domain/city`) es el predicado de la creación de unidades: lo aplica `production.CanTrain` al validar `city.train` en el tick, contra la población de la RAM, que ya incluye las reservas de los encargos anteriores. Con la población por encima del límite es falso para todo `n > 0`. El loop es el único escritor de esa RAM, así que dos encargos no pueden comprobar a la vez «cabe uno más»: el TOCTOU de arriba no tiene dónde ocurrir en el tick.
- `DOMAIN` — rebasar el límite responde `POPULATION_LIMIT_REACHED` (canon §16) a `city.train`, lo rechace el tick o la base (`city.ErrPopulationLimit`). Que la regla exista no exime de la barrera de la base: la regla protege la experiencia y el trigger protege el dato si la RAM y la base llegaran a divergir.
- `DB` — `cities.version` permite detectar la escritura concurrente perdida cuando el incremento se hace por lectura-modificación-escritura.

**Cómo se verifica.**

- `TestLasRestriccionesDeCiudadesRechazanFilasInvalidas` (integration) — `population > population_limit` al insertar falla por `cities_population_within_limit` y `population = -1` por `cities_population_check`, el nombre que PostgreSQL da al `CHECK` de columna; un límite negativo sigue fallando por su propio `CHECK`, aunque el trigger vaya antes.
- `TestElTriggerDejaBajarElLimiteYNoSubirLaPoblacionPorEncima` (integration) — bajar el límite por debajo de la población pasa, bajar la población pasa, subirla mientras siga por encima falla con `cities_population_within_limit`, y entrenar en esa ciudad es `city.ErrPopulationLimit` sin debitar.
- `TestLimiteDePoblacion` (unit, `internal/domain/city`) — `HasPopulationRoom` deja de admitir unidades exactamente en el límite.
- `TestCanTrainRespondeEnElOrdenDeLaSpec` (unit, `internal/domain/production`) y `TestRechazosDeEntrenamiento` (simulation) — sin plaza, `city.train` se rechaza con `POPULATION_LIMIT_REACHED`; el de dominio comprueba además que la población se mira antes que la madera.
- `TestEntrenarSinPlazaSeRechazaSinDebitar` (integration) — con el límite rebajado a mano por debajo de la reserva, la base rechaza el encargo y no debita la madera: es la última barrera.
- `TestUnaCiudadPorEncimaDeSuLimiteConservaYNoEntrena` (simulation) — con la población al tope, perder una casa deja 25 sobre 20: nadie muere, la producción en curso nace y un `city.train` nuevo es `POPULATION_LIMIT_REACHED`.
- `TestUnaCiudadPorEncimaDelLimiteDeSuEraNoPierdeUnidades` y `TestUnaCiudadPorEncimaDeSuLimiteNoEsUnHallazgo` (`internal/game/loadcheck`) — la carga deja el límite en el de su era y sus casas, no en el recuento, y una ciudad por encima no es un hallazgo.
- `TestSoloElRecuentoDeclaradoSubeLaPoblacionPorEncima` y `TestLaCargaRecuentaPorEncimaDelLimiteSinSubirlo` (integration) — sólo la transacción que declara el recuento sube la población por encima del límite, y la carga real de una ciudad con 23 unidades y límite 20 la deja en 23 y 20.

**Violación en runtime.** Imposible en disco: el trigger y el `CHECK` de columna la rechazan, y en el alta eso aborta la transacción entera. Una ciudad por encima de su límite **no** es una violación: es el estado legal de una ciudad que perdió casas o cuya era bajó de `population_cap` (una fila de `eras` editada). La validación de carga ya no lo repara: deja `population_limit` en el de su era y sus casas ([INV-ECON-004](economy.md#inv-econ-004)) y `population` en el recuento ([INV-CITY-017](#inv-city-017)).

---

<a id="inv-city-003"></a>
## INV-CITY-003 — `population_limit` deriva de la era vigente

| Campo | Valor |
|---|---|
| Severidad | ALTO |
| Aplicación | DB, DOMAIN, TEST |
| Milestone | M2 |
| Política ante violación | REPAIR |
| Cobertura | **Cubierto**: el único escritor lo cumple por construcción y lo comprueban `TestElAltaTomaElLimiteDePoblacionDeSuEra`, `TestUnAltaConUnaEraInexistenteNoEscribeNada` y `TestLasRestriccionesDeCiudadesRechazanFilasInvalidas` (integration); la recomputación al cargar, `TestLasCiudadesSeReparanDesdeSusFuentes` (`internal/game/loadcheck`) y `TestLaCargaReparaYAuditaLoQueElEsquemaNoGarantiza` (integration) |

**Enunciado.** Para toda ciudad, `population_limit = era.population_cap + modificadores de edificios`, donde `era` es la era vigente de la ciudad. Hasta M7 el conjunto de modificadores era vacío; desde E1 lo forman las casas completas, y la fórmula exacta es [INV-ECON-004](economy.md#inv-econ-004): `population_limit == era.population_cap + 5 × casas COMPLETE`. Una ciudad sin casas sigue teniendo exactamente el `population_cap` de su era.

**Razón.** El límite es una función del estado, no un dato independiente. Si se puede escribir un `population_limit` arbitrario, la progresión por eras se puede saltar editando una fila, y la información de «qué era estoy jugando» deja de ser deducible del límite. El invariante mantiene el límite como valor **derivado y recomputable**, lo que a su vez permite corregirlo sin ambigüedad si diverge.

Eras del MVP, definidas en la tabla `eras`, **no en código** (canon §10):

| Era | `population_cap` |
|---|---|
| `STONE_AGE` | 20 |
| `BRONZE_AGE` | 50 |
| `IRON_AGE` | 100 |
| `CASTLE_AGE` | 150 |

**Cómo se garantiza.**

- `DB` — `cities.era text NOT NULL REFERENCES eras (code)`: la referencia es al **código** de la era, no a un `era_id` numérico. Los `population_cap` viven en `eras`, poblada por la migración `000002_seed_catalogs`, y ningún literal `20`/`50`/`100`/`150` aparece en el código Go: `city.EraDefinition` es la fila del catálogo, no una constante.
- `DB` — `cities.population_limit integer NOT NULL CHECK (population_limit >= 0)`: el límite nunca es negativo, ni siquiera transitoriamente durante una recomputación.
- `DOMAIN` — el catálogo de eras se representa en Go como `city.EraDefinition` (`Code`, `Name`, `Ordinal`, `PopulationCap`), que es una **fila de la tabla `eras`**, no una constante.
- `DOMAIN` — **vigente**: el único escritor de `population_limit` es el alta, y el `Bootstrapper` lo lee con `CityRepo.PopulationCapOf` de la tabla `eras`, dentro de la misma transacción que crea la ciudad. La petición de alta lleva la era y **no** el límite, así que ningún llamante puede pasar uno incoherente. Una era que no está en el catálogo hace fallar el alta entera con `ErrNotFound`. Una ciudad recién fundada no tiene casas, así que la derivación es la identidad.
- `DOMAIN` — desde E1, el cálculo vive en un punto único, `building.PopulationLimit`, y el segundo escritor es la finalización de una casa, que suma su bono en la misma transacción que la marca `COMPLETE` ([INV-ECON-004](economy.md#inv-econ-004)).
- `DOMAIN` — ninguna ruta cambia `cities.era`: el avance de era está **fuera del alcance implementado hoy**. Cuando exista, tendrá que recomputar `population_limit` en la misma transacción y emitir `city.update` (canon §13).
- `DOMAIN` — la validación de carga (`internal/game/loadcheck`, `EO-119`) compara cada `population_limit` con el `population_cap` de su era, leído con `CityRepo.ListEras`, más el bono de sus casas completas, y escribe ese valor (el hallazgo se registra como `INV-ECON-004` si la ciudad tiene casas). La única excepción es [INV-CITY-002](#inv-city-002): si las unidades vivas ya superan ese valor, el límite queda en el recuento.

**Cómo se verifica.**

- `TestElAltaTomaElLimiteDePoblacionDeSuEra` (integration) — para cada una de las cuatro eras sembradas por `000002_seed_catalogs`, una ciudad fundada en ella nace con su `population_cap` exacto, en la base y en la RAM.
- `TestUnAltaConUnaEraInexistenteNoEscribeNada` (integration) — una era fuera del catálogo hace fallar el alta y no deja ni el jugador.
- `TestLasRestriccionesDeCiudadesRechazanFilasInvalidas` (integration) — la mitad `DB`: `cities_era_fkey` y `cities_population_limit_check`.
- `TestLasCiudadesSeReparanDesdeSusFuentes` (unit, `internal/game/loadcheck`) — un límite de 99 en `STONE_AGE` vuelve a 20, con una sola escritura por ciudad aunque haya varios hallazgos.
- `TestLaCargaReparaYAuditaLoQueElEsquemaNoGarantiza` (integration) — el valor corregido queda en la base con su evento de auditoría, y el arranque siguiente ya no encuentra nada.
- Pendiente con su mecánica: el cambio de era, que no existe.

**Violación en runtime.** Detección en la validación de carga. Log `invariant_violation` con `inv_id=INV-CITY-003`, `entity=city:<id>` y, en `detail`, el límite persistido y el de la era. Política `REPAIR`: se escribe el valor recomputado con `version + 1` y se registra un `InvariantRepaired` de auditoría con el tick del arranque. No se emite `city.update`: no hay nadie conectado. La reparación es segura porque el valor correcto es una función determinista del estado; ver la excepción de [INV-CITY-002](#inv-city-002) si la reparación deja la ciudad por encima del límite.

---

<a id="inv-city-004"></a>
## INV-CITY-004 — El dominio de `presence_state` es cerrado

| Campo | Valor |
|---|---|
| Severidad | CRITICO |
| Aplicación | DB, TYPE, TEST |
| Milestone | M5 |
| Política ante violación | FAIL_FAST |
| Cobertura | **Cubierto**: `DB` por `TestLasRestriccionesDeCiudadesRechazanFilasInvalidas` (integration); `TYPE` por `TestEstadosDePresenciaValidos` (`internal/domain/city`); la frontera por `TestLosEstadosDePresenciaDelDominioSonLosDelEsquema` (`internal/protocol`) |

**Enunciado.** `cities.presence_state` toma exclusivamente uno de estos tres valores: `ONLINE`, `OFFLINE_PENDING`, `PROTECTED`. Ningún otro valor, incluidos `NULL`, la cadena vacía y variantes de capitalización, es admisible.

**Razón.** Toda decisión de protección es un `switch` sobre este campo. Un cuarto valor cae en la rama `default`, y esa rama tiene que decidir algo: si decide «no protegida», un jugador offline pierde su protección sin causa; si decide «protegida», un jugador online se vuelve intocable. Ambas son fallas de gameplay severas producidas por un dato mal escrito.

El canon §11 fija la representación: enums de dominio como `text` + `CHECK`, **no** tipos `ENUM` de PostgreSQL, para permitir evolución sin locks. Eso hace la constraint la única defensa a nivel de datos, y por tanto obligatoria.

**Cómo se garantiza.**

- `DB` — `CONSTRAINT cities_presence_state_valid CHECK (presence_state IN ('ONLINE', 'OFFLINE_PENDING', 'PROTECTED'))`, con la columna `text NOT NULL DEFAULT 'ONLINE'`. Ése es el nombre real de la constraint.
- `TYPE` — en Go, `city.PresenceState` es un tipo con nombre sobre `string` con las tres constantes exportadas (`PresenceOnline`, `PresenceOfflinePending`, `PresenceProtected`) y el predicado `PresenceState.Valid() bool`. `city.CanTransition` lo consulta antes de admitir una transición. La hidratación **no** lo llama: lo que viene de la base ya pasó el `CHECK`.
- `TYPE` — el esquema Zod de `city.update` y de `world.snapshot.cities[]` en `packages/protocol` declara el campo como un enum de esos tres literales, y un contract test comprueba que coincide exactamente con las constantes de Go.
- `DB` — el valor inicial en la creación de la ciudad es `ONLINE`, coherente con la máquina de estados.

**Cómo se verifica.**

- `TestLasRestriccionesDeCiudadesRechazanFilasInvalidas` (integration) — `cities_presence_state_valid` rechaza `online` en minúsculas, la cadena vacía y un valor inventado.
- `TestEstadosDePresenciaValidos` (unit, `internal/domain/city`) — `Valid()` acepta exactamente los tres valores y rechaza cualquier otro, incluida la capitalización incorrecta y la cadena vacía.
- `TestLosEstadosDePresenciaDelDominioSonLosDelEsquema` (contract, `internal/protocol`) — el enum del esquema exportado coincide con las tres constantes, en `city.update` y en el snapshot.

**Violación en runtime.** Imposible en disco mientras exista el `CHECK`, y por eso la carga no lo revalida. No se asume nunca un estado por defecto, porque cualquiera de los dos defaults posibles perjudica a alguien.

---

<a id="inv-city-005"></a>
## INV-CITY-005 — Solo transiciones permitidas de `presence_state`

| Campo | Valor |
|---|---|
| Severidad | ALTO |
| Aplicación | DOMAIN, TEST |
| Milestone | M5 |
| Política ante violación | REJECT (la transición no se aplica) |
| Cobertura | **Cubierto** por `TestAutomataDePresencia`, `TestTransicionAlMismoEstadoEsIdempotente`, `TestNextStateOnDisconnect` y `TestShouldEngageProtection` (`internal/domain/city`) y por `TestCicloDePresenciaYProteccion` y `TestReconexionDentroDelMargenNoDegradaLaCiudad` (`internal/game/simulation`) |

**Enunciado.** Todo cambio de `presence_state` pertenece al conjunto de aristas permitidas: `ONLINE → OFFLINE_PENDING`, `OFFLINE_PENDING → PROTECTED`, `OFFLINE_PENDING → ONLINE`, `PROTECTED → ONLINE`. Cualquier otro par origen-destino es inválido.

**Precisión sobre la identidad.** Reaplicar el estado actual (`from == to`) **es válido y no es un cambio**: `city.CanTransition` lo admite explícitamente como operación idempotente, y `applyPresence` retorna sin tocar nada ni emitir `city.update`. Eso es lo que permite reenviar `PlayerConnected` desde una segunda sesión sin efectos secundarios.

**Razón.** El salto prohibido más peligroso es `ONLINE → PROTECTED` directo: eliminaría el cooldown de 300 s, permitiendo a un jugador desconectarse y quedar instantáneamente intocable. Ese cooldown es precisamente lo que hace que desconectarse no sea una jugada táctica. El salto inverso `PROTECTED → OFFLINE_PENDING` también está prohibido: retrocedería a un jugador desde protección a espera sin que él hiciera nada.

Nótese qué transición **no existe**: `ONLINE → PROTECTED`. Y qué transición no requiere temporizador: `PROTECTED → ONLINE` es inmediata al reconectar, sin penalización.

**Cómo se garantiza.**

- `DOMAIN` — una única función `city.CanTransition(from, to PresenceState) bool` implementa la tabla completa, y un único punto de escritura, `Simulation.applyPresence`, la consulta antes de mutar. Ningún otro sitio escribe el campo; el repositorio sólo persiste el resultado.
- `DOMAIN` — la tabla de transición es exhaustiva y explícita, no un conjunto de `if` encadenados; los pares no listados devuelven `false` en lugar de caer en un `default` permisivo, y `applyPresence` emite `invariant_violation` y **no** aplica el cambio.
- `DOMAIN` — la condición de `ONLINE → OFFLINE_PENDING` es: el contador de sesiones vivas del jugador llegó a cero **y** transcurrió `DisconnectGrace` (= `EO_PRESENCE_TTL_SECONDS`, 30 s) desde ese instante. Se evalúa en la fase 5 del tick (`ProcessTimers`), no en el manejador de cierre del socket: un socket que se cae no es por sí solo una desconexión. La marca `disconnectedAt` es estado en RAM del propio loop, no una lectura de Redis. Si varios jugadores agotan el margen en el mismo tick, se degradan en orden ascendente de ciudad, nunca en el orden aleatorio del `map` que guarda las marcas.
- `DOMAIN` — `OFFLINE_PENDING → PROTECTED` la dispara `city.ShouldEngageProtection(state, lastOfflineAt, cooldown, now)` con `cooldown = EO_CITY_OFFLINE_PROTECTION_COOLDOWN_SECONDS`, evaluado con el `Clock` inyectado; nunca con `time.Now()`.
- `DOMAIN` — cada transición aplicada se encola hacia la persistencia (`city.presence` → `CityRepo.SetPresence`) y emite `city.update`. `CityProtectionEngaged` es un evento del canon §15 que el MVP no escribe ([../specs/presence.md](../specs/presence.md) §11).

**Cómo se verifica.**

- `TestAutomataDePresencia` (unit, `internal/domain/city`) — **existe y pasa**: matriz completa de pares origen-destino; sólo las cuatro aristas permitidas devuelven `true`.
- `TestTransicionAlMismoEstadoEsIdempotente` (unit, `internal/domain/city`) — **existe y pasa**: `from == to` es admisible y no cuenta como transición.
- `TestNextStateOnDisconnect` y `TestShouldEngageProtection` (unit, `internal/domain/city`) — **existen y pasan**: cubren los bordes exactos del cooldown.
- `TestCicloDePresenciaYProteccion` (simulation, `internal/game/simulation`) — **existe y pasa**: con `FakeClock`, desconexión → 29 s sigue `ONLINE` → 31 s `OFFLINE_PENDING` → 290 s más sigue `OFFLINE_PENDING` → vencido el cooldown, `PROTECTED`. No hay salto directo `ONLINE → PROTECTED`.
- `TestReconexionDentroDelMargenNoDegradaLaCiudad` (simulation, `internal/game/simulation`) — **existe y pasa**: reconectar dentro del margen mantiene `ONLINE` sin transición intermedia.
- `TestVariasSesionesDelMismoJugador` (simulation, `internal/game/simulation`) — **existe y pasa**: cerrar una de dos sesiones no arma el margen.
- `TestLasCiudadesQueDegradanEnElMismoTickSalenEnOrden` (simulation, `presence_test.go`) — seis jugadores que agotan el margen en el mismo tick se degradan siempre en orden de ciudad. Verificado contra el código anterior, que recorría el `map` y fallaba en la primera ronda.
- La rama que rechaza una arista prohibida no tiene test: ningún comando puede pedirla, y por eso llegar a ella se trata como un defecto.

**Violación en runtime.** Detección en `applyPresence` al consultar `city.CanTransition`. Log `invariant_violation` con `inv_id=INV-CITY-005`, `entity=city:<id>`, estado origen y destino. Política `REJECT`: se conserva el estado anterior y no se emite `city.update`. Un estado congelado que se puede investigar es preferible a una transición inventada que cambia las reglas bajo el jugador.

---

<a id="inv-city-006"></a>
## INV-CITY-006 — Una ciudad protegida rechaza las acciones prohibidas

| Campo | Valor |
|---|---|
| Severidad | CRITICO |
| Aplicación | DOMAIN, TEST |
| Milestone | M5 |
| Política ante violación | REJECT |
| Cobertura | **Cubierto**: `TestIsProtected` y `TestLaProteccionVenceEnSuTope` (`internal/domain/city`) el predicado y su tope; `TestTodaAccionDelCatalogoEstaClasificada` (`internal/game/simulation`) la clasificación; `TestRechazosDelAtaque` (caso «dueño protegido») y `TestLaProteccionAMitadDePersecucionTerminaElEnfrentamiento` el rechazo de la primera acción hostil, `unit.attack`, al ordenarla y en cada golpe; `TestRechazosDeLaReclamacion` (caso «dueño protegido») y `TestQueRompeUnaReclamacion` (caso «el dueño queda protegido») el de `unit.claim`, al ordenarla y en cada tick (SPEC-TERRITORY-CONQUEST) |

**Enunciado.** Mientras `presence_state = PROTECTED`, toda acción del conjunto prohibido por la regla de protección dirigida contra esa ciudad o contra su territorio se rechaza con `CITY_PROTECTED`, sin producir ningún efecto sobre el estado.

**Razón.** La protección por desconexión es la promesa del juego a sus jugadores: apagar el ordenador no debe costar la partida. Si una sola vía de acción se salta la comprobación, la promesa es falsa y la protección se convierte en una falsa sensación de seguridad, que es peor que no tenerla.

El riesgo estructural es la **dispersión**: cada nueva acción que se añada al juego es una oportunidad de olvidar el chequeo. Por eso el invariante se garantiza en un punto único y obligatorio, no repitiendo `if` en cada handler.

**Cómo se garantiza.**

- `DOMAIN` — el predicado autoritativo es `City.IsProtected() bool` (`internal/domain/city`), que devuelve `PresenceState == PROTECTED` y nada más. Cuando exista la primera acción hostil, el punto único que la consulte devolverá `CITY_PROTECTED` (código estable del catálogo, `protocol.CodeCityProtected`); toda acción clasificada como hostil deberá pasar por él, sin ruta alternativa.
- `DOMAIN` — la clasificación de acciones existe desde [ADR-016](../decisions/ADR-016-foreign-territory-actions.md): `simulation.ActionPolicyOf` dice, para cada mensaje cliente→servidor que actúa sobre el mundo, si es hostil y dónde se permite, y un test recorre el catálogo cerrado `protocol.ClientMessageTypes` y falla si alguno no está clasificado ni declarado de sesión. Añadir una acción sin decidir si es hostil deja de ser un olvido posible. Hoy ninguna lo es: moverse, cancelar, guarnecer y salir no son agresión (la guarnición, por `RN-GARR-009`).
- `DOMAIN` — la evaluación usa el `presence_state` autoritativo del servidor. El cliente nunca aporta el estado de protección; lo observa por `city.update` ([INV-SEC-001](security.md#inv-sec-001)).
- `DOMAIN` — `protection_until` es `NULL` en MVP (protección indefinida mientras el jugador siga offline, canon §9): el chequeo depende del estado, **no** de una comparación de fechas. Un chequeo escrito como `now < protection_until` sería incorrecto en MVP, porque con `NULL` daría siempre falso.

**Alcance real** (precisión 2026-11-02). La primera acción hostil es `unit.attack` ([../specs/combat-raid.md](../specs/combat-raid.md)), y su punto único de rechazo es `Simulation.attackBlocked`, que consulta `City.ProtectedAt(now)`: la protección es del jugador entero, así que frena el ataque a cualquier unidad suya, dentro o fuera de la ciudad (decisión Q2), y deja de frenar al vencer su tope (`RN-PRESENCE-036`). El mismo predicado se reevalúa en cada golpe. El asedio y el saqueo de ciudades siguen fuera de scope.

Distinción con diplomacia: el `garrison` de unidades ajenas requiere un `treaties` en estado `ACTIVE` con `allows_garrison` (canon §10) y se rechaza con `TREATY_REQUIRED`, que es un código distinto y una regla distinta. La protección no sustituye a la diplomacia ni viceversa, y no bloquea la entrada de una guarnición aliada: `TestLaProteccionOfflineDelAnfitrionNoBloqueaLaEntrada` (`internal/domain/garrison`) lo fija.

**Cómo se verifica.**

- `TestIsProtected` (unit, `internal/domain/city`) — **existe y pasa**: `IsProtected()` es verdadero exactamente en `PROTECTED`, y lo es con `ProtectionUntil == nil`, que es el caso del MVP.
- `TestCatalogoDeErroresCoincideConElExportado` (contract, `internal/protocol`) — **existe y pasa**: `CITY_PROTECTED` está en el catálogo cerrado de 22 códigos y coincide con el exportado por `packages/protocol`.
- `TestRechazosDelAtaque` (unit, `internal/game/simulation`), caso «dueño protegido» — **existe y pasa**: `unit.attack` contra una unidad de un jugador protegido devuelve `CITY_PROTECTED` sin enfrentamiento ni movimiento. `TestLaProteccionAMitadDePersecucionTerminaElEnfrentamiento` — **existe y pasa**: si la protección llega durante la persecución, no cae ningún golpe. `TestLaProteccionVencidaYElTratadoCaducadoNoFrenan` fija que una protección vencida ya no frena.
- `TestTodaAccionDelCatalogoEstaClasificada` (unit, `internal/game/simulation`) — **existe y pasa**: todo mensaje del catálogo cerrado es de sesión o está clasificado, y no las dos cosas. `TestSoloAtaqueSaqueoAsedioYReclamarSonHostilesYNingunaSeRestringePorTerritorio` fija que las hostiles son `unit.attack`, `unit.pillage`, `unit.demolish`, `unit.claim` y, desde E31, `unit.assault` ([city-fall.md](../specs/city-fall.md) §6), y que ninguna se restringe por territorio. **Precisión (2026-11-23):** hasta E5 el test se llamaba `TestSoloElAtaqueEsHostilYNingunaSeRestringePorTerritorio` y la única hostil era `unit.attack`; el test cambió de nombre con el saqueo (E5) y el nombre creció con el asedio (E8) y la reclamación (E12).

**Violación en runtime.** No hay ruta conocida: el golpe sólo se calcula si `attackBlocked` no lo impide, en el mismo tick. Log `invariant_violation` con `inv_id=INV-CITY-006`, `city_id`, acción y `player_id` del actor. Política `REJECT` antes del efecto. Una violación consumada se trata como incidente: la protección es una garantía hacia el jugador, y su ruptura debe revisarse manualmente, no repararse en silencio.

---

<a id="inv-city-007"></a>
## INV-CITY-007 — El centro de la ciudad está sobre un tile válido

| Campo | Valor |
|---|---|
| Severidad | ALTO |
| Aplicación | DOMAIN, TEST |
| Milestone | M2 |
| Política ante violación | FAIL_FAST en creación |
| Cobertura | **Cubierto**: la creación por `TestElSitioCaeDentroDelMundoYSobreTerrenoTransitable`, `TestSinTerrenoTransitableNoHaySitio`, `TestUnCandidatoJuntoAlBordeSeDescarta` y `TestUnObstaculoEnElEntornoDescartaElCandidato` (`internal/game/founding`); la revalidación al arrancar por `TestUnCentroSobreAguaAbortaElArranque` (`internal/game/loadcheck`) y, sin escribir nada, `TestUnFatalAbortaLaCargaSinEscribirNada` (integration) |

**Enunciado.** Las coordenadas del centro de toda ciudad cumplen [INV-WORLD-001](world.md#inv-world-001) (dentro de `[0, EO_WORLD_WIDTH) × [0, EO_WORLD_HEIGHT)`) y el tile correspondiente tiene un terreno con `walkable = sí` según el canon §5.

**Razón.** El centro de la ciudad es a la vez ancla espacial y de red: es el punto en que se centra el área de interés al conectar (canon §13) y el origen desde el que se colocan los tres aldeanos iniciales. Un centro fuera de límites hace que el cálculo de `chunkId` produzca un chunk arbitrario y el jugador quede suscrito a una región del mundo que no es la suya. Un centro sobre `WATER` o `MOUNTAIN` deja una ciudad físicamente inalcanzable: ninguna unidad puede llegar a ella porque el pathfinder no expandirá nunca ese tile, lo que convierte la ciudad en un objeto decorativo permanentemente aislado.

Distinción importante: se exige terreno **transitable**, no ausencia de ocupación. La propia ciudad marca su zona urbana en la capa de ocupación al crearse; exigir un tile libre de ocupación sería contradictorio consigo mismo.

**Cómo se garantiza.**

- `DOMAIN` — `founding.FindSite` sólo considera candidatos cuyo entorno de radio 3 entero pasa `World.IsWalkable` —dentro del mundo, terreno transitable y sin ocupar—, lo que incluye el rectángulo 3 × 3 de la zona urbana amurallada, con una separación mínima de 24 tiles respecto de cualquier otro centro. Si no encuentra candidato devuelve `ErrNoSite`, la API responde `NO_SITE_AVAILABLE` y el alta no escribe nada ([INV-PLAYER-003](player.md#inv-player-003)): no se coloca la ciudad en un sitio inválido.
- `DOMAIN` — la búsqueda ocurre antes de abrir la transacción del alta (`RN-PLAYER-014` de [../specs/player.md](../specs/player.md)), contra el mundo ya cargado y validado por [INV-WORLD-002](world.md#inv-world-002).
- `DOMAIN` — el rango de coordenadas **no** lo verifica ninguna constraint: la migración `000001` declara `center_x integer NOT NULL` y `center_y integer NOT NULL` sin `CHECK` de límites, porque el límite superior es `EO_WORLD_WIDTH`/`EO_WORLD_HEIGHT` y eso es configuración, no esquema. La transitabilidad tampoco es verificable con un `CHECK`, porque el terreno vive en `world_chunks` como `bytea`. Ambas mitades del invariante se garantizan en dominio y test, y así se declara explícitamente: la ficha declara `DOMAIN` y `TEST`, no `DB`.
- `DOMAIN` — la validación de carga (`internal/game/loadcheck`, `EO-119`) revalida cada centro contra el terreno regenerado: dentro del mundo y sobre terreno transitable. Mira el terreno, no la capa de ocupación, que en ese momento aún no tiene las murallas. Como el terreno se regenera siempre desde la semilla ([INV-WORLD-005](world.md#inv-world-005)), una divergencia sólo puede venir de un cambio del generador o de una fila editada a mano.

**Cómo se verifica.**

- `TestElSitioCaeDentroDelMundoYSobreTerrenoTransitable` (unit, `internal/game/founding`) — sobre el generador real y seis semillas, el centro cae dentro del mundo, todo su entorno de radio 3 es transitable, la zona urbana es exactamente el 3 × 3 y los aldeanos nacen fuera de la muralla sobre terreno transitable.
- `TestSinTerrenoTransitableNoHaySitio` (unit) — en un mundo de agua, `FindSite` devuelve `ErrNoSite` en lugar de colocar la ciudad.
- `TestUnCandidatoJuntoAlBordeSeDescarta` y `TestUnObstaculoEnElEntornoDescartaElCandidato` (unit) — un entorno que se sale del mundo o que tiene un solo tile intransitable descarta el candidato. Verificado por mutación: comprobar sólo el centro hace fallar los tres tests.
- `TestUnCentroSobreAguaAbortaElArranque` (unit, `internal/game/loadcheck`) — un centro sobre `WATER` produce el hallazgo `FAIL_FAST`.
- `TestUnFatalAbortaLaCargaSinEscribirNada` (integration) — con un hallazgo `FAIL_FAST`, ni siquiera lo reparable llega a la base. Verificado por mutación: sin el aborto, el test falla.

**Violación en runtime.** En la colocación, `FindSite` no devuelve un sitio inválido. Al arrancar, la validación de carga emite `invariant_violation` con `inv_id=INV-CITY-007`, `entity=city:<id>` y las coordenadas en `detail`. Política `FAIL_FAST`: en creación, rollback; en arranque, aborta antes de aceptar conexiones y sin escribir ninguna otra reparación. Reubicar automáticamente una ciudad existente está prohibido: mover la ciudad de un jugador sin su conocimiento es un efecto de gameplay mayor que el problema que resolvería.

---

<a id="inv-city-008"></a>
## INV-CITY-008 — Las zonas urbanas de dos ciudades nunca se solapan

| Campo | Valor |
|---|---|
| Severidad | ALTO |
| Aplicación | DB, DOMAIN, TEST |
| Milestone | M2 |
| Política ante violación | FAIL_FAST en creación |
| Cobertura | **Cubierto**: `DB` por `TestDosCiudadesNoPuedenCompartirCentro` y `TestLasRestriccionesDeCiudadesRechazanFilasInvalidas`; la separación por `TestVariasFundacionesGuardanLaDistanciaYNoSeSolapan` (`internal/game/founding`) y, con altas simultáneas, por `TestAltasSimultaneasGuardanLaDistanciaMinima` (integration) |

**Enunciado.** Las zonas urbanas de dos ciudades distintas nunca comparten un tile en la capa de ocupación: dos ciudades no pueden tener el mismo centro y la separación Chebyshev mínima entre centros es de 24 tiles, muy por encima del 3 × 3 que ocupa cada zona.

**Razón.** La capa de ocupación es un conjunto de tiles bloqueados, no un mapa de propietarios: `World.SetBlocked` no guarda quién bloqueó qué. Si dos zonas urbanas compartieran tiles, destruir o mover una de las dos ciudades desbloquearía tiles que la otra sigue necesitando bloqueados, o al revés dejaría bloqueados tiles sin dueño para siempre. El invariante evita ese problema por geometría en lugar de por contabilidad: si las zonas no pueden tocarse, no hace falta llevar cuentas.

El margen es deliberadamente enorme. Cada zona urbana es un rectángulo 3 × 3 (radio 1 alrededor del centro), así que dos zonas se tocarían con centros a distancia Chebyshev 2. La separación mínima real es **24**, doce veces ese mínimo: no se busca sólo evitar el solape, sino garantizar que entre dos ciudades quepa terreno jugable.

**Cómo se garantiza.**

- `DB` — `CONSTRAINT cities_unique_center UNIQUE (center_x, center_y)`: dos ciudades no pueden compartir centro, ni siquiera por un `INSERT` directo.
- `DOMAIN` — `founding.FindSite` descarta todo candidato a menos de `minCityDistance = 24` tiles Chebyshev de cualquier centro existente, y exige además un entorno despejado de `clearRadius = 3`. La búsqueda es en espiral desde una semilla derivada del nombre de usuario, así que es determinista y reproducible.
- `DOMAIN` — «cualquier centro existente» incluye las altas simultáneas. `FindSite` busca fuera de la transacción (`RN-PLAYER-014`), así que dos altas pueden elegir a la vez sitios incompatibles. Por eso el `Bootstrapper` toma `pg_advisory_xact_lock` al empezar la transacción, vuelve a leer los centros dentro de ella y comprueba el elegido con `founding.FarEnough`, que es una pasada barata por la lista. Si otra alta se adelantó, deshace la transacción y repite la búsqueda, hasta tres veces; agotadas, el alta falla con `ErrPlacementContended` sin escribir nada y la API responde `SITE_CONTENDED` (503, `Retry-After: 1`). Antes de `EO-118` no había segunda comprobación, y dos registros simultáneos podían fundar a menos de 24 tiles: el `UNIQUE` sólo impide compartir el centro exacto.
- `DOMAIN` — el bloqueo se aplica como un único `World.SetBlocked(minX, minY, maxX, maxY, true)` con `townCenterRadius = 1`: la zona urbana es exactamente el 3 × 3 alrededor del centro, sin bordes borrosos que pudieran solaparse por un error de aritmética de índices.

**Cómo se verifica.**

- `TestDosCiudadesNoPuedenCompartirCentro` (integration) — la segunda alta con el mismo centro falla. `TestLasRestriccionesDeCiudadesRechazanFilasInvalidas` comprueba que es `cities_unique_center` quien la rechaza.
- `TestVariasFundacionesGuardanLaDistanciaYNoSeSolapan` (unit, `internal/game/founding`) — doce fundaciones seguidas desde la misma región: ningún par de centros a menos de 24 y ningún par de zonas 3 × 3 con un tile en común. Compara contra el 24 literal de esta ficha y no contra la constante, y por eso detecta que alguien la baje.
- `TestAltasSimultaneasGuardanLaDistanciaMinima` (integration) — seis altas simultáneas con la misma semilla: toda ciudad confirmada queda a 24 o más de las demás, y las que no caben fallan con `ErrPlacementContended` y ningún otro error.
- `TestUnSitioQueOtraAltaOcupoSeVuelveABuscar` y `TestUnSitioSiempreOcupadoAgotaLosIntentosSinEscribir` (integration) — un sitio que otra alta ocupó mientras tanto provoca otra búsqueda, y tres seguidos hacen fallar el alta sin escribir. Verificado por mutación: sin la comprobación de dentro fallan los tres tests.
- `TestFarEnoughEsLaSeparacionDeLaSpec` (unit) — 23 tiles no bastan y 24 sí, en las cuatro direcciones.

**Violación en runtime.** `FindSite` no devuelve un candidato demasiado cerca, y `cities_unique_center` rechaza el centro repetido; en los dos casos se aplica `FAIL_FAST` y la fundación no ocurre. La carga del arranque no revisa distancias: sólo una fila escrita a mano podría violarlas. Reubicar una ciudad ya existente está prohibido por la misma razón que en [INV-CITY-007](#inv-city-007).

---

<a id="inv-city-009"></a>
## INV-CITY-009 — `population` es el recuento de unidades vivas de la ciudad (DEROGADO)

**Estado: DEROGADO el 2026-10-27 por [ADR-023](../decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md).** El número queda quemado. Lo sustituye [INV-CITY-017](#inv-city-017).

**Enunciado derogado.** Para toda ciudad, `cities.population` es igual al número de filas de `units` con `city_id` de esa ciudad y `status <> 'DEAD'`, tras cada transacción confirmada.

**Por qué se deroga.** SPEC-ECON-WOOD reserva la población al **ordenar** un entrenamiento (`RN-ECON-010`): `population += 1` en la transacción del encargo, para que el `CHECK (population <= population_limit)` de `cities` siga siendo la última barrera mientras el aldeano se entrena. Desde ese momento, y hasta que el aldeano nace, la población es el recuento de unidades vivas **más uno**: el enunciado de arriba deja de ser cierto por diseño. Mientras no existió ninguna ruta que creara unidades después del alta, los dos enunciados coincidían.

Lo que el invariante protegía —que el contador denormalizado no diverja de sus fuentes— lo protege [INV-CITY-017](#inv-city-017) con la fuente completa.

---

<a id="inv-city-010"></a>
## INV-CITY-010 — Fundar una ciudad no muta el terreno

| Campo | Valor |
|---|---|
| Severidad | ALTO |
| Aplicación | DOMAIN, TEST |
| Milestone | M2 |
| Política ante violación | FAIL_FAST |
| Cobertura | **Cubierto** por `TestCapaDeOcupacionNoMutaElTerreno` (`internal/game/world`) y `TestMundoPersistidoCoincideByteAByteConLaSemilla` (integration) |

**Enunciado.** El `TerrainType` de un tile nunca cambia por la existencia de una ciudad: el contenido de `world_chunks` regenerado desde `EO_WORLD_SEED` es idéntico byte a byte antes y después de fundar ciudades; fundar sólo escribe la capa de ocupación.

**Razón.** Terreno y ocupación son dos capas distintas por diseño (ver el contexto de [world.md](world.md)), y la separación es lo que hace que [INV-WORLD-005](world.md#inv-world-005) siga siendo cierto en un mundo poblado: si fundar una ciudad reescribiera el terreno a un valor «urbano», el mapa dejaría de ser función pura de la semilla y regenerarlo produciría un mundo distinto del persistido. A partir de ahí, la validación de arranque no podría distinguir «el generador cambió» de «hay ciudades».

La consecuencia práctica es que el terreno bajo una ciudad **sigue siendo el que era**: si se derribara la muralla, el tile vuelve a ser `GRASSLAND` o `FOREST` sin necesidad de recordar qué había. La ocupación es un overlay booleano reconstruible; el terreno es dato generado.

**Cómo se garantiza.**

- `DOMAIN` — `World.SetBlocked(minX, minY, maxX, maxY, bool)` escribe **exclusivamente** la capa de ocupación. No existe ninguna función exportada que escriba el array de terreno después de la generación.
- `DOMAIN` — `World.IsWalkable` combina las dos capas en la lectura (`terreno walkable` **y** `no bloqueado`), de modo que el efecto de bloqueo se obtiene sin tocar el terreno.
- `DOMAIN` — la fundación de ciudad llama a `SetBlocked` sobre el rectángulo 3 × 3 y a nada más; los aldeanos se colocan fuera de ese rectángulo, a `spawnRadius = 2`.

**Cómo se verifica.**

- `TestCapaDeOcupacionNoMutaElTerreno` (unit, `internal/game/world`) — tras `SetBlocked`, `TerrainAt` devuelve el mismo valor que antes y sólo `IsWalkable` cambia.
- `TestMundoPersistidoCoincideByteAByteConLaSemilla` (integration) — `world_chunks` coincide byte a byte con el terreno que genera la semilla. No funda ciudades: no hace falta, porque fundar no escribe `world_chunks`.

**Violación en runtime.** No tiene por dónde ocurrir. El terreno sólo se escribe al generar el mundo, `world_chunks` sólo se escribe la primera vez que arranca, y el servidor **regenera** el terreno desde la semilla en cada arranque en lugar de leerlo de `world_chunks` ([INV-WORLD-005](world.md#inv-world-005)). No hay comparación de arranque contra la copia persistida; si algún día los mapas se editan y `world_chunks` pasa a ser la fuente, esta ficha tendrá que volver a decir cómo se detecta.

---

<a id="inv-city-011"></a>
## INV-CITY-011 — Un estado no `ONLINE` siempre tiene marca de desconexión

| Campo | Valor |
|---|---|
| Severidad | ALTO |
| Aplicación | DOMAIN, TEST |
| Milestone | M5 |
| Política ante violación | REPAIR |
| Cobertura | **Cubierto**: la escritura por `TestLasMarcasDePresenciaAcompañanAlEstadoYNoRetroceden` (tras cada tick de un ciclo largo) y `TestCicloDePresenciaYProteccion` (`internal/game/simulation`); la reparación al cargar, `TestLasCiudadesSeReparanDesdeSusFuentes` (`internal/game/loadcheck`) y `TestLaCargaReparaYAuditaLoQueElEsquemaNoGarantiza` (integration) |

**Enunciado.** Si `cities.presence_state` es distinto de `'ONLINE'`, entonces `cities.last_offline_at IS NOT NULL`.

**Razón.** `last_offline_at` no es un dato informativo: es el **origen del cooldown** que decide cuándo `OFFLINE_PENDING` pasa a `PROTECTED`. `ShouldEngageProtection` devuelve `false` si `lastOfflineAt` es `nil`, así que una ciudad `OFFLINE_PENDING` con la marca nula se queda **atascada para siempre**: nunca alcanza la protección y su dueño pierde exactamente la garantía que el sistema le promete. Y una ciudad `PROTECTED` sin marca es un estado del que no se puede reconstruir cuándo empezó la protección, lo que hace imposible auditar si se concedió a tiempo ([INV-CITY-013](#inv-city-013)).

**Cómo se garantiza.**

- `DOMAIN` — `Simulation.applyPresence` escribe `LastOfflineAt = now` en el mismo paso en que fija el estado `OFFLINE_PENDING`, y `CityRepo.SetPresence` persiste las dos columnas en la misma sentencia. No hay ninguna ruta que fije el estado sin la marca.
- `DOMAIN` — `PROTECTED` sólo es alcanzable desde `OFFLINE_PENDING` ([INV-CITY-005](#inv-city-005)), que ya escribió la marca; y ninguna transición la borra. El único punto que toca `ProtectionUntil` es la vuelta a `ONLINE`, que lo pone a `NULL` sin tocar `LastOfflineAt`.
- `DOMAIN` — el valor de `now` viene del `Clock` inyectado, el mismo que evalúa el cooldown: origen y comparación usan el mismo reloj.

**Cómo se verifica.**

- `TestLasMarcasDePresenciaAcompañanAlEstadoYNoRetroceden` (simulation, `presence_test.go`) — tras **cada** tick de un ciclo de cinco conexiones y desconexiones, con cortes dentro y fuera del margen y protecciones concedidas y levantadas, ningún estado distinto de `ONLINE` carece de marca.
- `TestCicloDePresenciaYProteccion` (simulation) — al degradar a `OFFLINE_PENDING` la marca deja de ser nula.
- `TestLasCiudadesSeReparanDesdeSusFuentes` (unit, `internal/game/loadcheck`) y `TestLaCargaReparaYAuditaLoQueElEsquemaNoGarantiza` (integration) — una ciudad `OFFLINE_PENDING` sin marca la recibe con el instante del arranque, en memoria y en la base.

**Violación en runtime.** Sólo una fila editada a mano podría producirla. Detección en la validación de carga. Log `invariant_violation` con `inv_id=INV-CITY-011` y `entity=city:<id>`. Política `REPAIR`: se fija `last_offline_at` al instante de la detección y se registra un `InvariantRepaired`. Es una reparación conservadora —retrasa la protección, nunca la adelanta—, que es el lado seguro del error.

---

<a id="inv-city-012"></a>
## INV-CITY-012 — Una ciudad `ONLINE` no arrastra `protection_until`

| Campo | Valor |
|---|---|
| Severidad | ALTO |
| Aplicación | DOMAIN, TEST |
| Milestone | M5 |
| Política ante violación | REPAIR (limpiar el campo) |
| Cobertura | **Cubierto**: la escritura por `TestLasMarcasDePresenciaAcompañanAlEstadoYNoRetroceden` y `TestCicloDePresenciaYProteccion` (`internal/game/simulation`) y por `TestTransicionesDePresenciaSePersisten` (integration); la reparación al cargar, `TestLasCiudadesSeReparanDesdeSusFuentes` (`internal/game/loadcheck`) |

**Enunciado.** Si `cities.presence_state = 'ONLINE'`, entonces `cities.protection_until IS NULL`.

**Razón.** `protection_until` es el campo previsto para una protección **con caducidad**, que el MVP no implementa: hoy es siempre `NULL` y la protección se decide exclusivamente por el estado. Un `protection_until` no nulo sobre una ciudad `ONLINE` es, por tanto, un residuo: significa que alguien escribió el campo y la vuelta a `ONLINE` no lo limpió.

El peligro no es del MVP sino del futuro inmediato. En cuanto exista una comprobación del tipo `now < protection_until`, ese residuo protegería a un jugador **conectado**, que es justo lo contrario de lo que la mecánica pretende: la protección por desconexión existe para quien no está. Mantener el campo limpio mientras no se usa es lo que impide que su primer uso herede basura.

**Cómo se garantiza.**

- `DOMAIN` — `Simulation.applyPresence` pone `ProtectionUntil = nil` en la rama `ONLINE`, en el mismo paso en que fija el estado. Es la única rama que toca el campo.
- `DOMAIN` — ninguna ruta del MVP **asigna** un valor a `ProtectionUntil`: la rama `PROTECTED` no lo escribe. El campo sólo puede pasar de `NULL` a `NULL`.
- `BOUNDARY` — `city.update` emite `protectionUntilMs` como `null` cuando el campo es nulo, de modo que el cliente no puede inferir una caducidad inexistente.

**Cómo se verifica.**

- `TestLasMarcasDePresenciaAcompañanAlEstadoYNoRetroceden` (simulation) — tras cada tick del ciclo, ninguna ciudad `ONLINE` tiene `ProtectionUntil`.
- `TestCicloDePresenciaYProteccion` (simulation) — volver de `PROTECTED` a `ONLINE` deja el campo nulo.
- `TestTransicionesDePresenciaSePersisten` (integration) — en la base, la vuelta a `ONLINE` escribe `protection_until = NULL`.
- `TestLasCiudadesSeReparanDesdeSusFuentes` (unit, `internal/game/loadcheck`) — una ciudad `ONLINE` con `protection_until` lo pierde al cargar.

**Violación en runtime.** Sólo una fila editada a mano podría producirla. Detección en la validación de carga. Log `invariant_violation` con `inv_id=INV-CITY-012` y `entity=city:<id>`. Política `REPAIR`: se pone el campo a `NULL` y se registra un `InvariantRepaired`; no hay `city.update` porque en el arranque no hay nadie conectado. La reparación es segura porque en MVP el valor correcto es siempre `NULL`.

---

<a id="inv-city-013"></a>
## INV-CITY-013 — La protección nunca se concede antes de tiempo

| Campo | Valor |
|---|---|
| Severidad | CRITICO |
| Aplicación | DOMAIN, TEST |
| Milestone | M5 |
| Política ante violación | FAIL_FAST (la transición no se aplica) |
| Cobertura | **Cubierto** por `TestShouldEngageProtection` (`internal/domain/city`) y `TestCicloDePresenciaYProteccion` (`internal/game/simulation`) |

**Enunciado.** Para toda ciudad en `'PROTECTED'`, el instante actual no es anterior a `last_offline_at` más `EO_CITY_OFFLINE_PROTECTION_COOLDOWN_SECONDS`: la protección nunca se concede antes de que venza el cooldown completo.

**Razón.** El cooldown de 300 s es lo único que impide que desconectarse sea una jugada táctica. Si la protección se concediera antes —por un error de signo en la comparación, por un redondeo, o porque alguien usó `<=` donde tocaba `<`—, un jugador a punto de perder una batalla podría cerrar el cliente y volverse intocable en el acto. La mecánica pasaría de ser una promesa de que apagar el ordenador no cuesta la partida a ser un botón de invulnerabilidad.

Por eso la severidad es `CRITICO` y no `ALTO`: no es un estado incoherente acotado a una entidad, es una vía de abuso directo.

**Cómo se garantiza.**

- `DOMAIN` — la decisión está en una única función pura, `city.ShouldEngageProtection(state, lastOfflineAt, cooldown, now) bool`, escrita como `!now.Before(lastOfflineAt.Add(cooldown))`. La formulación en negativo es deliberada: expresa «no antes de», que es exactamente el enunciado, sin dejar margen a un `>` mal puesto.
- `DOMAIN` — la función devuelve `false` si el estado no es `OFFLINE_PENDING` o si `lastOfflineAt` es `nil`: ninguna de las dos condiciones de borde concede protección por defecto.
- `DOMAIN` — `now` viene del `Clock` inyectado, el mismo que escribió `lastOfflineAt` ([INV-CITY-011](#inv-city-011)). El dominio no llama a `time.Now()`, lo que hace el borde exacto reproducible con `FakeClock`.
- `DOMAIN` — el cooldown se lee de configuración (`EO_CITY_OFFLINE_PROTECTION_COOLDOWN_SECONDS`, por defecto 300 s), nunca de un literal en la lógica.

**Cómo se verifica.**

- `TestShouldEngageProtection` (unit, `internal/domain/city`) — **existe y pasa**: cubre los bordes exactos, incluido el instante justo anterior al vencimiento, el instante exacto y el estado equivocado.
- `TestCicloDePresenciaYProteccion` (simulation, `internal/game/simulation`) — **existe y pasa**: a 290 s del cooldown la ciudad sigue `OFFLINE_PENDING`; sólo tras vencerlo pasa a `PROTECTED`.
- `TestUnReinicioNoReiniciaElCooldownDeProteccion` (integration) — tras un reinicio, el cooldown se cuenta desde el `last_offline_at` persistido: a los 299 s todavía no hay protección y a los 300 s sí.
- `TestLaDegradacionSellaElInstanteDelTick` (simulation) — la marca de origen del cooldown es el instante del tick que la decide, el mismo reloj con el que se evalúa el vencimiento.

**Violación en runtime.** No hay una aserción aparte: `ShouldEngageProtection` **es** la comprobación, y la transición a `PROTECTED` sólo se aplica cuando devuelve `true`. Conceder protección de más es peor que concederla tarde.

---

<a id="inv-city-014"></a>
## INV-CITY-014 — Ninguna ciudad protegida tiene a su dueño presente

| Campo | Valor |
|---|---|
| Severidad | CRITICO |
| Aplicación | DOMAIN, TEST |
| Milestone | M5 |
| Política ante violación | REPAIR (volver a `ONLINE`) |
| Cobertura | **Cubierto** por `TestCicloDePresenciaYProteccion`, `TestReconexionDentroDelMargenNoDegradaLaCiudad` y `TestVariasSesionesDelMismoJugador` (`internal/game/simulation`) |

**Enunciado.** Ninguna ciudad permanece en `'PROTECTED'` u `'OFFLINE_PENDING'` mientras su dueño tenga al menos una sesión viva: aplicar el comando `PlayerConnected` la devuelve a `'ONLINE'` en el mismo comando que incrementa el contador de sesiones, antes de que se sirva el snapshot de esa sesión.

**Razón.** Es el reverso de [INV-CITY-013](#inv-city-013), y es igual de explotable en la otra dirección: un jugador **conectado** cuya ciudad siguiera `PROTECTED` sería intocable mientras juega. Eso convierte la protección por desconexión en invulnerabilidad permanente, que es el peor resultado posible de la mecánica.

La cualificación temporal —«en el mismo comando», «antes de que se sirva el snapshot»— no es adorno. Si la vuelta a `ONLINE` ocurriera en la fase 5 del tick siguiente, existiría una ventana de hasta un tick completo en la que el jugador ya está jugando y su ciudad todavía está protegida. A 10 Hz son 100 ms, suficientes para una acción.

**Cómo se garantiza.**

- `DOMAIN` — `handlePlayerConnected` hace las tres cosas en el mismo comando y en este orden: incrementa el contador de sesiones, borra la marca `disconnectedAt` y llama a `setPresence(playerID, ONLINE)`. No hay ninguna vía por la que una sesión se establezca sin ese comando.
- `DOMAIN` — el snapshot inicial se sirve como respuesta a un comando **posterior** en la misma cola (`RequestSnapshot`), de modo que el orden de la cola garantiza que la ciudad ya está `ONLINE` cuando el jugador ve el mundo.
- `DOMAIN` — la degradación es simétrica: `handlePlayerDisconnected` sólo arma la marca cuando el contador de sesiones llega a cero. Un jugador con dos pestañas abiertas que cierra una sigue `ONLINE`.
- `DOMAIN` — `ProcessTimers` reevalúa el contador antes de degradar: si aparece una sesión mientras corre el margen, la marca se borra y no hay transición.

**Cómo se verifica.**

- `TestCicloDePresenciaYProteccion` (simulation, `internal/game/simulation`) — **existe y pasa**: reconectar desde `PROTECTED` devuelve a `ONLINE` de inmediato.
- `TestReconexionDentroDelMargenNoDegradaLaCiudad` (simulation) — **existe y pasa**: reconectar durante el margen deja la ciudad `ONLINE` sin transición intermedia.
- `TestVariasSesionesDelMismoJugador` (simulation) — **existe y pasa**: con dos sesiones, cerrar una no degrada nada.

**Violación en runtime.** No hay detección en runtime: la garantía es el orden de la cola de comandos, que hace imposible servir un snapshot antes de aplicar `PlayerConnected`. Si algún día existiera otra vía para abrir una sesión, la reparación correcta sería aplicar la transición a `ONLINE` y emitir `city.update`: retira una protección indebida, nunca la concede.

---

<a id="inv-city-015"></a>
## INV-CITY-015 — Las marcas de presencia no retroceden

| Campo | Valor |
|---|---|
| Severidad | MEDIO |
| Aplicación | DOMAIN, TEST |
| Milestone | M5 |
| Política ante violación | Log `error` + métrica; sin reparación |
| Cobertura | **Cubierto** por `TestLasMarcasDePresenciaAcompañanAlEstadoYNoRetroceden` (`internal/game/simulation/presence_test.go`) |

**Enunciado.** `cities.last_online_at` y `cities.last_offline_at` son monótonos no decrecientes dentro de una ejecución del proceso.

**Razón.** Ambas marcas son entradas de cálculos temporales: `last_offline_at` es el origen del cooldown ([INV-CITY-013](#inv-city-013)) y `last_online_at` es la base de cualquier informe de actividad. Si retrocedieran, el cooldown se **reiniciaría hacia atrás** y una ciudad podría alcanzar la protección antes de lo debido, o quedarse esperando un vencimiento que ya pasó.

El alcance es deliberadamente «dentro de una ejecución del proceso», y no absoluto: garantizar monotonía a través de reinicios exigiría comparar contra el valor persistido y abortar ante un salto de reloj, que es la disciplina de [INV-WORLD-004](world.md#inv-world-004) para el `tickNumber`, no para estas marcas. Un ajuste NTP hacia atrás entre dos ejecuciones puede violar la propiedad sin que nada del MVP se rompa: por eso la severidad es `MEDIO` y la política no repara nada.

**Cómo se garantiza.**

- `DOMAIN` — las marcas se escriben exclusivamente en `Simulation.applyPresence`. La degradación a `OFFLINE_PENDING` usa el `now` que `ProcessTimers` recibe una vez por tick; la vuelta a `ONLINE`, que llega como comando, lee el `Clock` inyectado. Los dos son el mismo reloj, que dentro de una ejecución sólo avanza.
- `DOMAIN` — las marcas sólo se escriben en la transición, nunca en una reevaluación: reaplicar el estado actual retorna antes de tocar nada ([INV-CITY-005](#inv-city-005)).
- `DOMAIN` — con `FakeClock`, el tiempo sólo avanza cuando el test lo hace avanzar, lo que hace la propiedad comprobable de forma determinista.

**Cómo se verifica.**

- `TestLasMarcasDePresenciaAcompañanAlEstadoYNoRetroceden` (simulation) — con `FakeClock`, tras cada tick de un ciclo largo de conexiones y desconexiones, ninguna de las dos marcas es anterior a la previa.

**Violación en runtime.** No hay detección en runtime: `applyPresence` no compara la marca nueva con la anterior. Con el `SystemClock` de producción, sólo un ajuste del reloj del sistema hacia atrás podría producirla. Si se añade la aserción, la política es conservar el valor mayor y registrarlo, sin abortar el tick, porque un salto de reloj no corrompe estado durable.

---

<a id="inv-city-016"></a>
## INV-CITY-016 — La rehidratación de arranque no escribe presencia

| Campo | Valor |
|---|---|
| Severidad | MEDIO |
| Aplicación | TEST |
| Milestone | M5 |
| Política ante violación | Log `error`; revisión manual |
| Cobertura | **Cubierto** por `TestRehidratarDosVecesNoEscribePresencia` y `TestUnReinicioNoReiniciaElCooldownDeProteccion` (integration, `internal/persistence/postgres`) |

**Enunciado.** La rehidratación del arranque (`simulation.Hydrate`) no escribe `cities`: ejecutarla dos veces sobre la misma base de datos deja `presence_state`, `last_offline_at` y `last_online_at` idénticos.

**Razón.** Es la propiedad que hace del reinicio un no-evento para la presencia. `Hydrate` incorpora ciudades, unidades y movimientos al estado en RAM y resuelve los movimientos vencidos; si además tocara el estado de presencia, cada reinicio del proceso desplazaría las marcas y, con ellas, el origen del cooldown. Un servidor que se reinicia dos veces durante los 300 s de espera podría dejar a un jugador desconectado sin protección indefinidamente, reiniciando su cuenta atrás en cada arranque.

La presencia es un hecho sobre **el jugador**, no sobre el proceso. Reconstruirla es trabajo de la fase 5 del tick, que compara marcas contra el reloj; leerla es trabajo de `Hydrate`. Mezclar ambas cosas es lo que este invariante prohíbe.

**Cómo se garantiza.**

- `DOMAIN` — `Hydrate(state, units, cities, movements, nowMs, log)` sólo llama a `state.AddCity`, `state.AddUnit` y a la resolución de movimientos. Ni siquiera recibe el `Persister`: no tiene con qué escribir `cities`.
- `DOMAIN` — la primera reevaluación de presencia ocurre en el primer `ProcessTimers` posterior al arranque, con las marcas tal como estaban en disco. Si el cooldown venció durante la caída, la ciudad pasa a `PROTECTED` en ese primer tick, que es el comportamiento correcto.
- `DOMAIN` — `Hydrate` es idempotente por la misma razón que es de sólo lectura sobre `cities`: no tiene efectos que acumular.

**Cómo se verifica.**

- `TestRehidratarDosVecesNoEscribePresencia` (integration) — dos arranques seguidos sobre una ciudad `OFFLINE_PENDING` no encolan ninguna escritura y dejan `presence_state`, las dos marcas y `version` exactamente como estaban.
- `TestUnReinicioNoReiniciaElCooldownDeProteccion` (integration) — tras rehidratar, el cooldown sigue contando desde la marca persistida, no desde el arranque.

**Violación en runtime.** Sólo el test la detecta; el arranque no compara la huella de `cities` antes y después. Sin reparación automática: una escritura de presencia durante el arranque es un defecto de diseño que hay que quitar, no compensar.

---

<a id="inv-city-017"></a>
## INV-CITY-017 — `population` es el recuento de unidades vivas más las producciones en curso

| Campo | Valor |
|---|---|
| Severidad | ALTO |
| Aplicación | DB, DOMAIN, TEST |
| Milestone | E1 |
| Política ante violación | REPAIR (recontar desde `units` y `city_productions`) |
| Cobertura | **Cubierto**: las unidades y las producciones, por `TestLaPoblacionCuentaLasProduccionesEnCurso` (`internal/game/loadcheck`), `TestEntrenarReservaLaPlazaYEsIdempotente` y `TestElNacimientoEsIdempotenteYLaPlazaPasaALaUnidad` (integration), y `TestEntrenarUnAldeanoReservaYNaceAlVencer` (simulation); y las caravanas fuera del recuento (E15), por `TestLaPoblacionNoCuentaLasCaravanas` (`internal/game/loadcheck`) y `TestGoldenCaravanasDelTratoALaLlegada` (simulation) |

**Enunciado.** Para toda ciudad, `cities.population` es igual al número de filas de `units` con `city_id` de esa ciudad y `status <> 'DEAD'`, más el número de filas de `city_productions` de esa ciudad con `unit_id IS NULL` (en curso), tras cada transacción confirmada.

**Razón.** Es [INV-CITY-009](#inv-city-009) con la reserva de `RN-ECON-010` dentro. El contador sigue siendo denormalizado para que [INV-CITY-002](#inv-city-002) sea una comparación de dos enteros de la misma fila, y la reserva es lo que impide que dos encargos seguidos superen el límite entre la orden y el nacimiento.

**Cómo se garantiza.**

- `DOMAIN` — el alta fija `population` con `CityRepo.UpdatePopulation` (un `count(*)` de unidades vivas): en el alta no hay producciones.
- `DOMAIN` — `EconomyRepo.Train` suma uno a `population` en la transacción que inserta la producción; `EconomyRepo.CompleteProduction` inserta la unidad y apunta su id en `city_productions.unit_id` en una transacción, sin tocar `population`: la plaza pasa de la producción a la unidad en el mismo `COMMIT` ([ADR-023](../decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md)).
- `DB` — `cities_population_within_limit` rechaza la reserva que no cabe.
- `DOMAIN` — la validación de carga recuenta unidades vivas y producciones en curso y repara el contador.

**Cómo se verifica.**

- `TestLaPoblacionCuentaLasProduccionesEnCurso` (unit, `internal/game/loadcheck`) — una ciudad con tres aldeanos y una producción en curso tiene población 4 (un contador de 3 se repara a 4); una producción terminada no reserva nada. `TestLasCiudadesSeReparanDesdeSusFuentes` sigue cubriendo el recuento de unidades.
- `TestEntrenarReservaLaPlazaYEsIdempotente`, `TestElNacimientoEsIdempotenteYLaPlazaPasaALaUnidad` (integration) — tras un encargo la población sube uno; tras el nacimiento no cambia.
- `TestEntrenarUnAldeanoReservaYNaceAlVencer` (simulation) — la plaza se reserva al ordenar y pasa a la unidad al nacer.
- Siguen valiendo para la parte del alta `TestLaCiudadNaceConLaMarcaDelRelojYSuPoblacionReal` y `TestBootstrapCreaMundoCompletoDelJugador` (integration).

**Violación en runtime.** Detección en la validación de carga. Log `invariant_violation` con `inv_id=INV-CITY-017`, `entity=city:<id>` y el contador persistido frente al recuento. Política `REPAIR` con un `InvariantRepaired` de auditoría.

**Precisión (2026-11-13, [SPEC-CARAVANS](../specs/caravans.md) `RN-CARAVAN-003`, [ADR-037](../decisions/ADR-037-caravans-as-units.md) §1).**
Las unidades `CARAVAN` no cuentan: `population` es el número de unidades vivas de la ciudad **que no son caravanas**
más sus producciones en curso. Así la captura, que cambia el `city_id` de una caravana, no mueve el contador de
ninguna ciudad. `TestLaPoblacionNoCuentaLasCaravanas` (unit, `internal/game/loadcheck`: una caravana viva de la ciudad
no se cuenta) y el golden `TestGoldenCaravanasDelTratoALaLlegada` (la población no cambia al salir las caravanas) —
**existen y pasan**. Verificado por mutación: contar también las caravanas pone en rojo el primero.

---

<a id="inv-city-018"></a>
## INV-CITY-018 — La era de una ciudad nunca retrocede

| Campo | Valor |
|---|---|
| Severidad | ALTO |
| Aplicación | DB, DOMAIN, TEST |
| Milestone | E9 |
| Política ante violación | REJECT |
| Cobertura | **Cubierto** por `TestElFinDelAvanceSubeElLimiteUnaVez` y `TestUnAvanceDesdeOtraEraSeRechaza` (integration), `TestUnAvanceFueraDelCatalogoEsInvalido` (unit, `internal/domain/advance`) y `TestLaEraNoRetrocede` (simulation) |

**Enunciado.** Para toda ciudad y toda transacción confirmada, el `ordinal` de `cities.era` en `eras` es mayor o igual que el que tenía antes de la transacción; y en la RAM del Game Server, la era de una ciudad sólo cambia a la siguiente del catálogo, al terminar un avance.

**Razón.** La era fija el suelo del límite de población (`population_cap`, [INV-CITY-003](#inv-city-003)) y es lo que el jugador pagó con madera y piedra ([ADR-030](../decisions/ADR-030-stone-layer-and-era-advance.md)). Hasta E9 era cierto por vacuidad: sólo el alta escribía la era. Desde E9 tiene un escritor, y una era que bajara quitaría plazas que ningún asedio puede quitar ([ADR-029](../decisions/ADR-029-population-over-limit-and-house-destruction.md)) y se comería lo pagado.

**Cómo se garantiza.**

- `DB` — el fin del avance escribe la era sólo `WHERE era = from_era`, y `from_era` y `to_era` vienen de la fila de `city_era_advances`, que el encargo creó con la siguiente del catálogo ([ADR-030](../decisions/ADR-030-stone-layer-and-era-advance.md) §5).
- `DOMAIN` — `city.advance` sólo admite el paso de `STONE_AGE` a `BRONZE_AGE` (`RN-ECON-024`); ninguna otra orden, golpe ni ausencia escribe la era (`RN-ECON-028`).

**Cómo se verifica.**

- `TestElFinDelAvanceSubeElLimiteUnaVez` (integration) — el fin, repetido, no cambia nada, y un reintento tardío del encargo con la ciudad ya en Bronce no debita. Verificado por mutación: sin `AND era = from_era`, el límite sube dos veces y el test falla.
- `TestUnAvanceDesdeOtraEraSeRechaza` (integration) — un avance que no sale de la era de la ciudad se rechaza sin debitar, y `city_era_advances_forward` no admite uno que se quede en el sitio.
- `TestUnAvanceFueraDelCatalogoEsInvalido` (unit) — ni hacia atrás ni saltando eras.
- `TestLaEraNoRetrocede` (simulation) — una ciudad en Bronce que se ausenta y pasa a `PROTECTED` conserva su era y su límite.

**Violación en runtime.** No hay ruta que la produzca: la escritura condicionada es la guarda. Una fila de `city_era_advances` cuyo `from_era` no es la era de su ciudad la descarta la validación de carga con `invariant_violation`, `inv_id=INV-CITY-018`.

---

<a id="inv-city-019"></a>
## INV-CITY-019 — Una ciudad nueva nace al alcance de una caravana de alguna vecina

| Campo | Valor |
|---|---|
| Severidad | ALTO |
| Aplicación | DOMAIN, TEST |
| Milestone | E30 |
| Política ante violación | REJECT del candidato en la fundación (se prueba el siguiente de la espiral) |
| Cobertura | **Cubierto** por `TestUnaCiudadNuevaNaceAlAlcanceDeSuVecina`, `TestUnCandidatoSinRutaSeSalta`, `TestElTopeDelPathfindingCortaElAlcance`, `TestLasVecinasSePruebanDeLaMasCercanaYEmpatanPorId`, `TestElMundoVacioFundaComoAntes`, `TestUnaIslaSinSitioAlAlcanceFundaComoAntes` y `TestLaBusquedaConAlcanceEsDeterminista` (unit, `internal/game/founding`) y `TestElSegundoJugadorNaceAlAlcanceDelPrimero` (integration) |

**Enunciado.** Toda ciudad fundada cuando ya había al menos otra en el mundo tiene, en el instante de fundarse, una
ciudad vecina a una distancia de Chebyshev entre centros ≤ `EO_FOUNDING_MAX_NEIGHBOR_TILES` y una ruta entre los
depósitos de las dos dentro de los topes del pathfinding (`EO_PATHFINDING_MAX_DISTANCE` y `EO_PATHFINDING_MAX_NODES`),
salvo que ningún sitio del mundo que cumpla las demás reglas de emplazamiento la tuviera.

**Razón.** Desde E14 nadie pasa de Bronce sin bienes de otras civilizaciones, y un bien ajeno sólo llega en una
caravana, que pide una ruta entre depósitos (`RN-CARAVAN-002`). Una ciudad que nace sin ninguna vecina a la que llegue
una caravana no puede avanzar de era por cómo cayó en el mapa, algo que el jugador no elige: la ejecución larga de E29
lo encontró ([milestones.md](../roadmap/milestones.md) §E29). La fundación es el único momento en que se decide dónde
está una ciudad, y después no se reubica ([INV-CITY-007](#inv-city-007)).

**Cómo se garantiza.**

- `DOMAIN` — `founding.FindSite` comprueba la condición de alcance (`RN-CITY-024`) la última, para un candidato que
  ya cumple las demás reglas, probando las vecinas a ≤ `EO_FOUNDING_MAX_NEIGHBOR_TILES` de la más cercana a la más
  lejana (empate: menor id) con la misma búsqueda A\* que una caravana (`RN-CITY-025`). Si la espiral entera no da
  ningún candidato así, repite la búsqueda sin la condición: la excepción del enunciado, que nunca hace fallar el alta
  (`RN-CITY-006`).
- Las altas simultáneas: la comprobación dentro de la transacción del alta ([INV-CITY-008](#inv-city-008)) sigue
  siendo sólo la separación. Una ciudad que nace mientras tanto sólo añade vecinas, y su 3 × 3 sólo cortaría una
  ruta que pasara justo por él: no se repite el A\* bajo el cerrojo (precisión de la spec, §9.1).

**Cómo se verifica.**

- `TestUnaCiudadNuevaNaceAlAlcanceDeSuVecina` (unit) — la espiral que sin la regla funda a 160 tiles de la única
  ciudad funda a 96 o menos, con ruta. Compara contra el 96 literal de esta ficha.
- `TestUnCandidatoSinRutaSeSalta` (unit) — con un lago de lado a lado, los candidatos de la otra orilla a 70 tiles
  se saltan y la ciudad nace en la orilla de la vecina.
- `TestElTopeDelPathfindingCortaElAlcance` (unit) — con un paso por el lago, la otra orilla vale con 50 000 nodos y
  no con 2 000: la ruta es la de la caravana, con sus topes.
- `TestLasVecinasSePruebanDeLaMasCercanaYEmpatanPorId` (unit) — el orden de `RN-CITY-025`, la vecina a 97 sin probar
  y la primera con ruta basta.
- `TestElMundoVacioFundaComoAntes` y `TestUnaIslaSinSitioAlAlcanceFundaComoAntes` (unit) — la excepción: sin
  vecinas, o sin ningún sitio al alcance, funda donde antes y sin `ErrNoSite`.
- `TestLaBusquedaConAlcanceEsDeterminista` (unit) — `RN-CITY-005` con la regla, sobre terreno generado.
- `TestElSegundoJugadorNaceAlAlcanceDelPrimero` (integration) — por el listener interno, el segundo jugador nace a
  96 o menos del primero con ruta entre depósitos, cuando la búsqueda de antes lo habría fundado más lejos.
- **Verificado por mutación** (2026-11-22, restaurado desde una copia y comprobado con `cmp`): con la condición
  desactivada en `FindSite` caen `TestUnaCiudadNuevaNaceAlAlcanceDeSuVecina`, `TestUnCandidatoSinRutaSeSalta`,
  `TestElTopeDelPathfindingCortaElAlcance` y `TestLaBusquedaConAlcanceEsDeterminista`; aceptando cualquier vecina sin
  el A\*, `TestElTopeDelPathfindingCortaElAlcance` y `TestLasVecinasSePruebanDeLaMasCercanaYEmpatanPorId`; sin la
  búsqueda de reserva, `TestUnaIslaSinSitioAlAlcanceFundaComoAntes`; y con la regla apagada en `internal/httpapi`,
  `TestElSegundoJugadorNaceAlAlcanceDelPrimero` (el segundo nace a 98).

**Violación en runtime.** No hay detección después de fundar: la propiedad es del instante del alta, y las ciudades
y el terreno no se mueven. Una ciudad antigua, de antes de E30, puede no cumplirla y no es una violación: el
invariante habla de las fundaciones posteriores.

---

<a id="inv-city-020"></a>
## INV-CITY-020 — Todo jugador tiene exactamente una ciudad en pie

| Campo | Valor |
|---|---|
| Severidad | CRITICO |
| Aplicación | DB, DOMAIN, TEST |
| Milestone | E31 |
| Política ante violación | FAIL_FAST (constraint) |
| Cobertura | **Cubierto** por `TestLaBaseNoDejaDosCiudadesEnPieNiLevantarUnaCaida`, `TestLaCaidaArrasaYRefundaEnUnaTransaccion` y `TestUnaCaidaQueFallaNoDejaNadaAMedias` (integration) y `TestUnAsaltoQueAguantaElPlazoHaceCaerLaCiudad` (simulation) |

**Enunciado.** Tras cada transacción confirmada, todo jugador tiene exactamente una fila de `cities` sin `fallen_at`, y
la RAM de la simulación tiene esa misma ciudad como la suya (`State.CityOf`). Una ciudad caída nunca vuelve a estar en
pie.

**Razón.** La simulación deriva de la ciudad del jugador su civilización, su bando, la protección del atacante, su vista
y el destino de una caravana capturada ([SPEC-CITY-FALL](../specs/city-fall.md) §1.1). Un jugador sin ciudad dejaría
sin respuesta esas preguntas; uno con dos, con dos respuestas. Desde E31 una ciudad puede caer, así que «un jugador,
una ciudad» deja de ser una nota del alcance del MVP y pasa a ser una propiedad que la caída tiene que respetar.

**Cómo se garantiza.**

- `DB` — el índice único parcial `cities_one_standing_per_owner` sobre `(owner_player_id) WHERE fallen_at IS NULL`
  (migración `000030`) impide dos ciudades en pie del mismo dueño.
- `DOMAIN` — la caída arrasa y refunda en **una** transacción y la RAM la aplica en un solo comando
  ([ADR-050](../decisions/ADR-050-city-fall.md) §3): no hay instante con cero ciudades en pie. El alta sigue creando
  jugador y ciudad juntos ([INV-PLAYER-003](player.md#inv-player-003)).

**Cómo se verifica.**

- `TestLaBaseNoDejaDosCiudadesEnPieNiLevantarUnaCaida` (integration) — el índice rechaza una segunda ciudad en pie del
  mismo dueño, y el trigger, levantar una caída.
- `TestLaCaidaArrasaYRefundaEnUnaTransaccion` (integration) — tras la caída, `GetByOwner` devuelve la nueva y la caída
  no vuelve a la RAM ni a los centros; repetirla es un conflicto que no escribe nada.
- `TestUnaCaidaQueFallaNoDejaNadaAMedias` (integration) — sin sitio, o con el sitio pisado en cada intento, la ciudad
  sigue en pie y su dueño con una sola.
- `TestUnAsaltoQueAguantaElPlazoHaceCaerLaCiudad` (simulation) — en el tick en que vuelve la caída, `CityOf` es la
  ciudad nueva y la caída ya no está en el mundo.
- **Verificado por mutación** (2026-11-23): con `DROP INDEX cities_one_standing_per_owner` en la base de tests cae
  `TestLaBaseNoDejaDosCiudadesEnPieNiLevantarUnaCaida`; con el trigger desactivado (`DISABLE TRIGGER`), el mismo; y sin
  quitar la ciudad caída de la RAM (`RemoveCity` sobre otro id, restaurado desde una copia y comprobado con `cmp`), cae
  `TestUnAsaltoQueAguantaElPlazoHaceCaerLaCiudad`. El índice se volvió a crear y el trigger volvió a `tgenabled = 'O'`.

**Violación en runtime.** La validación de carga rechaza arrancar con un jugador sin ciudad en pie o con dos y registra
`invariant_violation` con `inv_id=INV-CITY-020`.

**Precisión (2026-11-24, [SPEC-MULTI-CITY](../specs/multi-city.md), [ADR-051](../decisions/ADR-051-multi-city-capital.md)):**
desde E34 el enunciado es «**al menos una** ciudad en pie», y `State.CityOf` devuelve la capital, la de id menor. El
tope de dos es [INV-CITY-022](#inv-city-022), y la caída que no refunda, [INV-CITY-023](#inv-city-023); el índice
`cities_one_standing_per_owner` pasa a ser por hueco (migración `000031`).

---

<a id="inv-city-021"></a>
## INV-CITY-021 — Una ciudad tiene como mucho un asalto activo

| Campo | Valor |
|---|---|
| Severidad | ALTO |
| Aplicación | DB, DOMAIN, TEST |
| Milestone | E31 |
| Política ante violación | REJECT |
| Cobertura | **Cubierto** por `TestLosRechazosDelAsalto` (caso «con otro asalto», simulation) y `TestElAsaltoSeEscribeUnaVezYUnoPorCiudad` (integration) |

**Enunciado.** En ningún instante hay dos filas `ACTIVE` de `city_assaults` sobre la misma ciudad, ni dos asaltos
activos sobre ella en la RAM.

**Razón.** El asalto es una cuenta atrás pública con un solo estandarte que defender (SPEC-CITY-FALL Q1). Dos asaltos a
la vez sobre la misma ciudad darían dos plazos y dos caídas posibles, y el defensor no sabría a quién matar; es la misma
razón que [INV-TERR-010](territory.md#inv-terr-010) para las reclamaciones.

**Cómo se garantiza.**

- `DB` — el índice único parcial de un `ACTIVE` por ciudad en `city_assaults` (migración `000030`).
- `DOMAIN` — `unit.assault` rechaza con `INVALID_TARGET` una ciudad con otro asalto activo o cayendo (`RN-SIEGE-010`).

**Cómo se verifica.** `TestLosRechazosDelAsalto`, caso «con otro asalto» (simulation: el segundo asalto sobre la misma
ciudad responde `INVALID_TARGET` y no escribe), y `TestElAsaltoSeEscribeUnaVezYUnoPorCiudad` (integration: el índice
rechaza la segunda fila con `ErrConflict`, y un reintento de la misma petición devuelve la primera) — **existen y
pasan**. **Verificado por mutación** (2026-11-23): sin la comprobación de la orden (restaurado desde una copia y
comprobado con `cmp`) cae el caso de simulación; con `DROP INDEX city_assaults_one_active_per_city` en la base de tests,
el de integración. El índice se volvió a crear.

**Violación en runtime.** La validación de carga, ante dos asaltos activos sobre una ciudad, conserva el más antiguo,
rompe el otro y registra `invariant_violation` con `inv_id=INV-CITY-021`.

---

<a id="inv-city-022"></a>
## INV-CITY-022 — Un jugador tiene como mucho dos ciudades en pie

| Campo | Valor |
|---|---|
| Severidad | CRITICO |
| Aplicación | DB, DOMAIN, TEST |
| Milestone | E34 |
| Política ante violación | FAIL_FAST (constraint) |
| Cobertura | **Cubierto** por `TestLaBaseDejaUnaCiudadPorHuecoYCuatroHuecos` y `TestLaFundacionCreaLaSegundaCiudadEnUnaTransaccion` (integration) y `TestUnAldeanoFundaLaSegundaCiudad` (simulation) |

**Precisión (2026-11-25):** desde E37 ([more-cities.md](../specs/more-cities.md)), «dos» es el tope de la era de la
capital al fundar o tomar (1 en Piedra, 2 en Bronce, 3 en Hierro, 4 en Castillos) y nunca más de cuatro en la base.

**Enunciado.** Tras cada transacción confirmada, ningún jugador tiene más de dos filas de `cities` sin `fallen_at`, y
la RAM de la simulación tiene esas mismas (`State.CitiesOf`), con la de id menor como capital (`State.CityOf`).

**Razón.** El tope de dos es una decisión de producto (SPEC-MULTI-CITY Q2), y la capital, la de id menor, responde por
el jugador en el resto del juego ([ADR-051](../decisions/ADR-051-multi-city-capital.md) §1): una tercera ciudad no
tendría reglas.

**Cómo se garantiza.**

- `DB` — `cities.slot` con `CHECK (slot IN (1, 2))` y el índice único parcial `cities_one_standing_per_owner` sobre
  `(owner_player_id, slot) WHERE fallen_at IS NULL` (migración `000031`).
- `DOMAIN` — `unit.found_city` rechaza con `INVALID_TARGET` a quien ya tiene dos o una fundación en vuelo
  (`RN-CITY-031`), y la transacción lo vuelve a contar bajo el lock de fundación.

**Cómo se verifica.**

- `TestLaBaseDejaUnaCiudadPorHuecoYCuatroHuecos` (integration) — el hueco 2 cabe; un segundo hueco 2 en pie choca con
  `cities_one_standing_per_owner` y un hueco 3, con `cities_slot_valid`.
- `TestLaFundacionCreaLaSegundaCiudadEnUnaTransaccion` (integration) — la fundación toma el hueco 2, y una tercera es
  `ErrFoundRejected` sin escribir nada.
- `TestUnAldeanoFundaLaSegundaCiudad` (simulation) — con dos ciudades, otra orden se rechaza con `INVALID_TARGET` por
  el tope, y no se encola.
- **Verificado por mutación** (2026-11-24): con `DROP INDEX cities_one_standing_per_owner` en la base de tests cae
  `TestLaBaseDejaUnaCiudadPorHuecoYCuatroHuecos` (el índice se volvió a crear por dueño y hueco); con el tope del tick en `>`
  en vez de `>=` (restaurado desde una copia y comprobado con `cmp`), cae `TestUnAldeanoFundaLaSegundaCiudad`.

**Violación en runtime.** La validación de carga rechaza arrancar con un jugador con más de dos ciudades en pie y
registra `invariant_violation` con `inv_id=INV-CITY-022`.

---

<a id="inv-city-023"></a>
## INV-CITY-023 — Una ciudad cae sin refundar sólo si su dueño tiene otra en pie

| Campo | Valor |
|---|---|
| Severidad | CRITICO |
| Aplicación | DB, DOMAIN, TEST |
| Milestone | E34 |
| Política ante violación | FAIL_FAST |
| Cobertura | **Cubierto** por `TestUnaCaidaConOtraEnPieNoRefunda` (integration y simulation) |

**Enunciado.** Una caída confirmada deja a su dueño con al menos una ciudad en pie: si tenía otra, la caída no refunda
y lo de la caída pasa a la que queda; si no, refunda en la misma transacción ([INV-CITY-020](#inv-city-020)).

**Razón.** Con dos ciudades, refundar siempre haría que perder una no costara nada; no refundar nunca dejaría a un
jugador sin ciudad, lo que rompe su civilización y su bando (SPEC-CITY-FALL §1.1). La elección se hace donde se ve
la verdad: en la transacción, bajo el lock de fundación ([ADR-051](../decisions/ADR-051-multi-city-capital.md) §3).

**Cómo se garantiza.**

- `DB` — `CityFallRepo` cuenta las ciudades en pie del vencido en la transacción de la caída y elige arrasar o
  arrasar y refundar.
- `DOMAIN` — la RAM aplica el resultado en un solo comando (`RN-CITY-035`).

**Cómo se verifica.** `TestUnaCaidaConOtraEnPieNoRefunda` (integration: con otra ciudad en pie la caída no busca sitio,
no refunda, pasa las unidades a la que queda, que es la capital, y cuando cae la última se refunda) y
`TestUnaCiudadQueCaeConOtraEnPieNoRefunda` (simulation: la RAM quita la caída, no añade refundada y la que queda es la
capital con lo suyo) — **existen y pasan**. **Verificado por mutación** (2026-11-24): con `FallCity` sin mirar si queda
otra (restaurado desde una copia y comprobado con `cmp`) cae el de integración; con la RAM sin aplicar `KeptCityID`,
el de simulación.

**Violación en runtime.** La validación de carga rechaza arrancar con un jugador sin ciudad en pie
(`INV-CITY-020`).

---

<a id="inv-city-024"></a>
## INV-CITY-024 — Una ciudad caída no conserva edificios en pie, y se toma como mucho una vez

| Campo | Valor |
|---|---|
| Severidad | ALTO |
| Aplicación | DB, DOMAIN, TEST |
| Milestone | E36 |
| Política ante violación | FAIL_FAST |
| Cobertura | **Cubierto** por `TestLaCaidaConHuecoTomaLaCiudad` (integration) y `TestUnaCiudadQueCaeConHuecoLaTomaElVencedor` |

**Enunciado.** Tras confirmarse una caída, todo edificio de la ciudad caída está `DESTROYED` o pasó, en la misma
transacción, a la ciudad que la tomó (`taken_from_city_id`); y ninguna caída tiene dos ciudades que la tomaron.

**Razón.** Un edificio en pie de una ciudad caída sería un fantasma: daría población, dispararía o comerciaría por una
ciudad que no existe. Dos tomadas de la misma caída duplicarían sus edificios ([ADR-052](../decisions/ADR-052-city-taken.md)).

**Cómo se garantiza.**

- `DB` — la transacción de la caída mueve los completos y destruye el resto; el índice único parcial de
  `taken_from_city_id`.
- `DOMAIN` — la RAM aplica en un comando lo que devuelve la transacción.

**Cómo se verifica.** `TestLaCaidaConHuecoTomaLaCiudad` (integration: la casa completa pasa a la tomada, la obra queda
`DESTROYED`, ningún edificio de la caída en pie, y una segunda tomada de la misma caída la rechaza el índice) y
`TestUnaCiudadQueCaeConHuecoLaTomaElVencedor` (simulation: la RAM deja la casa en la tomada y quita la obra) — **existen
y pasan**. **Verificado por mutación** (2026-11-25): con la transacción sin destruir las obras al tomar (restaurado
desde una copia y comprobado con `cmp`) cae el de integración por «la caída no conserva edificios en pie»; sin el
índice `cities_taken_once` en la base de tests (vuelto a crear y comprobado en `pg_indexes`), el mismo test por la
segunda tomada; con la RAM sin conservar los heredados, el de simulación.

**Violación en runtime.** La transacción falla y la caída se reintenta como cualquier escritura de la cola.

---

<a id="inv-city-025"></a>
## INV-CITY-025 — Dos ciudades en pie de un dueño no se llaman igual, y ningún nombre generado lleva dos numerales

| Campo | Valor |
|---|---|
| Severidad | MEDIO |
| Aplicación | DOMAIN, TEST |
| Milestone | E40 |
| Política ante violación | Sin detección en runtime; la garantía es estructural y de test |
| Cobertura | **Cubierto** por `TestLaFundadaLlevaElPrimerNombreLibreDeSuSerie`, `TestLaTomadaConservaSuNombreSalvoQueSeRepita`, `TestLaFundacionCreaLaSegundaCiudadEnUnaTransaccion`, `TestLaFundacionTrasCaerLaCapitalRecuperaElNombreBase`, `TestLaFundacionTrasCaerLaDelMedioTomaSuNombre` y `TestLaTomadaConUnNombreRepetidoTomaElSiguiente` (integration) |

**Enunciado.** Tras una fundación, una toma o una refundación, ninguna otra ciudad en pie del mismo dueño lleva el
nombre de la ciudad nueva, y el nombre que elige el servidor termina como mucho en un numeral (« II», « III» o « IV»).

**Razón.** El nombre es lo único que distingue en pantalla las ciudades de un jugador (el panel, «H», el registro, los
avisos). Antes de E40 salían «X II II» y tres `smoke_caidapolis` en el mismo dueño
([SPEC-CITY-NAMES](../specs/city-names.md) §1.1).

**Cómo se garantiza.**

- `DOMAIN` — una función pura de `internal/domain/city` elige el primer nombre libre de la serie contra los nombres de
  las ciudades en pie del dueño (`RN-CITY-043` a `RN-CITY-046`).
- Las transacciones de la fundación, la toma y la refundación leen esos nombres bajo el cerrojo de fundación con el que
  ya eligen el hueco. La base **no** lo garantiza con un índice (Q6): un nombre repetido no debe hacer fallar una caída.

**Cómo se verifica.** `TestLaFundadaLlevaElPrimerNombreLibreDeSuSerie` y `TestLaTomadaConservaSuNombreSalvoQueSeRepita`
(unit: el primer libre con la capital caída, con la del medio caída y con una tomada en pie; la base de «X II II»),
`TestLaFundacionCreaLaSegundaCiudadEnUnaTransaccion`, `TestLaFundacionTrasCaerLaCapitalRecuperaElNombreBase`,
`TestLaFundacionTrasCaerLaDelMedioTomaSuNombre` y `TestLaTomadaConUnNombreRepetidoTomaElSiguiente` (integration: el
nombre que guarda la base) — **existen y pasan**. **Verificado por mutación** (2026-11-26): con `FirstFreeName` sin
mirar las ciudades en pie (restaurado desde una copia y comprobado con `cmp`) caen los dos unit; con la fundación y la
toma leyendo sólo la mitad de los nombres en pie, caen `TestLaFundacionCreaLaSegundaCiudadEnUnaTransaccion`
(«vencidopolis» repetida) y `TestLaTomadaConUnNombreRepetidoTomaElSiguiente` (dos «vencidopolis» en el vencedor); con
la refundación con el nombre de la caída, `TestLaRefundadaLlevaElNombreBase` (`RN-CITY-046`).

**Violación en runtime.** Ninguna detección: un nombre repetido es cosmético y no bloquea nada.

---

<a id="inv-city-026"></a>
## INV-CITY-026 — Un asalto en pie no termina porque la ciudad asaltada vuelva a estar amurallada

| Campo | Valor |
|---|---|
| Severidad | ALTO |
| Aplicación | DOMAIN, TEST |
| Milestone | E43 |
| Política ante violación | Sin detección en runtime; la garantía es estructural y de test |
| Cobertura | **Cubierto** por `TestLaMurallaQueSeCompletaNoRompeElAsalto` y `TestUnAsaltoCargadoConLaCiudadAmuralladaCae` (simulación) |

**Enunciado.** Mientras un asalto está en pie, que la ciudad asaltada pase a tener una muralla completa no lo termina:
sólo lo terminan la unidad que sostiene el estandarte (muerta, con otra orden o fuera de su tile), el predicado de
agresión (la paz, la protección del asaltante), la ausencia del asaltante o la caída a su plazo. Vale también para un
asalto cargado al arrancar con la ciudad ya amurallada.

**Razón.** Con la muralla como causa de fin, un defensor con piedra no caía nunca: la encargaba a los 30–80 ms de la
brecha y se completaba en 104 s, un octavo del plazo ([SPEC-ASSAULT-BALANCE](../specs/assault-balance.md) §1,
[ADR-053](../decisions/ADR-053-wall-does-not-break-assault.md)).

**Cómo se garantiza.**

- `DOMAIN` — `assaultBroken`, en la fase 5 del tick de `internal/game/simulation`, no mira `State.Walled`
  (`RN-SIEGE-015`). Plantar sigue pidiendo la brecha (`RN-SIEGE-010`), así que la muralla protege del asalto siguiente.

**Cómo se verifica.** `TestLaMurallaQueSeCompletaNoRompeElAsalto` (la obra que se completa a los 5 min no rompe el
asalto y la ciudad cae en el tick de los 900 s; roto por la muerte del portaestandarte, la muralla rechaza el siguiente)
y `TestUnAsaltoCargadoConLaCiudadAmuralladaCae` (el asalto cargado al arrancar con la ciudad amurallada cae a su
plazo). **Verificado por mutación** (2026-11-28): con `if s.state.Walled(c.ID) && as.EndsAtMs > 0 { return
cityfall.EndWalled }` de vuelta en `assaultBroken`, caen los dos.

**Violación en runtime.** Ninguna detección: un asalto roto de más no deja el estado incoherente, sólo da al defensor
una defensa que la regla no le da.

---

<a id="inv-city-027"></a>
## INV-CITY-027 — Dos edificios en pie no comparten ningún tile, y ninguno sale del bloque de su ciudad

| Campo | Valor |
|---|---|
| Severidad | ALTO |
| Aplicación | DB, DOMAIN, TEST |
| Milestone | E48 |
| Política ante violación | El encargo se rechaza como un sitio inválido; la base rechaza dos edificios en pie con la misma ancla |
| Cobertura | **Cubierto** por `TestDosEdificiosEnPieNoComparteNingunTile` y `TestSoloSeConstruyeEnElAnclaDeUnHueco` (dominio), `TestLosNueveHuecosParticionanElBloque` (dominio) y `TestLaMigracionDeEscalaLlevaCadaEdificioASuAncla` (integración) |

**Enunciado.** Cada edificio en pie ocupa un hueco del bloque urbano de su ciudad, entero y sólo ése: dos edificios en
pie no tienen ningún tile en común, y ningún tile de un edificio queda fuera del bloque. La muralla, que pertenece al
tile del centro, es la única excepción: comparte el hueco central con el centro urbano.

**Razón.** Con un edificio por tile bastaba el índice único de `buildings (x, y)`. Con huecos de varios tiles
([ADR-055](../decisions/ADR-055-city-footprint-and-slots.md)), el índice sólo protege el ancla: dos anclas distintas
podrían dar huellas que se pisan si se aceptara cualquier tile como ancla.

**Cómo se garantiza.**

- `DOMAIN` — sólo se acepta un encargo en el ancla de un hueco libre (`RN-SCALE-003`), y los nueve huecos son disjuntos y
  cubren el bloque (`RN-SCALE-002`).
- `DB` — el índice único `buildings_unique_tile` sigue impidiendo dos edificios en pie con la misma ancla.

**Cómo se verifica.** `TestDosEdificiosEnPieNoComparteNingunTile` (los ocho huecos llenos no comparten tile y ninguno
sale del bloque), `TestSoloSeConstruyeEnElAnclaDeUnHueco` (el resto del hueco, el centro y el anillo se rechazan),
`TestLosNueveHuecosParticionanElBloque` (los nueve huecos son disjuntos y cubren el 7 × 7) y, en la base,
`TestLaMigracionDeEscalaLlevaCadaEdificioASuAncla` (dos ciudades con sus ocho huecos, ida y vuelta con el índice único
puesto). **Verificado por mutación** (2026-12-24), tres veces: con `CanPlace` aceptando tiles del hueco central que no
son ancla caen los dos primeros; con los huecos de los lados ensanchados hasta pisar los de las esquinas (`slotSpan`)
caen el tercero, el primero y el contraste con la tabla del protocolo (`TestLaTablaDeHuecosEsLaDelDominio`); y sin
`buildings_unique_tile` en la base de tests cae el de la migración.

**Violación en runtime.** El encargo se rechaza y no deja estado; una fila que lo incumpliera al cargar se registra y no
impide el arranque.

---

## Trazabilidad

| Invariante | Componente propietario | Relacionado con |
|---|---|---|
| INV-CITY-001 | `internal/domain/city` | [INV-PLAYER-003](player.md#inv-player-003) |
| INV-CITY-002 | `internal/domain/city` | [INV-CITY-003](#inv-city-003) |
| INV-CITY-003 | `internal/domain/city` | [../database/schema.md](../database/schema.md) |
| INV-CITY-004 | `internal/domain/city`, `packages/protocol` | [INV-CITY-005](#inv-city-005) |
| INV-CITY-005 | `internal/domain/city`, `internal/game/simulation` | [../architecture/game-loop.md](../architecture/game-loop.md) |
| INV-CITY-006 | `internal/domain/city` | [INV-SEC-001](security.md#inv-sec-001) |
| INV-CITY-007 | `internal/game/founding`, `internal/game/world` | [INV-WORLD-001](world.md#inv-world-001), [INV-UNIT-001](units.md#inv-unit-001) |
| INV-CITY-008 | `internal/game/founding`, `internal/game/world` | [INV-CITY-007](#inv-city-007) |
| INV-CITY-009 | — (DEROGADO, ver INV-CITY-017) | [ADR-023](../decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md) |
| INV-CITY-010 | `internal/game/world`, `internal/game/founding` | [INV-WORLD-005](world.md#inv-world-005) |
| INV-CITY-011 | `internal/game/simulation` | [INV-CITY-005](#inv-city-005) |
| INV-CITY-012 | `internal/game/simulation` | [INV-CITY-006](#inv-city-006) |
| INV-CITY-013 | `internal/domain/city`, `internal/game/simulation` | [INV-CITY-005](#inv-city-005) |
| INV-CITY-014 | `internal/game/simulation` | [INV-CITY-006](#inv-city-006) |
| INV-CITY-015 | `internal/game/simulation` | [INV-WORLD-004](world.md#inv-world-004) |
| INV-CITY-016 | `internal/game/simulation` | [INV-PERSIST-002](persistence.md#inv-persist-002) |
| INV-CITY-017 | `internal/persistence/postgres`, `internal/game/loadcheck` | [INV-CITY-002](#inv-city-002), [RN-ECON-010](../specs/economy-wood.md) |
| INV-CITY-018 | `internal/domain/advance`, `internal/persistence/postgres`, `internal/game/simulation` | [INV-CITY-003](#inv-city-003), [ADR-030](../decisions/ADR-030-stone-layer-and-era-advance.md) |
| INV-CITY-019 | `internal/game/founding`, `internal/httpapi` | [INV-CITY-007](#inv-city-007), [INV-CITY-008](#inv-city-008), [ADR-031](../decisions/ADR-031-pathfinding-node-cap-50k.md) |
| INV-CITY-020 | `internal/persistence/postgres`, `internal/game/simulation` | [INV-PLAYER-003](player.md#inv-player-003), [ADR-050](../decisions/ADR-050-city-fall.md) |
| INV-CITY-021 | `internal/game/simulation`, `internal/persistence/postgres` | [INV-TERR-010](territory.md#inv-terr-010), [ADR-050](../decisions/ADR-050-city-fall.md) |
| INV-CITY-022 | `internal/persistence/postgres`, `internal/game/simulation` | [INV-CITY-020](#inv-city-020), [ADR-051](../decisions/ADR-051-multi-city-capital.md) |
| INV-CITY-023 | `internal/persistence/postgres`, `internal/game/simulation` | [INV-CITY-020](#inv-city-020), [ADR-050](../decisions/ADR-050-city-fall.md), [ADR-051](../decisions/ADR-051-multi-city-capital.md) |
| INV-CITY-024 | `internal/persistence/postgres`, `internal/game/simulation` | [INV-CITY-023](#inv-city-023), [ADR-052](../decisions/ADR-052-city-taken.md) |
| INV-CITY-025 | `internal/domain/city`, `internal/persistence/postgres` | [INV-CITY-022](#inv-city-022), [INV-CITY-024](#inv-city-024) |
| INV-CITY-026 | `internal/game/simulation` | [INV-CITY-021](#inv-city-021), [ADR-053](../decisions/ADR-053-wall-does-not-break-assault.md) |
| INV-CITY-027 | `internal/domain/building`, `internal/domain/city`, `internal/persistence/postgres` | [INV-CITY-008](#inv-city-008), [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md) |
