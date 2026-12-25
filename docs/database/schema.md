# Esquema de base de datos

Modelo de datos normativo de Empires Online sobre PostgreSQL: el *durable source of truth* del mundo persistente, con DDL completo, semántica de cada columna y el diseño previsto de las tablas fuera de MVP.

Este documento es la referencia autoritativa del esquema. Las migraciones que lo materializan están descritas en [migrations.md](./migrations.md); los índices que sostienen las consultas calientes, en [indexing.md](./indexing.md). El reparto entre RAM, PostgreSQL y Redis se explica en [../architecture/persistence.md](../architecture/persistence.md).

Todo el DDL de este documento es **transcripción literal** de las migraciones aplicadas, `services/game-server/migrations/000001_initial_schema.up.sql`, `000002_seed_catalogs.up.sql` y, para la economía (§16), `000006_economy_wood.up.sql`; el combate añade `000007_combat_raid.up.sql` (columna `loot`, `units_loot_non_negative`, `units_dead_iff_zero_hp` y `WARRIOR` en `city_productions`). El agotamiento del bosque añade `000008_economy_forest.up.sql` (`forest_wood`, §16.5), la piedra y el avance de era, `000012_stone_and_era_advance.up.sql` (`STONE` y `GATHER_STONE` en sus `CHECK`, `hill_stone` y `city_era_advances`, §16.6 y §16.7), el comercio, `000013_trade.up.sql` (`trade_offers` y `trade_offer_lines`, §16.8), la conquista, `000014_territory_claims.up.sql` (`territory_claims`, §16.9), los bienes de civilización, `000016_civilization_goods.up.sql` (los bienes en `city_stocks` y en `trade_offer_lines`, `civilizations.good`, `WORKSHOP` y `city_crafts`, §16.10), las unidades de civilización, `000024_civilization_units.up.sql` (`civilizations.unit`, §6.1, y los tipos y el trigger de `city_productions`, §16.4), la Edad de los Castillos, `000025_castle_age.up.sql` (`CASTLE` y su único parcial en `buildings`, §16.3 y §16.15), las guerras entre clanes, `000026_clan_wars.up.sql` (`clan_wars`, sus triggers y el índice `world_events_war`, §16.13), el árbol tecnológico, `000027_technologies.up.sql` (`technologies`, `city_research`, `player_technologies` y sus tres triggers, §16.16), los mercados, `000028_markets.up.sql` (`MARKET`, `market_offers`, `market_purchases` y `caravans.market_purchase_id`, §16.17), el ariete y la muralla, `000029_siege_engines.up.sql` (`WALL`, su único parcial y su trigger, y `RAM` en `city_productions`, §16.18), la caída de una ciudad, `000030_city_fall.up.sql` (`cities.fallen_at`, los índices parciales de las ciudades en pie, su trigger y `city_assaults`, §16.19), el multiciudad, `000031_multi_city.up.sql` (`cities.slot` y el índice por dueño y hueco, §16.20), la ciudad tomada, `000032_city_taken.up.sql` (`cities.taken_from_city_id` y su único parcial, §16.21), más ciudades, `000033_more_cities.up.sql` (los huecos 1 a 4, §16.22), y la ciudad a escala, `000034_city_scale.up.sql` (las anclas de los edificios, §16.23). Si una consulta de este documento y el fichero de migración difieren, manda el fichero.

---

## 1. Alcance y clasificación de tablas

La migración `000001` creó diecisiete tablas; `000004` eliminó una, `idempotency_keys` (§14), y `000006` añadió las cuatro de la economía (§16), así que el esquema del juego tiene **veinte**, más `schema_migrations`, que es de golang-migrate. Lo que sigue describe qué escribe cada una **hoy**.

| Tabla | Clasificación | Escrito por |
|---|---|---|
| `players` | MVP: activa | Fundación del jugador (`POST /internal/players`, que llama `apps/web` al dar de alta una cuenta). Sin credenciales desde `000005` |
| `civilizations` | MVP: activa (catálogo) | Migración de semilla `000002` |
| `factions` | MVP: activa (catálogo) | Migración de semilla `000002` |
| `eras` | MVP: activa (catálogo) | Migración de semilla `000002` |
| `cities` | MVP: activa | Alta transaccional (incluido el recálculo de `population`) + `UPDATE` encolado por cada transición de presencia |
| `units` | MVP: activa | Alta transaccional; la transacción de inicio y la de cierre de cada movimiento ([ADR-013](../decisions/ADR-013-persistence-pipeline.md)); la de la guarnición; y dirty-set y flush por lotes para las unidades que no están en marcha |
| `unit_movements` | MVP: activa | Escritura durable encolada (inicio, cancelación, finalización) |
| `world_state` | MVP: activa (fila única) | `WorldRepo.LoadOrInit` en el bootstrap + `SaveTick` de `current_tick` en el apagado ordenado |
| `world_chunks` | MVP: activa | Generación determinista del mundo (`COPY`, una sola vez) |
| `sessions` | MVP: creada; **el servidor aún no la escribe** | La sesión viva está en RAM y en Redis (`presence:player:{playerId}`) |
| `schema_migrations` | MVP: activa (infraestructura) | golang-migrate |
| `territories` | MVP: **activa** | Sembrada al primer arranque por el Game Server, no por una migración: la geometría debe caber en un mundo cuyas dimensiones son configuración |
| `territory_control` | MVP: **activa** | Write-through transaccional en la fundación de la ciudad, con concurrencia optimista sobre `version` |
| `safe_zones` | MVP: **activa, vacía** | La lee `postgres.SafeZoneRepo` al arrancar para construir el índice en RAM. Ninguna migración la siembra: la geometría del mundo canónico es `TBD` ([../specs/safe-zones.md](../specs/safe-zones.md) §2) |
| `treaties` | MVP: **activa** | Ciclo de vida en `internal/domain/diplomacy`; caducidad barrida desde la fase 5 del tick. Desde E10, `TRADE` es el primer escalón de la escalera ([../specs/trade.md](../specs/trade.md) §4.1) |
| `trade_offers`, `trade_offer_lines` | E10: **activas** | Las ofertas de comercio y sus líneas. La RAM decide; cada transición va con su evento y el trato aceptado mueve los dos almacenes en la misma transacción ([ADR-032](../decisions/ADR-032-trade-offers-and-two-key-jobs.md)) |
| `territory_claims` | E12: **activa** | Las reclamaciones de territorio de los guerreros y su ciclo de vida. La RAM decide; la base la recupera tras un reinicio, y la captura cambia el control y el límite de dos ciudades en una transacción ([ADR-034](../decisions/ADR-034-territory-claims.md)) |
| `city_assaults` | E31: **activa** | Los asaltos de ciudades y su ciclo de vida. La RAM decide; la base la recupera tras un reinicio, y la caída arrasa la ciudad y refunda a su dueño en una transacción ([ADR-050](../decisions/ADR-050-city-fall.md)) |
| `garrisons` | MVP: **activa** | Sólo guarniciones ABIERTAS: al salir la fila se borra. La escriben `unit.garrison` y `unit.ungarrison` ([ADR-017](../decisions/ADR-017-garrison-commands.md)) |
| `world_events` | MVP: **activa** | Append-only. Hoy la escriben `PlayerBootstrapped` y `TerritoryControlChanged` en el alta, `UnitGarrisoned` y `UnitUngarrisoned` en la guarnición, los siete de tratado (desde E6), `BuildingOrdered`, `BuildingCompleted`, `TrainingOrdered` y `UnitTrained` en la economía, `UnitAttacked` (con `auto` en la respuesta automática), `UnitKilled` y `CityPillaged` en el combate y el saqueo, `ForestDepleted` y `HillDepleted` al agotarse un tile de bosque o de colina, `EraAdvanceOrdered` y `EraAdvanced` en el avance de era, `ResearchOrdered` y `TechnologyResearched` en la investigación (desde E25, de un solo jugador), los cinco `Trade*` en el comercio, e `InvariantRepaired` en la validación de carga del arranque. **Precisión (2026-11-17, [ADR-045](../decisions/ADR-045-clan-wars.md) §4):** desde E24, un `UnitKilled`, un `BuildingDestroyed` o un `TerritoryControlChanged` entre los dos lados de una guerra activa lleva en su payload `war: { warId, clanId, points }`, del que sale el marcador. **Precisión (2026-11-23, [ADR-050](../decisions/ADR-050-city-fall.md)):** desde E31, `CityAssaultStarted` y `CityFell`, éste con su `war` si la caída puntúa |
| `city_stocks` | E1: **activa** | Una fila por ciudad y recurso (`WOOD` y, desde `000012`, `STONE`), creada en la fundación (y para las ciudades existentes, por `000006` y `000012`). Deltas versionados: el volcado suma depósitos y cada encargo resta en la transacción de su efecto ([ADR-023](../decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md)) |
| `unit_tasks` | E1: **activa** | Write-through en cada transición de la tarea de recolección, con su tramo de movimiento y `units.status` en la misma transacción |
| `buildings` | E1: **activa** | Encargo de `city.build` (con su débito) y finalización en la fase 5 |
| `forest_wood` | E4: **activa** | La madera de los tiles de bosque tocados, aparte del terreno ([ADR-025](../decisions/ADR-025-forest-wood-layer.md)). Una carga descuenta un delta en la transacción de la tarea; una fila vencida cuenta como llena |
| `city_productions` | E1: **activa** | Encargo de `city.train` (con su débito y la reserva de población) y nacimiento del aldeano |
| `hill_stone` | E9: **activa** | La piedra de los tiles de colina tocados, hermana de `forest_wood` ([ADR-030](../decisions/ADR-030-stone-layer-and-era-advance.md) §1) |
| `city_era_advances` | E9: **activa** | Avances de era confirmados y en curso: una fila por ciudad, borrada en la transacción que cambia la era ([ADR-030](../decisions/ADR-030-stone-layer-and-era-advance.md) §4 y §5) |
| `city_crafts` | E14: **activa** | Elaboraciones del taller en curso: una fila por ciudad, borrada en la transacción que entrega el bien ([ADR-036](../decisions/ADR-036-civilization-goods.md) §4) |
| `caravans`, `caravan_cargo` | E15: **activas** | Las caravanas de un trato aceptado y su carga, creadas en la transacción de la aceptación y cerradas en la de su entrega o su pérdida ([ADR-037](../decisions/ADR-037-caravans-as-units.md), §16.11). **Precisión (2026-11-14):** hasta E16 esta tabla las seguía dando como «solo diseño» |
| `player_messages`, `message_reads`, `player_blocks` | E16: **activas** | Los mensajes entre jugadores, lo leído y los bloqueos. Los escribe la conexión del Game Server en su propia transacción, nunca la simulación ([ADR-038](../decisions/ADR-038-player-messages-session-subsystem.md), §16.12) |
| `technologies` | E25: **activa** (catálogo) | Sembrada por `000027` con las doce tecnologías de [SPEC-TECHNOLOGIES](../specs/technologies.md); el Game Server la valida al arrancar ([ADR-046](../decisions/ADR-046-technologies.md) §1). Un cambio de balance es una migración de catálogo |
| `city_research`, `player_technologies` | E25: **activas** | La investigación en curso de cada ciudad (una fila como mucho, borrada en la transacción que da la tecnología) y las tecnologías de cada jugador, para siempre ([ADR-046](../decisions/ADR-046-technologies.md) §3 y §4) |
| `market_offers`, `market_purchases` | E26: **activas** | Las ofertas públicas del mercado con su custodia (`lots_left × give_per_lot`) y las compras, cada una con sus dos caravanas ([ADR-047](../decisions/ADR-047-markets.md), §16.17) |
| `trade_routes` | Fuera de MVP: solo diseño | — |
| `markets` | No se crea: la sustituyen `market_offers` y `market_purchases` (E26, §16.17) | — |
| `trade_transactions` | No se crea: la sustituye `market_purchases` (E26, §16.17) | — |
| `clans`, `clan_members`, `clan_invites` | E18: **activas** | Los clanes, la historia de pertenencia (una fila por estancia) y las invitaciones. Las escribe la cola de la simulación ([ADR-040](../decisions/ADR-040-clans-membership-and-peace.md), §16.13). **Precisión (2026-11-15):** hasta E18 `clans` figuraba aquí como «solo diseño» |
| `clan_messages`, `clan_message_reads` | E18: **activas** | El canal de cada clan y lo leído. Los escribe la conexión del Game Server en su propia transacción, con el candado del clan (ADR-040 §5, §16.13) |
| `clan_alliances` | E21: **activa** | Las alianzas entre clanes y sus ofertas, una fila por alianza con el par en orden canónico ([SPEC-CLAN-ALLIANCES](../specs/clan-alliances.md), [ADR-042](../decisions/ADR-042-clan-alliances.md)). Las escribe la cola de la simulación con los candados de los dos clanes; la mezcla de bandos y la disolución, la transacción que las provoca. |
| `clan_wars` | E24: **activa** | Las guerras entre clanes, una fila por guerra con quien la declaró y quien la recibió ([SPEC-CLAN-WARS](../specs/clan-wars.md), [ADR-045](../decisions/ADR-045-clan-wars.md)). Las escribe la cola de la simulación con los candados de los dos clanes; el final por disolución, la transacción de la disolución. El marcador de una guerra abierta no está aquí: viaja en el payload de los eventos que puntúan (`war`), y la fila guarda el congelado al terminar. |

Las tablas de territorio, safe zones, tratados y guarniciones las creó `000001` antes de que existiera su mecánica, porque sus claves foráneas apuntan a tablas activas (`garrisons` → `units` y `cities`, `treaties` → `players`, `territory_control` → `territories`) y porque introducirlas más tarde habría obligado a un paso *expand* adicional sobre tablas ya grandes. Hoy todas tienen su lógica (M5–M7); la única tabla creada que sigue sin escritor es `sessions`.

---

## 2. Diagrama entidad-relación (MVP)

```mermaid
erDiagram
    civilizations ||--o{ players : "identidad cultural"
    factions      ||--o{ players : "eje global ORDER/CHAOS/NEUTRAL"
    players       ||--o{ cities : posee
    players       ||--o{ units : posee
    players       ||--o{ sessions : abre
    eras          ||--o{ cities : "define population_cap"
    cities        ||--o{ units : "hogar / guarnición"
    units         ||--o{ unit_movements : "historial de movimiento"
    territories   ||--|| territory_control : "estado de control"
    players       ||--o{ treaties : "par canónico A < B"
    cities        ||--o{ garrisons : hospeda
    units         ||--o{ garrisons : "unidad guarnecida"
    world_state   ||--o{ world_chunks : "seed + dimensiones"

    players {
        uuid id PK
        text username UK
        integer civilization_id FK
        integer faction_id FK
        timestamptz last_seen_at
        bigint event_log_seen_id
        integer faction_join_id FK
        timestamptz faction_join_at
    }
    civilizations {
        integer id PK
        text code UK
        text name
        jsonb traits
    }
    factions {
        integer id PK
        text code UK
        text name
    }
    eras {
        integer id PK
        text code UK
        integer ordinal UK
        integer population_cap
    }
    cities {
        bigint id PK
        uuid owner_player_id FK
        text era FK
        integer center_x
        integer center_y
        integer population
        integer population_limit
        text presence_state
        timestamptz last_online_at
        timestamptz last_offline_at
        timestamptz protection_until
        integer version
    }
    units {
        bigint id PK
        uuid player_id FK
        bigint city_id FK
        text unit_type
        text status
        integer x
        integer y
        integer chunk_x
        integer chunk_y
        integer hp
        integer max_hp
    }
    unit_movements {
        bigint id PK
        bigint unit_id FK
        jsonb path
        integer target_x
        integer target_y
        bigint start_time_ms
        bigint arrival_time_ms
        text status
        timestamptz finished_at
    }
    world_state {
        smallint id PK
        bigint seed
        integer width
        integer height
        integer chunk_size
        bigint epoch_ms
        bigint current_tick
    }
    world_chunks {
        integer chunk_x PK
        integer chunk_y PK
        bytea terrain
    }
    sessions {
        uuid id PK
        uuid player_id FK
        timestamptz connected_at
        timestamptz disconnected_at
        text remote_addr
        text client_version
    }
    world_events {
        bigint id PK
        text event_type
        bigint tick
        uuid player_id FK
        uuid counterpart_player_id FK
        jsonb payload
    }
```

---

## 3. Convenciones transversales

Estas reglas aplican a **todas** las tablas y no se repiten en cada ficha:

1. **Claves primarias**: `bigint GENERATED ALWAYS AS IDENTITY`, con cuatro excepciones explícitas y deliberadas:
   - `players.id` y `sessions.id` son `uuid` (identificadores expuestos al cliente y a los JWT como claim `sub`; el `uuid` lo genera la aplicación, no la base);
   - los catálogos `civilizations`, `factions` y `eras` usan `integer` con **id explícito**, porque sus filas las fija la migración de semilla `000002` y esos números son estables entre entornos;
   - `world_state.id` es `smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1)`: el singleton no necesita una secuencia;
   - las tablas cuya clave es natural o heredada: `world_chunks (chunk_x, chunk_y)`, `territory_control (territory_id)` y `garrisons (unit_id)`.
2. **Timestamps**: `timestamptz` siempre. Los instantes que la simulación compara con aritmética entera se guardan además como `bigint` en epoch milliseconds con sufijo `_time_ms` / `_ms` (ver §5). No todas las marcas humanas tienen contrapartida en milisegundos: sólo las que el dominio evalúa.
3. **`created_at timestamptz NOT NULL DEFAULT now()`** en toda tabla. **`updated_at`** existe y lo mantiene un trigger, nunca la aplicación, sólo en las seis tablas que se actualizan de verdad: `players`, `world_state`, `cities`, `units`, `unit_movements` y `territory_control`. Las tablas de una sola escritura (`civilizations`, `factions`, `eras`, `world_chunks`, `safe_zones`, `territories`, `garrisons`) y las append-only (`world_events`) no la llevan.
4. **Enums de dominio como `text` + `CHECK`**, nunca tipos `ENUM` de PostgreSQL: añadir un valor a un `CHECK` es un `ALTER TABLE ... ADD CONSTRAINT ... NOT VALID` seguido de `VALIDATE`, sin lock exclusivo prolongado ni el problema de `ALTER TYPE ... ADD VALUE` dentro de transacción.
5. **Concurrencia optimista**: `version integer NOT NULL DEFAULT 0` en `cities`, mutable desde dos caminos de escritura (la máquina de presencia y el recálculo de población), y en `territory_control`, cuyo cambio de dueño lo exige la spec de territorio (añadida por `000003`, §15.2). `units` **no** tiene `version`: su única escritura concurrente es el lote de flush, que es de un solo escritor. Añadir `version` a `units` sería pagar una columna y un conflicto que hoy nadie puede producir.
6. **Sin bounds de mundo hardcodeados**: ningún `CHECK` de coordenadas de entidad fija un límite superior. `EO_WORLD_WIDTH` / `EO_WORLD_HEIGHT` son configuración y el dominio los valida contra `world_state`. Poner `512` en un `CHECK` congelaría un valor de gameplay dentro del esquema y contradiría la regla de configuración única.
7. **`ON DELETE`**: se elige explícitamente donde importa. `CASCADE` desde el agregado raíz hacia sus hijos estrictos (`players` → `cities`, `units`, `sessions`, `treaties`; `units` → `unit_movements`, `garrisons`; `cities` → `garrisons`; `territories` → `territory_control`), `SET NULL` en referencias opcionales (`units.city_id`, `world_events.player_id`, `world_events.counterpart_player_id`) y **sin cláusula** —es decir `NO ACTION`— hacia los catálogos (`players.civilization_id`, `players.faction_id`, `cities.era`): borrar una civilización que tiene jugadores debe fallar, y `NO ACTION` ya lo impide.

### 3.1 Función de trigger compartida

```sql
CREATE OR REPLACE FUNCTION set_updated_at() RETURNS trigger AS $$
BEGIN
    NEW.updated_at = now();
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;
```

Cada tabla con `updated_at` declara su trigger con el nombre de la tabla como prefijo:

```sql
CREATE TRIGGER <tabla>_set_updated_at
    BEFORE UPDATE ON <tabla>
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
```

Los seis triggers existentes son `players_set_updated_at`, `world_state_set_updated_at`, `cities_set_updated_at`, `units_set_updated_at`, `unit_movements_set_updated_at` y `territory_control_set_updated_at`.

---

## 4. `schema_migrations`

**MVP: activa (infraestructura).** No la crea nuestro DDL: la crea y la mantiene golang-migrate. Contiene `version bigint` y `dirty boolean`. Ninguna migración ni ningún código de dominio la escribe; el arranque **sí la lee**: `postgres.Migrate` consulta la versión y, si la encuentra marcada como `dirty`, aborta el arranque en vez de adivinar qué quedó a medias. Detalles operativos en [migrations.md](./migrations.md).

---

## 5. Convención de epoch milliseconds junto a `timestamptz`

Los instantes que la **aritmética de la simulación** compara se guardan como `bigint` en milisegundos desde el epoch Unix UTC (`world_state.epoch_ms`, `unit_movements.start_time_ms` y `arrival_time_ms`); los instantes que sólo lee un humano o que sólo marcan un hecho se guardan como `timestamptz` (`cities.last_online_at`, `cities.last_offline_at`, `cities.protection_until`, `unit_movements.finished_at`, `sessions.connected_at`…). Que la aritmética viva en `bigint` no es redundancia accidental; es una decisión deliberada con tres motivos.

**Determinismo aritmético.** `epoch_ms` es el origen temporal declarado del mundo —el propio comentario de la migración lo escribe así: `tickTime = epoch_ms + tick * tickDurationMs`—, y el instante que el loop pasa a cada fase del tick es el `Clock.NowMs()` inyectado, también en milisegundos enteros desde el epoch (ver [../architecture/game-loop.md](../architecture/game-loop.md)). Con `bigint` esto es aritmética entera exacta, idéntica en Go, en PostgreSQL y en el navegador. Con `timestamptz` intervendrían microsegundos, redondeos y conversión a `float64` en JavaScript, donde `Date` sólo tiene resolución de milisegundo: la posición autoritativa de una unidad no puede depender de esa conversión.

**Reconstrucción analítica del movimiento.** La posición de una unidad en el instante `T` es el último waypoint de `unit_movements.path` con `tMs <= (T - start_time_ms)`. Eso es una resta de enteros. Si `start_time_ms` fuese `timestamptz`, cada consulta de recuperación tendría que hacer `EXTRACT(EPOCH FROM ...) * 1000` y confiar en el redondeo, y los índices sobre expresiones temporales serían más caros que un índice B-tree sobre `bigint`.

**Ausencia de ambigüedad de zona y de DST.** El mundo es 24/7 y global. Los milisegundos no tienen zona horaria ni horario de verano, y comparar `arrival_time_ms <= now_ms` no depende de `TimeZone` de la sesión de PostgreSQL.

El `timestamptz` se mantiene porque es lo que un operador humano necesita: leer un log, filtrar por rango de fechas, aplicar retención, correlacionar con métricas Prometheus. Formalmente:

| Aspecto | `*_ms` (`bigint`) | `*_at` (`timestamptz`) |
|---|---|---|
| Autoridad | **Sí.** El dominio lee y compara esta columna | No. Derivada, para humanos y herramientas |
| Fuente | `Clock.NowMs()` inyectado (o `epoch_ms + tick*period`) | `now()` de PostgreSQL o el mismo `Clock` |
| Uso típico | Aritmética de simulación, ETA, cooldowns, índices calientes | Auditoría, retención, dashboards, soporte |
| En tests | `FakeClock` produce valores exactos y reproducibles | Ignorado por las aserciones deterministas |

Regla de escritura: cuando ambas columnas describen el mismo hecho, **se escriben en el mismo `INSERT`/`UPDATE`** y el valor de `*_ms` proviene del `Clock` del dominio, no de `now()`. Nunca se deriva `*_ms` desde el `timestamptz` a posteriori.

Consecuencia práctica que hay que tener presente al leer el DDL: **`cities` no tiene ninguna columna `*_ms`**. Su ciclo de presencia se decide en RAM contra `DisconnectGrace` (= `EO_PRESENCE_TTL_SECONDS`) y contra `EO_CITY_OFFLINE_PROTECTION_COOLDOWN_SECONDS`, y a la base sólo llega el hecho consumado con su marca `timestamptz`. Cualquier documento que cite `cities.offline_since_ms`, `protection_eligible_at_ms`, `protection_engaged_at_ms` o `protection_until_ms` está describiendo columnas que no existen.

---

## 6. Catálogos

### 6.1 `civilizations`

**MVP: activa.** Identidad cultural del jugador (unidades, tecnologías y bonos futuros). Es un eje **ortogonal** a la facción global: una civilización no implica una facción.

```sql
CREATE TABLE civilizations (
    id          integer PRIMARY KEY,
    code        text        NOT NULL UNIQUE,
    name        text        NOT NULL,
    traits      jsonb       NOT NULL DEFAULT '{}'::jsonb,
    created_at  timestamptz NOT NULL DEFAULT now()
);
```

| Columna | Tipo | Semántica |
|---|---|---|
| `id` | `integer` PK explícita | Clave sustituta fijada por la semilla (`1..4`), referenciada por `players.civilization_id`. No es `IDENTITY`: los números deben ser idénticos en local, CI y producción |
| `code` | `text` UNIQUE | Identificador estable en inglés (`ROMAN`). Es lo que viaja por el protocolo y lo que usa la lógica; el `id` es interno |
| `name` | `text` | Nombre presentable, sin traducción en MVP |
| `traits` | `jsonb` | **Rasgos data-driven**, objeto clave → entero por mil desde `000015` (`{"unit.move_speed": 1100, ...}`, `1000` = sin efecto; antes, multiplicadores en coma flotante). Existe precisamente para que ningún sistema compare `code`: cada sistema consulta la clave que le concierne. `PlayerRepo.ListCivilizations` lo deserializa en `player.Civilization.Traits` (`map[string]int32`) y rechaza un decimal, un valor no positivo o una clave desconocida ([INV-PLAYER-012](../invariants/player.md#inv-player-012)) |

### 6.2 `factions`

**MVP: activa.** Facción global (`ORDER`, `CHAOS`, `NEUTRAL`). Sin efectos de gameplay en el MVP más allá de almacenarse y viajar en el snapshot. **Precisión (2026-11-15, [SPEC-FACTIONS](../specs/factions.md), [ADR-039](../decisions/ADR-039-faction-peace-and-affinity.md)):** desde E17 la facción cuenta: todo jugador nace `NEUTRAL` y puede unirse una vez a `ORDER` o `CHAOS` (`players.faction_join_id`, `faction_join_at` y el trigger `players_faction_transition`, §7); dos de la Orden no se agreden, la Orden y el Caos no firman pacto ni alianza, y la tierra del propio bando reduce el daño. El catálogo no cambia.

```sql
CREATE TABLE factions (
    id          integer PRIMARY KEY,
    code        text        NOT NULL UNIQUE,
    name        text        NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
```

| Columna | Tipo | Semántica |
|---|---|---|
| `id` | `integer` PK explícita | `1` ORDER, `2` CHAOS, `3` NEUTRAL, fijados por la semilla |
| `code` | `text` UNIQUE | Los tres valores canónicos. **No hay `CHECK` de dominio**: la tabla ya es el catálogo cerrado, y añadir una facción es un `INSERT` en una migración, no un `ALTER`. El cierre del conjunto lo impone la FK desde `players.faction_id` |
| `name` | `text` | Etiqueta presentable |

### 6.3 `eras`

**MVP: activa.** Define el `population_cap` por era. El canon es explícito: las eras se definen en esta tabla, **no en código**.

```sql
CREATE TABLE eras (
    id              integer PRIMARY KEY,
    code            text    NOT NULL UNIQUE,
    name            text    NOT NULL,
    ordinal         integer NOT NULL UNIQUE,
    population_cap  integer NOT NULL CHECK (population_cap > 0),
    created_at      timestamptz NOT NULL DEFAULT now()
);
```

| Columna | Tipo | Semántica |
|---|---|---|
| `code` | `text` UNIQUE | **Es la clave a la que apunta `cities.era`**: la FK de `cities` referencia `eras (code)`, no `eras (id)`, para que una fila de `cities` sea legible sin join |
| `ordinal` | `integer` UNIQUE | Orden de progresión, `1..4`. Permite `ORDER BY ordinal` y comparar eras sin depender del `id` |
| `population_cap` | `integer` CHECK `> 0` | Base de `cities.population_limit`. En MVP no hay modificadores de edificios, así que `population_limit = population_cap`. `CityRepo.ListEras` lo lee al arrancar |

### 6.4 Datos semilla de catálogos

Se insertan desde la migración `000002_seed_catalogs.up.sql` porque otras tablas dependen de ellos por clave foránea: sin filas en `eras` no se puede crear una ciudad. Son datos de juego, no datos de prueba. Todas las inserciones son idempotentes por `id`:

```sql
INSERT INTO civilizations (id, code, name, traits) VALUES
    (1, 'ROMAN',     'Romanos',   '{"unit.move_speed": 1.00, "build.speed": 1.10, "economy.gather_rate": 1.00}'),
    (2, 'BYZANTINE', 'Bizantinos','{"unit.move_speed": 0.95, "build.speed": 1.00, "defense.wall_hp": 1.20}'),
    (3, 'PERSIAN',   'Persas',    '{"unit.move_speed": 1.05, "build.speed": 0.95, "economy.trade_yield": 1.15}'),
    (4, 'NORSE',     'Nórdicos',  '{"unit.move_speed": 1.10, "build.speed": 0.90, "combat.raid_bonus": 1.15}')
ON CONFLICT (id) DO NOTHING;

INSERT INTO factions (id, code, name) VALUES
    (1, 'ORDER',   'Orden'),
    (2, 'CHAOS',   'Caos'),
    (3, 'NEUTRAL', 'Neutral')
ON CONFLICT (id) DO NOTHING;

INSERT INTO eras (id, code, name, ordinal, population_cap) VALUES
    (1, 'STONE_AGE',  'Edad de Piedra',    1,  20),
    (2, 'BRONZE_AGE', 'Edad de Bronce',    2,  50),
    (3, 'IRON_AGE',   'Edad de Hierro',    3, 100),
    (4, 'CASTLE_AGE', 'Edad de Castillos', 4, 150)
ON CONFLICT (id) DO NOTHING;
```

Nótese que `name` está en español (es la etiqueta presentable) mientras `code` está en inglés (es el identificador). Los `ordinal` empiezan en **1**, no en 0. Añadir una quinta civilización es una migración nueva, no una edición de `000002`: las migraciones publicadas son inmutables ([migrations.md](./migrations.md) §2.1).

Los multiplicadores de `000002` no los consumió nunca ningún sistema. **Desde `000015`** ([SPEC-CIVILIZATION](../specs/civilizations.md), [ADR-035](../decisions/ADR-035-civilization-traits.md)) los `traits` son enteros por mil con claves nuevas y se aplican al dar cada orden: la velocidad de las unidades, la duración de obras y entrenamiento, la vida de las casas, la carga de botín y el trabajo en el tile. Los valores vigentes son éstos:

| `code` | `traits` (`000015`) |
|---|---|
| `ROMAN` | `{"unit.move_speed": 1000, "production.speed": 1100}` |
| `BYZANTINE` | `{"unit.move_speed": 950, "production.speed": 1000, "building.house_hp": 1200}` |
| `PERSIAN` | `{"unit.move_speed": 1050, "production.speed": 950, "economy.gather_speed": 1100}` |
| `NORSE` | `{"unit.move_speed": 1100, "production.speed": 900, "combat.loot_carry": 1150}` |

**Desde `000024`** ([SPEC-CIVILIZATION-UNITS](../specs/civilization-units.md), [ADR-043](../decisions/ADR-043-civilization-units.md)) cada civilización tiene además su **unidad exclusiva** en `civilizations.unit` (`text NOT NULL`, `civilizations_unit_unique`, `civilizations_unit_valid` con los cuatro códigos): `ROMAN` → `LEGIONARY`, `BYZANTINE` → `CATAPHRACT`, `PERSIAN` → `HORSE_ARCHER`, `NORSE` → `BERSERKER`. Como `civilizations.good` (`000016`), es lo que el entrenamiento pregunta, nunca el código; las estadísticas de cada unidad viven en el catálogo de Go (`unit.Lookup`), y la carga exige que cada una sea exclusiva y entrenable en él (`INV-UNIT-013`).

---

## 7. `players`

**MVP: activa.** Cuenta de juego. Todos los jugadores son humanos; la variedad procede de `civilization_id` y `faction_id`, ejes independientes entre sí.

```sql
CREATE TABLE players (
    id                uuid        PRIMARY KEY,
    username          text        NOT NULL UNIQUE,
    civilization_id   integer     NOT NULL REFERENCES civilizations (id),
    faction_id        integer     NOT NULL REFERENCES factions (id),
    last_seen_at      timestamptz,
    event_log_seen_id bigint      NOT NULL DEFAULT 0 CHECK (event_log_seen_id >= 0),  -- 000010
    faction_join_id   integer     REFERENCES factions (id),                          -- 000019
    faction_join_at   timestamptz,                                                   -- 000019
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT players_username_format CHECK (username ~ '^[A-Za-z0-9_-]{3,24}$'),
    CONSTRAINT players_faction_join_pair
        CHECK ((faction_join_id IS NULL) = (faction_join_at IS NULL))               -- 000019
);

-- 000019 (INV-PLAYER-013): la facción sólo cambia de NEUTRAL a ORDER o CHAOS, y
-- una entrada pendiente sólo existe sobre un NEUTRAL, no cambia ni se retira.
CREATE TRIGGER players_faction_transition
    BEFORE INSERT OR UPDATE OF faction_id, faction_join_id, faction_join_at ON players
    FOR EACH ROW EXECUTE FUNCTION players_faction_transition();

CREATE TRIGGER players_set_updated_at
    BEFORE UPDATE ON players
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
```

| Columna | Tipo | Semántica |
|---|---|---|
| `id` | `uuid` PK | Identificador público del jugador. Es el claim `sub` del game ticket JWT y el campo `player_id` de los logs estructurados. UUID y no `bigint` porque se expone al cliente y no debe ser enumerable. **Sin `DEFAULT`**: lo elige `apps/web` al crear la cuenta (es también `accounts.id` del almacén de identidad, [ADR-018](../decisions/ADR-018-identity-store-and-ticket-issuer.md)) y llega en la fundación, de modo que la aplicación conoce el id antes del `COMMIT` y puede crear ciudad y unidades en la misma transacción |
| `username` | `text` UNIQUE | Nombre visible del jugador y semilla de su emplazamiento; el nombre de acceso vive en `accounts.username`, con la misma regla. El `CHECK` admite mayúsculas, minúsculas, dígitos, `_` y `-`, de 3 a 24 caracteres: `^[A-Za-z0-9_-]{3,24}$` |
| `civilization_id` | `integer` FK | Civilización elegida por el jugador al registrarse. Sin `ON DELETE`: el `NO ACTION` por defecto impide borrar un catálogo referenciado. Desde `000015` no cambia después del alta: el trigger `players_civilization_immutable` rechaza un `UPDATE` que la cambie ([INV-PLAYER-011](../invariants/player.md#inv-player-011)). La carga la lee con cada ciudad (`city.City.Civilization`, el código) |
| `faction_id` | `integer` FK | Facción global. Ortogonal a la civilización: cualquier combinación es válida. Todo jugador nace `NEUTRAL`; desde `000019` sólo cambia de `NEUTRAL` a `ORDER` o `CHAOS`, una vez, al contar su entrada ([SPEC-FACTIONS](../specs/factions.md), [INV-PLAYER-013](../invariants/player.md#inv-player-013)). La carga la lee con cada ciudad (`city.City.Faction`, el código) |
| `faction_join_id`, `faction_join_at` | `integer` FK, `timestamptz` | Desde `000019`: la entrada pendiente en un bando y el instante en que cuenta, las dos o ninguna (`players_faction_join_pair`). Las escribe `FactionRepo.RequestJoin`; `FactionRepo.CompleteJoin` las borra en la misma transacción que escribe `faction_id` y rompe los pactos y alianzas con el bando contrario ([ADR-039](../decisions/ADR-039-faction-peace-and-affinity.md) §4). La carga las lee con cada ciudad (`city.City.FactionJoin`) |
| `last_seen_at` | `timestamptz` | Última actividad observada. `PlayerRepo.TouchLastSeen` existe pero **ninguna ruta la llama**: hoy la columna queda `NULL` |
| `event_log_seen_id` | `bigint` | Desde `000010` ([SPEC-EVENT-LOG](../specs/event-log.md)): el último `world_events.id` que el jugador dio por visto en su registro. Sólo avanza (`GREATEST`) y nunca más allá del tope marcable de la página que lo permitió ([INV-PERSIST-006](../invariants/persistence.md#inv-persist-006)); `0` es «nada visto» |

**Credenciales.** Ninguna, desde la migración `000005_players_without_credentials` ([ADR-018](../decisions/ADR-018-identity-store-and-ticket-issuer.md)). Hasta entonces el Game Server guardaba aquí `password_hash` (bcrypt) y servía el alta y el login, como provisional. Ahora la identidad —nombre de acceso, hash `scrypt` y sesiones web— vive en el almacén propio de `apps/web` (base `empires_identity`, tablas `accounts` y `web_sessions`), que este documento no describe porque no es el esquema del juego: su DDL está en `apps/web/identity/migrations.mjs`. Los hashes que había no se migraron: eran de cuentas de humo y de la siembra de desarrollo. El contrato del ticket está en [../specs/websocket-protocol.md](../specs/websocket-protocol.md).

---

## 8. `cities`

**MVP: activa.** Asentamiento del jugador y unidad de protección offline. Cada ciudad inicial arranca con una muralla de 3×3 tiles bloqueados alrededor del centro y 3 `VILLAGER` que nacen a radio 2.

```sql
CREATE TABLE cities (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    owner_player_id   uuid        NOT NULL REFERENCES players (id) ON DELETE CASCADE,
    name              text        NOT NULL,
    center_x          integer     NOT NULL,
    center_y          integer     NOT NULL,
    era               text        NOT NULL REFERENCES eras (code),
    population        integer     NOT NULL DEFAULT 0 CHECK (population >= 0),
    population_limit  integer     NOT NULL CHECK (population_limit >= 0),
    presence_state    text        NOT NULL DEFAULT 'ONLINE',
    last_online_at    timestamptz,
    last_offline_at   timestamptz,
    protection_until  timestamptz,
    version           integer     NOT NULL DEFAULT 0,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),

    -- INV-CITY-004: el autómata de presencia sólo admite estos tres valores.
    CONSTRAINT cities_presence_state_valid
        CHECK (presence_state IN ('ONLINE', 'OFFLINE_PENDING', 'PROTECTED')),
    -- INV-CITY-002 hasta 000011: la población nunca supera el límite. Desde
    -- 000011 lo sustituye el trigger cities_population_not_raised_over_limit
    -- (abajo, ADR-029).
    CONSTRAINT cities_population_within_limit
        CHECK (population <= population_limit),
    -- Dos ciudades no pueden compartir el mismo centro.
    CONSTRAINT cities_unique_center UNIQUE (center_x, center_y)
);

CREATE TRIGGER cities_set_updated_at
    BEFORE UPDATE ON cities
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE INDEX cities_owner_idx ON cities (owner_player_id);

-- 000011 (SPEC-COMBAT-SIEGE, ADR-029 §2): quita cities_population_within_limit
-- y pone en su lugar un trigger que sólo rechaza SUBIR la población por encima
-- del límite, con check_violation y el mismo nombre de restricción. Bajar el
-- límite (una casa derribada) o la población siempre pasa; el recuento de la
-- carga se exime con SET LOCAL eo.population_recount = 'on' (ADR-029 §3).
CREATE TRIGGER cities_population_not_raised_over_limit
    BEFORE INSERT OR UPDATE OF population, population_limit ON cities
    FOR EACH ROW EXECUTE FUNCTION cities_population_not_raised_over_limit();
-- Consulta del barrido de timers: ciudades cuyo cooldown puede haber vencido.
CREATE INDEX cities_offline_pending_idx
    ON cities (last_offline_at)
    WHERE presence_state = 'OFFLINE_PENDING';
```

| Columna | Tipo | Semántica |
|---|---|---|
| `owner_player_id` | `uuid` FK CASCADE | Propietario. `CASCADE` porque una ciudad no tiene sentido sin su jugador; el borrado de jugadores es una operación de soporte, no de gameplay |
| `name` | `text` | Nombre de la ciudad |
| `center_x`, `center_y` | `integer` | Tile del centro urbano. `int32` lógico del canon; `integer` de PostgreSQL es exactamente int32 |
| `era` | `text` FK → `eras (code)` | Era actual de la ciudad, por **código** (`STONE_AGE` al crearse). Referenciar el código y no el `id` hace la fila legible sin join |
| `population` | `integer` DEFAULT 0, CHECK `>= 0` | Población actual. **No se lleva a mano**: `CityRepo.UpdatePopulation` la recalcula como `count(*)` de las unidades vivas de la ciudad y devuelve el valor, de modo que la columna no puede desincronizarse del mundo real |
| `population_limit` | `integer` CHECK `>= 0` | Materializado desde `eras.population_cap` más 5 por casa completa en pie ([INV-ECON-004](../invariants/economy.md#inv-econ-004)). Se materializa para no unir contra `eras` y `buildings` en cada validación de `POPULATION_LIMIT_REACHED`. Desde `000011` puede quedar por debajo de `population`: una ciudad que pierde casas conserva sus unidades y no crea ninguna hasta volver bajo el límite ([INV-CITY-002](../invariants/city.md#inv-city-002), ADR-029) |
| `presence_state` | `text` + CHECK | `ONLINE` / `OFFLINE_PENDING` / `PROTECTED`. Sólo el servidor lo escribe; el cliente lo observa |
| `last_online_at` | `timestamptz` | Última vez que la ciudad pasó a `ONLINE`. Lo escribe `SetPresence` |
| `last_offline_at` | `timestamptz` | Instante en que la ciudad pasó a `OFFLINE_PENDING`. Es la columna indexada por `cities_offline_pending_idx` y contra la que se compara el cooldown |
| `protection_until` | `timestamptz` | Fin de la protección. **Siempre `NULL` en MVP**: mientras el jugador siga offline la protección es indefinida. La columna existe para límites temporales futuros y `SetPresence` la limpia al volver a `ONLINE` |
| `version` | `integer` | Concurrencia optimista. Cada `SetPresence` y cada `UpdatePopulation` hacen `version = version + 1` |

Transiciones (autoridad exclusiva del servidor):

```
ONLINE --desconexión + gracia (EO_PRESENCE_TTL_SECONDS)--> OFFLINE_PENDING --cooldown 300 s--> PROTECTED
PROTECTED --connect--> ONLINE
OFFLINE_PENDING --connect--> ONLINE
```

La máquina de estados **no** está materializada como `CHECK` de coherencia entre columnas: el `CHECK` del esquema cierra el dominio de `presence_state` y nada más. Quién decide la transición es la fase 5 del tick, en RAM, contra `city.CanTransition`; la base recibe el hecho consumado. La razón es deliberada: un `CHECK` que ligara `presence_state` a la nulidad de otras columnas obligaría a escribirlas todas en el mismo `UPDATE` y convertiría cualquier ampliación de la máquina de estados en una migración de la restricción.

`cities_unique_center` impide dos ciudades en pie en el mismo tile (desde `000030`, un índice único parcial `WHERE fallen_at IS NULL`). Hasta E31 la regla "un jugador tiene exactamente una ciudad" se validaba sólo en el dominio, porque el multi-ciudad es una evolución prevista; desde `000030` la impone la base sobre las ciudades **en pie**, con el índice único parcial `cities_one_standing_per_owner` (INV-CITY-020, §16.19), y una ciudad caída se queda como fila. `cities_owner_idx` sigue siendo un índice normal, no único, y `CityRepo.GetByOwner` devuelve la ciudad en pie (`AND fallen_at IS NULL`). **Precisión (2026-11-24, [SPEC-MULTI-CITY](../specs/multi-city.md)):** desde `000031` el índice es por dueño y hueco: un jugador tiene una o dos ciudades en pie ([INV-CITY-022](../invariants/city.md#inv-city-022), §16.20), y `GetByOwner` devuelve la capital, la de id menor.

La parte de `INV-CITY-001` que sí es estructural —"exactamente **un** owner"— la garantizan `owner_player_id uuid NOT NULL REFERENCES players (id) ON DELETE CASCADE` y el hecho de que la columna sea escalar. Aviso de deriva: la ficha de [`INV-CITY-001`](../invariants/city.md) nombra un `uq_cities_owner` y un `fk_cities_owner` que **no existen** con esos nombres en la migración `000001`; los nombres reales son la restricción de clave foránea implícita de la columna y `cities_owner_idx`, que no es único.

`cities` **no** tiene `chunk_x` / `chunk_y`: la desnormalización de chunk sólo existe en `units`, que es la tabla que el interest management consulta por rango espacial. Una ciudad se localiza por su dueño, no por su chunk.

---

## 9. `units`

**MVP: activa.** Entidad móvil del mundo. El único `unit_type` del MVP es `VILLAGER` (hp 40, 600 ms/tile). `TOWN_CENTER` es un *building*, no una unidad, y no vive en esta tabla.

```sql
CREATE TABLE units (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    player_id  uuid        NOT NULL REFERENCES players (id) ON DELETE CASCADE,
    city_id    bigint      REFERENCES cities (id) ON DELETE SET NULL,
    unit_type  text        NOT NULL,
    x          integer     NOT NULL,
    y          integer     NOT NULL,
    hp         integer     NOT NULL CHECK (hp >= 0),
    max_hp     integer     NOT NULL CHECK (max_hp > 0),
    status     text        NOT NULL DEFAULT 'IDLE',
    chunk_x    integer     NOT NULL,
    chunk_y    integer     NOT NULL,
    loot       integer     NOT NULL DEFAULT 0,      -- desde 000007 (RN-COMBAT-010)
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT units_status_valid
        CHECK (status IN ('IDLE', 'MOVING', 'GARRISONED', 'HIDDEN', 'WORKING', 'DEAD')),  -- WORKING desde 000006
    -- INV-UNIT-004: hp nunca supera max_hp.
    CONSTRAINT units_hp_within_max CHECK (hp <= max_hp),
    -- Desde 000007: el botín no es negativo, e INV-COMBAT-001 ata la muerte a la vida.
    CONSTRAINT units_loot_non_negative CHECK (loot >= 0),
    CONSTRAINT units_dead_iff_zero_hp CHECK ((status = 'DEAD') = (hp = 0))
);

CREATE TRIGGER units_set_updated_at
    BEFORE UPDATE ON units
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

CREATE INDEX units_player_idx ON units (player_id) WHERE status <> 'DEAD';
CREATE INDEX units_city_idx   ON units (city_id)   WHERE city_id IS NOT NULL;
-- Consulta del snapshot: todas las unidades vivas de un chunk.
CREATE INDEX units_chunk_idx  ON units (chunk_x, chunk_y) WHERE status <> 'DEAD';
```

| Columna | Tipo | Semántica |
|---|---|---|
| `player_id` | `uuid` FK CASCADE | Dueño. Base de la validación `UNIT_NOT_OWNED` |
| `city_id` | `bigint` FK SET NULL, anulable | Ciudad de origen / hogar. `SET NULL` porque una unidad puede sobrevivir a la destrucción de su ciudad; nunca se borra una unidad en cascada desde `cities` |
| `unit_type` | `text` | `VILLAGER` y, desde E2, `WARRIOR`. **Sin `CHECK` de dominio**: el catálogo de tipos vive en `internal/domain/unit` y `unit.Lookup` rechaza un tipo desconocido antes de que llegue a la base. Añadir un tipo no exige migración |
| `x`, `y` | `integer` | **Posición consolidada.** Autoritativa sólo cuando `status <> 'MOVING'`. Durante un movimiento la posición autoritativa se deriva de la polilínea (§10); esta columna es entonces el último punto volcado por el flush periódico |
| `hp`, `max_hp` | `integer` + CHECK | `VILLAGER`: 40/40; `WARRIOR`: 60/60. `hp >= 0`, `max_hp > 0` y `units_hp_within_max` materializa `INV-UNIT-004`; `units_dead_iff_zero_hp` (desde `000007`), `INV-COMBAT-001`. El `hp` de una herida llega en el volcado periódico (ADR-024 §2) |
| `loot` | `integer` + CHECK | Desde `000007`: el botín que carga un `WARRIOR` hasta depositarlo (`RN-COMBAT-010`). La carga de un aldeano vive en `unit_tasks.carrying`. Llega en el volcado; la transacción de muerte lo pone a 0 en la víctima |
| `status` | `text` + CHECK | `IDLE`, `MOVING`, `GARRISONED`, `HIDDEN`, `WORKING`, `DEAD`. `MOVING` implica un `unit_movements` `ACTIVE` (`INV-UNIT-005`); `WORKING` (desde `000006`) implica una fila de `unit_tasks` en fase `WORKING` (`INV-ECON-003`) |
| `chunk_x`, `chunk_y` | `integer` | Chunk desnormalizado para interest management, calculado por la aplicación como `x / chunk_size` (no `x >> 5`: `EO_CHUNK_SIZE` es configuración y no tiene por qué ser potencia de dos). Es el índice espacial del MVP; ver [indexing.md](./indexing.md) |

`units` **no** tiene `version`, ni `base_ms_per_tile`, ni `position_time_ms`. Las tres se consideraron y ninguna se materializó:

- **`version`**: el único escritor concurrente de estas filas es el lote de flush, de un solo escritor por construcción (§3, regla 5).
- **`base_ms_per_tile`**: el coste temporal por tile es una propiedad del **tipo** de unidad, no de la instancia, y vive en el catálogo de `internal/domain/unit` (`VILLAGER` = 600 ms/tile). La recuperación tras un crash no lo necesita: la polilínea ya está persistida en `unit_movements.path` con sus `tMs` calculados, así que reconstruir la posición no vuelve a calcular duración alguna.
- **`position_time_ms`**: no hace falta un instante asociado a `(x, y)` porque la ambigüedad que resolvería no existe. Si la unidad tiene un movimiento `ACTIVE`, la posición autoritativa es la derivada de la polilínea y la columna se ignora; si no lo tiene, la columna es la posición y punto.

**Persistencia.** Alta de unidad: dentro de la transacción de alta del jugador. `x`, `y`, `chunk_x`, `chunk_y`, `status`: dirty-set y flush cada `EO_PERSISTENCE_FLUSH_INTERVAL_TICKS = 50` ticks (5 s a 10 Hz) mediante un único `UPDATE ... FROM unnest(...)`; ver [persistence-strategy.md](./persistence-strategy.md). `hp` no cambia en el MVP porque no hay combate, y por eso la sentencia del flush **no lo incluye**: escribe exactamente `x`, `y`, `status`, `chunk_x` y `chunk_y`.

---

## 10. `unit_movements`

**MVP: activa.** Persiste la polilínea temporizada de cada orden de movimiento. Es la tabla que hace que el mundo sobreviva a un reinicio del proceso sin replay de ticks.

```sql
CREATE TABLE unit_movements (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    unit_id         bigint      NOT NULL REFERENCES units (id) ON DELETE CASCADE,
    -- [{"x":int,"y":int,"tMs":int}, ...] — el primer waypoint es el origen con tMs = 0.
    path            jsonb       NOT NULL,
    target_x        integer     NOT NULL,
    target_y        integer     NOT NULL,
    start_time_ms   bigint      NOT NULL,
    arrival_time_ms bigint      NOT NULL,
    status          text        NOT NULL DEFAULT 'ACTIVE',
    finished_at     timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_at      timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT unit_movements_status_valid
        CHECK (status IN ('ACTIVE', 'COMPLETED', 'CANCELLED', 'FAILED')),
    CONSTRAINT unit_movements_time_ordered
        CHECK (arrival_time_ms >= start_time_ms),
    CONSTRAINT unit_movements_path_is_array
        CHECK (jsonb_typeof(path) = 'array' AND jsonb_array_length(path) >= 1)
);

CREATE TRIGGER unit_movements_set_updated_at
    BEFORE UPDATE ON unit_movements
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();

-- Garantía física de INV-MOVE-001.
CREATE UNIQUE INDEX unit_movements_one_active_per_unit
    ON unit_movements (unit_id)
    WHERE status = 'ACTIVE';

-- Consulta de arranque: rehidratar todos los movimientos vivos, en orden estable.
CREATE INDEX unit_movements_active_idx
    ON unit_movements (arrival_time_ms, id)
    WHERE status = 'ACTIVE';
```

| Columna | Tipo | Semántica |
|---|---|---|
| `unit_id` | `bigint` FK CASCADE | Unidad que se mueve. Es la única FK de la tabla: no hay `player_id` desnormalizado, porque toda consulta por jugador pasa antes por `units`, que ya está indexada por `player_id` |
| `path` | `jsonb` | **Polilínea temporizada**: `[{"x":int,"y":int,"tMs":int}, ...]`. `tMs` es el offset en milisegundos desde `start_time_ms` en que la unidad **alcanza** ese tile. El primer elemento es el origen con `tMs = 0` |
| `target_x`, `target_y` | `integer` | Destino solicitado. El origen no se duplica en columnas: es el waypoint `tMs = 0` de `path` |
| `start_time_ms` | `bigint` | Instante de inicio en epoch ms, del `Clock` inyectado |
| `arrival_time_ms` | `bigint` | `start_time_ms + tMs` del último waypoint. Materializado para poder consultar y ordenar por rango sin abrir el JSON |
| `status` | `text` + CHECK | `ACTIVE`, `COMPLETED`, `CANCELLED`, `FAILED` |
| `finished_at` | `timestamptz` | Instante de cierre, escrito como `now()` junto al estado terminal. `NULL` mientras `ACTIVE`. **El instante de mundo en que el movimiento debía terminar es `arrival_time_ms`**, no esta columna: `finished_at` sólo dice cuándo lo escribió el proceso |

No hay `cancel_reason` en la tabla. El motivo de cancelación (`REPLACED`, `CANCELLED_BY_PLAYER`, `PATH_BLOCKED`, `UNIT_DEAD`, `SERVER`) viaja en el mensaje `unit.movement.cancelled` y **no sobrevive al reinicio**: la fila conserva el hecho (`status = 'CANCELLED'`, `finished_at`) pero no su causa. Es una omisión consciente — nadie consulta el porqué de una cancelación tras un reinicio — y no una columna olvidada.

Tampoco hay `request_id`: la deduplicación del MVP vive entera en Redis (`idem:{playerId}:{requestId}`, `SETNX`), y correlacionar un movimiento con la petición que lo originó se hace por el `request_id` del log estructurado.

Sobre `unit_movements_path_is_array`: el `CHECK` exige un array **no vacío**, es decir `>= 1` waypoint, exactamente lo mismo que `movement.Validate` rechaza en el dominio (`ErrEmptyPath`). Que la base admita una polilínea de un solo waypoint no es una fisura: la simulación nunca crea una, porque cuando el destino coincide con la posición actual acepta la orden **sin crear movimiento**. Endurecer el `CHECK` a `>= 2` bloquearía un caso que el dominio ya no produce, a cambio de una migración sobre la tabla que más crece.

Sobre `unit_movements_time_ordered`: el `CHECK` es `arrival_time_ms >= start_time_ms`, no `>`. La igualdad es alcanzable sólo por una polilínea de un waypoint, es decir por el caso que el párrafo anterior describe.

Ejemplo de `path` (villager, 600 ms/tile base, un tramo ortogonal sobre GRASSLAND y uno diagonal sobre FOREST):

```json
[
  { "x": 10, "y": 10, "tMs": 0 },
  { "x": 11, "y": 10, "tMs": 600 },
  { "x": 12, "y": 11, "tMs": 1958 }
]
```

El segundo tramo es diagonal hacia FOREST: `600 × 1.6 = 960` ms ortogonales, y el factor diagonal en punto fijo da `(960 × 1414214 + 500000) / 1000000 = 1358` ms — cada segmento se redondea al milisegundo más cercano **antes** de acumularse, así que el waypoint final queda en `600 + 1358 = 1958`. El detalle del cálculo y del pathfinding vive en [../specs/movement.md](../specs/movement.md); aquí sólo importa que la columna es la salida ya calculada, no una entrada del cliente.

### 10.1 `unit_movements_one_active_per_unit` es la garantía física de INV-MOVE-001

`INV-MOVE-001` dice: *una unidad tiene como máximo un movimiento `ACTIVE`*. Ese invariante puede violarse por dos caminos que ninguna validación en memoria cubre por sí sola: dos comandos `unit.move` de la misma unidad procesados por transacciones concurrentes, y un reintento tras un fallo parcial que reinserta un movimiento que ya existía.

El índice único **parcial** lo hace imposible a nivel de almacenamiento. Es parcial (`WHERE status = 'ACTIVE'`) por una razón esencial: la unicidad debe aplicarse sólo al estado vivo. Una unidad acumula decenas de movimientos `COMPLETED` y `CANCELLED` a lo largo de su vida; un `UNIQUE (unit_id)` total los prohibiría y destruiría el historial. Con el predicado, el índice sólo contiene las filas vivas — como mucho una por unidad, es decir un índice diminuto y con altísima tasa de aciertos en caché — y las filas terminales ni siquiera entran en él.

La secuencia canónica de una nueva orden, **dentro de una sola transacción** (`GameStore.PersistMovementStart` → `MovementRepo.Start`):

```sql
BEGIN;

-- 1. Cancelar el movimiento activo previo, si lo hay. RETURNING devuelve su id
--    (o ninguna fila, que es el caso normal).
UPDATE unit_movements
   SET status = 'CANCELLED', finished_at = now()
 WHERE unit_id = $1 AND status = 'ACTIVE'
 RETURNING id;

-- 2. Insertar el nuevo, con el id que asignó la simulación.
INSERT INTO unit_movements
    (id, unit_id, path, target_x, target_y, start_time_ms, arrival_time_ms, status)
OVERRIDING SYSTEM VALUE
VALUES ($1, $2, $3, $4, $5, $6, $7, 'ACTIVE');

-- 3. La unidad queda MOVING en su origen.
UPDATE units SET x = …, y = …, chunk_x = …, chunk_y = …, status = 'MOVING' WHERE id = $2;

COMMIT;
```

Las operaciones van juntas **por necesidad**: si se hicieran por separado, entre una y otra la unidad tendría dos movimientos `ACTIVE`, o estaría `MOVING` sin movimiento que la respalde. El cierre es simétrico: cierra la fila y deja la unidad `IDLE` en su tile final, en una transacción ([ADR-013](../decisions/ADR-013-persistence-pipeline.md)). `units` no necesita `version`: el único escritor es el game loop, y la cola ejecuta en orden las escrituras de una misma unidad.

> **`unit_movements.id` lo asigna la simulación.** La columna sigue siendo `GENERATED ALWAYS AS IDENTITY`, pero el Game Server inserta siempre con `OVERRIDING SYSTEM VALUE` y un id propio, por encima del máximo leído al arrancar. Su secuencia queda desfasada y no se usa: un `INSERT` manual sin id chocaría con ids ya asignados.

Si dos transacciones concurrentes intentan esto, la segunda bloquea en el índice único y termina abortando con `23505` (`unique_violation`) o con un conflicto de serialización. El trabajo se reintenta hasta **3 veces**, con una espera creciente de 200 ms por número de intento, en la cola de persistencia; si se agotan, se ejecuta la compensación `OnPermanentFailure` del trabajo. Para un inicio de movimiento, esa compensación vuelve a entrar en el loop por el canal de comandos —el worker no puede mutar el mundo desde otra goroutine— y la simulación detiene la unidad ([ADR-013](../decisions/ADR-013-persistence-pipeline.md) §2.4, `TestUnInicioQueNoSePersisteDetieneLaUnidad`). Nunca se resuelve borrando el índice.

**Recuperación tras crash.** Al arrancar se cargan todos los movimientos `ACTIVE` con `MovementRepo.ListActive` (§2.3 de [indexing.md](./indexing.md)). Para cada uno, `simulation.Hydrate` decide: si `arrival_time_ms <= now_ms`, el movimiento se completa —la unidad aparece en el último waypoint, vuelve a `IDLE` y la fila se cierra como `COMPLETED`—; si sigue en curso, se reanuda desde la polilínea calculando la posición como el último waypoint con `tMs <= now_ms - start_time_ms`; y si la polilínea es inválida —o su unidad ya no existe— la fila se cierra como `FAILED` y **la unidad se queda en su última posición consolidada**, sin teletransportarse a ninguna parte por un dato dudoso. El cierre de esas filas lo aplica `GameStore.FinishRecoveredMovements` antes de arrancar el loop, una transacción por movimiento que escribe `status` + `finished_at = now()` en la fila y deja la unidad `IDLE` en su tile.

---

## 11. `world_state`

**MVP: activa.** Fila única con los parámetros del mundo instanciado y el reloj de simulación.

```sql
CREATE TABLE world_state (
    id           smallint    PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    seed         bigint      NOT NULL,
    width        integer     NOT NULL CHECK (width > 0),
    height       integer     NOT NULL CHECK (height > 0),
    chunk_size   integer     NOT NULL CHECK (chunk_size > 0),
    -- Origen temporal de la simulación: tickTime = epoch_ms + tick*tickDurationMs.
    epoch_ms     bigint      NOT NULL,
    current_tick bigint      NOT NULL DEFAULT 0 CHECK (current_tick >= 0),
    created_at   timestamptz NOT NULL DEFAULT now(),
    updated_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TRIGGER world_state_set_updated_at
    BEFORE UPDATE ON world_state
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
```

| Columna | Tipo | Semántica |
|---|---|---|
| `id` | `smallint` PK `DEFAULT 1` + CHECK `= 1` | Patrón singleton: el `CHECK` hace físicamente imposible una segunda fila. Preferible a una tabla sin PK con un trigger contador |
| `seed` | `bigint` | Valor efectivo de `EO_WORLD_SEED` (20260909 por defecto) usado para generar el terreno. Se persiste para que el mundo sea auditable y regenerable |
| `width`, `height` | `integer` CHECK `> 0` | Valores efectivos de `EO_WORLD_WIDTH` / `EO_WORLD_HEIGHT` (512 × 512 en MVP) |
| `chunk_size` | `integer` CHECK `> 0` | Valor efectivo de `EO_CHUNK_SIZE` (32). Con 512/32 resultan 16 chunks por fila y 256 chunks totales |
| `epoch_ms` | `bigint` | Origen del reloj de simulación. `tickTime = epoch_ms + tickNumber * tickDurationMs`. Se fija una sola vez, en el bootstrap del mundo, y **nunca se modifica**: cambiarlo reinterpretaría todo `unit_movements` |
| `current_tick` | `bigint` DEFAULT 0, CHECK `>= 0` | Último tick persistido. Lo escribe `WorldRepo.SaveTick` **una sola vez, en el apagado ordenado**, nunca dentro del tick, y al arrancar es sólo un suelo: el contador se reancla al reloj, `max(current_tick, (ahora − epoch_ms) / período)` ([ADR-015](../decisions/ADR-015-tick-continuity.md)), así que una caída no lo hace retroceder. Ninguna regla de gameplay depende del número de tick: las posiciones y los plazos se calculan con instantes en epoch ms (`start_time_ms`, `arrival_time_ms`, `Clock.NowMs()`) |

**La alineación mundo/chunk no es un `CHECK`.** Que `width` y `height` sean múltiplos exactos de `chunk_size` lo valida `Config.Load()` al arrancar, junto al resto de validaciones cruzadas (`EO_TICK_RATE_HZ` divide a 1000, `EO_PRESENCE_HEARTBEAT_SECONDS < EO_PRESENCE_TTL_SECONDS`, …), y el proceso no arranca si falla. Ponerlo también en el esquema duplicaría la regla en dos sitios; la configuración tiene un solo dueño.

**Coherencia mundo persistido / configuración.** `WorldRepo.LoadOrInit` compara `seed`, `width`, `height` y `chunk_size` de la fila con la configuración actual y **falla el arranque** si difieren: arrancar con otra semilla o con otras dimensiones dejaría unidades sobre terreno que no existe. No se autocorrige nada.

---

## 12. `world_chunks`

**MVP: activa.** Terreno base persistido por chunk. **No es la fuente primaria**: el mapa se regenera desde `world_state.seed` en cada arranque, y esta tabla existe para auditoría (comparar byte a byte lo generado con lo persistido, `INV-WORLD-005`) y para permitir en el futuro mapas editados a mano que ya no deriven de una semilla.

```sql
CREATE TABLE world_chunks (
    chunk_x    integer     NOT NULL CHECK (chunk_x >= 0),
    chunk_y    integer     NOT NULL CHECK (chunk_y >= 0),
    terrain    bytea       NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (chunk_x, chunk_y)
);
```

| Columna | Tipo | Semántica |
|---|---|---|
| `chunk_x`, `chunk_y` | `integer` (PK compuesta) + CHECK `>= 0` | Clave natural del chunk: `chunkX = x / chunk_size`, `chunkY = y / chunk_size`. La PK compuesta es también el índice de lectura del chunk |
| `terrain` | `bytea` | `chunk_size²` bytes —**1024 con `EO_CHUNK_SIZE=32`**—, un byte por tile con el valor de `TerrainType` (GRASSLAND 0, FOREST 1, HILL 2, MOUNTAIN 3, WATER 4, ROAD 5). Orden row-major: el tile local `(lx, ly)` está en el offset `ly * chunk_size + lx` |

No hay `CHECK (octet_length(terrain) = 1024)` ni columna `chunk_id`, y ambas ausencias son deliberadas: el `CHECK` congelaría `EO_CHUNK_SIZE` en el esquema, y `chunk_id` (`chunkY * chunksPerRow + chunkX`) depende de `EO_WORLD_WIDTH / EO_CHUNK_SIZE`, con el mismo problema. La verificación del tamaño la hace `WorldRepo.LoadTerrain`, que compara cada `terrain` con `chunk_size²` leído de `world_state` y falla la carga si no cuadra — y verifica además que estén **todos** los chunks esperados.

Tampoco hay `generated_from_seed` por fila: la semilla del mundo es única y vive en `world_state.seed`; repetirla en 256 filas sería redundancia sin lector.

La escritura es un **`COPY`** de todos los chunks a la vez (`WorldRepo.SaveChunks`), una sola vez, cuando el mundo se genera por primera vez. Después el terreno es inmutable y sólo se lee.

La capa de **ocupación** (murallas, ciudades, bloqueo dinámico) **no** vive aquí: no muta el terreno base. Es un overlay en memoria reconstruible desde `cities`. Persistir el bloqueo dentro de `terrain` haría imposible distinguir "montaña" de "hay una muralla".

---

## 13. `sessions`

**MVP: creada, todavía sin escritor.** Registro durable de conexiones WebSocket, pensado como historial y auditoría, no como estado caliente. Hoy la sesión viva vive en RAM (el `Hub`) y en Redis (`presence:player:{playerId}`, TTL 30 s), y **el Game Server aún no inserta filas aquí**.

```sql
CREATE TABLE sessions (
    id             uuid        PRIMARY KEY,
    player_id      uuid        NOT NULL REFERENCES players (id) ON DELETE CASCADE,
    connected_at   timestamptz NOT NULL DEFAULT now(),
    disconnected_at timestamptz,
    remote_addr    text,
    client_version text
);

CREATE INDEX sessions_player_idx ON sessions (player_id, connected_at DESC);
```

| Columna | Tipo | Semántica |
|---|---|---|
| `id` | `uuid` PK | `session_id` de los logs estructurados. Lo genera el servidor al aceptar el `session.hello`, igual que `players.id` |
| `player_id` | `uuid` FK CASCADE | Dueño de la conexión |
| `connected_at` | `timestamptz` DEFAULT `now()` | Instante de aceptación del `session.hello` |
| `disconnected_at` | `timestamptz` | Cierre de la conexión. `NULL` mientras está abierta. Cerrar las filas que quedaron abiertas tras un reinicio es trabajo pendiente: hoy, al no haber escritor, tampoco hay filas huérfanas que cerrar |
| `remote_addr` | `text` | IP de origen, como texto (no `inet`: no se hace ninguna consulta por rango de red). Dato personal, sujeto a la política de retención de [migrations.md](./migrations.md#8-retención) |
| `client_version` | `text` | Versión declarada por el cliente, para diagnóstico |

No hay columna `jti`. La defensa anti-replay del game ticket es **exclusivamente** `ticket:jti:{jti}` en Redis, consumido con `SETNX` y TTL 120 s. Documentar aquí una segunda línea de defensa en PostgreSQL describiría una protección que no existe.

Tampoco hay `close_code`: el código de cierre WebSocket (`1000` normal, o los de aplicación `4400`, `4401`, `4403`, `4408`, `4429`, `4500`) queda en el log estructurado.

Ninguna decisión de gameplay lee esta tabla. La transición `ONLINE → OFFLINE_PENDING` la decide el game loop en RAM comparando contra `DisconnectGrace`, no una consulta a `sessions` ni la expiración de una clave de Redis.

---

## 14. `idempotency_keys` (eliminada)

**Eliminada por la migración `000004_drop_idempotency_keys`** ([ADR-014](../decisions/ADR-014-command-idempotency.md)). La creaba `000001` como
deduplicación durable de comandos, respaldo del registro de Redis, y ninguna ruta llegó a escribirla.

La deduplicación vigente es `idem:{playerId}:{requestId}` en Redis, con TTL de 300 s, reservada con `SETNX`
antes de ejecutar; si Redis no responde, el comando se ejecuta igualmente. Un comando futuro cuyo efecto
durable no se pueda repetir sin daño guardará su `requestId` **en la fila de su efecto**, con una restricción
`UNIQUE` y en la misma transacción: la idempotencia queda atada al dato que protege. El `.down.sql` de
`000004` recrea la tabla tal como estaba.

---

## 15. Tablas creadas con lógica diferida

Se crean en el MVP; el Game Server del MVP no ejecuta reglas sobre ellas.

### 15.1 `territories`

Geometría rectangular. No se usa PostGIS: un rectángulo alineado a ejes se compara con cuatro enteros.

```sql
CREATE TABLE territories (
    id                 bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name               text        NOT NULL,
    min_x              integer     NOT NULL,
    min_y              integer     NOT NULL,
    max_x              integer     NOT NULL,
    max_y              integer     NOT NULL,
    type               text        NOT NULL DEFAULT 'PLAINS',
    resource_modifiers jsonb       NOT NULL DEFAULT '{}'::jsonb,
    created_at         timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT territories_bounds_ordered CHECK (min_x <= max_x AND min_y <= max_y)
);
```

| Columna | Semántica |
|---|---|
| `name` | Nombre del territorio |
| `min_x`, `min_y`, `max_x`, `max_y` | Rectángulo inclusivo en coordenadas de tile. El `CHECK` sólo exige que el rectángulo esté bien ordenado; el límite superior lo valida el dominio contra `world_state` |
| `type` | Tipo de terreno dominante, `PLAINS` por defecto. Sin `CHECK`: el catálogo de tipos aún no está cerrado |
| `resource_modifiers` | Multiplicadores de recurso, data-driven como `civilizations.traits`. `{}` mientras la mecánica esté diferida |

### 15.2 `territory_control`

Separada de `territories` por decisión canónica: la geometría es estable, el control cambia. Mezclarlas convertiría cada cambio de dueño en un `UPDATE` sobre la fila de geometría y complicaría el historial futuro.

```sql
CREATE TABLE territory_control (
    territory_id   bigint      PRIMARY KEY REFERENCES territories (id) ON DELETE CASCADE,
    owner_type     text        NOT NULL DEFAULT 'NONE',
    owner_id       text,
    control_points integer     NOT NULL DEFAULT 0 CHECK (control_points >= 0),
    contested      boolean     NOT NULL DEFAULT false,
    captured_at    timestamptz,
    -- Concurrencia optimista. Añadida por la migración 000003, NO por 000001.
    version        integer     NOT NULL DEFAULT 0,
    updated_at     timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT territory_control_owner_type_valid
        CHECK (owner_type IN ('NONE', 'PLAYER', 'CLAN', 'FACTION')),
    -- Un dueño distinto de NONE exige identificador; NONE exige que no lo haya.
    CONSTRAINT territory_control_owner_consistency
        CHECK ((owner_type = 'NONE' AND owner_id IS NULL) OR (owner_type <> 'NONE' AND owner_id IS NOT NULL))
);

CREATE TRIGGER territory_control_set_updated_at
    BEFORE UPDATE ON territory_control
    FOR EACH ROW EXECUTE FUNCTION set_updated_at();
```

| Columna | Semántica |
|---|---|
| `territory_id` | PK **y** FK a la vez: exactamente una fila de control por territorio, sin `id` sustituta ni `UNIQUE` añadido |
| `owner_type` | `NONE`, `PLAYER`, `CLAN` o `FACTION`. Es la pieza que permite introducir clanes e influencia de facción sin migrar destructivamente: el dueño es polimórfico desde el primer día |
| `owner_id` | Identificador del dueño **como texto**, porque un `uuid` de jugador y un `bigint` de clan no caben en la misma columna tipada. `territory_control_owner_consistency` garantiza el acoplamiento con `owner_type`: `NONE` ⟺ `owner_id IS NULL` |
| `control_points` | Progreso de captura, CHECK `>= 0`. Regla de acumulación: **TBD (fuera de MVP)** |
| `contested` | Marca de territorio disputado |
| `captured_at` | Instante de la última captura |
| `version` | Concurrencia optimista, igual que en `cities`. Todo cambio de dueño lleva `WHERE version = $esperada`, así que dos fundaciones simultáneas sobre el mismo territorio no pueden ganar las dos |

**El bloque de arriba es el estado ACTUAL de la tabla, no el de la migración 000001.** `version` la añade
[`000003_territory_control_version`](../../services/game-server/migrations/000003_territory_control_version.up.sql):
la spec de territorio la exigía desde el principio y `000001` la omitió. Una migración publicada no se
reescribe, así que la corrección va en una migración nueva.

La contrapartida de que `owner_id` sea `text` es que **no hay clave foránea hacia `players`**: la integridad referencial del dueño la sostiene el dominio, no la base. Es el precio consciente del polimorfismo.

### 15.3 `safe_zones`

```sql
CREATE TABLE safe_zones (
    id         bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name       text        NOT NULL,
    zone_type  text        NOT NULL,
    min_x      integer     NOT NULL,
    min_y      integer     NOT NULL,
    max_x      integer     NOT NULL,
    max_y      integer     NOT NULL,
    created_at timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT safe_zones_type_valid CHECK (zone_type IN ('DENSE_FOREST', 'CAVERN')),
    CONSTRAINT safe_zones_bounds_ordered CHECK (min_x <= max_x AND min_y <= max_y)
);
```

`DENSE_FOREST` se ancla sobre terreno FOREST y `CAVERN` sobre terreno adyacente a MOUNTAIN, pero esa coherencia **no** se impone con un `CHECK` (requeriría leer `world_chunks`). La aplica el servidor tile a tile al construir el índice en RAM: el rectángulo es sólo una caja, y la zona real es la parte de la caja que cumple el predicado de su tipo. La contención en el mundo tampoco es un `CHECK`, porque las dimensiones son configuración: una zona que se sale del mundo se descarta al cargar. La seguridad efectiva de un tile la calcula y valida siempre el servidor.

### 15.4 `treaties`

```sql
CREATE TABLE treaties (
    id               bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    player_a_id      uuid        NOT NULL REFERENCES players (id) ON DELETE CASCADE,
    player_b_id      uuid        NOT NULL REFERENCES players (id) ON DELETE CASCADE,
    treaty_type      text        NOT NULL,
    status           text        NOT NULL DEFAULT 'PROPOSED',
    allows_garrison  boolean     NOT NULL DEFAULT false,
    proposed_at      timestamptz NOT NULL DEFAULT now(),
    accepted_at      timestamptz,
    expires_at       timestamptz,
    broken_at        timestamptz,

    CONSTRAINT treaties_type_valid CHECK (treaty_type IN ('NON_AGGRESSION', 'ALLIANCE', 'TRADE')),
    CONSTRAINT treaties_status_valid CHECK (status IN ('PROPOSED', 'ACTIVE', 'EXPIRED', 'BROKEN')),
    -- Un jugador no firma tratados consigo mismo.
    CONSTRAINT treaties_distinct_players CHECK (player_a_id <> player_b_id),
    -- Orden canónico del par: evita duplicados A-B / B-A.
    CONSTRAINT treaties_canonical_pair CHECK (player_a_id < player_b_id)
);

-- Como máximo un tratado vigente de cada tipo entre dos jugadores.
CREATE UNIQUE INDEX treaties_one_active_per_pair_and_type
    ON treaties (player_a_id, player_b_id, treaty_type)
    WHERE status = 'ACTIVE';
```

| Columna | Semántica |
|---|---|
| `player_a_id`, `player_b_id` | Las dos partes, en **orden canónico**: `treaties_canonical_pair` exige `player_a_id < player_b_id`. Quién propuso y quién recibió no se guarda: el par es simétrico, y normalizarlo en las columnas es lo que permite que el índice único sea un B-tree trivial sobre tres columnas en vez de un índice sobre `LEAST`/`GREATEST` |
| `treaty_type` | `NON_AGGRESSION`, `ALLIANCE`, `TRADE` |
| `status` | `PROPOSED`, `ACTIVE`, `EXPIRED`, `BROKEN`. **Sólo `ACTIVE` habilita garrison** |
| `allows_garrison` | Flag independiente del tipo: un `ALLIANCE` puede no permitir guarnición |
| `proposed_at`, `accepted_at`, `expires_at`, `broken_at` | Las cuatro marcas del ciclo de vida, todas `timestamptz`. Ningún `CHECK` las liga al `status`: un tratado `PROPOSED` que caduca pasa a `EXPIRED` sin haber tenido nunca `accepted_at`, y ésa es una transición legítima que una restricción de coherencia habría hecho imposible de representar sin falsear la auditoría |

El índice único parcial `treaties_one_active_per_pair_and_type` impedía dos tratados `ACTIVE` del mismo tipo entre los mismos dos jugadores. Es directo gracias al orden canónico del par.

**Migración `000009` (SPEC-DIPLOMACY, [ADR-027](../decisions/ADR-027-hot-treaties.md) §4).** Con los tratados en caliente la tabla gana cuatro columnas y
cambia dos reglas:

```sql
ALTER TABLE treaties
    ADD COLUMN proposed_by        uuid REFERENCES players (id) ON DELETE CASCADE,
    ADD COLUMN request_id         text,
    ADD COLUMN break_effective_at timestamptz,
    ADD COLUMN closed_at          timestamptz;
-- treaties_status_valid admite además 'REJECTED' y 'WITHDRAWN'.
-- treaties_proposer_in_pair: proposed_by IS NULL OR proposed_by IN (player_a_id, player_b_id).
DROP INDEX treaties_one_active_per_pair_and_type;
CREATE UNIQUE INDEX treaties_one_active_per_pair ON treaties (player_a_id, player_b_id) WHERE status = 'ACTIVE';
CREATE UNIQUE INDEX treaties_one_offer_per_pair  ON treaties (player_a_id, player_b_id) WHERE status = 'PROPOSED';
CREATE UNIQUE INDEX treaties_unique_request      ON treaties (proposed_by, request_id) WHERE request_id IS NOT NULL;
```

| Columna | Semántica |
|---|---|
| `proposed_by` | Quién propuso: el par canónico no lo dice. `NULL` en los tratados administrativos. Decide quién responde y quién retira ([INV-DIPLO-001](../invariants/diplomacy.md#inv-diplo-001)) |
| `request_id` | El de la orden `treaty.propose`, para que el reintento no inserte dos ofertas |
| `break_effective_at` | Con valor, el tratado está en preaviso: sigue `ACTIVE` y deja de valer en ese instante (`RN-DIPLO-004`) |
| `closed_at` | Cuándo se rechazó, retiró o caducó una oferta; de ella sale la espera tras un rechazo (`RN-DIPLO-008`) |

`treaties_one_active_per_pair` y `treaties_one_offer_per_pair` son [INV-DIPLO-002](../invariants/diplomacy.md#inv-diplo-002):
un vigente y una oferta como mucho por par, del tipo que sean. El índice por par y tipo de `000001` desaparece.

### 15.5 `garrisons`

```sql
CREATE TABLE garrisons (
    unit_id    bigint      PRIMARY KEY REFERENCES units (id) ON DELETE CASCADE,
    city_id    bigint      NOT NULL REFERENCES cities (id) ON DELETE CASCADE,
    entered_at timestamptz NOT NULL DEFAULT now()
);

CREATE INDEX garrisons_city_idx ON garrisons (city_id);
```

La tabla modela **la guarnición vigente**, no su historial: `unit_id` es la clave primaria, así que una unidad está guarnecida o no lo está, y salir de la guarnición es borrar la fila. Por eso no hay `left_at`, ni índice único parcial sobre guarniciones vivas: la PK ya lo garantiza.

Tampoco hay `treaty_id` ni `host_player_id`/`guest_player_id`. La regla que produce `TREATY_REQUIRED` —guarnecer en ciudad ajena exige un tratado `ACTIVE` que lo permita— **se valida en el dominio**, no en el esquema: exigirla con un `CHECK` habría requerido desnormalizar dos jugadores en cada fila y una FK `RESTRICT` a `treaties`, y el tratado no es una condición continua sino de entrada. La comprueba la transacción de `GarrisonRepo.Enter`, que registra en el evento `UnitGarrisoned` qué tratado la autorizó. `garrisons_city_idx` sirve la consulta natural: qué unidades hay guarnecidas en una ciudad.

`garrisons.city_id` es la **única** sede de la ciudad anfitriona: `units.city_id` sigue siendo la ciudad de origen de la unidad y no cambia al guarnecer, para que la población no viaje con ella ([ADR-017](../decisions/ADR-017-garrison-commands.md) §2.4).

### 15.6 `world_events`

**Log append-only** de eventos de dominio. Es la base de auditoría y la contraparte durable de los deltas de red.

```sql
CREATE TABLE world_events (
    id          bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_type  text        NOT NULL,
    tick        bigint      NOT NULL,
    occurred_at timestamptz NOT NULL DEFAULT now(),
    player_id   uuid        REFERENCES players (id) ON DELETE SET NULL,
    payload     jsonb       NOT NULL DEFAULT '{}'::jsonb,
    -- 000010 (SPEC-EVENT-LOG, ADR-028 §2)
    counterpart_player_id uuid REFERENCES players (id) ON DELETE SET NULL
);

CREATE INDEX world_events_type_time_idx  ON world_events (event_type, occurred_at DESC);
CREATE INDEX world_events_player_idx     ON world_events (player_id, occurred_at DESC)
    WHERE player_id IS NOT NULL;
CREATE INDEX world_events_counterpart_idx ON world_events (counterpart_player_id, occurred_at DESC)
    WHERE counterpart_player_id IS NOT NULL;
```

| Columna | Semántica |
|---|---|
| `event_type` | Nombre del evento de dominio en **pasado**. Los que se escriben hoy están en el párrafo de abajo. El movimiento y la presencia no escriben eventos por decisión ([../specs/movement.md](../specs/movement.md) §11, [../specs/presence.md](../specs/presence.md) §11). Sin `CHECK` de formato: el conjunto crece constantemente y una expresión regular en el esquema sólo añadiría una migración por cada convención nueva |
| `tick` | `tickNumber` en que ocurrió. Permite reproducir el orden exacto dentro de un mismo milisegundo |
| `occurred_at` | Instante del hecho, `now()` por defecto. **No hay `occurred_at_ms`**: el orden fino ya lo da `tick`, y nada compara este instante con aritmética entera |
| `player_id` | El jugador al que se atribuye el evento: el actor en la mayoría, la víctima en `UnitKilled`, `CityPillaged` y `UnitAttacked`, y quien propuso en los de tratado (`player_a` en los administrativos, desde `000010`). `SET NULL` para no perder el evento al borrar un jugador. El índice por jugador es parcial, porque los eventos sin jugador no se consultan por esta vía |
| `counterpart_player_id` | Desde `000010` ([ADR-028](../decisions/ADR-028-event-log-from-world-events.md) §2): el otro jugador implicado, sin cambiar lo que significa `player_id`: el autor en `UnitKilled`, `CityPillaged` y `UnitAttacked`, el otro firmante en los de tratado; `NULL` en los demás y en las filas anteriores. El registro de un jugador es `player_id = P OR counterpart_player_id = P`, con un índice parcial por cada columna |
| `payload` | Cuerpo del evento, `{}` por defecto. `jsonb` y no columnas tipadas porque cada evento tiene forma propia |

**Append-only** significa: sin `UPDATE`, sin `DELETE`, sin trigger `updated_at`. Sólo la retención por antigüedad puede borrar filas, y es una operación de mantenimiento explícita. En MVP la escriben estos tipos de evento: `PlayerBootstrapped` y `TerritoryControlChanged`, dentro de la transacción de alta; desde E1, `BuildingOrdered` (`{buildingId, cityId, type, x, y, requestId}`), `BuildingCompleted` (`{buildingId, cityId}`), `TrainingOrdered` (`{cityId, unitType, requestId}`) y `UnitTrained` (`{cityId, unitId}`), cada uno en la transacción de su hecho; `UnitGarrisoned` (`{unitId, cityId, cancelledMovement, treatyId?}`) y `UnitUngarrisoned` (`{unitId, x, y}`), en la transacción de entrada y de salida de una guarnición ([ADR-017](../decisions/ADR-017-garrison-commands.md)); los siete de tratado (`TreatyProposed`, `TreatyAccepted`, `TreatyRejected`, `TreatyWithdrawn`, `TreatyBreakAnnounced`, `TreatyBroken` y `TreatyExpired`, con `{treatyId, playerA, playerB, treatyType, status, from?, breakEffectiveAt?, atMs?, byPlayerId?}`), en la transacción de cada transición ([ADR-027](../decisions/ADR-027-hot-treaties.md)); `UnitKilled` (`{unitId, killerId, killerPlayerId, x, y, loot, lost, unitType, atMs}`), `UnitAttacked` (`{unitId, attackerId, attackerPlayerId, x, y, auto, atMs}`) y `CityPillaged` (`{cityId, attackerId, attackerPlayerId, amount, x, y, atMs}`), del combate y el saqueo; `ForestDepleted`, al agotarse un tile de bosque; e `InvariantRepaired`, uno por cada corrección de la validación de carga del arranque (`EO-119`), con `{inv_id, severity, entity, detail}` en el `payload` y el tick de arranque. El volumen se controla antes de convertir esta tabla en el bus principal. Desde E7 la lee el registro de cada jugador ([SPEC-EVENT-LOG](../specs/event-log.md)), que no la modifica: `atMs` es el instante del suceso en la simulación y `occurred_at` el de su escritura, que un reintento de la cola retrasa.

---

## 16. Economía: madera (`000006`)

**E1: activas.** Las cuatro tablas del primer slice de economía ([../specs/economy-wood.md](../specs/economy-wood.md)).
El reparto entre RAM y base, y por qué el stock se escribe por deltas, está en
[ADR-023](../decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md); los invariantes, en
[../invariants/economy.md](../invariants/economy.md).

### 16.1 `city_stocks`

```sql
CREATE TABLE city_stocks (
    city_id   bigint NOT NULL REFERENCES cities (id) ON DELETE CASCADE,
    resource  text   NOT NULL,
    amount    bigint NOT NULL DEFAULT 0,
    version   bigint NOT NULL DEFAULT 0,
    PRIMARY KEY (city_id, resource),
    CONSTRAINT city_stocks_resource_valid CHECK (resource IN ('WOOD')),  -- 000012: ('WOOD', 'STONE'); 000016: y los cuatro bienes
    CONSTRAINT city_stocks_amount_non_negative CHECK (amount >= 0),
    CONSTRAINT city_stocks_version_non_negative CHECK (version >= 0)
);
```

| Columna | Semántica |
|---|---|
| `resource` | `WOOD` en E1, `STONE` desde `000012` y `WINE`, `SILK`, `SPICES` y `FURS` (los bienes de civilización) desde `000016`. El dominio cerrado vive también en `economy.Resources()` |
| `amount` | Madera de la ciudad. `city_stocks_amount_non_negative` es la mitad `DB` de `INV-ECON-001` |
| `version` | Sube con cada cambio en la RAM. Toda escritura es `amount = amount + delta, version = v WHERE version < v`: un reintento no aplica dos veces el mismo delta y una escritura vieja no pisa una nueva |

La fila nace a cero en la transacción de la fundación; `000006` la creó para las ciudades que ya existían.

### 16.2 `unit_tasks`

```sql
CREATE TABLE unit_tasks (
    unit_id        bigint      PRIMARY KEY REFERENCES units (id) ON DELETE CASCADE,
    kind           text        NOT NULL,
    target_x       integer     NOT NULL,
    target_y       integer     NOT NULL,
    phase          text        NOT NULL,
    phase_until_ms bigint,
    carrying       integer     NOT NULL DEFAULT 0,
    trips_done     integer     NOT NULL DEFAULT 0,
    created_at     timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT unit_tasks_kind_valid CHECK (kind IN ('GATHER_WOOD')),  -- 000012: ('GATHER_WOOD', 'GATHER_STONE')
    CONSTRAINT unit_tasks_phase_valid CHECK (phase IN ('TO_RESOURCE', 'WORKING', 'TO_DEPOSIT')),
    CONSTRAINT unit_tasks_working_has_deadline
        CHECK ((phase = 'WORKING') = (phase_until_ms IS NOT NULL)),
    CONSTRAINT unit_tasks_carrying_non_negative CHECK (carrying >= 0),
    CONSTRAINT unit_tasks_trips_non_negative CHECK (trips_done >= 0)
);
```

La clave primaria es la unidad: «una unidad, una tarea» (`INV-ECON-003`) no se comprueba, es imposible violarlo. Los
tramos de la tarea son filas normales de `unit_movements`; la tarea sólo dice qué viene después. `phase_until_ms`
es el instante absoluto en que vence `WORKING`, el único que se persiste porque es el único que no se deduce de un
movimiento. Cada transición escribe esta fila, el tramo que cierra o abre y `units.status` en una transacción; una
orden de movimiento, `unit.cancel_move` o un tramo detenido borran la fila en la transacción que cierra el
movimiento.

### 16.3 `buildings`

```sql
CREATE TABLE buildings (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    city_id         bigint      NOT NULL REFERENCES cities (id) ON DELETE CASCADE,
    type            text        NOT NULL,
    x               integer     NOT NULL,
    y               integer     NOT NULL,
    status          text        NOT NULL,
    completes_at_ms bigint      NOT NULL,
    request_id      text        NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT buildings_type_valid CHECK (type IN ('HOUSE')),
    CONSTRAINT buildings_status_valid CHECK (status IN ('UNDER_CONSTRUCTION', 'COMPLETE')),
    CONSTRAINT buildings_unique_tile UNIQUE (x, y),
    CONSTRAINT buildings_unique_request UNIQUE (city_id, request_id)
);

-- 000011 (SPEC-COMBAT-SIEGE, ADR-029 §6): DESTROYED entra en el CHECK de
-- estado, y el único por tile pasa a valer sólo para las casas en pie, para
-- poder reconstruir en el mismo sitio.
--   buildings_status_valid CHECK (status IN ('UNDER_CONSTRUCTION', 'COMPLETE', 'DESTROYED'))
--   CREATE UNIQUE INDEX buildings_unique_tile ON buildings (x, y) WHERE status <> 'DESTROYED';

-- 000016 (SPEC-CIVILIZATION-GOODS, ADR-036 §3): el taller, y como mucho uno en
-- pie por ciudad (INV-ECON-010).
--   buildings_type_valid CHECK (type IN ('HOUSE', 'WORKSHOP'))
--   CREATE UNIQUE INDEX buildings_one_workshop_per_city ON buildings (city_id)
--       WHERE type = 'WORKSHOP' AND status <> 'DESTROYED';

-- 000025 (SPEC-CASTLE-AGE, ADR-044 §8): el castillo, y como mucho uno en pie
-- por ciudad (INV-ECON-012).
--   buildings_type_valid CHECK (type IN ('HOUSE', 'WORKSHOP', 'CASTLE'))
--   CREATE UNIQUE INDEX buildings_one_castle_per_city ON buildings (city_id)
--       WHERE type = 'CASTLE' AND status <> 'DESTROYED';

-- 000028 (SPEC-MARKETS, §16.17): el mercado. 000029 (SPEC-SIEGE-ENGINES,
-- §16.18): la muralla, una en pie por ciudad y sólo en el centro.
--   buildings_type_valid CHECK (type IN ('HOUSE', 'WORKSHOP', 'CASTLE', 'MARKET', 'WALL'))
```

| Columna | Semántica |
|---|---|
| `x`, `y` | Un tile de la zona urbana 3×3 que no es el centro (`RN-ECON-007`). Sin `CHECK` de geometría: la zona urbana se calcula desde `cities`, y eso es dominio. `buildings_unique_tile` impide dos edificios en pie en un tile. **Precisión (2026-11-19):** la muralla (`WALL`, `000029`) es la excepción: va en el centro, y lo garantiza el trigger `buildings_wall_at_center` (§16.18). **Precisión (2026-12-24):** desde `000034` es el **ancla** de uno de los ocho huecos del bloque de 7 × 7, a 0 o ±2 del centro en cada eje, y el edificio ocupa el hueco entero; `buildings_unique_tile` impide dos en pie con la misma ancla, y que dos huellas no se pisen lo garantiza el dominio, que sólo acepta anclas ([INV-CITY-027](../invariants/city.md#inv-city-027), §16.23) |
| `status` | `UNDER_CONSTRUCTION`, `COMPLETE` y, desde `000011`, `DESTROYED`: una casa derribada por un asedio conserva su fila, no se carga al arrancar y no cuenta para el límite ([ADR-029](../decisions/ADR-029-population-over-limit-and-house-destruction.md) §6) |
| `completes_at_ms` | Instante absoluto en que termina la obra, fijado al ordenar; la fase 5 lo compara con el reloj del tick (`INV-ECON-005`) |
| `request_id` | El `requestId` del `city.build` que lo encargó. Con `buildings_unique_request`, un reintento tras perder el `COMMIT` encuentra su fila y no debita dos veces ([ADR-014](../decisions/ADR-014-command-idempotency.md)) |

El índice de `buildings_unique_request` empieza por `city_id` y sirve también para listar los edificios de una
ciudad: no hay índice aparte.

### 16.4 `city_productions`

```sql
CREATE TABLE city_productions (
    city_id         bigint      PRIMARY KEY REFERENCES cities (id) ON DELETE CASCADE,
    unit_type       text        NOT NULL,
    completes_at_ms bigint      NOT NULL,
    request_id      text        NOT NULL,
    unit_id         bigint      REFERENCES units (id) ON DELETE CASCADE,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT city_productions_unit_type_valid CHECK (unit_type IN (
        'VILLAGER', 'WARRIOR',                                       -- WARRIOR desde 000007
        'LEGIONARY', 'CATAPHRACT', 'HORSE_ARCHER', 'BERSERKER',      -- desde 000024
        'RAM'))                                                      -- desde 000029
);
```

**Desde `000024`**, el trigger `city_productions_civilization_unit` (`BEFORE INSERT`) rechaza con `23514` una unidad
exclusiva que no sea `civilizations.unit` de la civilización del dueño de la ciudad, o pedida en una era con `ordinal`
menor que el de `BRONZE_AGE` (`INV-UNIT-012`); las comunes no las mira. `EconomyRepo.Train` lo devuelve como
`INVALID_TARGET`. El débito de una unidad exclusiva es de tres recursos (madera, piedra y el bien propio), un delta
versionado por recurso en la misma transacción ([ADR-043](../decisions/ADR-043-civilization-units.md) §4).

Una fila por ciudad. `unit_id` es `NULL` mientras el entrenamiento está en curso y el id del aldeano desde la
transacción que lo inserta: es lo que hace idempotente el nacimiento y lo que distingue la población reservada
(`INV-CITY-017`). La fila de una producción terminada se queda hasta el siguiente encargo de la ciudad, que la
sustituye en su transacción.

**Persistencia de las cuatro.** Ver §18 y [ADR-023](../decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md):
todo es escritura encolada salvo los depósitos, que viajan por volcado.

### 16.5 `forest_wood` (`000008`)

La madera de los tiles de bosque que alguien ha empezado a talar ([../specs/economy-forest.md](../specs/economy-forest.md),
[ADR-025](../decisions/ADR-025-forest-wood-layer.md)). El terreno no cambia: un tile sin fila está lleno.

```sql
CREATE TABLE forest_wood (
    x             integer NOT NULL,
    y             integer NOT NULL,
    remaining     integer NOT NULL,
    regrows_at_ms bigint  NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT forest_wood_pkey PRIMARY KEY (x, y),
    CONSTRAINT forest_wood_remaining_range CHECK (remaining BETWEEN 0 AND 100)
);
```

Una carga la escribe como **delta** en la transacción de la transición de la tarea, sólo si la tarea sigue en la
fase `WORKING` que la carga consume (así un reintento no descuenta dos veces). Una fila con `regrows_at_ms` vencido
cuenta como llena: la carga siguiente parte de 100 y `GREATEST` conserva la regeneración más tardía. El arranque
borra las vencidas como limpieza.

### 16.6 `hill_stone` (`000012`)

La piedra de los tiles de colina que alguien ha empezado a picar ([../specs/economy-stone.md](../specs/economy-stone.md),
[ADR-030](../decisions/ADR-030-stone-layer-and-era-advance.md) §1). La misma forma y las mismas reglas de escritura que
`forest_wood`: un tile es bosque o colina, nunca las dos cosas, y el terreno decide la tabla.

```sql
CREATE TABLE hill_stone (
    x             integer NOT NULL,
    y             integer NOT NULL,
    remaining     integer NOT NULL,
    regrows_at_ms bigint  NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT hill_stone_pkey PRIMARY KEY (x, y),
    CONSTRAINT hill_stone_remaining_range CHECK (remaining BETWEEN 0 AND 100)
);
```

### 16.7 `city_era_advances` (`000012`)

El avance de una ciudad a la era siguiente, confirmado y en curso ([ADR-030](../decisions/ADR-030-stone-layer-and-era-advance.md)
§4). No es una fila de `city_productions`: el avance no reserva población ([INV-CITY-017](../invariants/city.md#inv-city-017)).

```sql
CREATE TABLE city_era_advances (
    city_id         bigint      PRIMARY KEY REFERENCES cities (id) ON DELETE CASCADE,
    from_era        text        NOT NULL REFERENCES eras (code),
    to_era          text        NOT NULL REFERENCES eras (code),
    completes_at_ms bigint      NOT NULL,
    request_id      text        NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT city_era_advances_forward CHECK (from_era <> to_era)
);
```

El encargo la inserta en la transacción que debita todo el coste (`EraAdvanceOrdered`), idempotente por `request_id`;
el fin la borra en la transacción que cambia `cities.era` y sube `population_limit` en `cap(to) − cap(from)`, sólo si
la ciudad seguía en `from_era` (`EraAdvanced`, [INV-CITY-018](../invariants/city.md#inv-city-018)). Mientras exista,
`city.train` responde `CITY_BUSY`, y una producción en curso impide insertarla.

### 16.8 `trade_offers` y `trade_offer_lines` (`000013`)

Las ofertas de comercio «doy esto, pido aquello» entre dos jugadores ([../specs/trade.md](../specs/trade.md),
[ADR-032](../decisions/ADR-032-trade-offers-and-two-key-jobs.md) §6).

```sql
CREATE TABLE trade_offers (
    id                  bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    proposer_id         uuid        NOT NULL REFERENCES players (id),
    target_id           uuid        NOT NULL REFERENCES players (id),
    proposer_city_id    bigint      NOT NULL REFERENCES cities (id),
    target_city_id      bigint      NOT NULL REFERENCES cities (id),
    status              text        NOT NULL,
    request_id          text        NOT NULL,
    accepted_request_id text        NULL,
    created_at          timestamptz NOT NULL,
    expires_at          timestamptz NOT NULL,
    closed_at           timestamptz NULL,
    CONSTRAINT trade_offers_status_valid
        CHECK (status IN ('PROPOSED', 'ACCEPTED', 'REJECTED', 'WITHDRAWN', 'EXPIRED')),
    CONSTRAINT trade_offers_distinct_players CHECK (proposer_id <> target_id),
    CONSTRAINT trade_offers_expiry_after_creation CHECK (expires_at > created_at),
    CONSTRAINT trade_offers_closed_has_time
        CHECK ((status = 'PROPOSED') = (closed_at IS NULL)),
    CONSTRAINT trade_offers_accepted_has_request
        CHECK ((status = 'ACCEPTED') = (accepted_request_id IS NOT NULL))
);
CREATE UNIQUE INDEX trade_offers_one_pending_per_pair
    ON trade_offers (least(proposer_id, target_id), greatest(proposer_id, target_id))
    WHERE status = 'PROPOSED';
CREATE UNIQUE INDEX trade_offers_unique_request ON trade_offers (proposer_id, request_id);
CREATE INDEX trade_offers_pending_idx ON trade_offers (id) WHERE status = 'PROPOSED';

CREATE TABLE trade_offer_lines (
    offer_id bigint NOT NULL REFERENCES trade_offers (id) ON DELETE CASCADE,
    side     text   NOT NULL,
    resource text   NOT NULL,
    amount   bigint NOT NULL,
    PRIMARY KEY (offer_id, resource),
    CONSTRAINT trade_offer_lines_side_valid CHECK (side IN ('GIVE', 'WANT')),
    CONSTRAINT trade_offer_lines_resource_valid CHECK (resource IN ('WOOD', 'STONE')),
    CONSTRAINT trade_offer_lines_amount_positive CHECK (amount > 0 AND amount <= 1000000)
);
```

`trade_offers_one_pending_per_pair` es [INV-TRADE-003](../invariants/trade.md#inv-trade-003): una oferta pendiente por
par, la proponga quien la proponga. La PK de las líneas impide un recurso en los dos lados (SPEC-TRADE Q4). Aceptar
bloquea la fila, aplica los deltas versionados de los dos almacenes y la pasa a `ACCEPTED` en una transacción
([INV-TRADE-001](../invariants/trade.md#inv-trade-001)); el `CHECK` de recurso de las líneas es el de `city_stocks`, y un
recurso nuevo toca los dos.

### 16.9 `territory_claims` (`000014`)

Las reclamaciones de territorio ([../specs/territory-conquest.md](../specs/territory-conquest.md),
[ADR-034](../decisions/ADR-034-territory-claims.md) §7).

```sql
CREATE TABLE territory_claims (
    id               bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    territory_id     bigint      NOT NULL REFERENCES territories (id) ON DELETE CASCADE,
    unit_id          bigint      NOT NULL REFERENCES units (id),
    player_id        uuid        NOT NULL REFERENCES players (id),
    city_id          bigint      NOT NULL REFERENCES cities (id),
    owner_player_id  uuid        NULL REFERENCES players (id) ON DELETE SET NULL,
    x                integer     NOT NULL,
    y                integer     NOT NULL,
    started_at_ms    bigint      NOT NULL,
    completes_at_ms  bigint      NOT NULL,
    status           text        NOT NULL,
    end_reason       text        NULL,
    request_id       text        NOT NULL,
    created_at       timestamptz NOT NULL DEFAULT now(),
    ended_at         timestamptz NULL,
    CONSTRAINT territory_claims_status_valid CHECK (status IN ('ACTIVE', 'COMPLETED', 'FAILED')),
    CONSTRAINT territory_claims_after_start CHECK (completes_at_ms > started_at_ms),
    CONSTRAINT territory_claims_ended_has_time CHECK ((status = 'ACTIVE') = (ended_at IS NULL)),
    CONSTRAINT territory_claims_not_own CHECK (owner_player_id IS NULL OR owner_player_id <> player_id)
);
CREATE UNIQUE INDEX territory_claims_one_active_per_territory
    ON territory_claims (territory_id) WHERE status = 'ACTIVE';
CREATE UNIQUE INDEX territory_claims_one_active_per_unit
    ON territory_claims (unit_id) WHERE status = 'ACTIVE';
CREATE UNIQUE INDEX territory_claims_unique_request ON territory_claims (player_id, request_id);
```

`territory_claims_one_active_per_territory` es [INV-TERR-010](../invariants/territory.md#inv-terr-010). La captura
cierra la fila, comprueba la capital ([INV-TERR-011](../invariants/territory.md#inv-terr-011)), cambia
`territory_control` con su versión y mueve el `population_limit` de las dos ciudades en una transacción.
`territory_control.contested` es «hay una fila `ACTIVE`» ([INV-TERR-006](../invariants/territory.md#inv-terr-006)).

**Territorios de clan (`000021`, [SPEC-CLAN-TERRITORIES](../specs/clan-territories.md), [ADR-041](../decisions/ADR-041-clan-territories.md)).**

```sql
ALTER TABLE territory_claims ADD COLUMN clan_id bigint NULL REFERENCES clans (id);
-- territory_control_clan_owner_guard: BEFORE INSERT OR UPDATE OF owner_type, owner_id ON territory_control
-- clans_dissolve_territory_guard:     BEFORE UPDATE OF dissolved_at ON clans
```

`clan_id` es el clan para el que se reclama (nulo: para el jugador). Un territorio de clan tiene
`owner_type = 'CLAN'` y su `owner_id` es el `id` del clan en decimal, sin columna nueva en `territory_control`. Como el
dueño polimórfico no tiene clave foránea, dos triggers sostienen [INV-TERR-012](../invariants/territory.md#inv-terr-012):
`territory_control_clan_owner_guard` rechaza con `23514` un dueño `CLAN` cuyo `owner_id` no es el `id` de un clan sin
`dissolved_at` (toma su fila con `FOR UPDATE`), y `clans_dissolve_territory_guard` rechaza fijar `dissolved_at` mientras
quede algún territorio a nombre del clan. La salida del último miembro libera antes sus territorios en su misma
transacción (`owner_type = 'NONE'`, `version + 1`). La captura para un clan comprueba con el candado del clan que quien
reclamó tiene una estancia abierta en él ([INV-CLAN-004](../invariants/clans.md#inv-clan-004)). El `.down.sql` libera
los territorios de clan antes de quitar los triggers y la columna.

---

### 16.10 Bienes de civilización (`000016`)

Los bienes de civilización ([../specs/civilization-goods.md](../specs/civilization-goods.md),
[ADR-036](../decisions/ADR-036-civilization-goods.md) §7). Cuatro recursos nuevos en `city_stocks` y en
`trade_offer_lines` (con su fila a cero para cada ciudad que ya existía), `WORKSHOP` en `buildings` (§16.3),
qué bien es de qué civilización y la elaboración en curso de cada taller:

```sql
ALTER TABLE civilizations ADD COLUMN good text;   -- WINE, SILK, SPICES, FURS para ROMAN, BYZANTINE, PERSIAN, NORSE
ALTER TABLE civilizations ALTER COLUMN good SET NOT NULL;
ALTER TABLE civilizations ADD CONSTRAINT civilizations_good_unique UNIQUE (good);
ALTER TABLE civilizations ADD CONSTRAINT civilizations_good_valid CHECK (good IN ('WINE', 'SILK', 'SPICES', 'FURS'));

CREATE TABLE city_crafts (
    city_id         bigint      PRIMARY KEY REFERENCES cities (id) ON DELETE CASCADE,
    good            text        NOT NULL,
    amount          integer     NOT NULL,
    completes_at_ms bigint      NOT NULL,
    request_id      text        NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT city_crafts_good_valid CHECK (good IN ('WINE', 'SILK', 'SPICES', 'FURS')),
    CONSTRAINT city_crafts_amount_positive CHECK (amount > 0)
);
```

| Columna | Semántica |
|---|---|
| `civilizations.good` | El bien que sólo elabora el taller de esa civilización (`RN-GOODS-001`). Único: dos civilizaciones no comparten bien. El taller lo pregunta aquí, nunca por el código de la civilización (`RN-PLAYER-012`) |
| `city_crafts.city_id` | Una elaboración en curso por ciudad (`INV-ECON-010`); convive con `city_productions` y `city_era_advances` |
| `good`, `amount` | El bien y la cantidad, fijados al ordenar con la civilización del dueño (`INV-ECON-009`); la carga no los recalcula |
| `completes_at_ms` | Instante absoluto de la entrega, con el rasgo `production.speed` ya aplicado (`INV-ECON-005`) |
| `request_id` | El `requestId` del `city.craft`: un reintento del encargo encuentra su fila y no debita dos veces. La entrega borra la fila y acredita el bien en una transacción; un reintento sin fila no acredita nada |

Derribar el taller borra su fila en la transacción del derribo (`RN-GOODS-007`).

### 16.11 `caravans` y `caravan_cargo` (`000017`)

Las caravanas que llevan la mercancía de un trato ([../specs/caravans.md](../specs/caravans.md),
[ADR-037](../decisions/ADR-037-caravans-as-units.md) §8). La caravana es una unidad: su posición, su vida y su
movimiento están en `units` (con `unit_type = 'CARAVAN'`) y en `unit_movements`, como los de cualquier otra. Estas
dos tablas guardan lo demás:

```sql
CREATE TABLE caravans (
    id                  bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    unit_id             bigint      REFERENCES units (id) ON DELETE SET NULL,
    offer_id            bigint      NOT NULL REFERENCES trade_offers (id),
    sender_player_id    uuid        NOT NULL REFERENCES players (id),
    from_city_id        bigint      NOT NULL REFERENCES cities (id),
    to_city_id          bigint      NOT NULL REFERENCES cities (id),
    original_to_city_id bigint      NOT NULL REFERENCES cities (id),
    status              text        NOT NULL DEFAULT 'IN_TRANSIT',
    departed_at         timestamptz NOT NULL,
    closed_at           timestamptz,
    CONSTRAINT caravans_status_valid CHECK (status IN ('IN_TRANSIT', 'DELIVERED', 'LOST')),
    CONSTRAINT caravans_unit_while_in_transit CHECK ((status = 'IN_TRANSIT') = (unit_id IS NOT NULL)),
    CONSTRAINT caravans_closed_when_done CHECK ((status = 'IN_TRANSIT') = (closed_at IS NULL))
);
CREATE UNIQUE INDEX caravans_one_per_unit ON caravans (unit_id) WHERE status = 'IN_TRANSIT';
CREATE UNIQUE INDEX caravans_two_per_offer ON caravans (offer_id, from_city_id);

CREATE TABLE caravan_cargo (
    caravan_id bigint  NOT NULL REFERENCES caravans (id) ON DELETE CASCADE,
    resource   text    NOT NULL,   -- el CHECK de city_stocks
    amount     integer NOT NULL CHECK (amount > 0),
    PRIMARY KEY (caravan_id, resource)
);
```

| Columna | Semántica |
|---|---|
| `unit_id` | La unidad `CARAVAN` mientras está en camino; `NULL` al cerrarse, cuando su unidad se borra en la misma transacción. Por el `CHECK` y la FK, la unidad de una caravana en camino no se puede borrar sola |
| `offer_id`, `from_city_id` | El trato del que nace y la ciudad de la que sale: dos por trato, una por sentido, creadas en la transacción de la aceptación (`INV-TRADE-007`) |
| `sender_player_id` | Quien la mandó: el que dio esa mitad del trato. El dueño de ahora es `units.player_id`, que cambia al capturarla |
| `to_city_id`, `original_to_city_id` | Adónde va ahora (la ciudad del captor tras una captura) y adónde iba al salir |
| `status` | `IN_TRANSIT`, `DELIVERED` (su carga entró en `to_city_id` una sola vez, `INV-TRADE-006`) o `LOST` (capturada sin ruta: la carga se perdió) |
| `caravan_cargo` | Lo que lleva, una fila por recurso: exactamente las líneas de su lado del trato, que no cambian ni al capturarla (`INV-TRADE-005`). La comprobación del arranque (`CaravanRepo.Violations`) no incorpora una caravana que no cuadre |

**Precisión (2026-11-19), E26.** La migración `000028` ([§16.17](#1617-el-mercado-000028)) cambia esta tabla: una
caravana nace también de una compra en el mercado.

- `offer_id` **admite nulos**: es `NULL` en las dos caravanas de una compra.
- `market_purchase_id` (`bigint NULL`, FK a `market_purchases`) es la compra de la que nace; `NULL` en las de un trato.
- `caravans_one_source` (`CHECK (num_nonnulls(offer_id, market_purchase_id) = 1)`): exactamente uno de los dos.
  `caravans_two_per_offer` sigue igual (un único sobre `NULL` no choca), y `caravans_two_per_purchase`, único parcial
  sobre `(market_purchase_id, from_city_id) WHERE market_purchase_id IS NOT NULL`, da la misma garantía a la compra
  (`INV-TRADE-007`).
- La carga de una caravana de compra son los lotes comprados (la del vendedor) o lo pagado sin la comisión (la del
  comprador), y `CaravanRepo.Violations` la comprueba contra la compra.

### 16.12 Mensajes entre jugadores (`000018`)

Los mensajes de texto entre dos jugadores, lo leído de cada conversación y los bloqueos
([../specs/messages.md](../specs/messages.md), [ADR-038](../decisions/ADR-038-player-messages-session-subsystem.md)).
No son estado del mundo: los escribe y los lee la conexión del Game Server, nunca la simulación, y no van a
`world_events`.

```sql
CREATE TABLE player_messages (
    id                  bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    sender_player_id    uuid        NOT NULL REFERENCES players (id) ON DELETE CASCADE,
    recipient_player_id uuid        NOT NULL REFERENCES players (id) ON DELETE CASCADE,
    player_low          uuid        NOT NULL,
    player_high         uuid        NOT NULL,
    body                text        NOT NULL,
    request_id          uuid        NOT NULL,
    sent_at             timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT player_messages_pair_canonical CHECK (player_low < player_high),
    CONSTRAINT player_messages_pair_matches CHECK (
        (player_low = sender_player_id AND player_high = recipient_player_id)
        OR (player_low = recipient_player_id AND player_high = sender_player_id)),
    CONSTRAINT player_messages_body_length CHECK (char_length(body) BETWEEN 1 AND 500),
    CONSTRAINT player_messages_request_once UNIQUE (sender_player_id, request_id)
);
CREATE INDEX player_messages_pair_idx ON player_messages (player_low, player_high, id DESC);
CREATE INDEX player_messages_high_idx ON player_messages (player_high, player_low, id DESC);

CREATE TABLE message_reads (
    player_id       uuid   NOT NULL REFERENCES players (id) ON DELETE CASCADE,
    other_player_id uuid   NOT NULL REFERENCES players (id) ON DELETE CASCADE,
    read_up_to_id   bigint NOT NULL DEFAULT 0 CHECK (read_up_to_id >= 0),
    PRIMARY KEY (player_id, other_player_id),
    CHECK (player_id <> other_player_id)
);

CREATE TABLE player_blocks (
    player_id         uuid        NOT NULL REFERENCES players (id) ON DELETE CASCADE,
    blocked_player_id uuid        NOT NULL REFERENCES players (id) ON DELETE CASCADE,
    created_at        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (player_id, blocked_player_id),
    CHECK (player_id <> blocked_player_id)
);
CREATE INDEX player_blocks_blocked_idx ON player_blocks (blocked_player_id, player_id);
```

| Columna | Semántica |
|---|---|
| `player_low`, `player_high` | La pareja del remitente y el destinatario en el orden de `uuid` de PostgreSQL: la conversación de A con B es la de B con A. Su índice sirve una conversación; el de `player_high`, la otra mitad de la bandeja. El envío y el bloqueo toman un candado de transacción por la pareja (`pg_advisory_xact_lock(int4, int4)`), así que los `id` de una conversación se confirman en orden (`INV-PERSIST-007`) y ningún mensaje cruza un bloqueo (`INV-SEC-011`) |
| `body` | El texto ya recortado y validado, de 1 a 500 caracteres (`RN-MSG-003`). Se guarda tal cual: el cliente lo pinta como texto |
| `request_id` | El `requestId` del envío: un reintento encuentra la fila y recibe el mismo mensaje (`INV-SEC-007`), sin pasar por Redis |
| `sent_at` | Cuándo se guardó (el `now()` de la transacción). La bandeja y las páginas muestran los últimos `EO_MESSAGE_MAX_DAYS` días; lo más viejo sigue en la tabla hasta que la operación 24/7 añada el borrado |
| `message_reads.read_up_to_id` | Hasta qué mensaje leyó `player_id` su conversación con `other_player_id`. Sólo avanza (`GREATEST`) y nunca pasa de lo que se sirvió a la sesión que marca (`INV-PERSIST-007`) |
| `player_blocks` | `player_id` tiene bloqueado a `blocked_player_id`: no hay mensajes entre ellos en ningún sentido (`RN-MSG-004`) |

### 16.13 Clanes (`000020`)

[SPEC-CLANS](../specs/clans.md) §7, [ADR-040](../decisions/ADR-040-clans-membership-and-peace.md). El DDL completo está en `services/game-server/migrations/000020_clans.up.sql`; aquí, lo que importa para leerlo:

| Tabla / columna | Semántica |
|---|---|
| `clans.name`, `clans.tag` | Únicos entre los clanes vivos (`dissolved_at IS NULL`): el nombre sin distinguir mayúsculas (`clans_name_live_key` sobre `lower(name)`) y la sigla tal cual (`clans_tag_live_key`). Un `CHECK` acota el nombre (de 3 a 24 caracteres, sin espacios en los extremos ni dobles) y la sigla (`^[A-Z0-9]{2,4}$`); qué caracteres admite el nombre lo decide el dominio |
| `clans.leader_player_id` | El líder actual, que es siempre un miembro abierto (`INV-CLAN-001`): lo garantiza la transacción que lo cambia y lo comprueba la validación de carga, no la base |
| `clans.dissolved_at` | La salida del último miembro. El clan disuelto conserva su fila y su historia; su nombre y su sigla quedan libres |
| `clan_members` | Una fila por estancia: `joined_at`, `left_at` y `left_reason` (`LEFT` o `EXPELLED`; las dos nulas mientras sigue). `clan_members_one_open` (único parcial sobre `player_id` con `left_at IS NULL`) es la mitad física de `INV-CLAN-001`. De las fechas sale la paz residual (ADR-040 §3) |
| `clan_members.first_message_id` | El mayor `id` del canal en el instante de entrar, leído con el candado del clan: el miembro lee sólo los mensajes posteriores (`INV-SEC-012`) |
| `clan_members.rank` | Desde `000022` ([SPEC-CLAN-GOVERNANCE](../specs/clan-governance.md)): `MEMBER` u `OFFICER` (`clan_members_rank_valid`), `MEMBER` al entrar. El líder sigue en `clans.leader_player_id` y el rango de su estancia es `MEMBER`. Dos triggers (`clan_members_rank_guard`, `clans_leader_rank_guard`, `23514`) rechazan un líder con rango de oficial y que una estancia cerrada cambie de rango; cada orden comprueba el rango de quien la da en su transacción, con el candado del clan (`INV-CLAN-005`) |
| `clan_invites` | Una invitación viva por clan e invitado (PK de los dos), con su caducidad. Entrar en un clan borra todas las del jugador; disolverlo, todas las del clan |
| `clan_messages` | Como `player_messages`: el texto ya validado (1–500 caracteres), `UNIQUE (sender_player_id, request_id)` para la idempotencia, y un índice `(clan_id, id DESC)` |
| `clan_message_reads` | Lo leído del canal por cada miembro; sólo avanza (`GREATEST`) |
| `clan_mixes_factions(clan_id)` y sus dos triggers | `INV-CLAN-002`: al abrir una estancia (`clan_members_faction_guard`) y al cambiar la facción o la entrada pendiente de un miembro (`players_clan_faction_guard`), la base rechaza con `23514` un clan con un miembro (o una entrada) de `ORDER` y otro de `CHAOS`. Los dos toman la fila del clan antes de mirar |
| `clan_alliances` | Desde `000023` ([SPEC-CLAN-ALLIANCES](../specs/clan-alliances.md)): `clan_a < clan_b` (`clan_alliances_canonical_pair`), `proposed_by_clan` uno de los dos, `status` con los seis estados de un tratado, `break_effective_at` y `break_reason` (`CANCEL` o `FACTIONS`) juntos, `accepted_at` en las que estuvieron activas y `closed_at` en las cerradas; `UNIQUE (proposed_by_player, request_id)` para el reintento de una oferta. Dos índices únicos parciales por par (`ACTIVE` y `PROPOSED`, `INV-CLAN-006`). Dos triggers (`clan_alliances_dissolved_guard`, `clan_alliances_faction_guard`, `23514`) rechazan abrir o aceptar una alianza con un clan disuelto o que junte a la Orden y al Caos (`clan_pair_mixes_factions`); la mezcla posterior abre el preaviso en la transacción que la crea. |
| `clan_wars` | Desde `000026` ([SPEC-CLAN-WARS](../specs/clan-wars.md)): `attacker_clan <> defender_clan`, `status` con `DECLARED`, `ACTIVE` y `ENDED`, `ends_at` desde que empieza (`clan_wars_ends_at`), el final (`ended_at`, `end_reason` de los cuatro motivos, `attacker_score` y `defender_score`) sólo y siempre en `ENDED` (`clan_wars_ended`), sin ofertas de paz en una terminada, `winner_clan` una de las partes o `NULL` (empate), y `UNIQUE (declared_by_player, request_id)` para el reintento. Un índice único parcial sobre el par sin orden (`LEAST`, `GREATEST`) para las abiertas (`clan_wars_one_open`, `INV-CLAN-008`) e índices por clan. Tres triggers (`23514`): `clan_wars_dissolved_guard` y `clan_wars_alliance_guard` rechazan que nazca una guerra con un clan disuelto o entre dos clanes aliados, y `clan_alliances_war_guard`, que nazca o se acepte una alianza entre dos clanes en guerra. El índice de expresión `world_events_war` sobre `(payload -> 'war' ->> 'warId')::bigint` suma el marcador (`INV-CLAN-009`). |

La entrada, la salida y cada envío del canal toman el candado de transacción del clan (`pg_advisory_xact_lock(int4, int4)`, con el espacio «CLAN» y el `id`): los `id` del canal se confirman en orden y nadie escribe tras su salida.

### 16.14 Unidades de civilización (`000024`)

[SPEC-CIVILIZATION-UNITS](../specs/civilization-units.md), [ADR-043](../decisions/ADR-043-civilization-units.md). Sin
tablas nuevas: una columna del catálogo, el `CHECK` de tipos de `city_productions` y un trigger.

```sql
ALTER TABLE civilizations ADD COLUMN unit text;   -- rellenada con las cuatro, después NOT NULL
ALTER TABLE civilizations ADD CONSTRAINT civilizations_unit_unique UNIQUE (unit);
ALTER TABLE civilizations ADD CONSTRAINT civilizations_unit_valid
    CHECK (unit IN ('LEGIONARY', 'CATAPHRACT', 'HORSE_ARCHER', 'BERSERKER'));
CREATE TRIGGER city_productions_civilization_unit
    BEFORE INSERT ON city_productions
    FOR EACH ROW EXECUTE FUNCTION city_productions_civilization_unit();
```

| Objeto | Semántica |
|---|---|
| `civilizations.unit` | La unidad exclusiva de la civilización (`RN-CIVUNIT-001`), una por civilización y sin repetir (`INV-UNIT-013`). El entrenamiento la pregunta aquí, nunca por el código (`RN-PLAYER-012`) |
| `city_productions_civilization_unit` | `INV-UNIT-012`: un `INSERT` de una unidad exclusiva que no es la de la civilización del dueño, o en una era anterior a `BRONZE_AGE` (por `eras.ordinal`), falla con `23514`. Las comunes pasan sin mirar |

### 16.15 La Edad de los Castillos (`000025`)

[SPEC-CASTLE-AGE](../specs/castle-age.md), [ADR-044](../decisions/ADR-044-castle-shooting.md). Sin tablas nuevas: el
avance de Hierro a Castillos usa `city_era_advances` (§16.7), que admite cualquier par de eras del catálogo, y `eras`
tiene `CASTLE_AGE` con su `population_cap` de 150 desde `000002`. Lo nuevo es el castillo.

```sql
ALTER TABLE buildings ADD CONSTRAINT buildings_type_valid CHECK (type IN ('HOUSE', 'WORKSHOP', 'CASTLE'));
CREATE UNIQUE INDEX buildings_one_castle_per_city ON buildings (city_id)
    WHERE type = 'CASTLE' AND status <> 'DESTROYED';
```

| Objeto | Semántica |
|---|---|
| `CASTLE` en `buildings_type_valid` | El castillo de la zona urbana (`RN-CASTLE-002`). Que sólo lo tenga una ciudad en `CASTLE_AGE` lo garantiza el dominio al encargarlo, y la era no retrocede (`INV-CITY-018`) |
| `buildings_one_castle_per_city` | `INV-ECON-012`: como mucho un castillo en pie (en obra o completo) por ciudad; derribado, se puede construir otro. Hermano de `buildings_one_workshop_per_city` |

El disparo del castillo no se persiste: el próximo disparo y el objetivo viven en la RAM y un reinicio los olvida
([ADR-044](../decisions/ADR-044-castle-shooting.md) §2). Sus muertes se escriben como cualquier otra, en `units` y en
`world_events` (`UnitKilled` con `killerBuildingId` y `killerBuildingType` en el payload).

La migración de vuelta borra las producciones de tipos exclusivos y deja las unidades ya nacidas en `units`, que no
tiene `CHECK` de tipo: un servidor anterior las excluye al cargar (`INV-UNIT-009`) y recalcula la población.

### 16.16 El árbol tecnológico (`000027`)

[SPEC-TECHNOLOGIES](../specs/technologies.md), [ADR-046](../decisions/ADR-046-technologies.md). El catálogo, la
investigación en curso y las tecnologías de cada jugador. La tabla puente `civilization_technologies` del diseño de §17
no se creó: la exclusiva de una civilización es una columna.

```sql
CREATE TABLE technologies (
    id              integer     PRIMARY KEY,
    code            text        NOT NULL UNIQUE,
    name            text        NOT NULL,
    era             text        NOT NULL REFERENCES eras (code),
    civilization_id integer     NULL REFERENCES civilizations (id),
    costs           jsonb       NOT NULL DEFAULT '{}'::jsonb,
    foreign_goods   integer     NOT NULL DEFAULT 0,
    own_good        integer     NOT NULL DEFAULT 0,
    duration_ms     integer     NOT NULL,
    requires        jsonb       NOT NULL DEFAULT '[]'::jsonb,
    effects         jsonb       NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),

    CONSTRAINT technologies_duration CHECK (duration_ms > 0),
    CONSTRAINT technologies_goods_amounts CHECK (foreign_goods >= 0 AND own_good >= 0),
    -- SPEC-TECHNOLOGIES Q5: una exclusiva cobra su bien propio y ningún ajeno;
    -- una común, ningún bien propio.
    CONSTRAINT technologies_exclusive_goods CHECK (
        (civilization_id IS NULL AND own_good = 0)
        OR (civilization_id IS NOT NULL AND own_good > 0 AND foreign_goods = 0)
    ),
    CONSTRAINT technologies_json_shapes CHECK (
        jsonb_typeof(costs) = 'object' AND jsonb_typeof(requires) = 'array' AND jsonb_typeof(effects) = 'object'
    )
);

CREATE TABLE city_research (
    city_id         bigint      PRIMARY KEY REFERENCES cities (id) ON DELETE CASCADE,
    technology_id   integer     NOT NULL REFERENCES technologies (id),
    completes_at_ms bigint      NOT NULL,
    request_id      text        NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE player_technologies (
    player_id     uuid        NOT NULL REFERENCES players (id) ON DELETE CASCADE,
    technology_id integer     NOT NULL REFERENCES technologies (id),
    researched_at timestamptz NOT NULL,
    PRIMARY KEY (player_id, technology_id)
);
```

| Objeto | Semántica |
|---|---|
| `technologies` | El catálogo: la era que pide, la civilización de una exclusiva, los costes fijos (`{"WOOD": n, "STONE": n}`), los bienes ajenos o el propio, el plazo base, los requisitos (códigos) y los efectos (`{"clave": por mil}`). Sembrada con las doce de la spec |
| `city_research.city_id` | `INV-TECH-001`: como mucho una investigación por ciudad. La escribe la transacción del encargo con su débito; la borra la del fin |
| `player_technologies` | Las tecnologías de cada jugador. La escribe la transacción del fin, idempotente (`ON CONFLICT DO NOTHING`), con `TechnologyResearched` en `world_events` |
| `city_research_guard` (trigger) | `INV-TECH-001`: rechaza con `23514` una investigación en una ciudad que avanza de era, de una era posterior a la de la ciudad, exclusiva de otra civilización, ya tenida o sin sus requisitos |
| `city_era_advances_research_guard` (trigger) | `RN-ECON-026` e `INV-TECH-001`: rechaza un avance de era en una ciudad que investiga |
| `player_technologies_civ_guard` (trigger) | `INV-TECH-001`: rechaza una exclusiva para un jugador de otra civilización |

Los eventos `ResearchOrdered` y `TechnologyResearched` son de un solo jugador y sin `counterpart`: no van al registro
ni a los avisos (SPEC-TECHNOLOGIES Q13). La migración de vuelta borra las tres tablas, con lo investigado y lo pagado.

### 16.17 El mercado (`000028`)

[SPEC-MARKETS](../specs/markets.md), [ADR-047](../decisions/ADR-047-markets.md). El edificio `MARKET`, las ofertas con su
custodia y las compras. Sustituye a `markets` y `trade_transactions` del diseño de §17.2, que imaginaban un mercado por
ciudad y recurso con su precio.

```sql
ALTER TABLE buildings ADD CONSTRAINT buildings_type_valid CHECK (type IN ('HOUSE', 'WORKSHOP', 'CASTLE', 'MARKET'));
CREATE UNIQUE INDEX buildings_one_market_per_city ON buildings (city_id)
    WHERE type = 'MARKET' AND status <> 'DESTROYED';

CREATE TABLE market_offers (
    id                bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    player_id         uuid        NOT NULL REFERENCES players (id),
    city_id           bigint      NOT NULL REFERENCES cities (id),
    give_resource     text        NOT NULL,   -- el CHECK de city_stocks
    give_per_lot      bigint      NOT NULL,
    want_resource     text        NOT NULL,   -- el CHECK de city_stocks, distinto de give_resource
    want_per_lot      bigint      NOT NULL,
    lots_total        integer     NOT NULL,   -- 1 a 100
    lots_left         integer     NOT NULL,   -- 0 a lots_total; > 0 si OPEN, 0 si SOLD_OUT
    seller_commission bigint      NOT NULL,   -- lots_total × ⌈give_per_lot / 10⌉
    status            text        NOT NULL,   -- OPEN | SOLD_OUT | WITHDRAWN | EXPIRED
    request_id        text        NOT NULL,   -- UNIQUE (player_id, request_id)
    created_at        timestamptz NOT NULL,
    expires_at        timestamptz NOT NULL,
    closed_at         timestamptz NULL        -- NULL sólo si OPEN
);

CREATE TABLE market_purchases (
    id               bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    offer_id         bigint      NOT NULL REFERENCES market_offers (id),
    buyer_player_id  uuid        NOT NULL REFERENCES players (id),
    buyer_city_id    bigint      NOT NULL REFERENCES cities (id),
    lots             integer     NOT NULL,   -- 1 a 100
    paid_per_lot     bigint      NOT NULL,
    buyer_commission bigint      NOT NULL,   -- lots × ⌈paid_per_lot / 10⌉
    request_id       text        NOT NULL,   -- UNIQUE (buyer_player_id, request_id)
    occurred_at      timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE caravans ALTER COLUMN offer_id DROP NOT NULL;
ALTER TABLE caravans ADD COLUMN market_purchase_id bigint NULL REFERENCES market_purchases (id);
ALTER TABLE caravans ADD CONSTRAINT caravans_one_source CHECK (num_nonnulls(offer_id, market_purchase_id) = 1);
CREATE UNIQUE INDEX caravans_two_per_purchase ON caravans (market_purchase_id, from_city_id)
    WHERE market_purchase_id IS NOT NULL;
```

| Objeto | Semántica |
|---|---|
| `MARKET` en `buildings_type_valid` y `buildings_one_market_per_city` | El mercado de la zona urbana, uno en pie por ciudad (`RN-MARKET-001`); derribado, se puede construir otro |
| `market_offers` | Las ofertas públicas. La custodia no se guarda aparte: es `lots_left × give_per_lot` mientras está `OPEN`, y cero cerrada (`INV-TRADE-008`). Al retirarse o caducar, `lots_left` guarda los lotes devueltos. La escribe la transacción de la publicación con su débito; la compra descuenta los lotes condicionada a `status = 'OPEN' AND lots_left >= k` (`INV-TRADE-009`); el cierre, condicionado a `OPEN`, con el crédito de lo devuelto |
| `market_offers_*` (`CHECK`) | Los recursos del catálogo y distintos, cantidades positivas, de 1 a 100 lotes, `lots_left` en rango, abierta con lotes y agotada sin ellos, la cota de 1 000 000 por lado, la comisión de `RN-MARKET-006` y `closed_at` sólo en una cerrada |
| `market_offers_open_idx` | El tablón y la carga del arranque: las abiertas, las más recientes primero |
| `market_purchases` | Cada compra, idempotente por `(buyer_player_id, request_id)`, con la comisión del comprador; sus dos caravanas apuntan a ella |
| `market_purchases_not_own` (trigger) | `INV-TRADE-010`: rechaza con `23514` la compra del dueño de la oferta |
| `caravans_one_source` y `caravans_two_per_purchase` | `INV-TRADE-007`: una caravana nace de un trato o de una compra, exactamente de uno, y una compra tiene como mucho una por ciudad de salida |

Los eventos: `MarketOfferPosted` y `MarketOfferWithdrawn`, del vendedor y fuera del registro; `MarketPurchase`, con el
vendedor como `player_id` y el comprador como `counterpart_player_id`, y `MarketOfferExpired`, sin `counterpart`, que sí
van al registro del vendedor ([event-log.md](../specs/event-log.md)). La comisión queda en la oferta, en la compra y en
el payload de sus eventos. La migración de vuelta borra las caravanas de las compras con su carga y su unidad, las dos
tablas y los mercados construidos.

### 16.18 El ariete y la muralla (`000029`)

[SPEC-SIEGE-ENGINES](../specs/siege-engines.md), [ADR-048](../decisions/ADR-048-siege-engines-and-wall.md). Sin tablas
nuevas: la muralla es una fila de `buildings` en el tile del centro y el ariete, una de `units`.

```sql
ALTER TABLE buildings DROP CONSTRAINT buildings_type_valid;
ALTER TABLE buildings ADD CONSTRAINT buildings_type_valid
    CHECK (type IN ('HOUSE', 'WORKSHOP', 'CASTLE', 'MARKET', 'WALL'));
CREATE UNIQUE INDEX buildings_one_wall_per_city ON buildings (city_id)
    WHERE type = 'WALL' AND status <> 'DESTROYED';
-- buildings_wall_at_center: BEFORE INSERT OR UPDATE OF type, x, y, city_id, rechaza
-- con 23514 una muralla que no está en (cities.center_x, cities.center_y).
ALTER TABLE city_productions DROP CONSTRAINT city_productions_unit_type_valid;
ALTER TABLE city_productions ADD CONSTRAINT city_productions_unit_type_valid
    CHECK (unit_type IN ('VILLAGER', 'WARRIOR', 'LEGIONARY', 'CATAPHRACT', 'HORSE_ARCHER', 'BERSERKER', 'RAM'));
```

| Objeto | Semántica |
|---|---|
| `WALL` en `buildings_type_valid` y `buildings_one_wall_per_city` | La muralla de piedra, una en pie por ciudad (`RN-SIEGE-001`); derribada, se puede levantar otra. Su daño vive en la RAM, como el de una casa; su derribo es un `BuildingDestroyed` con `type = WALL` en el payload, que no toca `population_limit` |
| `buildings_wall_at_center` (trigger) | `RN-SIEGE-001`: la muralla, sólo en el centro de su ciudad. `EconomyRepo.Build` traduce su `23514` a `building.ErrInvalidSite` |
| `RAM` en `city_productions_unit_type_valid` | El encargo del ariete. `units.unit_type` sigue sin `CHECK` de tipo: lo valida la carga contra el catálogo de Go (`INV-UNIT-009`) |

La migración de vuelta borra las producciones y las unidades de arietes, las murallas, el trigger y el índice, y deja los
`CHECK` de `000028`.

### 16.19 La caída de una ciudad (`000030`)

[SPEC-CITY-FALL](../specs/city-fall.md), [ADR-050](../decisions/ADR-050-city-fall.md). Una ciudad caída no se borra
ni cambia de dueño: se queda con `fallen_at`, porque cuatro tablas la referencian sin cascada.

```sql
ALTER TABLE cities ADD COLUMN fallen_at timestamptz NULL;
ALTER TABLE cities DROP CONSTRAINT cities_unique_center;
CREATE UNIQUE INDEX cities_unique_center ON cities (center_x, center_y) WHERE fallen_at IS NULL;
CREATE UNIQUE INDEX cities_one_standing_per_owner ON cities (owner_player_id) WHERE fallen_at IS NULL;
-- cities_fallen_is_final: BEFORE UPDATE OF fallen_at, rechaza con 23514 cambiar el
-- fallen_at de una ciudad que ya cayó.

CREATE TABLE city_assaults (
    id             bigint      GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    city_id        bigint      NOT NULL REFERENCES cities (id),
    unit_id        bigint      NOT NULL REFERENCES units (id),
    player_id      uuid        NOT NULL REFERENCES players (id),
    from_city_id   bigint      NOT NULL REFERENCES cities (id),
    x              integer     NOT NULL,
    y              integer     NOT NULL,
    started_at_ms  bigint      NOT NULL,
    ends_at_ms     bigint      NOT NULL,
    status         text        NOT NULL,
    end_reason     text        NULL,
    request_id     text        NOT NULL,
    created_at     timestamptz NOT NULL DEFAULT now(),
    ended_at       timestamptz NULL,
    CONSTRAINT city_assaults_status_valid CHECK (status IN ('ACTIVE', 'FELL', 'BROKEN')),
    CONSTRAINT city_assaults_after_start CHECK (ends_at_ms > started_at_ms),
    CONSTRAINT city_assaults_ended_has_time CHECK ((status = 'ACTIVE') = (ended_at IS NULL)),
    CONSTRAINT city_assaults_not_own CHECK (from_city_id <> city_id)
);
CREATE UNIQUE INDEX city_assaults_one_active_per_city ON city_assaults (city_id) WHERE status = 'ACTIVE';
CREATE UNIQUE INDEX city_assaults_one_active_per_unit ON city_assaults (unit_id) WHERE status = 'ACTIVE';
CREATE UNIQUE INDEX city_assaults_unique_request ON city_assaults (player_id, request_id);
```

| Objeto | Semántica |
|---|---|
| `fallen_at` | La ciudad cayó (`RN-CITY-026`): no se carga en la RAM, no ocupa su 3 × 3 y ninguna consulta de «la ciudad del jugador» la devuelve (`GetByOwner`, `ListAll`, `ListCenters`, el `DISTINCT ON` de mensajes, registro y clanes, la carga del almacén). Sus edificios quedan `DESTROYED`, su almacén a cero y sus encargos borrados |
| `cities_one_standing_per_owner` | [INV-CITY-020](../invariants/city.md#inv-city-020): una ciudad en pie por jugador. La transacción de la caída escribe `fallen_at` antes de fundar la nueva |
| `cities_unique_center` (parcial) | Otra ciudad puede fundar donde estuvo una caída |
| `cities_fallen_is_final` (trigger) | Una caída no vuelve a estar en pie |
| `city_assaults` | Cada asalto con su ciclo: `ACTIVE`, y después `FELL` (cayó) o `BROKEN` (se rompió, con `end_reason`). `city_assaults_one_active_per_city` es [INV-CITY-021](../invariants/city.md#inv-city-021) |

`created_at` de `cities` sale desde E31 del reloj del juego (el instante de la fundación): de él se deriva la inmunidad de
una ciudad recién fundada o refundada (`RN-CITY-029`). La migración de vuelta borra los asaltos y las ciudades caídas
con lo que cuelga de ellas, y deja el centro único de `000001`.

### 16.20 El multiciudad (`000031`)

[SPEC-MULTI-CITY](../specs/multi-city.md), [ADR-051](../decisions/ADR-051-multi-city-capital.md): un jugador puede tener
dos ciudades en pie, cada una en su hueco.

```sql
ALTER TABLE cities ADD COLUMN slot smallint NOT NULL DEFAULT 1;
ALTER TABLE cities ADD CONSTRAINT cities_slot_valid CHECK (slot IN (1, 2));

DROP INDEX cities_one_standing_per_owner;
CREATE UNIQUE INDEX cities_one_standing_per_owner ON cities (owner_player_id, slot) WHERE fallen_at IS NULL;
```

| Objeto | Semántica |
|---|---|
| `slot` | El hueco de la ciudad entre las de su dueño (1 o 2). El alta y la refundación toman el 1; la fundación de una segunda (`CityFallRepo.FoundCity`), el libre |
| `cities_one_standing_per_owner` (por hueco) | [INV-CITY-022](../invariants/city.md#inv-city-022): como mucho dos ciudades en pie por jugador; dos fundaciones a la vez no dan tres aunque se adelanten al cerrojo |
| `cities_slot_valid` | No hay hueco 3: subir el tope es ampliar este `CHECK`. **Precisión (2026-11-25):** desde `000033`, huecos 1 a 4 (§16.22) |

La capital no se guarda: es la ciudad en pie de id menor (`GetByOwner`, `ORDER BY id LIMIT 1`). La caída de una ciudad
con otra en pie no refunda ([INV-CITY-023](../invariants/city.md#inv-city-023)). La migración de vuelta falla si algún
jugador tiene dos ciudades en pie.

## 17. Modelo previsto — Fuera de MVP: solo diseño

Sin DDL definitivo y **sin migración**. Se documenta la forma prevista para verificar que encaja sin romper el esquema del MVP. Todas estas tablas son **aditivas**: no exigen modificar ninguna columna existente. Las únicas intrusiones previstas sobre tablas MVP son columnas nuevas y anulables, introducidas mediante el patrón *expand* descrito en [migrations.md](./migrations.md).

### 17.1 Tecnología

| Tabla | Campos previstos | Encaje |
|---|---|---|
| `technologies` | `id`, `code` UNIQUE, `name`, `era_id` → `eras`, `cost` jsonb, `prerequisites` jsonb (códigos de tecnología), `effects` jsonb | Nueva tabla de catálogo que cuelga de `eras`, ya existente. No toca `cities` ni `units` |
| `civilization_technologies` | `id`, `civilization_id` → `civilizations`, `technology_id` → `technologies`, `is_unique` boolean, `modifier` jsonb, UNIQUE `(civilization_id, technology_id)` | Tabla puente pura. Materializa el bono cultural sin añadir columnas a `civilizations`, que ya lleva su `traits jsonb` para los rasgos simples |

La investigación **por jugador** requerirá una tercera tabla (`player_technologies` o `city_technologies`, decisión **TBD (fuera de MVP)**). Los efectos sobre gameplay se resolverán en RAM al cargar el jugador, no con joins por tick.

**Precisión (2026-11-18):** este diseño lo realizó `000027` con otra forma (§16.16, [ADR-046](../decisions/ADR-046-technologies.md)): `technologies` con la era por código, la civilización de una exclusiva como columna y los costes, requisitos y efectos en `jsonb`; sin `civilization_technologies`; `city_research` y `player_technologies` (por jugador). Los efectos se componen en la RAM.

### 17.2 Economía y comercio

| Tabla | Campos previstos | Encaje |
|---|---|---|
| `markets` | `id`, `city_id` → `cities`, `resource_type`, `stock`, `price`, `updated_at` | Cuelga de `cities`. Un mercado por ciudad y recurso. El stock de la ciudad ya existe (`city_stocks`, §16.1); el del mercado sería otro |
| `trade_routes` | `id`, `origin_city_id` → `cities`, `destination_city_id` → `cities`, `path` jsonb, `total_travel_ms` bigint, `status` text + CHECK, `treaty_id` → `treaties` (nullable) | **Reutiliza la polilínea temporizada de `unit_movements`**: `path` con el mismo formato `{x,y,tMs}`. El cálculo de trayecto usa el mismo `Pathfinder` |
| `caravans` | `id`, `trade_route_id` → `trade_routes`, `unit_id` → `units` (nullable), `cargo` jsonb, `start_time_ms`, `arrival_time_ms`, `status` text + CHECK | Una caravana es, estructuralmente, un movimiento con carga. Puede o no materializarse como una `units` visible; si lo hace, se apoya en la tabla existente sin cambiarla |
| `trade_transactions` | `id`, `market_id` → `markets`, `buyer_player_id` → `players`, `seller_player_id` → `players`, `resource_type`, `quantity`, `unit_price`, `occurred_at_ms`, `occurred_at` | Log append-only, mismo patrón que `world_events` |

El punto clave de encaje: `caravans` y `trade_routes` **no** reinventan el movimiento. Al reutilizar la polilínea temporizada, la reconstrucción tras crash es idéntica y no aparece un segundo sistema de posición.

### 17.3 Clanes

| Tabla | Campos previstos | Encaje |
|---|---|---|
| `clans` | `id`, `code` UNIQUE, `name`, `founder_player_id` → `players`, `faction_id` → `factions` (nullable), `created_at` | Tabla nueva más una tabla puente `clan_members` (**TBD (fuera de MVP)**). La pertenencia se modela como puente, **no** como una columna `clan_id` en `players`, para soportar historial y roles sin migrar `players` |

Cuando `clans` llegue, `territory_control` no necesitará ninguna columna nueva: `owner_type = 'CLAN'` con el `owner_id` correspondiente ya está previsto en el `CHECK` del esquema actual. Ése era justamente el objetivo del dueño polimórfico.

**Precisión (2026-11-15, [SPEC-CLANS](../specs/clans.md) §7, [ADR-040](../decisions/ADR-040-clans-membership-and-peace.md) §6).** E18 sustituye este diseño por el de la migración `000020`: la sigla (`tag`) en lugar de `code`, el líder actual en lugar del fundador, sin `faction_id`, y `clan_members` con una fila por estancia (entrada, salida y motivo), de la que salen la paz residual y lo que cada miembro lee del canal; más `clan_invites`, `clan_messages` y `clan_message_reads`. El dueño `CLAN` del territorio sigue sin usarse. Las tablas están en §16.13.

**Precisión (2026-11-16, [SPEC-CLAN-TERRITORIES](../specs/clan-territories.md) §7, [ADR-041](../decisions/ADR-041-clan-territories.md) §6).** E19 usa el dueño `CLAN`: `owner_id` es el `id` del clan en texto, sin columna nueva en `territory_control`, como se previó. La migración `000021` añade `territory_claims.clan_id` (la reclamación para un clan) y dos triggers que impiden un dueño `CLAN` inexistente o disuelto y la disolución de un clan con territorios ([INV-TERR-012](../invariants/territory.md#inv-terr-012)). Están en §16.9.

---

## 18. Resumen de autoridad y persistencia

Respuesta explícita a las cuatro preguntas del canon §12 para el esquema del MVP. Atención a un matiz que recorre toda la tabla: **"durable" no significa "síncrono"**. Salvo el alta de jugador, toda escritura durable se aplica primero en RAM y se **encola** en la cola de persistencia, que la ejecuta fuera del tick con hasta 3 intentos y compensación si se agotan. Eso abre una ventana de riesgo real —si el proceso muere entre la confirmación al cliente y el `COMMIT`, esa escritura se pierde— documentada en [persistence-strategy.md](./persistence-strategy.md) §4 y §6.1.

| Dato | ¿Autoritativo en RAM? | ¿Escritura durable? | ¿Eventual? | ¿Reconstruible? |
|---|---|---|---|---|
| Alta de player + city + 3 units | Sí (tras el alta) | **Sí, transacción síncrona** antes de introducir al jugador en el mundo | — | No |
| Inicio / fin / cancelación de movimiento | Sí | Sí, transacción **encolada** (`unit_movements`) | — | No |
| Posición durante un movimiento activo | Sí | No | Converge por flush | **Sí**, desde `path` + `start_time_ms` |
| Posición consolidada, `chunk_x`/`chunk_y` y `status` de la unidad | Sí | No | **Sí**, flush cada 50 ticks | Parcialmente |
| `units.hp` | Sí | No | No: el `UPDATE` del flush no escribe `hp`, y sin combate no cambia | No |
| `presence_state` de la ciudad | Sí (fase 5 del tick, en RAM) | Sí, `UPDATE` encolado | — | No |
| `cities.population` | Sí | Sí, recalculado con `count(*)` en la transacción de alta, y `+1` en la de cada encargo de entrenamiento | — | **Sí**, desde `units` y `city_productions` en curso (`INV-CITY-017`) |
| `cities.population_limit` | Sí | Sí, en el alta y `+5` en la transacción que completa una casa | — | **Sí**, desde `eras` y `buildings` (`INV-ECON-004`) |
| `city_stocks.amount` | Sí | Sí, cada débito en la transacción de su efecto | **Sí**, los depósitos por volcado cada 50 ticks | No |
| `unit_tasks`, `buildings`, `city_productions` | Sí | Sí, transacción **encolada** en cada cambio | — | No |
| Presencia del jugador | RAM (decide) + Redis (publica) | No (Redis, TTL 30 s) | — | **Sí**, derivada |
| Conjuntos de interés / suscripciones | Sí | No | No | **Sí** |
| `world_state.current_tick` | Sí | **Sí**, un `SaveTick` en el apagado ordenado | — | No hace falta: el contador se reancla al reloj al arrancar (ADR-015) |
| Terreno | Sí (mapa regenerado desde la semilla) | Una vez, `COPY` en el bootstrap | — | **Sí**, desde `seed` |
| `world_events` | No | Sí, junto al hecho que lo origina | — | No |
| `sessions` | Sí / Redis | **Todavía no se escribe** (§13) | — | — |
| `player_messages`, `message_reads`, `player_blocks` | No: el loop no los ve | Sí, transacción **síncrona desde la conexión**, antes de entregar el mensaje (ADR-038) | — | No; la bandeja y los no leídos se derivan al leer |
| `clans`, `clan_members`, `clan_invites` | Sí: la pertenencia, el líder, las invitaciones vivas y las salidas recientes (ADR-040 §1) | Sí, transacción **encolada**: fundar, invitar y entrar en dos fases; salir y expulsar, optimistas | — | La paz residual, sí: de las fechas de `clan_members` |
| `clan_messages`, `clan_message_reads` | No: el loop no los ve | Sí, transacción **síncrona desde la conexión** con el candado del clan, antes de entregar (ADR-040 §5) | — | No |
| `clan_alliances` | Sí: las abiertas, las cerradas dentro de la paz residual y los rechazos recientes (ADR-042 §1) | Sí, transacción **en dos fases** desde la cola con los candados de los dos clanes; los vencimientos, optimistas | — | No |
| `clan_wars` | Sí: las abiertas con su marcador, las terminadas dentro de la tregua y el historial (ADR-045 §1) | Sí, transacción **en dos fases** desde la cola con los candados de los dos clanes; el comienzo y el plazo, optimistas | — | El marcador de una guerra abierta, sí: la suma del campo `war` de sus eventos |

---

## Documentos relacionados

- [migrations.md](./migrations.md) — cómo se materializa y evoluciona este esquema
- [indexing.md](./indexing.md) — índices, consultas calientes y medición
- [persistence-strategy.md](./persistence-strategy.md) — dirty-set, cola, RPO y recuperación
- [../architecture/game-loop.md](../architecture/game-loop.md) — el tick, sus fases y por qué no hace I/O de Postgres
- [../architecture/persistence.md](../architecture/persistence.md) — capas de estado y cola de persistencia
- [../specs/movement.md](../specs/movement.md) — cálculo de la polilínea temporizada e `INV-MOVE-001`
- [../specs/websocket-protocol.md](../specs/websocket-protocol.md) — envelopes, `requestId` e idempotencia
- [../decisions/ADR-012-database-migrations.md](../decisions/ADR-012-database-migrations.md) — migraciones SQL embebidas

### 16.21 La ciudad tomada (`000032`)

[SPEC-CITY-TAKEN](../specs/city-taken.md), [ADR-052](../decisions/ADR-052-city-taken.md): la ciudad que el vencedor se
queda es una fila nueva suya en el centro de la caída, que apunta a ella.

```sql
ALTER TABLE cities ADD COLUMN taken_from_city_id bigint NULL REFERENCES cities (id);
ALTER TABLE cities ADD CONSTRAINT cities_taken_from_other CHECK (taken_from_city_id <> id);
CREATE UNIQUE INDEX cities_taken_once ON cities (taken_from_city_id) WHERE taken_from_city_id IS NOT NULL;
```

| Objeto | Semántica |
|---|---|
| `taken_from_city_id` | La ciudad caída de la que viene la tomada; `NULL` en las fundadas, refundadas y del alta. La escribe sólo `CityFallRepo.FallCity` |
| `cities_taken_once` | [INV-CITY-024](../invariants/city.md#inv-city-024): una caída se toma como mucho una vez |
| `cities_taken_from_other` | Una ciudad no se toma a sí misma |

Los edificios completos de la caída pasan a la tomada (`UPDATE buildings SET city_id`) en la misma transacción que la
arrasa; el resto, `DESTROYED`. La migración de vuelta quita la columna y los dos objetos.

### 16.22 Más ciudades (`000033`)

[SPEC-MORE-CITIES](../specs/more-cities.md): el tope de ciudades en pie es el de la era de la capital (1 a 4,
`RN-CITY-040`), y la base no deja más de cuatro.

```sql
ALTER TABLE cities DROP CONSTRAINT cities_slot_valid;
ALTER TABLE cities ADD CONSTRAINT cities_slot_valid CHECK (slot BETWEEN 1 AND 4);
```

La fundación (`CityFallRepo.FoundCity`) y la toma (`CityFallRepo.FallCity`) leen la era de la capital (la de id menor en
pie) bajo el cerrojo de fundación, cuentan contra su tope y eligen el menor hueco libre (`city.FreeSlot`). La migración
de vuelta falla si alguna ciudad está en el hueco 3 o 4.

### 16.23 La ciudad a escala (`000034`)

[SPEC-CITY-SCALE](../specs/city-scale.md) §4.6, [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md) §6: sólo
datos, sin cambio de esquema. Cada edificio que no está en el centro de su ciudad pasa al doble de distancia, en su
dirección: `x' = cx + 2·(x − cx)`, `y' = cy + 2·(y − cy)`, también las filas `DESTROYED`. La vuelta lo deshace.
`buildings_unique_tile` no choca durante el `UPDATE`: los sitios viejos están a 1 del centro, los nuevos a 2, y dos
ciudades a 24 o más.

