# Catálogo de Invariantes

Especificación formal de corrección de Empires Online: el conjunto de propiedades que el sistema debe cumplir en todo momento, cómo se garantiza cada una y qué test la verifica.

---

## 1. Qué es un invariante en este proyecto

Un **invariante** es una propiedad del estado del sistema que es verdadera **en todo instante observable**, para **cualquier** secuencia de entradas legales o ilegales, y cuya violación significa que el sistema está **roto**, no que un jugador hizo algo no permitido.

Contraste con una **regla de negocio**:

| | Invariante | Regla de negocio |
|---|---|---|
| Naturaleza | Propiedad estructural del estado | Política de gameplay |
| Puede cambiar por diseño | No sin cambiar el modelo | Sí, es esperable que cambie |
| Violación significa | Bug o corrupción | Intento no permitido del jugador |
| Respuesta del sistema | Log `error`, fail-fast o reparación | Rechazo con código de error estable |
| Ejemplo | «una unidad tiene como máximo un movimiento `ACTIVE`» | «el destino intransitable se rechaza con `TARGET_NOT_WALKABLE`» |
| Dónde vive | Este catálogo | Spec funcional del feature |

Una regla de negocio bien implementada **protege** un invariante. `TARGET_NOT_WALKABLE` es la regla; [INV-WORLD-003](world.md#inv-world-003) e [INV-MOVE-004](movement.md#inv-move-004) son los invariantes que esa regla defiende. Que la regla se rechace correctamente es comportamiento esperado; que un path atraviese agua es un fallo del sistema.

Corolario operativo: **un invariante nunca se comunica al jugador**. Si el servidor detecta una violación de invariante en runtime, el cliente recibe `INTERNAL_ERROR` (canon §16), nunca un mensaje que describa la condición interna.

## 2. Convención de identificadores

```
INV-<AREA>-<NNN>
```

- `<AREA>` ∈ `WORLD`, `PLAYER`, `CITY`, `UNIT`, `MOVE`, `PERSIST`, `SEC`, `TERR`, `SAFE`, `GARR`, `DIPLO`, `ECON`, `COMBAT`, `TRADE`, `CLAN`, `TECH`.
- `<NNN>` es un correlativo de tres dígitos con ceros a la izquierda, **asignado una sola vez y jamás reutilizado**.
- Un invariante que deja de aplicar no se borra ni se renumera: se marca `DEROGADO` con la fecha y el ADR que lo deroga, y su número queda quemado.
- Un invariante nuevo toma el siguiente número libre del área, aunque el catálogo quede desordenado temáticamente.

Las siete primeras familias son las del canon §22. Las tres últimas —`TERR`, `SAFE`, `GARR`— se añadieron al aparecer las specs de territorio, safe zones y guarnición, que necesitaban propiedades que ninguna familia existente expresaba: la geometría de una región no es la del mundo, y el ocultamiento de una unidad no es su posición. Se registran en dos archivos nuevos, [territory.md](territory.md) (`TERR` y `SAFE`) y [diplomacy.md](diplomacy.md) (`GARR`), y quedan enlazadas desde este índice. La undécima, `ECON`, llegó con el primer slice de economía ([../specs/economy-wood.md](../specs/economy-wood.md)) y vive en [economy.md](economy.md): el stock de un recurso, la tarea de recolección y el límite de población que suben las casas no son propiedades de ninguna familia anterior. La duodécima, `COMBAT`, llegó con el slice de incursión ([../specs/combat-raid.md](../specs/combat-raid.md)) y vive en [combat.md](combat.md): la vida y la muerte de una unidad y el botín. `DIPLO` llegó con la diplomacia en caliente ([../specs/diplomacy.md](../specs/diplomacy.md)) y comparte archivo con `GARR`. La decimocuarta, `TRADE`, llegó con el slice de comercio ([../specs/trade.md](../specs/trade.md)) y vive en [trade.md](trade.md): lo que un trato mueve entre dos almacenes no es una propiedad del stock de una ciudad ni de un tratado. La decimoquinta, `CLAN`, llegó con el slice de clanes ([../specs/clans.md](../specs/clans.md)) y vive en [clans.md](clans.md): quién pertenece a qué grupo, quién lo dirige y la paz entre sus miembros no son propiedades de un jugador solo ni de un tratado entre dos. La decimosexta, `TECH`, llegó con el árbol tecnológico ([../specs/technologies.md](../specs/technologies.md)) y vive en [technology.md](technology.md): qué puede investigar una ciudad y cómo se componen los efectos de las tecnologías no son propiedades del stock ni de la civilización.

> **Regla de resolución de colisiones.** Este catálogo es el **único registro** de invariantes del proyecto. Un ID estable designa un solo invariante, aquí y en cualquier documento que lo cite. Las specs de `docs/specs/` **citan IDs, no los redefinen** (§8): si una spec necesita una propiedad nueva, se añade aquí primero y se numera continuando la familia por encima del máximo ya asignado. Un ID reutilizado con otro significado es un defecto de documentación tan grave como un invariante roto, porque hace que dos equipos lean lo mismo y entiendan cosas distintas.

Los IDs son **referenciables desde el código**. Un chequeo defensivo en Go debe citar el ID en el comentario y en el log:

```go
// INV-MOVE-001: una unidad tiene como máximo un movimiento ACTIVE.
if existing != nil {
    return fmt.Errorf("INV-MOVE-001 violated: unit %d has active movement %d", unitID, existing.ID)
}
```

## 3. Formato obligatorio de cada ficha

Cada invariante se documenta con exactamente esta estructura. No se admiten fichas parciales: una ficha sin test previsto es una ficha incompleta.

```markdown
### INV-AREA-NNN — Título corto

| Campo | Valor |
|---|---|
| Severidad | CRITICO \| ALTO \| MEDIO |
| Aplicación | DB, TYPE, BOUNDARY, DOMAIN, TEST |
| Milestone | M1 |
| Política ante violación | FAIL_FAST \| REJECT \| REPAIR \| EXCLUDE |
| Cobertura | **Cubierto** por `TestX` (paquete) \| **Parcial**: … \| **Sin cobertura**: … |

**Enunciado.** Una frase precisa y verificable, sin adverbios ni condicionales.

**Razón.** Qué se rompe concretamente si se viola.

**Cómo se garantiza.** Mecanismo concreto por cada nivel de aplicación declarado.

**Cómo se verifica.** Los tests, distinguiendo los que **existen y pasan** de los **previstos**.

**Violación en runtime.** Detección, log, métrica y política.
```

### 3.1 La fila `Cobertura` y las tres etiquetas de test

La fila `Cobertura` responde a una sola pregunta —**¿hay hoy un test real que verifique esto?**— y sólo admite tres respuestas, con el nombre exacto del test cuando lo hay:

| Etiqueta | Significado |
|---|---|
| **Cubierto** | Existe al menos un test que **está escrito y pasa** en la suite actual. Se cita su nombre real y su paquete. |
| **Parcial** | Hay tests reales que cubren una parte del enunciado, y se dice explícitamente qué parte queda fuera. |
| **Sin cobertura** | No hay ningún test en verde que cubra el enunciado: o el test no existe todavía, o existe pero nadie ha comprobado que cubra el enunciado entero y la fila sigue sin reconciliar (`EO-118`). |

La misma disciplina se aplica dentro de **Cómo se verifica**, donde cada línea lleva su marca:

- `TestX` (unit, `internal/...`) — **existe y pasa**.
- `TestY` (integration, `internal/...`) — los de integración se ejecutan en la CI y en local contra PostgreSQL y Redis reales: cuentan como cobertura igual que los demás niveles.
- Test previsto: `Test_INV_...` — no existe todavía; el nombre fija la convención de §6 para cuando se escriba.

Esta distinción no es burocracia. Un catálogo que enumera nombres de test sin decir cuáles existen da una falsa sensación de cobertura, y esa falsa sensación es exactamente lo que un catálogo de invariantes no puede permitirse. Los nombres reales de los tests del proyecto están en español (`TestEjemploNumericoCanonico`, `TestAutomataDePresencia`); los `Test_INV_*` que aparecen en las fichas son, salvo indicación en contra, nombres **previstos**.

Reglas de redacción del **enunciado**: debe poder traducirse mecánicamente a una aserción. «La posición es coherente» no es un enunciado válido; «la posición de una unidad referencia un tile dentro de `[0, EO_WORLD_WIDTH) × [0, EO_WORLD_HEIGHT)` cuyo terreno es `walkable` y que no está en la capa de ocupación» sí lo es.

## 4. Niveles de aplicación

«Dónde se garantiza» un invariante. Un invariante fuerte se garantiza en **varios** niveles simultáneamente: la defensa en profundidad no es redundancia, es supervivencia ante un bug en cualquier capa individual.

| Token | Nivel | Mecanismo típico | Coste de violarlo |
|---|---|---|---|
| `DB` | Constraint de PostgreSQL | `CHECK`, `UNIQUE`, `FOREIGN KEY`, `NOT NULL`, índice parcial único, transacción | El dato incorrecto **no puede existir** en disco |
| `TYPE` | Sistema de tipos | tipo Go dedicado con constructor validante, `Zod` en `@empires-online/protocol` | El estado inválido **no es representable** |
| `BOUNDARY` | Validación en el límite | decodificador WebSocket, verificación del ticket, límites de tamaño y tasa | El dato sucio **no entra** al proceso |
| `DOMAIN` | Chequeo en el dominio | guarda explícita en el agregado, función pura de validación | El dominio **rechaza** la transición |
| `TEST` | Verificación automatizada | unit, integration, contract, simulation, recovery (canon §19) | La regresión **rompe el CI** |

Orden de preferencia: **`DB` y `TYPE` antes que `DOMAIN`; `DOMAIN` antes que `TEST` solo**. Un invariante cuyo único nivel es `TEST` es un invariante frágil y debe declararse así explícitamente en su ficha.

### 4.1 Nombres de constraint: los reales, no los de convención

Las fichas de este catálogo citan **los nombres que la migración `000001_initial_schema.up.sql` declara realmente**, no un esquema de nomenclatura idealizado. La DDL vigente no usa prefijos `ck_` / `uq_` / `fk_`: nombra las constraints con el patrón `<tabla>_<regla>` y deja **sin nombrar** las claves foráneas, que se declaran en línea y reciben el nombre generado por PostgreSQL (`<tabla>_<columna>_fkey`).

| Constraint real | Tabla | Qué impone |
|---|---|---|
| `players_username_format` | `players` | `CHECK (username ~ '^[A-Za-z0-9_-]{3,24}$')` |
| `cities_presence_state_valid` | `cities` | Dominio cerrado de `presence_state` |
| `cities_population_within_limit` | `cities` | `CHECK (population <= population_limit)` |
| `cities_unique_center` | `cities` | `UNIQUE (center_x, center_y)` |
| `units_status_valid` | `units` | Dominio cerrado de `status` |
| `units_hp_within_max` | `units` | `CHECK (hp <= max_hp)` |
| `unit_movements_status_valid` | `unit_movements` | Dominio cerrado de `status` |
| `unit_movements_time_ordered` | `unit_movements` | `CHECK (arrival_time_ms >= start_time_ms)` |
| `unit_movements_path_is_array` | `unit_movements` | `path` es un array `jsonb` no vacío |
| `unit_movements_one_active_per_unit` | `unit_movements` | Índice **parcial** único `WHERE status = 'ACTIVE'` |
| `territories_bounds_ordered` | `territories` | `min_x <= max_x AND min_y <= max_y` |
| `territory_control_owner_type_valid` | `territory_control` | Dominio cerrado de `owner_type` |
| `territory_control_owner_consistency` | `territory_control` | `owner_type = 'NONE'` ⟺ `owner_id IS NULL` |
| `safe_zones_type_valid` | `safe_zones` | `zone_type IN ('DENSE_FOREST','CAVERN')` |
| `safe_zones_bounds_ordered` | `safe_zones` | `min_x <= max_x AND min_y <= max_y` |
| `treaties_type_valid`, `treaties_status_valid` | `treaties` | Dominios cerrados |
| `treaties_distinct_players`, `treaties_canonical_pair` | `treaties` | `player_a_id <> player_b_id` y `player_a_id < player_b_id` |
| `treaties_one_active_per_pair` y `treaties_one_offer_per_pair` | `treaties` | Índices **parciales** únicos por par `WHERE status = 'ACTIVE'` y `WHERE status = 'PROPOSED'` (`000009`; sustituyen al de par y tipo) |

> **Lo que la base de datos NO garantiza.** Merece decirse en el índice y no sólo en las fichas, porque es la fuente de error más habitual al leer este catálogo:
>
> - **No hay `CHECK` de límites de coordenadas** en `units` ni en `cities`. Ni superior ni inferior. El límite superior es `EO_WORLD_WIDTH`/`EO_WORLD_HEIGHT`, que es configuración y no puede empotrarse en una migración sin congelarla. Un `INSERT` directo fuera del mundo **es aceptado**.
> - **No hay índice único sobre `cities.owner_player_id`**: `cities_owner_idx` es un índice normal. «Una ciudad por jugador» es una regla de dominio, no una constraint.
> - **No existe `units.version`**: sólo `cities` tiene columna de concurrencia optimista.
> - **`schema_migrations` no guarda checksums**: `golang-migrate` registra versión y estado `dirty`. La inmutabilidad de una migración publicada es convención de revisión, no comprobación automática.
> - **No hay idempotencia durable**: la deduplicación de comandos es sólo Redis, y `idempotency_keys` se eliminó en `000004` ([ADR-014](../decisions/ADR-014-command-idempotency.md)).
>
> Ninguna ficha de este catálogo debe declarar `DB` para una propiedad de esta lista.

## 5. Severidad

| Nivel | Definición | Política por defecto |
|---|---|---|
| **CRITICO** | La violación corrompe el estado autoritativo, permite hacer trampa o rompe la garantía de servidor autoritativo (canon §1.1). | `FAIL_FAST` en arranque y en el loop; `REJECT` con `INTERNAL_ERROR` en el borde de comandos. Alerta inmediata. |
| **ALTO** | La violación produce estado incoherente observable por jugadores, acotado a una entidad y reparable de forma determinista. | `REPAIR` con evento de auditoría, o `REJECT` del comando. Alerta agregada. |
| **MEDIO** | La violación degrada una propiedad de calidad (determinismo, precisión, reproducibilidad) sin corromper el estado durable. | Log `error` + métrica; reparación diferida. Sin alerta de guardia. |

Políticas ante violación:

- **`FAIL_FAST`** — el proceso no continúa con estado sospechoso. En arranque: aborta antes de aceptar conexiones. En el tick: aborta el tick, marca la entidad como no simulable y escala. Nunca «continúa y espera lo mejor».
- **`REJECT`** — el comando en curso no se aplica; se devuelve `system.error` con el código canónico correspondiente (`INTERNAL_ERROR` si la violación es interna) y no se muta estado.
- **`REPAIR`** — se aplica una corrección determinista y documentada (por ejemplo, derivar `units.status` desde `unit_movements`, que es la fuente write-through), se registra un `world_events` de auditoría y se sigue.

### 5.1 Señal obligatoria ante cualquier violación

Toda detección emite un log estructurado `log/slog` de nivel `error` con los campos estándar del canon §18 (`ts`, `level`, `msg`, `player_id`, `session_id`, `request_id`, `tick`) más:

```json
{
  "level": "error",
  "msg": "invariant_violation",
  "inv_id": "INV-MOVE-001",
  "severity": "CRITICO",
  "policy": "REJECT",
  "entity": "unit:8123",
  "detail": "unit has 2 ACTIVE movements: 551, 552"
}
```

> **Nota de alcance.** El catálogo de métricas realmente implementado en `internal/observability/metrics.go` es: `eo_connected_players`, `eo_connected_websockets`, `eo_active_units`, `eo_active_movements`, `eo_persistence_queue_depth`, `eo_game_tick_duration_seconds`, `eo_game_tick_overruns_total`, `eo_commands_total{type,result}`, `eo_ws_messages_total{direction,type}`, `eo_protocol_errors_total{code}`, `eo_pathfinding_requests_total{result}`, `eo_pathfinding_duration_seconds`, `eo_database_latency_seconds` y `eo_redis_latency_seconds`. **No incluye** ninguna métrica de violación de invariantes.
>
> Este catálogo propone `eo_invariant_violations_total{inv, severity}` como **extensión pendiente de ADR**. Hasta que ese ADR se apruebe, la señal obligatoria y suficiente es el log `msg="invariant_violation"` con el campo `inv_id`, que no requiere ningún cambio en el código de métricas. Las métricas que sí existen (`eo_game_tick_overruns_total`, `eo_persistence_queue_depth`, `eo_protocol_errors_total`…) se citan en las fichas cuando la violación se correlaciona con ellas.

## 6. Convención de nombres de test

Cada invariante tiene **al menos un test cuyo nombre contiene su ID** con guiones bajos. Esto hace que la trazabilidad invariante → test sea `grep`-able y verificable en CI.

```go
func Test_INV_MOVE_001_SecondOrderCancelsPreviousMovement(t *testing.T) { ... }
```

```ts
describe('INV-SEC-005 message size limit', () => { ... })
```

Niveles de test según canon §19: `unit`, `integration`, `contract`, `simulation` (con `FakeClock`), `recovery` y `load` (diferido).

Los de **integración** están doblemente cerrados en el repositorio real: llevan `//go:build integration` y además comprueban `os.Getenv("EO_INTEGRATION") == "1"`, saltándose con un mensaje si falta. Se ejecutan con `EO_INTEGRATION=1 go test -tags=integration ./...` contra PostgreSQL y Redis reales —con Docker o sin él, ver [../operations/local-development.md](../operations/local-development.md) §9— y la CI los ejecuta en cada push. Hasta septiembre de 2026 no se habían ejecutado nunca y este catálogo los etiquetaba como «diseñado, aún no ejecutado»; algunas filas conservan todavía esa marca sin reconciliar.

Los tests **que ya existen** en el repositorio están escritos en español y **no** contienen el ID en su nombre: `TestEjemploNumericoCanonico`, `TestAutomataDePresencia`, `TestNuevaOrdenReemplazaLaAnterior`. Esa es la realidad del árbol hoy y este catálogo la refleja tal cual: cada ficha cita el nombre real del test que la cubre. La convención `Test_INV_*` se aplica a los tests **nuevos** que se escriban específicamente para cerrar un invariante sin cobertura.

Regla de CI **propuesta** (no implementada) para el paso `lint`: un script recorre `docs/invariants/*.md`, extrae todos los IDs y comprueba que cada uno aparece o bien en un nombre de test del repositorio, o bien en la fila `Cobertura` de su ficha con una etiqueta explícita de ausencia. La segunda mitad es imprescindible: sin ella, la regla obligaría a inventar tests vacíos para invariantes cuya mecánica todavía no existe. Detalle en [../testing/strategy.md](../testing/strategy.md).

## 7. Tabla resumen

**167 invariantes** —165 vigentes y 2 `DEROGADO`, `INV-GARR-003` e `INV-CITY-009`— repartidos en dieciséis familias y catorce archivos, con una ficha por fila. `Sev` = severidad; `Aplicación` usa los tokens de §4. La columna `Cob.` resume la fila `Cobertura` de cada ficha:

| Marca | Significado |
|---|---|
| ✓ | **Cubierto** por al menos un test que existe y pasa hoy |
| ~ | **Parcial**: hay test real para una parte del enunciado |
| ○ | **Sin cobertura** en verde: el test no existe, o la fila no se ha reconciliado con la suite |

La columna `Test` cita el test **real** cuando lo hay, y el nombre **previsto** cuando no. Cada ficha lo detalla.

### WORLD — [world.md](world.md)

| ID | Invariante | Sev | Aplicación | Cob. | Test |
|---|---|---|---|---|---|
| INV-WORLD-001 | Toda coordenada válida cae en `[0, EO_WORLD_WIDTH) × [0, EO_WORLD_HEIGHT)` | CRITICO | TYPE, BOUNDARY, DOMAIN, TEST | ✓ | `TestLimitesDelMundo`, `TestRechazosDeMovimiento`, `TestUnaEntidadFueraDelMundoAbortaElArranque` |
| INV-WORLD-002 | Todo tile referenciado existe en el mundo cargado | CRITICO | DOMAIN, TEST | ✓ | `TestNewRechazaDimensionesIncoherentes`, `TestElArranqueRechazaUnTerrenoPersistidoQueNoEsElDeLaSemilla` |
| INV-WORLD-003 | Ningún waypoint de un path es un tile bloqueado | CRITICO | DOMAIN, TEST | ✓ | `TestRodeaElObstaculo`, `TestUnaRutaQueCruzaLaMurallaNuevaSeDetieneConPathBlocked` |
| INV-WORLD-004 | `tickNumber` es estrictamente monótono creciente | CRITICO | TYPE, DOMAIN, TEST | ✓ | `TestElTickSeReanclaAlRelojAlArrancar`, `TestElTickEsEstrictamenteCreciente` |
| INV-WORLD-005 | El mapa generado desde un mismo seed es idéntico byte a byte | ALTO | DOMAIN, TEST | ✓ | `TestGeneracionEsDeterminista`, `TestElMundoCanonicoConservaSuHuella`, `TestElArranqueRechazaUnTerrenoPersistidoQueNoEsElDeLaSemilla` |
| INV-WORLD-006 | Cada tile pertenece a exactamente un chunk | ALTO | DOMAIN, TEST | ✓ | `TestConversionTileChunk` |

### PLAYER — [player.md](player.md)

| ID | Invariante | Sev | Aplicación | Cob. | Test |
|---|---|---|---|---|---|
| INV-PLAYER-001 | Un jugador sólo puede comandar unidades que le pertenecen | CRITICO | DB, BOUNDARY, DOMAIN, TEST | ✓ | `TestNoSePuedeComandarUnaUnidadAjena`, `TestRechazosDeMovimiento` |
| INV-PLAYER-002 | Todo jugador tiene exactamente una civilization, la que eligió en el registro, y exactamente una faction | ALTO | DB, TEST | ✓ | `TestLasRestriccionesDeJugadoresRechazanFilasInvalidas`, `TestLosDosEjesSonOrtogonales`, `TestLaFundacionEscribeLaCivilizacionElegida`, `TestUnaCiudadSinCivilizacionDelCatalogoAbortaElArranque`, `TestUnaCiudadSinFaccionValidaOConUnaEntradaImposibleAbortaElArranque`; en `apps/web`, `authService.test.ts` y `store.integration.test.ts` |
| INV-PLAYER-003 | Un jugador recién creado tiene exactamente una ciudad y exactamente 3 `VILLAGER` | ALTO | DOMAIN, TEST | ✓ | `TestBootstrapCreaMundoCompletoDelJugador`, `TestBootstrapFallidoNoDejaNadaAMedias`, `TestUnAltaConOtroNumeroDeAldeanosSeRechazaSinEscribir` |
| INV-PLAYER-004 | La identidad del jugador de una sesión proviene del ticket verificado | CRITICO | TYPE, BOUNDARY, TEST | ✓ | `TestTicketValidoSeVerifica` |
| INV-PLAYER-005 | `players.id` es `uuid` y único; ningún otro mecanismo identifica a un jugador | ALTO | DB, TYPE, TEST | ✓ | `TestLasRestriccionesDeJugadoresRechazanFilasInvalidas` |
| INV-PLAYER-006 | `username` es único y cumple `^[A-Za-z0-9_-]{3,24}$` en boundary y en `CHECK` | ALTO | DB, BOUNDARY, TEST | ✓ | `TestValidateUsernameAplicaLaReglaDelEsquema`, `TestValidateUsernameYElCheckDicenLoMismo` |
| INV-PLAYER-007 | Ninguna tabla ni log contiene contraseña, hash, token de sesión, ticket ni `EO_AUTH_JWT_SECRET` | CRITICO | DB, BOUNDARY, TEST | ✓ | `TestElEsquemaDelJuegoNoTieneCredenciales`, `TestLosLogsDeLaFundacionNoContienenSecretos`, `TestLosLogsDelHandshakeNoContienenTicketsNiSecreto`; en `apps/web`, los del almacén y de la identidad |
| INV-PLAYER-008 | El mundo en RAM sólo conoce jugadores ya confirmados en PostgreSQL | ALTO | DOMAIN, TEST | ✓ | `TestLaFundacionIntroduceAlJugadorDespuesDelCommit`, `TestUnNombreDeOtroJugadorNoSeFundaNiSeReasigna` |
| INV-PLAYER-009 | Una cuenta sólo entra si su jugador existe en el mundo | ALTO | DB, DOMAIN, TEST | ✓ | `TestLaFundacionEsIdempotentePorPlayerId`, `TestDosFundacionesSimultaneasDelMismoJugadorAcabanEnUno`; en `apps/web`, `authService.test.ts` y `store.integration.test.ts` |
| INV-PLAYER-010 | Una cuenta pendiente sólo se borra si el mundo confirma que su jugador no existe | ALTO | DB, DOMAIN, TEST | ✓ | `TestLaConsultaDistingueUnJugadorFundadoDeUnoQueNoExiste`, `TestLaConsultaExigeUnTokenInternoDeSuSub`; en `apps/web`, `pending.test.ts`, `authService.test.ts` y `store.integration.test.ts` |
| INV-PLAYER-011 | La civilización de un jugador no cambia después del alta | ALTO | DB, TEST | ✓ | `TestLaCivilizacionDeUnJugadorNoCambia` |
| INV-PLAYER-012 | Todo rasgo de civilización es un entero positivo por mil y se aplica sólo con aritmética entera | ALTO | DOMAIN, TEST | ✓ | `TestLasFormulasDeLosRasgosDanLosValoresDeLaSpec`, `TestUnRasgoInvalidoEnElCatalogoAbortaElArranque`, `TestUnCatalogoConUnRasgoInvalidoNoSeCarga`, los golden de `civilization_test.go` |
| INV-PLAYER-013 | La facción de un jugador sólo cambia de `NEUTRAL` a `ORDER` o a `CHAOS`, y como mucho una vez | ALTO | DB, DOMAIN, TEST | ✓ | `TestElTriggerSoloDejaEntrarEnUnBandoDesdeNeutral`, `TestRechazosDeUnirseAUnBando`, `TestUnaCiudadSinFaccionValidaOConUnaEntradaImposibleAbortaElArranque` |

### CITY — [city.md](city.md)

| ID | Invariante | Sev | Aplicación | Cob. | Test |
|---|---|---|---|---|---|
| INV-CITY-001 | Una ciudad tiene exactamente un owner | CRITICO | DB, TYPE, TEST | ✓ | `TestLasRestriccionesDeCiudadesRechazanFilasInvalidas`, `TestBootstrapCreaMundoCompletoDelJugador` |
| INV-CITY-002 | Nada se crea por encima de `population_limit` | ALTO | DB, DOMAIN, TEST | ✓ | `TestElTriggerDejaBajarElLimiteYNoSubirLaPoblacionPorEncima`, `TestEntrenarSinPlazaSeRechazaSinDebitar`, `TestUnaCiudadPorEncimaDeSuLimiteConservaYNoEntrena`, `TestLaCargaRecuentaPorEncimaDelLimiteSinSubirlo` |
| INV-CITY-003 | `population_limit` deriva de la era vigente | ALTO | DB, DOMAIN, TEST | ✓ | `TestElAltaTomaElLimiteDePoblacionDeSuEra`, `TestLasCiudadesSeReparanDesdeSusFuentes`, `TestLaCargaReparaYAuditaLoQueElEsquemaNoGarantiza` |
| INV-CITY-004 | `presence_state` sólo toma `ONLINE`, `OFFLINE_PENDING` o `PROTECTED` | CRITICO | DB, TYPE, TEST | ✓ | `TestLasRestriccionesDeCiudadesRechazanFilasInvalidas`, `TestEstadosDePresenciaValidos`, `TestLosEstadosDePresenciaDelDominioSonLosDelEsquema` |
| INV-CITY-005 | Toda transición de `presence_state` pertenece al conjunto permitido | ALTO | DOMAIN, TEST | ✓ | `TestAutomataDePresencia`, `TestLasCiudadesQueDegradanEnElMismoTickSalenEnOrden` |
| INV-CITY-006 | Una ciudad `PROTECTED` no recibe acciones prohibidas por la protección | CRITICO | DOMAIN, TEST | ✓ | `TestIsProtected`, `TestLaProteccionVenceEnSuTope`, `TestTodaAccionDelCatalogoEstaClasificada`, `TestRechazosDelAtaque` (dueño protegido), `TestLaProteccionAMitadDePersecucionTerminaElEnfrentamiento` |
| INV-CITY-007 | El centro de la ciudad está sobre un tile válido y transitable | ALTO | DOMAIN, TEST | ✓ | `TestElSitioCaeDentroDelMundoYSobreTerrenoTransitable`, `TestSinTerrenoTransitableNoHaySitio`, `TestUnCentroSobreAguaAbortaElArranque` |
| INV-CITY-008 | Las zonas urbanas de dos ciudades nunca comparten tile (centro único, 24 tiles de separación) | ALTO | DB, DOMAIN, TEST | ✓ | `TestVariasFundacionesGuardanLaDistanciaYNoSeSolapan`, `TestAltasSimultaneasGuardanLaDistanciaMinima`, `TestDosCiudadesNoPuedenCompartirCentro` |
| INV-CITY-009 | ~~`population` es el recuento de `units` de la ciudad con `status <> 'DEAD'`~~ | ALTO | — | DEROGADO | Derogado el 2026-10-27 por [ADR-023](../decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md); lo sustituye INV-CITY-017 |
| INV-CITY-010 | Fundar una ciudad no muta el `TerrainType` de ningún tile | ALTO | DOMAIN, TEST | ✓ | `TestCapaDeOcupacionNoMutaElTerreno`, `TestMundoPersistidoCoincideByteAByteConLaSemilla` |
| INV-CITY-011 | `presence_state <> 'ONLINE'` implica `last_offline_at IS NOT NULL` | ALTO | DOMAIN, TEST | ✓ | `TestLasMarcasDePresenciaAcompañanAlEstadoYNoRetroceden`, `TestLasCiudadesSeReparanDesdeSusFuentes` |
| INV-CITY-012 | `presence_state = 'ONLINE'` implica `protection_until IS NULL` | ALTO | DOMAIN, TEST | ✓ | `TestLasMarcasDePresenciaAcompañanAlEstadoYNoRetroceden`, `TestTransicionesDePresenciaSePersisten`, `TestLasCiudadesSeReparanDesdeSusFuentes` |
| INV-CITY-013 | La protección nunca se concede antes de vencer el cooldown completo | CRITICO | DOMAIN, TEST | ✓ | `TestShouldEngageProtection` |
| INV-CITY-014 | Ninguna ciudad sigue protegida mientras su dueño tenga una sesión viva | CRITICO | DOMAIN, TEST | ✓ | `TestCicloDePresenciaYProteccion` |
| INV-CITY-015 | `last_online_at` y `last_offline_at` son monótonos no decrecientes en una ejecución | MEDIO | DOMAIN, TEST | ✓ | `TestLasMarcasDePresenciaAcompañanAlEstadoYNoRetroceden` |
| INV-CITY-016 | `simulation.Hydrate` no escribe `cities`: es idempotente para la presencia | MEDIO | TEST | ✓ | `TestRehidratarDosVecesNoEscribePresencia` |
| INV-CITY-017 | `population` es el recuento de unidades vivas más las producciones en curso | ALTO | DB, DOMAIN, TEST | ✓ | `TestLaPoblacionCuentaLasProduccionesEnCurso`, `TestEntrenarReservaLaPlazaYEsIdempotente`, `TestElNacimientoEsIdempotenteYLaPlazaPasaALaUnidad`, `TestLaPoblacionNoCuentaLasCaravanas` |
| INV-CITY-018 | La era de una ciudad nunca retrocede | ALTO | DB, DOMAIN, TEST | ✓ | `TestElFinDelAvanceSubeElLimiteUnaVez`, `TestUnAvanceDesdeOtraEraSeRechaza`, `TestLaEraNoRetrocede` |
| INV-CITY-019 | Una ciudad nueva nace al alcance de una caravana de alguna vecina, si había vecinas y algún sitio lo permitía | ALTO | DOMAIN, TEST | ✓ | `TestUnaCiudadNuevaNaceAlAlcanceDeSuVecina`, `TestUnCandidatoSinRutaSeSalta`, `TestElTopeDelPathfindingCortaElAlcance`, `TestUnaIslaSinSitioAlAlcanceFundaComoAntes`, `TestElSegundoJugadorNaceAlAlcanceDelPrimero` (integration) |
| INV-CITY-020 | Todo jugador tiene exactamente una ciudad en pie | CRITICO | DB, DOMAIN, TEST | ✓ | `TestLaBaseNoDejaDosCiudadesEnPieNiLevantarUnaCaida`, `TestLaCaidaArrasaYRefundaEnUnaTransaccion`, `TestUnaCaidaQueFallaNoDejaNadaAMedias` (integration), `TestUnAsaltoQueAguantaElPlazoHaceCaerLaCiudad` |
| INV-CITY-021 | Una ciudad tiene como mucho un asalto activo | ALTO | DB, DOMAIN, TEST | ✓ | `TestLosRechazosDelAsalto`, `TestElAsaltoSeEscribeUnaVezYUnoPorCiudad` (integration) |
| INV-CITY-022 | Un jugador tiene como mucho dos ciudades en pie | CRITICO | DB, DOMAIN, TEST | ✓ | `TestLaBaseDejaUnaCiudadPorHuecoYCuatroHuecos`, `TestLaFundacionCreaLaSegundaCiudadEnUnaTransaccion` (integration), `TestUnAldeanoFundaLaSegundaCiudad` |
| INV-CITY-023 | Una ciudad cae sin refundar sólo si su dueño tiene otra en pie | CRITICO | DB, DOMAIN, TEST | ✓ | `TestUnaCaidaConOtraEnPieNoRefunda` (integration), `TestUnaCiudadQueCaeConOtraEnPieNoRefunda` |
| INV-CITY-024 | Una ciudad caída no conserva edificios en pie, y se toma como mucho una vez | ALTO | DB, DOMAIN, TEST | ✓ | `TestLaCaidaConHuecoTomaLaCiudad` (integration), `TestUnaCiudadQueCaeConHuecoLaTomaElVencedor` |
| INV-CITY-025 | Dos ciudades en pie de un dueño no se llaman igual, y ningún nombre generado lleva dos numerales | MEDIO | DOMAIN, TEST | ✓ | `TestLaFundadaLlevaElPrimerNombreLibreDeSuSerie`, `TestLaTomadaConservaSuNombreSalvoQueSeRepita`, `TestLaFundacionTrasCaerLaDelMedioTomaSuNombre` (integration), `TestLaTomadaConUnNombreRepetidoTomaElSiguiente` (integration) |
| INV-CITY-026 | Un asalto en pie no termina porque la ciudad asaltada vuelva a estar amurallada | ALTO | DOMAIN, TEST | ✓ | `TestLaMurallaQueSeCompletaNoRompeElAsalto`, `TestUnAsaltoCargadoConLaCiudadAmuralladaCae` |
| INV-CITY-027 | Dos edificios en pie no comparten ningún tile, y ninguno sale del bloque de su ciudad | ALTO | DB, DOMAIN, TEST | ✓ | `TestDosEdificiosEnPieNoComparteNingunTile`, `TestSoloSeConstruyeEnElAnclaDeUnHueco`, `TestLosNueveHuecosParticionanElBloque`, `TestLaMigracionDeEscalaLlevaCadaEdificioASuAncla` (integración) |

### UNIT — [units.md](units.md)

| ID | Invariante | Sev | Aplicación | Cob. | Test |
|---|---|---|---|---|---|
| INV-UNIT-001 | La posición de una unidad referencia un tile válido y transitable | CRITICO | DOMAIN, TEST | ✓ | `TestRechazosDeMovimiento`, `TestFundarApartaLaUnidadQueQuedaDentroDeLaMuralla`, `TestLasUnidadesSeExcluyenSeReparanOAbortan` |
| INV-UNIT-002 | Una unidad `DEAD` no acepta órdenes | ALTO | DB, DOMAIN, TEST | ✓ | `TestRechazosDeMovimiento`, `TestEnsureCanMoveDecidePorEstado` |
| INV-UNIT-003 | Una unidad `GARRISONED` no ocupa tile del mundo | ALTO | DOMAIN, TEST | ✓ | `TestRechazosDeMovimiento`, `TestUnaUnidadGuarnecidaSoloLaVeSuDuenoEnElSnapshot`, `TestLaGuarnicionPorLaRedSoloLaVeSuDueno` |
| INV-UNIT-004 | `hp` está en `[0, max_hp]` | ALTO | DB, DOMAIN, TEST | ✓ | `TestLasRestriccionesDeUnidadesRechazanFilasInvalidas`, `TestIsAliveExigeEstadoYVida`, `TestLasUnidadesSeExcluyenSeReparanOAbortan` |
| INV-UNIT-005 | `status = MOVING` si y sólo si existe un movimiento `ACTIVE` | CRITICO | DB, DOMAIN, TEST | ✓ | `TestRecuperacionReconciliaUnaUnidadMovingSinMovimiento`, `TestRecuperacionNoReanudaElMovimientoDeUnaUnidadGuarnecida`, `TestVerticalSliceMovimiento` |
| INV-UNIT-006 | Una unidad pertenece a un único jugador | CRITICO | DB, TYPE, TEST | ✓ | `TestLasRestriccionesDeUnidadesRechazanFilasInvalidas`, `TestNoSePuedeComandarUnaUnidadAjena` |
| INV-UNIT-007 | `GARRISONED` implica `city_id IS NOT NULL` y fila en `garrisons` | ALTO | DB, DOMAIN, TEST | ✓ | `TestGuarnecerConTratadoActivoDejaLaUnidadGarrisonedYPersistida`, `TestLaGuarnicionSeDerivaDeSuTabla`, `TestGuarnecerYSalirNoCambianLaCiudadDeOrigenNiElDueno` |
| INV-UNIT-008 | `HIDDEN` implica Safe Zone activa y reposo; moverse deja de ocultar | MEDIO | DOMAIN, TEST | ✓ | `TestReglaDeOcultamiento`, `TestUnaUnidadOcultaQueRecibeUnMoveSeRevelaEnElMismoTick` |
| INV-UNIT-009 | Todo `unit_type` persistido resuelve en el catálogo de `unit.Lookup` | ALTO | DOMAIN, TEST | ✓ | `TestLookupSoloConoceElCatalogo`, `TestLasUnidadesSeExcluyenSeReparanOAbortan` |
| INV-UNIT-010 | `player_id` y `unit_type` son inmutables tras la creación en MVP | MEDIO | DOMAIN, TEST | ✓ | `TestNingunaEscrituraCambiaElDuenoNiElTipoYTodasMantienenElChunk` |
| INV-UNIT-011 | `chunk_x` y `chunk_y` son siempre el chunk de `(x, y)` | ALTO | DOMAIN, TEST | ✓ | `TestFlushPositionsEscribeElLoteYMantieneElChunk`, `TestNingunaEscrituraCambiaElDuenoNiElTipoYTodasMantienenElChunk` |
| INV-UNIT-012 | Una ciudad sólo produce la unidad exclusiva de la civilización de su dueño, y desde la Edad de Bronce | ALTO | DB, DOMAIN, TEST | ✓ | `TestLaUnidadExclusivaPideSuCivilizacionSuEraYSuBien`, `TestRechazosDeLaUnidadExclusiva`, `TestEntrenarUnLegionarioPorLaRed`, `TestLaBaseRechazaLaUnidadDeOtraCivilizacionOAntesDeBronce` (integration) |
| INV-UNIT-013 | Cada civilización tiene exactamente una unidad exclusiva, entrenable, que no comparte con ninguna otra | ALTO | DB, DOMAIN, TEST | ✓ | `TestElCatalogoTieneUnaUnidadExclusivaPorCivilizacion`, `TestUnCatalogoSinUnaUnidadPorCivilizacionAbortaElArranque`, `TestCadaCivilizacionTieneSuUnidadEnLaBase` (integration) |

### MOVEMENT — [movement.md](movement.md)

| ID | Invariante | Sev | Aplicación | Cob. | Test |
|---|---|---|---|---|---|
| INV-MOVE-001 | Una unidad tiene como máximo un movimiento `ACTIVE` | CRITICO | DB, DOMAIN, TEST | ✓ | `TestNuevaOrdenReemplazaLaAnterior` |
| INV-MOVE-002 | La polilínea es no vacía y su primer waypoint es el origen con `tMs = 0` | CRITICO | DB, DOMAIN, TEST | ✓ | `TestValidateComprobaciones` |
| INV-MOVE-003 | Los `tMs` de la polilínea son estrictamente crecientes | CRITICO | DOMAIN, TEST | ✓ | `TestNingunPasoEsInstantaneo` |
| INV-MOVE-004 | Waypoints transitables y contiguos en 8-vecindad, sin corner cutting | CRITICO | DOMAIN, TEST | ✓ | `TestValidateComprobaciones`, `TestUnaRutaQueCruzaLaMurallaNuevaSeDetieneConPathBlocked` |
| INV-MOVE-005 | `arrival_time_ms = start_time_ms + tMs` del último waypoint | ALTO | DB, DOMAIN, TEST | ✓ | `TestMovementCicloDeVida`, `TestRecuperacionRecomputaLaLlegadaDeUnaFilaQueNoCuadra` |
| INV-MOVE-006 | La posición autoritativa derivada nunca adelanta al tiempo del servidor | CRITICO | DOMAIN, TEST | ✓ | `TestPositionAt`, `TestLaPosicionNuncaAdelantaAlReloj` |
| INV-MOVE-007 | Un movimiento terminado nunca vuelve a `ACTIVE` | CRITICO | DB, DOMAIN, TEST | ✓ | `TestEstadosDeMovimiento` |
| INV-MOVE-008 | Cancelar deja la unidad exactamente en el último tile alcanzado | ALTO | DOMAIN, TEST | ✓ | `TestCancelacionExplicita` |
| INV-MOVE-009 | La posición es función pura de `(path, start_time_ms, T)`, sin replay de ticks | ALTO | DOMAIN, TEST | ✓ | `TestSimulacionEsReproducible` |
| INV-MOVE-010 | La posición sólo cambia a tiles de la propia polilínea, nunca desde datos del cliente | CRITICO | DOMAIN, TEST | ✓ | `TestVerticalSliceMovimiento` |
| INV-MOVE-011 | Ningún mensaje cliente→servidor transporta posición, ruta, `tMs`, velocidad ni llegada | CRITICO | TYPE, BOUNDARY, TEST | ✓ | `TestElComandoDeMovimientoNoAdmiteRuta`, `TestElDecodificadorEsTanEstrictoComoElEsquema` |
| INV-MOVE-012 | El último waypoint es exactamente el destino pedido; no hay rutas parciales | MEDIO | DOMAIN, TEST | ✓ | `TestVerticalSliceMovimiento` |
| INV-MOVE-013 | Redondeo por segmento con aritmética entera pura; resultado idéntico en toda plataforma | ALTO | DOMAIN, TEST | ✓ | `TestEjemploNumericoCanonico` |
| INV-MOVE-014 | Moverse al tile propio se acepta sin crear movimiento y cancela el activo | MEDIO | DOMAIN, TEST | ✓ | `TestMoverseAlSitioDondeYaEstas`, `TestMoverseAlTileQueOcupaEnTransitoLaDetiene` |

### PERSISTENCE — [persistence.md](persistence.md)

| ID | Invariante | Sev | Aplicación | Cob. | Test |
|---|---|---|---|---|---|
| INV-PERSIST-001 | Una transacción durable confirmada no se pierde por una desconexión de WebSocket | CRITICO | DB, DOMAIN, TEST | ✓ | `TestElMovimientoContinuaConElJugadorDesconectado`, `TestCancelarElProcesoNoCancelaUnaEscrituraEnVuelo`, `TestAlPararElLoopVuelcaLoQueQuedabaSucio` |
| INV-PERSIST-002 | Tras reinicio el estado reconstruido es consistente con lo confirmado antes del corte | CRITICO | DOMAIN, TEST | ✓ | `TestRecuperacionCompletaTrasReinicio`, `TestRecuperacionReconciliaUnaUnidadMovingSinMovimiento` |
| INV-PERSIST-003 | Ningún dato durable existe únicamente en Redis | CRITICO | DOMAIN, TEST | ✓ | `TestNingunaClaveDelServidorQuedaSinCaducidad`, `TestUnAlmacenSinTTLNoSeConstruye` |
| INV-PERSIST-004 | El flush periódico nunca escribe una posición que contradiga un movimiento `ACTIVE` | ALTO | DOMAIN, TEST | ✓ | `TestUnaUnidadEnMarchaNoSeVuelca`, `TestConLaColaRealElMovimientoLlevaSuIdYCierraConSuPosicion` |
| INV-PERSIST-005 | Las migraciones son ordenadas, idempotentes en su aplicación e inmutables tras publicarse | ALTO | DB, DOMAIN, TEST | ✓ | `TestLasMigracionesSonCorrelativasYCompletas`, `TestElMigradorEsIdempotente`, `TestUnEsquemaDirtyAbortaElMigrador` |
| INV-PERSIST-006 | `players.event_log_seen_id` nunca pasa por encima de un evento que no estaba confirmado al servir la página que lo permitió, y nunca retrocede | ALTO | DB, BOUNDARY, TEST | ✓ | `TestUnaFilaQueSeConfirmaTardeNoQuedaEscondida`, `TestElTopeMarcableSoloCubreLoAsentado`, `TestLoVistoNoPasaDelTopeDeLaUltimaPagina` |
| INV-PERSIST-007 | `message_reads.read_up_to_id` nunca pasa por encima de un mensaje de esa conversación que no estaba confirmado y servido a la sesión que marcó, y nunca retrocede | ALTO | DB, BOUNDARY, TEST | ✓ | `Test_INV_PERSIST_007_LosIdDeUnaConversacionSeConfirmanEnOrden`, `TestUnMensajeSeVeDesdeLosDosLadosYLoLeidoSoloAvanza` (integration), `TestUnMensajeLlegaATodasLasSesionesDeLosDos` |

### SECURITY — [security.md](security.md)

| ID | Invariante | Sev | Aplicación | Cob. | Test |
|---|---|---|---|---|---|
| INV-SEC-001 | El estado provisto por el cliente jamás muta directamente el estado autoritativo | CRITICO | TYPE, BOUNDARY, TEST | ✓ | `TestElDecodificadorEsTanEstrictoComoElEsquema`, `TestPayloadConCamposExtraNoAportaEstado` |
| INV-SEC-002 | Toda conexión WebSocket está autenticada antes de aceptar cualquier comando | CRITICO | BOUNDARY, TEST | ✓ | `TestNoSeAceptanComandosSinAutenticar`, `TestSinHandshakeEnPlazoSeCierraCon4408` |
| INV-SEC-003 | Un ticket sólo puede canjearse una vez | CRITICO | BOUNDARY, TEST | ✓ | `TestTicketSoloSeConsumeUnaVez`, `TestFalloDelRegistroDeTicketsFallaCerrado` |
| INV-SEC-004 | Todo comando valida ownership antes de ejecutarse | CRITICO | DOMAIN, TEST | ✓ | `TestRechazosDeMovimiento` |
| INV-SEC-005 | Los mensajes que superan el límite de tamaño o de tasa se rechazan sin procesarse | ALTO | BOUNDARY, TEST | ✓ | `TestUnMensajeDemasiadoGrandeCierraCon1009`, `TestUnaRafagaPorEncimaDelBurstCierraCon4429` |
| INV-SEC-006 | Las credenciales de infraestructura nunca llegan al cliente ni al repositorio | CRITICO | BOUNDARY, TEST | ✓ | `TestLosSecretosNoSeImprimenPorNingunaVia`, `TestUnErrorDeInfraestructuraNoLlegaAlCliente`; `scripts/scan-secrets.mjs` (árbol, historia y bundle con canarios, en la CI) |
| INV-SEC-007 | Un `requestId` repetido nunca produce un segundo efecto | CRITICO | BOUNDARY, TEST | ✓ | `TestComandoDuplicadoSeIgnora`, `TestUnDuplicadoTrasReconectarRecibeLaRespuestaOriginal` |
| INV-SEC-008 | Un token sólo sirve a su audiencia: un ticket de juego no funda y un token de fundación no abre sesión | CRITICO | BOUNDARY, TEST | ✓ | `TestLasAudienciasSonDisjuntas`, `TestUnTicketDeJuegoNoFundaJugadores`, `TestUnTokenDeFundacionSirveUnaVezYSoloParaSuSub` |
| INV-SEC-009 | El registro de un jugador sólo cuenta sucesos en los que es parte (`player_id` o `counterpart_player_id`), y sus avisos en vivo también | ALTO | BOUNDARY, DOMAIN, TEST | ✓ | `TestUnTerceroNoVeLosSucesosDeOtros`, `TestElRegistroCuentaCadaLadoYNadaAUnTercero`, `TestElRegistroSeSirveAlJugadorDeLaSesion`, `TestSinOtroJugadorNoHayAviso`, `TestUnAvisoLlegaConLaVistaEnOtraParteDelMapa` |
| INV-SEC-010 | Una sesión sólo recibe mensajes de las conversaciones de su jugador, y todo mensaje lleva como remitente al jugador de la sesión que lo envió | CRITICO | BOUNDARY, DB, TEST | ✓ | `Test_INV_SEC_010_UnTerceroNoVeLaConversacionDeOtros` (integration), `TestUnMensajeLlegaATodasLasSesionesDeLosDos`, `TestLosComandosDeMensajesSonLosDelEsquema` |
| INV-SEC-011 | Ningún mensaje entre dos jugadores se confirma mientras uno tiene bloqueado al otro | ALTO | DB, BOUNDARY, TEST | ✓ | `Test_INV_SEC_011_NingunMensajeCruzaUnBloqueo`, `TestUnEnvioQueEsperaAlCandadoVeElBloqueo` (integration), `TestElBloqueoCortaLosMensajesEnLosDosSentidos` |
| INV-SEC-012 | Una sesión sólo recibe el canal del clan de su jugador, y sólo lo posterior a su entrada; todo mensaje del canal lleva como remitente al jugador de la sesión | CRITICO | BOUNDARY, DB, TEST | ✓ | `TestElCanalDeUnClan`, `TestUnaSalidaEsperaAlCandadoDelCanal` (integration), `TestUnClanPorLaRed` |

### TERRITORY — [territory.md](territory.md)

| ID | Invariante | Sev | Aplicación | Cob. | Test |
|---|---|---|---|---|---|
| INV-TERR-001 | El rectángulo de un territorio está ordenado y contenido en el mundo | ALTO | DB, DOMAIN, TEST | ✓ | `TestLasRestriccionesDeTerritoriosRechazanFilasInvalidas`, `TestUnTerritorioFueraDelMundoNoSePuedeConstruir`, `TestUnRectanguloDesordenadoNoSePuedeConstruir` |
| INV-TERR-002 | Dos territorios no comparten ningún tile | ALTO | DOMAIN, TEST | ✓ | `TestDosTerritoriosSolapadosResuelvenElIDMenorYSeReportan`, `TestLaRejillaCubreElMundoSinHuecosNiSolapes` |
| INV-TERR-003 | Un territorio tiene como máximo una fila de control, y toda fila referencia un territorio | ALTO | DB, TEST | ✓ | `TestLasRestriccionesDeTerritoriosRechazanFilasInvalidas`, `TestLaSiembraCreaUnaFilaDeControlPorTerritorio`, `TestUnControlDeTerritorioInexistenteNoEmiteNada` |
| INV-TERR-004 | `owner_type = 'NONE'` si y sólo si `owner_id IS NULL` | CRITICO | DB, DOMAIN, TEST | ✓ | `TestLasRestriccionesDeTerritoriosRechazanFilasInvalidas`, `TestUnDueñoExigeIdentificadorYFechaDeCaptura` |
| INV-TERR-005 | `owner_type = 'PLAYER'` implica que `owner_id` es un `players.id` existente | ALTO | DOMAIN, TEST | ✓ | `TestFundarReclamaElTerritorioDelCentroYRegistraElEvento`, `TestLosControlesSeReparan` |
| INV-TERR-006 | En MVP, `control_points = 0` en toda fila de control, y `contested` es «hay una reclamación activa» | MEDIO | TEST | ✓ | `TestLaSiembraCreaUnaFilaDeControlPorTerritorio`, `TestUnFinDeReclamacionEsIdempotente`, `TestContestedSeAlineaConLasReclamacionesActivas` |
| INV-TERR-007 | `owner_type <> 'NONE'` implica `captured_at IS NOT NULL` | MEDIO | DOMAIN, TEST | ✓ | `TestFundarReclamaElTerritorioDelCentroYRegistraElEvento`, `TestUnDueñoExigeIdentificadorYFechaDeCaptura`, `TestLosControlesSeReparan` |
| INV-TERR-008 | El índice `territoryOfTile` es función pura de `territories` | MEDIO | TEST | ✓ | `TestElIndiceEsFuncionPuraDeLosTerritorios` |
| INV-TERR-009 | Todo cambio de control emite `territory.update` a la huella de chunks | ALTO | BOUNDARY, TEST | ✓ | `TestUnCambioDeControlSeAplicaYSeEmiteUnaVezALaHuella`, `TestBroadcastChunksEntregaUnaSolaVezAQuienEstaSuscritoAVarios` |
| INV-TERR-010 | Un territorio tiene como mucho una reclamación activa | ALTO | DB, DOMAIN, TEST | ✓ | `TestRechazosDeLaReclamacion`, `TestUnaReclamacionLibreYSuCapturaSeEscribenUnaVez` |
| INV-TERR-011 | La capital de un jugador (el territorio con el centro de su ciudad) no cambia de dueño | ALTO | DB, DOMAIN, TEST | ✓ | `TestQueTerritorioSePuedeReclamar`, `TestRechazosDeLaReclamacion`, `TestUnaCapturaAjenaMueveLosDosLimitesYSeRegistra` |
| INV-TERR-012 | Un territorio de clan es de un clan vivo: ningún clan disuelto posee un territorio | ALTO | DB, DOMAIN, TEST | ✓ | `TestLaBaseNoDejaTerritoriosAClanesMuertos` (integration), `TestLosTerritoriosDeClanesMuertosSeLiberan`, `TestLaDisolucionDeUnClanConTerritorios`, `TestLaSalidaOptimistaAplicaLoQueLaBaseLibera`, `TestLoLiberadoNoPisaUnControlMasNuevo` |

### SAFE ZONES — [territory.md](territory.md)

| ID | Invariante | Sev | Aplicación | Cob. | Test |
|---|---|---|---|---|---|
| INV-SAFE-001 | Dos Safe Zones no comparten ningún tile | ALTO | DOMAIN, TEST | ✓ | `TestDosZonasSolapadasResuelvenElIDMenorYSeReportan` |
| INV-SAFE-002 | Ningún tile de una Safe Zone es intransitable | ALTO | DOMAIN, TEST | ✓ | `TestTodoTileDelIndiceEsTransitable`, `TestExcluirRetiraLosTilesYDiceDeQueZona` |
| INV-SAFE-003 | `HIDDEN` implica estar en una zona y sin movimiento `ACTIVE` | CRITICO | DOMAIN, TEST | ✓ | `TestUnaUnidadEnReposoDentroDeLaZonaSeOcultaTrasUnTick` y el barrido tras cada tick de `safezones_test.go` |
| INV-SAFE-004 | Ninguna unidad `HIDDEN` aparece en un delta dirigido a un tercero | CRITICO | BOUNDARY, TEST | ✓ | `TestUnaUnidadOcultaEsInvisibleParaTercerosYVisibleParaSuDueno`, `TestElSnapshotDeUnTerceroNoIncluyeUnidadesOcultas`, `TestUnaUnidadOcultaQueCruzaDeChunkSoloSeAnunciaASuDueno` |
| INV-SAFE-005 | El rectángulo de una Safe Zone está ordenado y contenido en el mundo | ALTO | DB, DOMAIN, TEST | ✓ | `TestLosCheckDeSafeZonesRechazanTipoYLimitesInvalidos`, `TestZonasInvalidasSeRechazanSinArrastrarALasDemas` |
| INV-SAFE-006 | Ninguna Safe Zone se solapa con la zona urbana de una ciudad | MEDIO | TEST | ✓ | `TestUnaZonaCargadaSobreUnaCiudadExcluyeSuMuralla`, `TestUnaZonaSobreUnaCiudadSeRecortaYSeInforma` |
| INV-SAFE-007 | El índice `safeZoneOfTile` es función pura de `(safe_zones, terreno)` | MEDIO | TEST | ✓ | `TestElIndiceEsDeterminista` |

### GARRISON — [diplomacy.md](diplomacy.md)

| ID | Invariante | Sev | Aplicación | Cob. | Test |
|---|---|---|---|---|---|
| INV-GARR-001 | Una unidad tiene como máximo una guarnición abierta (`unit_id` es `PRIMARY KEY`) | CRITICO | DB, DOMAIN, TEST | ✓ | `TestUnaUnidadNoPuedeTenerDosGuarnicionesAbiertas`, `TestUnaEntradaRepetidaEsIdempotenteYNoDuplicaElEvento` |
| INV-GARR-002 | `status = 'GARRISONED'` si y sólo si existe fila en `garrisons` | CRITICO | DOMAIN, TEST | ✓ | `TestGuarnecerConTratadoActivoDejaLaUnidadGarrisonedYPersistida`, `TestMientrasEntraLaUnidadNoAceptaOrdenesNiSeVuelca`, `TestLaGuarnicionSeDerivaDeSuTabla` |
| INV-GARR-003 | ~~`units.city_id` es igual a `garrisons.city_id` cuando hay guarnición~~ | ALTO | — | DEROGADO | Derogado el 2026-10-20 por [ADR-017](../decisions/ADR-017-garrison-commands.md); lo sustituye INV-GARR-009 |
| INV-GARR-004 | Guarnecer en ciudad ajena exige un `treaty` `ACTIVE` con `allows_garrison` en la entrada | CRITICO | DOMAIN, TEST | ✓ | `TestEnCiudadAjenaSinTratadoSeRechaza`, `TestUnTratadoRotoDejaDeHabilitarGuarnicionesNuevas`, `TestGuarnecerEnUnaCiudadAjenaSinTratadoLlegaComoTreatyRequired` |
| INV-GARR-005 | Ninguna unidad `GARRISONED` figura en la capa de ocupación | ALTO | DOMAIN, TEST | ✓ | `TestGuarnecerEnLaCiudadPropiaEnDosFases`, `TestLaMurallaNuevaNoTocaUnidadesGuarnecidas` |
| INV-GARR-006 | Ninguna unidad `GARRISONED` aparece en un delta dirigido a un tercero | CRITICO | BOUNDARY, DOMAIN, TEST | ✓ | `TestUnaUnidadGuarnecidaSoloLaVeSuDuenoEnElSnapshot`, `TestLaGuarnicionPorLaRedSoloLaVeSuDueno` |
| INV-GARR-007 | El ownership no cambia al entrar ni al salir de la guarnición | ALTO | DOMAIN, TEST | ✓ | `TestGuarnecerYSalirNoCambianLaCiudadDeOrigenNiElDueno`, `TestNingunaEscrituraCambiaElDuenoNiElTipoYTodasMantienenElChunk` |
| INV-GARR-008 | Al terminar una alianza, nadie queda guarnecido en la ciudad del otro | ALTO | DOMAIN, TEST | ✓ | `TestGoldenAlianzaPropuestaAceptacionRupturaYExpulsion` |
| INV-GARR-009 | Entrar y salir de la guarnición no cambian `units.city_id`: la población se queda en la ciudad de origen | ALTO | DOMAIN, TEST | ✓ | `TestGuarnecerYSalirNoCambianLaCiudadDeOrigenNiElDueno`, `TestGuarnecerEnLaCiudadPropiaEnDosFases` |
| INV-DIPLO-001 | Una oferta sólo la acepta o la rechaza el jugador que no la propuso | CRITICO | DOMAIN, TEST | ✓ | `TestSoloRespondeQuienNoPropusoYSoloRetiraQuienPropuso`, `TestRechazosDeLaDiplomacia` |
| INV-DIPLO-002 | Entre dos jugadores, como mucho un tratado vigente y una oferta pendiente | ALTO | DB, DOMAIN, TEST | ✓ | `Test_INV_DIPLO_002_UnVigenteYUnaOfertaComoMuchoPorPar` (integration), `TestRechazosDeLaDiplomacia`, `TestUnaAlianzaSustituyeAlPactoVigente`, `TestLaEscaleraDeTratados` |
| INV-DIPLO-003 | Entre la Orden y el Caos nunca nace un pacto ni una alianza, y el que quede vigente está en preaviso | ALTO | DOMAIN, TEST | ✓ | `TestLaTablaDeLosBandos`, `TestUnaPazEntreBandosContrariosNoSeAcepta`, `TestAlEntrarSeRompenLosPactosConElBandoContrario`, `TestUnFalloEnElVencimientoNoDejaNadaAMedias` |
| INV-DIPLO-004 | Entre dos clanes en guerra no nace un pacto ni una alianza entre sus miembros, y el que quede vigente está en preaviso | ALTO | DOMAIN, TEST | ✓ | `TestGoldenGuerraDeClanes`, `TestElCompromisoAlcanzaATodos` |

### ECONOMY — [economy.md](economy.md)

| ID | Invariante | Sev | Aplicación | Cob. | Test |
|---|---|---|---|---|---|
| INV-ECON-001 | El stock de una ciudad nunca es negativo | CRITICO | DB, DOMAIN, TEST | ✓ | `Test_INV_ECON_001_UnDebitoMayorQueElStockNoSeEscribe`, `TestUnDebitoNuncaDejaElStockNegativo` |
| INV-ECON-002 | Todo débito ocurre en la misma transacción que su efecto | CRITICO | DB, DOMAIN, TEST | ✓ | `Test_INV_ECON_002_UnFalloAlInsertarElEdificioNoGastaMadera`, `TestUnEncargoDeCasaEsIdempotentePorRequestID`, `TestUnEncargoRechazadoDevuelveLaMadera`, `Test_INV_ECON_002_UnAvanceSinPiedraNoGastaMadera`, `TestUnAvanceRechazadoDevuelveLosDosRecursos` |
| INV-ECON-003 | Una unidad tiene como mucho una tarea, y está `WORKING` si y sólo si su tarea está en `WORKING` | ALTO | DB, DOMAIN, TEST | ✓ | `TestUnaTransicionDeTareaEscribeTramoUnidadYTarea`, `TestLasTareasIncoherentesSeReparanHaciaElLadoSinTarea` |
| INV-ECON-004 | `population_limit` es el de la era más cinco por casa completa y cinco por territorio conquistado | ALTO | DOMAIN, TEST | ✓ | `TestElLimiteDePoblacionCuentaLasCasasCompletas`, `TestElLimiteDePoblacionCuentaLosTerritoriosConquistados`, `TestElLimiteDePoblacionNoCuentaLosTerritoriosDeClan`, `TestCompletarUnaCasaSumaSuBonoUnaVez`, `TestUnaCapturaAjenaMueveLosDosLimitesYSeRegistra` |
| INV-ECON-005 | Lo que estaba a medias termina, tras un reinicio, en el mismo instante absoluto | ALTO | DOMAIN, TEST | ✓ | `TestReinicioConLaLlegadaAlBosqueVencidaEnLaCaida`, `TestReinicioDuranteUnaConstruccion` y el resto de `economy_recovery_test.go`, `TestReinicioConUnAvanceAMedias` |
| INV-ECON-006 | Ningún viaje nuevo empieza con el dueño ausente | ALTO | DOMAIN, TEST | ✓ | `TestConElDuenoAusenteElViajeTerminaYNoEmpiezaOtro`, `TestUnaCiudadOnlineSinSesionNoEmpiezaViajesNuevos` |
| INV-ECON-007 | El recurso de un tile está entre 0 y su capacidad, y sólo existe para el terreno que lo da | ALTO | DB, DOMAIN, TEST | ✓ | `Test_INV_ECON_007_ElCheckRechazaMaderaFueraDeRango`, `TestLaCapaDelArranqueDescartaLoQueNoVale`, `Test_INV_ECON_007_ElCheckRechazaPiedraFueraDeRango`, `TestLaCapaDePiedraDelArranqueDescartaLoQueNoVale` |
| INV-ECON-008 | Una carga nunca crea recurso | ALTO | DB, DOMAIN, TEST | ✓ | `TestUnaCargaQueFallaNoDejaNadaAMedias`, `TestLaCargaDescuentaElBosqueUnaSolaVezAunqueSeReintente`, golden «tala», `TestLaCargaDePiedraDescuentaLaColinaUnaSolaVez`, golden «cantera» |
| INV-ECON-009 | Un bien sólo nace en el taller de la civilización que lo produce | ALTO | DB, DOMAIN, TEST | ✓ | `TestUnRomanoElaboraVino`, `TestUnNordicoElaboraPieles`, `TestLaEntregaAcreditaElBienUnaSolaVez`, `TestLosCheckDeLosBienes` |
| INV-ECON-010 | Una ciudad tiene como mucho un taller en pie y una elaboración en curso | ALTO | DB, DOMAIN, TEST | ✓ | `Test_INV_ECON_010_UnTallerEnPiePorCiudad`, `TestLaElaboracionSeEncargaEnUnaTransaccion`, `TestElTallerPideBronceCuestaDosRecursosYEsUnico` |
| INV-ECON-011 | Ningún avance de era (Hierro, Castillos) cobra el bien de la civilización de la ciudad | ALTO | DOMAIN, TEST | ✓ | `TestResolveTomaBienesAjenosEnOrdenYNuncaElPropio`, `TestElAvanceAHierroCobraBienesAjenosYNuncaElPropio` |
| INV-ECON-012 | Una ciudad tiene como mucho un castillo en pie, y sólo si está en la Edad de los Castillos | ALTO | DB, DOMAIN, TEST | ✓ | `Test_INV_ECON_012_UnCastilloEnPiePorCiudad`, `TestElCastilloPideCastillosYEsUnico`, `TestElCastilloPideCastillosCuestaDosRecursosYEsUnico` |

### COMBAT — [combat.md](combat.md)

| ID | Invariante | Sev | Aplicación | Cob. | Test |
|---|---|---|---|---|---|
| INV-COMBAT-001 | Una unidad está `DEAD` si y sólo si su `hp` es 0 | ALTO | DB, DOMAIN, TEST | ✓ | `Test_INV_COMBAT_001_LaConstraintRechazaUnaMuertaConVida`, `TestLaMuerteSeEscribeEnUnaTransaccionIdempotente`, `TestElGuerreroPersigueYMataAlAldeano` |
| INV-COMBAT-002 | Ningún golpe cae donde la protección, el refugio o el ocultamiento lo prohíben | CRITICO | DOMAIN, TEST | ✓ | `TestNingunGolpeCaeSobreUnaUnidadEnSafeZone`, `TestRechazosDelAtaque`, `TestLaProteccionAMitadDePersecucionTerminaElEnfrentamiento`, `TestRechazosDelAsedio`, `TestLaProteccionDelDuenoNoCubreSuCaravana` |
| INV-COMBAT-003 | Un combate o un saqueo nunca crea madera | ALTO | DOMAIN, TEST | ✓ | `TestElBotinPasaAlAsesinoYSeDeposita`, `TestElVolcadoEscribeVidaYBotinYNoResucita`, `TestElSaqueoGoldenCuatroGolpesYDeposito`, `TestLaCargaPendienteNoSeVuelcaNiSeHereda`, `TestUnGolpeDeSaqueoQueFallaNoDejaNadaAMedias` |
| INV-COMBAT-004 | Ningún saqueo deja el almacén de una ciudad por debajo del suelo | ALTO | DOMAIN, TEST | ✓ | `TestElSaqueoRespetaElSuelo`, `TestDosSaqueadoresSeRepartenLoQueQuedaPorEncimaDelSuelo` |
| INV-COMBAT-005 | Ningún golpe de saqueo o de asedio cae con el dueño del atacante ausente | ALTO | DOMAIN, TEST | ✓ | `TestElSaqueoTerminaConElDuenoAusente`, `TestElAsedioTerminaConElDuenoAusente` |
| INV-COMBAT-006 | Ningún golpe, robo, derribo ni avance de estandarte se aplica entre dos jugadores de la Orden | CRITICO | DOMAIN, TEST | ✓ | `TestLaTablaDeLosBandos`, `TestDosDeLaOrdenDejanDePelearAlEntrarElSegundo`, `TestLaOrdenNoSaqueaNiConquistaALosSuyos`, `TestUnirseALaOrdenPorLaRed` |
| INV-COMBAT-007 | Un castillo sólo golpea a quien, a su alcance, ataca algo de su dueño, y nunca en paz | CRITICO | DOMAIN, TEST | ✓ | `TestElCastilloSoloGolpeaAQuienAtacaASuDueno`, `TestElCastilloGoldenMataAlGuerreroQueAsedia`, `TestElCastilloDisparaPorLaRed` |
| INV-COMBAT-008 | Con la muralla en pie, sólo el ariete daña la ciudad, y sólo a la muralla | CRITICO | DOMAIN, TEST | ✓ | `TestQuienDanaQue`, `TestGoldenTresArietesAbrenLaMuralla`, `TestLaMurallaQueSeCompletaAMitadDetieneElDerribo`, `TestElArieteAbreLaMurallaPorLaRed` |
| INV-COMBAT-009 | Un ariete nunca hiere a una unidad ni roba | ALTO | DOMAIN, TEST | ✓ | `TestElArieteSoloGolpeaEdificios`, `TestElArieteSoloDerriba`, `TestElCatalogoDeUnidadesEsElDePresentacion` |
| INV-COMBAT-010 | Una ciudad sólo cae por un asalto válido hasta el final | CRITICO | DOMAIN, TEST | ✓ | `TestLoQueRompeUnAsalto`, `TestUnAsaltoQueAguantaElPlazoHaceCaerLaCiudad`, `TestUnAsaltoSobreviveAUnReinicio` |

### TRADE — [trade.md](trade.md)

| ID | Invariante | Sev | Aplicación | Cob. | Test |
|---|---|---|---|---|---|
| INV-TRADE-001 | Un trato nunca crea ni destruye recursos | CRITICO | DB, DOMAIN, TEST | ✓ | `Test_INV_TRADE_001_UnTratoConFalloEnUnDeltaNoMueveNada`, `TestUnTratoDebitaLosDosAlmacenesYCreaSusCaravanasUnaVez`, `TestGoldenComercioOfertaAceptacionYLosDosAlmacenes`, `TestGoldenCaravanasDelTratoALaLlegada`, `TestElEjemploDeLaSpec`, `TestGoldenMercadoPublicarComprarLlegarYCaducar` |
| INV-TRADE-002 | Toda oferta aceptada se aceptó con un tratado vigente entre los dos | ALTO | DOMAIN, TEST | ✓ | `TestAceptarSinTratadoSeRechaza`, `TestElFinDelPreavisoCierraLasOfertas`, `TestQueTratadoDejaComerciar` |
| INV-TRADE-003 | Entre dos jugadores, como mucho una oferta pendiente | ALTO | DB, DOMAIN, TEST | ✓ | `Test_INV_TRADE_003_UnaOfertaPendientePorPar` (integration), `TestRechazosDelComercio` |
| INV-TRADE-004 | Una oferta sólo la acepta o la rechaza su destinatario, y sólo la retira quien la hizo | CRITICO | DOMAIN, TEST | ✓ | `TestSoloRespondeElDestinatarioYSoloRetiraQuienOfrece`, `TestRechazosDelComercio` |
| INV-TRADE-005 | La carga de una caravana no cambia en el camino | CRITICO | DB, DOMAIN, TEST | ✓ | `TestUnaCapturaCambiaElDuenoYNoLaCarga`, `TestLasCaravanasQueNoCuadranSeSenalanAlArrancar` (integration), `TestUnTerceroCapturaLaCaravanaYSeLaLleva` |
| INV-TRADE-006 | Una caravana se entrega como mucho una vez | CRITICO | DB, DOMAIN, TEST | ✓ | `Test_INV_TRADE_006_UnaCaravanaSeEntregaUnaSolaVez`, `TestUnaEntregaAdelantadaNoEscribeNada` (integration), `TestUnaEntregaDescartadaSeReintentaConVersionNueva`, `TestTrasUnReinicioLasCaravanasLleganASuHora` |
| INV-TRADE-007 | Toda caravana nace de un trato aceptado, dos por trato | ALTO | DB, DOMAIN, TEST | ✓ | `TestUnTratoDebitaLosDosAlmacenesYCreaSusCaravanasUnaVez`, `TestLasRestriccionesDeLasCaravanas`, `TestLasCaravanasQueNoCuadranSeSenalanAlArrancar` (integration), `TestGoldenCaravanasDelTratoALaLlegada`, `TestUnaCompraDescuentaLosLotesYCreaSusCaravanasUnaVez` (integration) |
| INV-TRADE-008 | La custodia de una oferta del mercado cuadra | CRITICO | DB, DOMAIN, TEST | ✓ | `TestGoldenMercadoPublicarComprarLlegarYCaducar`, `TestUnCierreDescartadoSeReintentaConVersionNueva`, `Test_INV_TRADE_008_UnaCompraConElDeltaSuperadoNoMueveNada`, `TestCerrarUnaOfertaDevuelveUnaVez` (integration) |
| INV-TRADE-009 | Ninguna oferta del mercado vende más lotes de los que publicó | CRITICO | DB, DOMAIN, TEST | ✓ | `TestDosComprasEnElMismoTick`, `TestUnaCompraDescuentaLosLotesYCreaSusCaravanasUnaVez` (integration) |
| INV-TRADE-010 | Nadie se compra a sí mismo en el mercado | ALTO | DB, DOMAIN, TEST | ✓ | `TestQuienCompraYCuantosLotes`, `TestRechazosDelMercado`, `TestLasRestriccionesDelMercado` (integration) |

### CLAN — [clans.md](clans.md)

| ID | Invariante | Sev | Aplicación | Cob. | Test |
|---|---|---|---|---|---|
| INV-CLAN-001 | Un jugador está en un clan como mucho, y todo clan vivo tiene un único líder que es miembro | ALTO | DB, DOMAIN, TEST | ✓ | `TestUnaEstanciaAbiertaPorJugador`, `TestLaPertenenciaAUnClanEnLaBase` (integration), `TestElLiderazgoYLaDisolucion`, `TestAlSalirElLiderHeredaElOficialMasAntiguo`, `TestElBarridoDeLaAusenciaUnaVezPorMinuto`, `TestElCambioDeLiderEnLaBase` (integration) |
| INV-CLAN-002 | Ningún clan junta a la Orden y al Caos, contando las entradas pendientes | ALTO | DB, DOMAIN, TEST | ✓ | `TestLosTriggersNoJuntanALaOrdenYAlCaos` (integration), `TestUnClanNoJuntaALaOrdenYAlCaos` |
| INV-CLAN-003 | Ningún golpe, robo, derribo ni avance de estandarte se aplica entre compañeros de clan, ni durante la paz residual | CRITICO | DOMAIN, TEST | ✓ | `TestDosDelMismoClanDejanDePelear`, `TestLaPazResidualTrasSalir`, `TestLosClanesVuelvenAlArrancar`, `TestUnClanPorLaRed` |
| INV-CLAN-004 | Una reclamación para un clan sólo se completa mientras quien la sostiene es miembro de ese clan | ALTO | DB, DOMAIN, TEST | ✓ | `TestQueRompeUnaReclamacionConUnClan`, `TestUnaReclamacionParaElClanTrasUnReinicio`, `TestLaCapturaParaUnClanExigeSerDeEl` (integration) |
| INV-CLAN-005 | Sólo el rango que lo permite cambia la pertenencia ajena, los rangos o el liderazgo de un clan | ALTO | DB, DOMAIN, TEST | ✓ | `TestLosPermisosPorRango`, `TestLoQueLaBaseNoEscribeSeDeshace`, `TestElRangoSeCompruebaEnLaBase` (integration), `TestElCambioDeLiderEnLaBase` (integration), `TestElRangoDeUnaEstanciaSoloEsMiembroUOficial` (integration) |
| INV-CLAN-006 | Una alianza entre clanes es única por par, respeta el tope de cada clan y nunca nace entre la Orden y el Caos | ALTO | DB, DOMAIN, TEST | ✓ | `TestLasOrdenesDeUnaAlianza`, `TestLasAlianzasTrasUnReinicio`, `TestLaAlianzaEnLaBase` (integration), `TestLasRestriccionesDeLasAlianzas` (integration) |
| INV-CLAN-007 | Ningún golpe, robo, derribo, avance de estandarte ni reclamación se aplica entre miembros de dos clanes aliados, ni durante el preaviso ni durante la paz residual | CRITICO | DOMAIN, TEST | ✓ | `TestGoldenAlianzaDeClanes`, `TestLaPazResidualConLosAliados`, `TestUnaReclamacionContraUnAliadoSeRechaza`, `TestUnaAlianzaDeClanesPorLaRed` |
| INV-CLAN-008 | Una guerra entre clanes es única por par, nunca convive con una alianza entre ellos y respeta el tope de declaradas | ALTO | DB, DOMAIN, TEST | ✓ | `TestLasOrdenesDeUnaGuerra`, `TestLaGuerraEnLaBase` (integration), `TestLasRestriccionesDeLasGuerras` (integration) |
| INV-CLAN-009 | Cada punto del marcador de una guerra lo lleva un evento de un hecho entre sus dos lados, y al arrancar el marcador es la suma de esos eventos | ALTO | DOMAIN, TEST | ✓ | `TestGoldenGuerraDeClanes`, `TestQuePuntuaEnUnaGuerra`, `TestUnaConquistaEnGuerraPuntuaAlConfirmarse`, `TestUnaCaravanaQueMataUnCastilloNoPuntua`, `TestElMarcadorEsLaSumaDeLosEventos`, `TestLaCapturaEscribeLaGuerraEnUnaFila`, `TestLaCapturaDeUnClanEscribeLaGuerraEnUnaSolaFila`, `TestElDerriboEscribeLaGuerraEnSuPayload` (integration) |

### TECH — [technology.md](technology.md)

| ID | Invariante | Sev | Aplicación | Cob. | Test |
|---|---|---|---|---|---|
| INV-TECH-001 | Una ciudad investiga como mucho una tecnología, nunca durante un avance de era, y sólo una a su alcance | ALTO | DB, DOMAIN, TEST | ✓ | `TestLosRechazosDeInvestigar`, `TestLaInvestigacionYElAvanceNoConviven`, `TestLaOrdenDeInvestigar`, `TestLaCargaDescartaLasInvestigacionesMalFormadas`, `TestLaInvestigacionEnLaBase` (integration), `TestLosTriggersDeLaInvestigacion` (integration) |
| INV-TECH-002 | Todo efecto de una tecnología es un dato del catálogo que se compone con la civilización en un único punto | ALTO | DOMAIN, TEST | ✓ | `TestLaComposicionDeLosEfectos`, `TestLaValidacionDelCatalogo`, `TestGoldenInvestigacion`, los ocho de cada punto de consumo, `TestLasInvestigacionesTrasUnReinicio`, `TestElCatalogoDeTecnologiasEnLaBase` (integration) |

### Distribución

Por severidad:

| Severidad | Cantidad |
|---|---|
| CRITICO | 61 |
| ALTO | 92 |
| MEDIO | 12 |
| **Total** | **165** |

La distribución cuenta los vigentes: los dos `DEROGADO` no tienen severidad que aplicar.

Por familia:

| Familia | Rango asignado | Nº | Archivo |
|---|---|---|---|
| `INV-WORLD` | 001–006 | 6 | [world.md](world.md) |
| `INV-PLAYER` | 001–013 | 13 | [player.md](player.md) |
| `INV-CITY` | 001–027 | 27 | [city.md](city.md) |
| `INV-UNIT` | 001–013 | 13 | [units.md](units.md) |
| `INV-MOVE` | 001–014 | 14 | [movement.md](movement.md) |
| `INV-PERSIST` | 001–007 | 7 | [persistence.md](persistence.md) |
| `INV-SEC` | 001–012 | 12 | [security.md](security.md) |
| `INV-TERR` | 001–012 | 12 | [territory.md](territory.md) |
| `INV-SAFE` | 001–007 | 7 | [territory.md](territory.md) |
| `INV-GARR` | 001–009 | 9 | [diplomacy.md](diplomacy.md) |
| `INV-DIPLO` | 001–004 | 4 | [diplomacy.md](diplomacy.md) |
| `INV-ECON` | 001–012 | 12 | [economy.md](economy.md) |
| `INV-COMBAT` | 001–010 | 10 | [combat.md](combat.md) |
| `INV-TRADE` | 001–010 | 10 | [trade.md](trade.md) |
| `INV-CLAN` | 001–009 | 9 | [clans.md](clans.md) |
| `INV-TECH` | 001–002 | 2 | [technology.md](technology.md) |

Los rangos son **contiguos y sin huecos**: el siguiente ID libre de cada familia es el máximo más uno. Hay dos números quemados, `INV-GARR-003`, derogado por [ADR-017](../decisions/ADR-017-garrison-commands.md), e `INV-CITY-009`, derogado por [ADR-023](../decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md): conservan su fila y su ficha con la marca `DEROGADO`, y no se reutilizan. `INV-GARR-008` estuvo reservado hasta el 2026-11-03 y desde entonces es vigente, con fila y ficha.

### Estado de cobertura

| Marca | Nº | Lectura |
|---|---|---|
| ✓ Cubierto | 165 | Tienen al menos un test que existe y pasa hoy |
| ~ Parcial | 0 | Hay test real para parte del enunciado |
| ○ Sin cobertura | 0 | Test inexistente, o fila sin reconciliar con la suite |
| `DEROGADO` | 2 | Ya no aplica; la fila se conserva para que el número no se reutilice |
| **Total** | **167** | |

> **167 filas y 167 fichas.** Hasta el 2026-11-03, [`INV-GARR-008`](diplomacy.md) tenía ficha pero no fila: era un
> ID reservado para la gracia de expulsión, que no tenía dónde vivir en el esquema. [SPEC-DIPLOMACY](../specs/diplomacy.md)
> Q6 le dio un enunciado verificable sin columna nueva y pasó a vigente.

`INV-CITY-027` se registró el 2026-12-24 con [SPEC-CITY-SCALE](../specs/city-scale.md) y [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md), antes de escribir su código, y pasó a ✓ con su implementación el mismo día, verificado por mutación (el encargo fuera de un ancla, los huecos que se pisan y el índice único de la base).

`INV-CITY-026` se registró el 2026-11-28 con [SPEC-ASSAULT-BALANCE](../specs/assault-balance.md) y [ADR-053](../decisions/ADR-053-wall-does-not-break-assault.md), antes de escribir su código, y pasó a ✓ con su implementación el mismo día, verificado por mutación (la muralla de vuelta en `assaultBroken`).

`INV-CITY-025` se registró el 2026-11-26 con [SPEC-CITY-NAMES](../specs/city-names.md), antes de escribir su código, y pasó a ✓ con su implementación el mismo día, verificado por mutación (la función de dominio y la lectura de nombres de la fundación y de la toma).

`INV-CITY-024` se registró el 2026-11-25 con [SPEC-CITY-TAKEN](../specs/city-taken.md) y [ADR-052](../decisions/ADR-052-city-taken.md) y pasó a ✓ con su implementación el mismo día, verificado por mutación (la transacción, el índice y la RAM).

`INV-CITY-022` e `INV-CITY-023` se registraron el 2026-11-24 con [SPEC-MULTI-CITY](../specs/multi-city.md) y [ADR-051](../decisions/ADR-051-multi-city-capital.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día, verificados por mutación (el índice por hueco, el tope del tick, la caída que mira si queda otra y la RAM que la aplica).

`INV-CITY-020`, `INV-CITY-021` e `INV-COMBAT-010` se registraron el 2026-11-23 con SPEC-CITY-FALL y [ADR-050](../decisions/ADR-050-city-fall.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día, verificados por mutación (seis de código, los dos índices con `DROP INDEX` y el trigger con `DISABLE TRIGGER` en la base de tests); el mismo día se precisaron `INV-CITY-001` (una ciudad caída conserva su único dueño), `INV-PLAYER-003` (la refundación no es un alta) e `INV-TERR-011` (la capital es la de la ciudad en pie), que siguen en ✓. Ninguna fila queda sin cobertura ni parcial.

`INV-CITY-019` se registró el 2026-11-22 con [SPEC-TRADE-REACH](../specs/trade-reach.md), sin ADR, antes de escribir su código, como manda §8, y pasó a ✓ con su implementación ese mismo día, verificado por mutación (cuatro mutaciones de código). Ninguna fila queda sin cobertura ni parcial.

`INV-COMBAT-008` e `INV-COMBAT-009` se registraron el 2026-11-19 con SPEC-SIEGE-ENGINES y [ADR-048](../decisions/ADR-048-siege-engines-and-wall.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día, verificados por mutación (cinco mutaciones de código). Ninguna fila queda sin cobertura ni parcial.

`INV-TRADE-008`, `INV-TRADE-009` e `INV-TRADE-010` se registraron el 2026-11-18 con SPEC-MARKETS y [ADR-047](../decisions/ADR-047-markets.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día, verificados por mutación (seis mutaciones de código y el trigger, con `DISABLE TRIGGER` en la base de tests); el mismo día se precisaron `INV-TRADE-001` (la comisión del mercado es, con la caravana capturada sin ruta, lo único que el comercio destruye) e `INV-TRADE-007` (una caravana nace de un trato o de una compra en el mercado), que volvieron a ✓ con sus tests. Ninguna fila queda sin cobertura ni parcial.

`INV-TECH-001` e `INV-TECH-002` se registraron el 2026-11-18 con SPEC-TECHNOLOGIES y [ADR-046](../decisions/ADR-046-technologies.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día, verificados por mutación (los triggers, con `DISABLE TRIGGER` en la base de tests); con ellos llegó la familia `INV-TECH` y su archivo, [technology.md](technology.md). Ninguna fila queda sin cobertura ni parcial.

`INV-CLAN-008`, `INV-CLAN-009` e `INV-DIPLO-004` se registraron el 2026-11-17 con SPEC-CLAN-WARS y [ADR-045](../decisions/ADR-045-clan-wars.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día, verificados por mutación (el trigger, con `DISABLE TRIGGER` en la base de tests). Ninguna fila queda sin cobertura ni parcial.

`INV-ECON-012` e `INV-COMBAT-007` se registraron el 2026-11-17 con SPEC-CASTLE-AGE y [ADR-044](../decisions/ADR-044-castle-shooting.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día, verificados por mutación (el índice, con `DROP INDEX` en la base de tests); el mismo día se precisó `INV-ECON-011` (ningún avance de era, tampoco el de Castillos, cobra el bien propio), que volvió a ✓ con sus tests. Ninguna fila queda sin cobertura ni parcial.

`INV-UNIT-012` e `INV-UNIT-013` se registraron el 2026-11-17 con SPEC-CIVILIZATION-UNITS y [ADR-043](../decisions/ADR-043-civilization-units.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día, verificados por mutación (el trigger, con `DISABLE TRIGGER` en la base de tests). Ninguna fila queda sin cobertura ni parcial.

`INV-CLAN-006` e `INV-CLAN-007` se registraron el 2026-11-16 con SPEC-CLAN-ALLIANCES y [ADR-042](../decisions/ADR-042-clan-alliances.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día. Ninguna fila queda sin cobertura ni parcial.

`INV-CLAN-005` se registró el 2026-11-16 con SPEC-CLAN-GOVERNANCE, sin ADR nuevo, antes de escribir su código, como manda §8, y pasó a ✓ con su implementación ese mismo día; el mismo día se precisó `INV-CLAN-001` (el líder cambia también por traspaso y por ausencia). Ninguna fila queda sin cobertura ni parcial.

`INV-TERR-012` e `INV-CLAN-004` se registraron el 2026-11-16 con SPEC-CLAN-TERRITORIES y [ADR-041](../decisions/ADR-041-clan-territories.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día. Ninguna fila queda sin cobertura ni parcial.

`INV-CLAN-001`, `INV-CLAN-002`, `INV-CLAN-003` e `INV-SEC-012` se registraron el 2026-11-15 con SPEC-CLANS y [ADR-040](../decisions/ADR-040-clans-membership-and-peace.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día; con ellos llegó la familia `INV-CLAN` y su archivo, [clans.md](clans.md). Ninguna fila queda sin cobertura ni parcial.

`INV-PLAYER-013`, `INV-COMBAT-006` e `INV-DIPLO-003` se registraron el 2026-11-15 con SPEC-FACTIONS y [ADR-039](../decisions/ADR-039-faction-peace-and-affinity.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día; el mismo día se precisó `INV-PLAYER-002` (la facción puede cambiar una vez, de `NEUTRAL` a un bando, y la carga exige una del catálogo), que volvió a ✓ con sus tests. Ninguna fila queda sin cobertura ni parcial.

`INV-SEC-010`, `INV-SEC-011` e `INV-PERSIST-007` se registraron el 2026-11-14 con SPEC-MESSAGES y [ADR-038](../decisions/ADR-038-player-messages-session-subsystem.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación el mismo día. Ninguna fila queda sin cobertura ni parcial.

`INV-TRADE-005`, `INV-TRADE-006` e `INV-TRADE-007` se registraron el 2026-11-13 con SPEC-CARAVANS y [ADR-037](../decisions/ADR-037-caravans-as-units.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día; el mismo día se precisaron `INV-TRADE-001` (lo que sale de un almacén entra en una caravana, y sólo la pérdida de una caravana capturada destruye recursos), `INV-COMBAT-002` (la protección del dueño no cubre a una caravana) e `INV-CITY-017` (las caravanas no cuentan en la población), y volvieron a ✓ con sus tests. Ninguna fila queda sin cobertura ni parcial. `INV-ECON-009`, `INV-ECON-010` e `INV-ECON-011` se registraron el 2026-11-06 con SPEC-CIVILIZATION-GOODS y [ADR-036](../decisions/ADR-036-civilization-goods.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación el 2026-11-10. Ninguna fila queda sin cobertura ni parcial. `INV-PLAYER-011` e `INV-PLAYER-012` se registraron el 2026-11-05 con SPEC-CIVILIZATION y [ADR-035](../decisions/ADR-035-civilization-traits.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día; el mismo día `INV-PLAYER-002` (la civilización la elige el jugador, también en el reintento de la fundación) se precisó y volvió a ✓ con sus tests. `INV-TERR-010` e `INV-TERR-011` se registraron el 2026-11-04 con SPEC-TERRITORY-CONQUEST y [ADR-034](../decisions/ADR-034-territory-claims.md), antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día; el mismo día `INV-TERR-006` (`contested` sigue a las reclamaciones) e `INV-ECON-004` (el bono de los territorios conquistados) se precisaron y volvieron a ✓ con sus tests. `INV-SEC-009` amplió su enunciado el 2026-11-04 a los avisos en vivo, con SPEC-LIVE-NOTICES y [ADR-033](../decisions/ADR-033-live-notices-ephemeral.md), antes de escribir su código, como manda §8, y volvió a ✓ con su implementación ese mismo día. La familia `INV-TRADE` se registró el 2026-11-04 con SPEC-TRADE y [ADR-032](../decisions/ADR-032-trade-offers-and-two-key-jobs.md), antes de escribir su código, como manda §8, y pasó a ✓ con su implementación ese mismo día. El mismo día se precisaron `INV-DIPLO-002` (la escalera de tratados) e `INV-ECON-002` (el trato como débito con su efecto en otra ciudad). `INV-CITY-018` se registró el 2026-11-04 con SPEC-ECON-STONE y [ADR-030](../decisions/ADR-030-stone-layer-and-era-advance.md), antes de escribir su código, como manda §8, y pasó a ✓ con su implementación ese mismo día; ese día también se amplió el enunciado de `INV-ECON-002`, `INV-ECON-005`, `INV-ECON-007` e `INV-ECON-008` a la piedra y al avance de era, y la distribución por severidad, que se había quedado en 109 vigentes, se recontó. `INV-CITY-002` se reescribió el 2026-11-04 con [ADR-029](../decisions/ADR-029-population-over-limit-and-house-destruction.md) y SPEC-COMBAT-SIEGE, antes de escribir su código, como manda §8, y volvió a ✓ con su implementación ese mismo día. `INV-SEC-009` e `INV-PERSIST-006` se registraron el 2026-11-03 con SPEC-EVENT-LOG, antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día. `INV-GARR-008`, `INV-DIPLO-001` e `INV-DIPLO-002` se registraron el 2026-11-03 con SPEC-DIPLOMACY, antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día. `INV-COMBAT-004` e `INV-COMBAT-005` se registraron el 2026-11-03 con SPEC-COMBAT-PILLAGE, antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación ese mismo día. `INV-ECON-007` e `INV-ECON-008` se registraron el 2026-11-03 con SPEC-ECON-FOREST, antes de escribir su código, como manda §8, y pasaron a ✓ con su implementación. La familia `INV-COMBAT` se registró el 2026-11-02 antes de escribir su código, como manda §8, y pasó a ✓ con la implementación de SPEC-COMBAT-RAID; con ella, `INV-CITY-006` tiene por fin su test de rechazo: `unit.attack` es la primera acción hostil. Las siete de E1 —la familia `INV-ECON` e `INV-CITY-017`— se registraron antes de escribir su código, como manda §8, y pasaron a ✓ con la implementación de SPEC-ECON-WOOD, cada una con sus tests reales. Antes de ellas, las cinco que lo estaban eran de `INV-GARR` y describían efectos de una guarnición que ningún comando de red podía producir; con `unit.garrison` y `unit.ungarrison` ([ADR-017](../decisions/ADR-017-garrison-commands.md)) la familia se reconcilió ficha por ficha, y sus filas citan ya los tests reales en lugar de los nombres `Test_INV_*` previstos. El proyecto nombra los tests en español y pone el ID del invariante en un comentario ([../testing/strategy.md](../testing/strategy.md)).

La familia `INV-SAFE` y `INV-UNIT-008` pasaron de ○ a ✓ al implementarse las Safe Zones. Las familias `INV-TERR`, `INV-CITY`, `INV-PLAYER`, `INV-PERSIST`, `INV-UNIT`, `INV-SEC`, `INV-MOVE` e `INV-WORLD` se reconciliaron ficha por ficha con `EO-118`, y `INV-GARR` con los comandos de guarnición: el catálogo entero está reconciliado. La detección y la reparación al arrancar que prometían once fichas las hace desde `EO-119` la validación de carga (`internal/game/loadcheck`). `INV-CITY-006`, la última parcial, pasó a ✓ con la primera acción hostil (SPEC-COMBAT-RAID, [ADR-016](../decisions/ADR-016-foreign-territory-actions.md)). `INV-SEC-006` pasó a ✓ con el escaneo de secretos del repositorio, de su historia y del bundle del cliente (`scripts/scan-secrets.mjs`, en la CI). `INV-PLAYER-007` pasó a ✓ con [ADR-018](../decisions/ADR-018-identity-store-and-ticket-issuer.md), que sacó la identidad del Game Server y trajo el test de los logs del handshake que le faltaba; con el mismo ADR nacieron `INV-PLAYER-009` (una cuenta sólo entra si su jugador existe) e `INV-SEC-008` (audiencias disjuntas), y con [ADR-020](../decisions/ADR-020-stale-pending-accounts.md), `INV-PLAYER-010` (una cuenta pendiente sólo se borra si el mundo confirma que su jugador no existe). En las familias reconciliadas, tabla y fichas nombran los mismos tests reales.

Los once invariantes `MEDIO` desmienten la nota anterior de este catálogo, que afirmaba que no había ninguno en el MVP: están repartidos entre `CITY` (015, 016), `UNIT` (008, 010), `MOVE` (012, 014), `SAFE` (006, 007) y `TERR` (006, 007, 008). Cubren exactamente lo que la escala prevé: propiedades de calidad —determinismo, reproducibilidad, monotonía, idempotencia, alcance de MVP— cuya violación degrada garantías sin corromper estado durable.

### Nota sobre las anclas de los enlaces

Las referencias cruzadas de este catálogo enlazan al archivo de la familia y añaden un fragmento con el ID en minúsculas —`archivo.md`, más `#inv-xxx-nnn`—, que es la convención establecida en todo el árbol `docs/`. El **archivo** siempre existe —eso se puede verificar mecánicamente y se verifica—; el fragmento `#inv-xxx-nnn` es una convención de lectura, no el slug que GitHub genera para un encabezado que incluye además el título del invariante. Normalizar todas las anclas es trabajo pendiente y afecta a todo el árbol de documentación, no sólo a este directorio: **TBD (fuera de MVP)**.

## 8. Cómo usar este catálogo

1. **Al escribir una spec funcional.** La sección «Invariantes» de la spec (canon §22) **cita IDs**, no los redefine. Si un feature necesita una propiedad nueva, se añade aquí primero, continuando la numeración de su familia. Una spec que renumera o redefine un ID ya asignado introduce una colisión, y una colisión de IDs es un defecto que hay que corregir en la spec, nunca aquí.
2. **Al implementar.** Cada guarda defensiva cita el ID en comentario y en el log de violación.
3. **Al escribir tests.** El nombre del test lleva el ID. La suite de invariantes es la columna vertebral de la Definition of Done (canon §19).
4. **Al revisar un PR.** «¿Qué invariante puede romper este cambio?» es una pregunta obligatoria de la revisión. Un PR que toca movimiento sin tocar ningún test `Test_INV_MOVE_*` merece justificación explícita.

## 9. Archivos de este catálogo

| Archivo | Familias | Nº |
|---|---|---|
| [world.md](world.md) | `INV-WORLD` | 6 |
| [player.md](player.md) | `INV-PLAYER` | 10 |
| [city.md](city.md) | `INV-CITY` | 21 |
| [units.md](units.md) | `INV-UNIT` | 13 |
| [movement.md](movement.md) | `INV-MOVE` | 14 |
| [persistence.md](persistence.md) | `INV-PERSIST` | 6 |
| [security.md](security.md) | `INV-SEC` | 9 |
| [territory.md](territory.md) | `INV-TERR`, `INV-SAFE` | 17 |
| [diplomacy.md](diplomacy.md) | `INV-GARR`, `INV-DIPLO` | 12 |
| [economy.md](economy.md) | `INV-ECON` | 12 |
| [combat.md](combat.md) | `INV-COMBAT` | 10 |
| [trade.md](trade.md) | `INV-TRADE` | 10 |
| [clans.md](clans.md) | `INV-CLAN` | 9 |
| [technology.md](technology.md) | `INV-TECH` | 2 |

## 10. Documentos relacionados

- [../architecture/game-loop.md](../architecture/game-loop.md) — orden fijo de fases del tick, base de INV-WORLD-004 e INV-MOVE-006.
- [../architecture/persistence.md](../architecture/persistence.md) — capas de estado y estrategia write-through / flush.
- [../architecture/pathfinding.md](../architecture/pathfinding.md) — A\*, escalas de coste y heurística; base de INV-MOVE-004.
- [../architecture/networking.md](../architecture/networking.md) — límites de transporte e interest management.
- [../operations/monitoring.md](../operations/monitoring.md) — logging estructurado y catálogo de métricas.
- [../specs/websocket-protocol.md](../specs/websocket-protocol.md) — envelopes, límites, códigos de cierre y de error.
- [../database/schema.md](../database/schema.md) — DDL canónica y nombres reales de constraints.
- [../testing/strategy.md](../testing/strategy.md) — niveles de test y gating por `EO_INTEGRATION=1`.
- [../decisions/ADR-011-movement-timed-polyline.md](../decisions/ADR-011-movement-timed-polyline.md) — decisión de la polilínea temporizada.
- [../decisions/ADR-012-database-migrations.md](../decisions/ADR-012-database-migrations.md) — disciplina de migraciones.

> Las rutas relativas asumen la estructura de `docs/` definida por el grupo de arquitectura. Si un documento se mueve, se actualiza esta sección y los enlaces de las fichas.
