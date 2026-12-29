# Configuración

Referencia completa y normativa de la configuración del Game Server: todas las variables `EO_`, su precedencia, su validación al arrancar, la separación entre infraestructura y gameplay, y el manejo de secretos.

> Regla del canon que gobierna este documento: **ningún valor de gameplay se hardcodea en más de un lugar;
> todo pasa por `internal/config`**. Un literal `300` disperso en el dominio es una violación de diseño,
> aunque coincida con el valor por defecto.

---

## 1. Modelo de configuración

La configuración se carga **una sola vez, al arrancar**, en un struct inmutable producido por
`internal/config`. Ese struct se inyecta explícitamente en los componentes que lo necesitan. No hay
*singleton* global mutable, no hay lecturas de `os.Getenv` fuera de `internal/config`, y no hay recarga en
caliente en MVP.

```
os.Environ()  ──► config.Load() ──► config.Config (inmutable) ──► loop / ws / persistence / pathfinding
                        │
                        └──► validación agregada ──► error fatal si algo falta o está fuera de rango
```

Consecuencia práctica: **el único momento en que el proceso puede rechazar una configuración es el
arranque**. Si `config.Load()` devuelve error, el proceso escribe el motivo en stderr y sale con código
distinto de cero. Nunca arranca "a medias" con valores parciales.

---

## 2. Precedencia y origen de los valores

**El valor efectivo sale del entorno del proceso.** `internal/config` lee con `os.LookupEnv` y aplica los
defaults del código. No hay TOML ni YAML.

Sobre eso hay **una** capa adicional, y sólo una: `config.LoadDotEnv()`, que `cmd/server` y `cmd/migrate`
invocan como primerísimo paso. Busca un archivo `.env` subiendo desde el directorio actual —hasta cinco
niveles, para que funcione igual desde la raíz del repositorio que desde `services/game-server`— y
**exporta al entorno del proceso únicamente las variables que aún no estén definidas**.

```
1. defaults en código  <  2. archivo .env, si existe  <  3. entorno real del proceso
```

| Nivel | Origen | Uso previsto |
|---|---|---|
| 1 | Defaults de `internal/config` (columna *Default* de §3) | Valores del canon; sirven de documentación ejecutable |
| 2 | Archivo `.env` cargado por `config.LoadDotEnv()` | **Sólo comodidad de desarrollo.** Nunca pisa el nivel 3 |
| 3 | Entorno real del proceso (`docker run -e`, `--env-file`, systemd `Environment=`, gestor de secretos) | **Manda siempre.** Es el mecanismo de staging y producción |

Que el nivel 3 gane sobre el 2 no es un detalle: significa que exportar una variable a mano para una
ejecución concreta **siempre** funciona, sin tener que editar ni recordar el archivo. Y que la ausencia de
`.env` no sea un error es lo que permite que el mismo binario arranque en un contenedor donde no hay ninguno.

El parser es deliberadamente tonto: admite comentarios con `#`, el prefijo `export` y comillas simples o
dobles, pero **no expande variables ni procesa escapes**. Un archivo de configuración que se comporta como
un script es una fuente inagotable de sorpresas.

Reglas duras:

- **En staging y producción no se despliega ningún `.env` junto al binario.** Antes esta regla se apoyaba en
  que el proceso no leería el archivo; ahora **sí lo lee**, así que la razón es más fuerte, no más débil: un
  `.env` olvidado en la imagen filtra secretos **y además puede aportar valores** a cualquier variable que el
  entorno real no haya definido. El `Dockerfile` no lo copia y el `.gitignore` no lo versiona; el
  `docker build` usa el contexto del repositorio, donde `.env` está ignorado.
- Como el entorno real tiene prioridad, un `.env` presente **no puede sobrescribir** una variable inyectada
  por el orquestador. El riesgo es de omisión, no de suplantación.
- Una variable presente en el entorno con valor **cadena vacía** se trata como **ausente** y cae al default.
  Para las obligatorias (`EO_POSTGRES_URL`, `EO_AUTH_JWT_SECRET`; y `EO_REDIS_URL` solo en producción) el default es la cadena
  vacía, así que el resultado es el correcto: error de validación y proceso muerto. Nunca se arranca con
  `EO_AUTH_JWT_SECRET=""` aceptando tickets firmados con secreto vacío.
- Una sola vía (entorno) elimina la clase entera de bugs "¿de dónde salió este valor?".

---

## 3. Referencia de variables

Todas las variables del canon §17, **más `EO_WS_OUTBOUND_QUEUE_SIZE`**, que añade la implementación
(§3.8). Los rangos de esta sección son los que `internal/config` valida realmente. Convenciones de la tabla:

- **Tipo**: cómo se parsea. `duration-s` = entero de segundos; `bytes` = entero de bytes.
- **Obligatoria**: sin default; su ausencia es error fatal.
- **Secreto**: nunca se registra en logs, nunca se expone en `/metrics`, nunca llega al cliente.
- **Hot**: recargable en caliente. En MVP, **ninguna** lo es (§4.3).

### 3.1 Entorno y logging

| Variable | Tipo | Default | Rango válido | Secreto | Hot | Efecto |
|---|---|---|---|---|---|---|
| `EO_ENV` | string | `development` | **exactamente** `development` \| `test` \| `production` | No | No | Selecciona el perfil de arranque. En `production` se prohíben los secretos de desarrollo (§4.2), `EO_REDIS_URL` y `EO_WS_ALLOWED_ORIGINS` pasan a ser obligatorias y `EO_MIGRATE_ON_START` vale `false`. **La lista es cerrada**: `prod`, `Production` o `staging` abortan el arranque con `EO_ENV="prod" no es un entorno válido (usa development, test, production)`. Antes el cargador aceptaba texto libre y cualquier cadena distinta de `production` activaba en silencio la semántica de desarrollo. `test` existe para los tests de integración y la CI: se comporta como `development`. |
| `EO_LOG_LEVEL` | string | `info` | `debug` \| `info` \| `warn` \| `error` | No | No | Nivel mínimo de `log/slog`. En `debug` se emiten trazas por comando y por tick, con coste de CPU y volumen apreciables: no usar en producción salvo diagnóstico acotado. |

### 3.2 Red del proceso

| Variable | Tipo | Default | Rango válido | Secreto | Hot | Efecto |
|---|---|---|---|---|---|---|
| `EO_HTTP_ADDR` | addr | `:8080` | `host:port` o `:port`, con puerto entre 1 y 65535 | No | No | Dirección de escucha del servidor HTTP **público** (detrás del reverse proxy): upgrade WebSocket en `/ws`, `GET /health` y `GET /ready`. Nada más: la API interna tiene su propio listener. |
| `EO_INTERNAL_ADDR` | addr | `127.0.0.1:8081` | `host:port` o `:port`, con puerto entre 1 y 65535 | No | No | Dirección de escucha de la **API interna**: `POST /internal/players` (fundación, [ADR-018](../decisions/ADR-018-identity-store-and-ticket-issuer.md)) y `GET /internal/players/{playerId}` (consulta, [ADR-020](../decisions/ADR-020-stale-pending-accounts.md)), las dos llamadas sólo por `apps/web` con un token de fundación. Es un `http.Server` **aparte** del público para que el reverse proxy no pueda publicarlo ([ADR-021](../decisions/ADR-021-game-server-perimeter.md)): por defecto escucha **sólo en loopback**, y desde `8080` esas rutas responden `404`. `/health` y `/ready` **no** se sirven aquí: los consume el balanceador por el listener público. Cómo llega `apps/web` hasta él según dónde corra: [deployment.md §4.4](./deployment.md#44-el-listener-interno-no-se-publica). |
| `EO_METRICS_ADDR` | addr | `:9090` | `host:port` o `:port`, con puerto entre 1 y 65535 | No | No | Dirección de escucha de `/metrics` (Prometheus), en un `http.Server` **separado** a propósito: permite exponer 8080 al mundo y dejar 9090 accesible solo desde la red de monitorización. **Los tres listeners necesitan puertos distintos**: el cargador lo valida (§4.2, regla 8) y falla al arrancar en vez de al abrir el segundo. |

### 3.3 Dependencias

| Variable | Tipo | Default | Rango válido | Secreto | Hot | Efecto |
|---|---|---|---|---|---|---|
| `EO_POSTGRES_URL` | URL | — (**obligatoria**) | esquema `postgres://`, `postgresql://`, `pgx://` o `pgx5://` | **Sí** | No | DSN de la *durable source of truth*. Rige el pool de conexiones y toda la persistencia. También lo usa el migrador, que reescribe el esquema a `pgx5` para golang-migrate. En producción debe llevar `sslmode=require` o superior — es una regla operativa, **no** la comprueba el cargador. |
| `EO_REDIS_URL` | URL | — (**obligatoria solo en producción**) | `redis://` o `rediss://`, o **vacía** | **Sí** (contiene contraseña) | No | DSN del estado *hot/transient*: presencia (`presence:player:{playerId}`), idempotencia (`idem:{playerId}:{requestId}`) y anti-replay del ticket (`ticket:jti:{jti}`). **Vacía en desarrollo** conmuta a `internal/persistence/memory`: mismas garantías con un solo proceso, y el arranque lo avisa con un `WARN`. Con `EO_ENV=production` y vacía, el cargador **falla**: un almacén en proceso no se comparte entre instancias y el anti-replay dejaría de valer (INV-SEC-003). En producción debe usarse `rediss://` (TLS) — regla operativa, no validada por el cargador. |
| `EO_AUTH_JWT_SECRET` | string | — (**obligatoria**) | **≥ 32 caracteres**; no puede contener `dev-only` si `EO_ENV=production` | **Sí** | No | Clave HS256 con la que se firma el *game ticket* y con la que el Game Server lo verifica. Debe ser **idéntica** en emisor y verificador. Rotación en §6.3. |

### 3.4 Simulación y mundo

| Variable | Tipo | Default | Rango válido | Secreto | Hot | Efecto |
|---|---|---|---|---|---|---|
| `EO_TICK_RATE_HZ` | int | `10` | 1–1000, **y debe dividir exactamente a 1000** | No | No | Frecuencia del game loop. Período = `1000 / EO_TICK_RATE_HZ` ms; con el default, **100 ms**. Define la resolución temporal de todas las fases del tick y el umbral de `eo_game_tick_overruns_total`. Subirla multiplica el coste de CPU y el volumen de deltas. |
| `EO_WORLD_WIDTH` | int | `512` | 16–65536, **múltiplo exacto de `EO_CHUNK_SIZE`** | No | No | Ancho del mundo en tiles (eje X, hacia el este). |
| `EO_WORLD_HEIGHT` | int | `512` | 16–65536, **múltiplo exacto de `EO_CHUNK_SIZE`** | No | No | Alto del mundo en tiles (eje Y, hacia el sur). |
| `EO_WORLD_SEED` | int64 | `20260909` | cualquier int64 | No | No | Semilla de la generación determinista del terreno. **El mapa se regenera desde la semilla en cada arranque**; `world_chunks` guarda una copia para auditoría y para permitir mapas editados en el futuro, pero no es la fuente primaria. Cambiar la semilla sobre un mundo ya poblado produce un terreno distinto bajo entidades colocadas con el anterior: no se hace. |
| `EO_CHUNK_SIZE` | int | `32` | 1–256 | No | No | Lado del chunk en tiles. Con 512×512 y chunk 32 salen 16×16 = **256 chunks**. El cargador **no** exige potencia de 2, solo que el mundo sea múltiplo exacto del chunk. |
| `EO_INTEREST_RADIUS_CHUNKS` | int | `2` | 0–64 | No | No | Radio de suscripción alrededor del centro de vista, en chunks. Con 2, el área de interés es 5×5 = 25 chunks. Subirlo aumenta cuadráticamente el tamaño de `world.snapshot` y el volumen de deltas por jugador. |

### 3.5 Presencia y protección

| Variable | Tipo | Default | Rango válido | Secreto | Hot | Efecto |
|---|---|---|---|---|---|---|
| `EO_PRESENCE_TTL_SECONDS` | duration-s | `30` | 1–3600, y **estrictamente mayor** que `EO_PRESENCE_HEARTBEAT_SECONDS` | No | No | Dos usos: TTL de `presence:player:{playerId}` en Redis, y **`DisconnectGrace` del game loop**. La transición a `OFFLINE_PENDING` la decide el loop en RAM comparando contra este valor, **no** leyendo la expiración de la clave de Redis. Un jugador con varias sesiones abiertas sigue `ONLINE` mientras le quede una. |
| `EO_PRESENCE_HEARTBEAT_SECONDS` | duration-s | `10` | 1–3600, y **estrictamente menor** que `EO_PRESENCE_TTL_SECONDS` | No | No | Cadencia con la que el servidor refresca la clave de presencia. También es el `heartbeatIntervalMs` que se anuncia al cliente en `session.welcome`. La relación 10/30 da margen para perder dos heartbeats seguidos sin declarar ausente a nadie. |
| `EO_CITY_PROTECTION_MAX_HOURS` | int | `48` | 0–8760 | No | No | Cuánto dura como mucho la protección offline una vez concedida; 0 = sin tope. Al vencer, la ciudad sigue `PROTECTED` pero ya no frena ataques. Ver [../specs/presence.md](../specs/presence.md) `RN-PRESENCE-036` y [ADR-024](../decisions/ADR-024-combat-simultaneous-resolution.md). |
| `EO_COMBAT_REPATH_TICKS` | int | `5` | 1–1000 | No | No | Cada cuántos ticks, como mucho, la persecución recalcula la ruta hacia un objetivo que se movió. Ver [../specs/combat-raid.md](../specs/combat-raid.md) §4.2. |
| `EO_COMBAT_MAX_CHASE_TILES` | int | `32` | 1–1024 | No | No | Distancia Chebyshev a la que el atacante abandona la persecución. |
| `EO_COMBAT_GUARD_RADIUS_TILES` | int | `6` | 1–64 | No | No | Radio de guardia: un golpe sobre una unidad despierta a los guerreros parados de su dueño a esta distancia Chebyshev; en un golpe a una ciudad se mide a su centro. Era `4` hasta E48: con el bloque de 7 × 7 son los mismos tres tiles desde su borde ([../specs/city-scale.md](../specs/city-scale.md) `RN-SCALE-006`). Ver [../specs/combat-response.md](../specs/combat-response.md) `RN-COMBAT-014`. |
| `EO_COMBAT_LEASH_TILES` | int | `10` | 1–1024 | No | No | Correa de la respuesta automática: el guerrero abandona cuando el atacante queda más lejos de su puesto y vuelve a él (`RN-COMBAT-017`). 10 desde E48 (SPEC-CITY-SCALE Q8; antes 8): el radio de respuesta más el del anillo, para alcanzar el lado contrario de la ciudad. |
| `EO_PILLAGE_WOOD_PER_HIT` | int | `5` | 1–1000 | No | No | Madera que roba cada golpe de saqueo (SPEC-COMBAT-PILLAGE §4.2, `RN-COMBAT-021`). |
| `EO_PILLAGE_STOCK_FLOOR` | int | `50` | 1–1000000 | No | No | Suelo del almacén: ningún saqueo lo deja por debajo (`RN-COMBAT-023`, `INV-COMBAT-004`). |
| `EO_SIEGE_DAMAGE_RESET_SECONDS` | int | `300` | 1–86400 | No | No | Segundos sin golpes tras los que una casa dañada por un asedio vuelve a estar entera; un reinicio también la deja entera (SPEC-COMBAT-SIEGE `RN-COMBAT-032`). |
| `EO_TREATY_OFFER_HOURS` | int | `24` | 1–720 | No | No | Vida de una oferta de tratado sin respuesta; al vencer pasa a `EXPIRED` (`RN-DIPLO-007`). |
| `EO_TREATY_BREAK_NOTICE_MINUTES` | int | `15` | 1–1440 | No | No | Preaviso de una ruptura: el tratado sigue `ACTIVE`, con la paz y las guarniciones, hasta que vence (`RN-DIPLO-004`). |
| `EO_TREATY_RETRY_MINUTES` | int | `10` | 1–1440 | No | No | Tras un rechazo, cuánto espera quien propuso para volver a proponer al mismo jugador (`RN-DIPLO-008`). |
| `EO_TRADE_OFFER_HOURS` | int | `24` | 1–720 | No | No | Vida de una oferta de comercio sin respuesta; al vencer pasa a `EXPIRED` (SPEC-TRADE Q5, `RN-TRADE-006`). |
| `EO_MARKET_OFFER_HOURS` | int | `24` | 1–720 | No | No | Vida de una oferta del mercado; al vencer pasa a `EXPIRED` y lo que queda en custodia vuelve al almacén del vendedor, sin la comisión (SPEC-MARKETS Q10, `RN-MARKET-008`). |
| `EO_TERRITORY_CLAIM_FREE_SECONDS` | int | `300` | 1–86400 | No | No | Segundos que un guerrero tiene que aguantar para conquistar un territorio libre (SPEC-TERRITORY-CONQUEST Q3, `RN-CONQ-007`). |
| `EO_TERRITORY_CLAIM_SECONDS` | int | `600` | 1–86400 | No | No | Lo mismo para un territorio con dueño: da tiempo a que el dueño reciba el aviso y lo defienda (SPEC-TERRITORY-CONQUEST Q3). |
| `EO_FACTION_JOIN_SECONDS` | int | `900` | 1–86400 | No | No | Preaviso de una entrada en un bando: hasta entonces el jugador sigue `NEUTRAL` a todos los efectos (SPEC-FACTIONS Q3, `RN-FAC-002`). |
| `EO_FACTION_AFFINE_DAMAGE_PERMILLE` | int | `800` | 1–1000 | No | No | Daño, por mil, que recibe una unidad golpeada en tierra afín a su dueño; 800 es un 20 % menos (SPEC-FACTIONS Q6, `RN-FAC-008`). |
| `EO_CLAN_MAX_MEMBERS` | int | `20` | 2–500 | No | No | Tope de miembros de un clan; las invitaciones vivas y las entradas en vuelo cuentan al invitar (SPEC-CLANS Q5, `RN-CLAN-001`). |
| `EO_CLAN_INVITE_HOURS` | int | `24` | 1–720 | No | No | Horas de vida de una invitación a un clan (SPEC-CLANS Q3, `RN-CLAN-003`). |
| `EO_CLAN_PEACE_GRACE_SECONDS` | int | `900` | 1–86400 | No | No | Paz residual: segundos que quien sale o es expulsado de un clan sigue en paz con quienes eran sus compañeros (SPEC-CLANS Q6, `RN-CLAN-005`). |
| `EO_CLAN_LEADER_INACTIVE_SECONDS` | int | `604800` | 60–31536000 | No | No | Segundos que la ciudad del líder de un clan tiene que llevar sin estar `ONLINE` para que el liderazgo pase al oficial (o miembro) activo más antiguo; 7 días (SPEC-CLAN-GOVERNANCE Q6, `RN-CLANGOV-005`). En segundos para que el humo y los tests puedan acortarlo. |
| `EO_CLAN_MAX_ALLIES` | int | `2` | 1–20 | No | No | Tope de alianzas activas de un clan; las aceptaciones en vuelo cuentan (SPEC-CLAN-ALLIANCES Q4, `RN-CLANALLY-001`). Las ofertas no cuentan. Los plazos de las alianzas son los de los tratados (`EO_TREATY_OFFER_HOURS`, `EO_TREATY_BREAK_NOTICE_MINUTES`, `EO_TREATY_RETRY_MINUTES`), y su paz residual, `EO_CLAN_PEACE_GRACE_SECONDS`. |
| `EO_CLAN_MAX_WARS` | int | `1` | 1–20 | No | No | Tope de guerras abiertas (en preparación o activas) que declara un clan; las declaraciones en vuelo cuentan y las recibidas no (SPEC-CLAN-WARS Q7, `RN-CLANWAR-001`). La preparación es `EO_TREATY_BREAK_NOTICE_MINUTES`. |
| `EO_CLAN_WAR_HOURS` | int | `72` | 1–720 | No | No | Horas que dura como mucho una guerra desde que empieza; al cumplirse gana el clan con más puntos (SPEC-CLAN-WARS Q4, Q6, `RN-CLANWAR-006`). |
| `EO_CLAN_WAR_COOLDOWN_HOURS` | int | `24` | 0–720 | No | No | Tregua tras una guerra: horas durante las que ninguno de los dos clanes declara la guerra al otro; no da paz (SPEC-CLAN-WARS Q6). |
| `EO_CLAN_WAR_SCORE_PUSH_SECONDS` | int | `10` | 1–3600 | No | No | Cada cuántos segundos, como mucho, se difunde en `clan.update` un marcador de guerra que cambió (SPEC-CLAN-WARS §6). |
| `EO_TECHNOLOGY_RESEARCH_SECONDS` | int | `0` | 0–3600 | No | No | Si es positivo, toda investigación dura esos segundos en vez del plazo del catálogo; `0` usa el del catálogo con `production.speed`. Sólo para el humo en desarrollo (SPEC-TECHNOLOGIES §9, [ADR-046](../decisions/ADR-046-technologies.md) §3). |
| `EO_EVENT_LOG_MAX_DAYS` | int | `7` | 1–90 | No | No | Hasta cuántos días atrás lee el registro de un jugador; lo más viejo sigue en `world_events` como auditoría (`RN-LOG-003`). |
| `EO_EVENT_LOG_PAGE_SIZE` | int | `50` | 1–200 | No | No | Entradas, ya agrupadas, de una página del registro (`RN-LOG-003`). |
| `EO_EVENT_LOG_GROUP_GAP_MINUTES` | int | `10` | 1–1440 | No | No | Hueco máximo entre dos sucesos del mismo tipo y con el mismo jugador para que formen una entrada (SPEC-EVENT-LOG §4.2). |
| `EO_MESSAGE_MAX_DAYS` | int | `30` | 1–365 | No | No | Hasta cuántos días atrás se muestran los mensajes entre jugadores; la base los conserva (SPEC-MESSAGES Q4). |
| `EO_MESSAGE_PAGE_SIZE` | int | `50` | 1–200 | No | No | Mensajes de una página de una conversación (SPEC-MESSAGES §4.3). |
| `EO_MESSAGE_RATE_PER_MINUTE` | int | `10` | 1–600 | No | No | Mensajes que un jugador puede enviar por minuto, sumando sus sesiones; por encima, `RATE_LIMITED` sin cerrar la conexión (`RN-MSG-005`). |
| `EO_MESSAGE_NEW_RECIPIENTS_PER_HOUR` | int | `10` | 1–1000 | No | No | Conversaciones nuevas que un jugador puede abrir por hora (`RN-MSG-005`). |
| `EO_CITY_OFFLINE_PROTECTION_COOLDOWN_SECONDS` | duration-s | `300` | 0–86400 | No | No | Tiempo en `OFFLINE_PENDING` antes de transicionar a `PROTECTED`. Constante **de gameplay**: define la ventana en la que una ciudad recién abandonada sigue siendo atacable. Ver [../specs/presence.md](../specs/presence.md). |

### 3.6 Persistencia

| Variable | Tipo | Default | Rango válido | Secreto | Hot | Efecto |
|---|---|---|---|---|---|---|
| `EO_PERSISTENCE_FLUSH_INTERVAL_TICKS` | int | `50` | 1–100000 | No | No | Cada cuántos ticks se vuelca el conjunto *dirty* (posiciones consolidadas de unidades, HP). Con 10 Hz, 50 ticks = **5 s**. Es directamente la **ventana máxima de pérdida de estado eventual** ante un crash: bajarlo reduce esa ventana y sube la carga de escritura; subirlo, al revés. No afecta al estado write-through, que se encola inmediatamente. |
| `EO_MIGRATE_ON_START` | bool | `true` fuera de producción, `false` con `EO_ENV=production` | `true/false`, `1/0`, `yes/no`, `on/off` | No | No | Si el servidor aplica las migraciones pendientes al arrancar. Cómodo en desarrollo; en producción se desactiva porque varias instancias levantándose a la vez competirían por el mismo esquema — allí se ejecuta el binario `cmd/migrate` como paso previo del despliegue. Un valor ilegible es un error, no un silencio. Ver [ADR-012](../decisions/ADR-012-database-migrations.md). |

### 3.7 Pathfinding

| Variable | Tipo | Default | Rango válido | Secreto | Hot | Efecto |
|---|---|---|---|---|---|---|
| `EO_PATHFINDING_MAX_NODES` | int | `50000` | 100–10000000 | No | No | Tope de nodos expandidos por búsqueda A\*: 20 000 hasta [ADR-031](../decisions/ADR-031-pathfinding-node-cap-50k.md), que lo subió para que las rutas a la colina quepan. Al excederse se rechaza con `PATH_TOO_LONG`. Es la defensa principal contra que un jugador consuma CPU del tick con destinos patológicos. |
| `EO_PATHFINDING_MAX_DISTANCE` | int | `256` | 1–65536 | No | No | Distancia máxima admitida entre origen y destino, en tiles. Al excederse: `PATH_TOO_LONG`, **antes** de ejecutar la búsqueda. |

### 3.7-bis Fundación

| Variable | Tipo | Default | Rango válido | Secreto | Hot | Efecto |
|---|---|---|---|---|---|---|
| `EO_FOUNDING_MAX_NEIGHBOR_TILES` | int | `96` | 24–65536 | No | No | Si ya hay ciudades, una nueva nace a esta distancia de Chebyshev, como mucho, de alguna existente y con una ruta de caravana entre los dos depósitos dentro de `EO_PATHFINDING_MAX_NODES` y `EO_PATHFINDING_MAX_DISTANCE` ([SPEC-TRADE-REACH](../specs/trade-reach.md), `RN-CITY-024`); si ningún sitio del mundo lo cumple, funda sin la condición. No baja de 24, la separación mínima entre ciudades (`RN-CITY-004`). Por encima de `EO_PATHFINDING_MAX_DISTANCE` no sirve: más lejos no llega ninguna caravana. Lo lee el listener interno al fundar (y `cmd/devseed`), no el tick. |

### 3.7.1 La caída de una ciudad

| Variable | Tipo | Default | Rango válido | Secreto | Hot | Efecto |
|---|---|---|---|---|---|---|
| `EO_CITY_ASSAULT_SECONDS` | int | `900` | 1–86400 | No | No | Lo que una unidad tiene que sostener el estandarte en el anillo de una ciudad en brecha para que caiga ([SPEC-CITY-FALL](../specs/city-fall.md) Q1, `RN-SIEGE-011`). El humo lo acorta. |
| `EO_CITY_FALL_IMMUNITY_HOURS` | int | `72` | 0–8760 | No | No | Horas desde su fundación, o su refundación, en las que una ciudad no se puede asaltar (`RN-CITY-029`, Q7); el saqueo y el derribo no cambian. `0` la quita: sólo para el humo. |
| `EO_CITY_REFOUND_MIN_DISTANCE` | int | `64` | 0–65536 | No | No | Distancia de Chebyshev mínima de la ciudad refundada a la que cayó y a la del vencedor (`RN-CITY-027`, Q6); si ningún sitio la cumple, se funda como un alta. `0` la quita. |
| `EO_CITY_FOUND_WOOD` | int | `800` | 1–1000000 | No | No | Madera que cuesta fundar una segunda ciudad, del almacén de la ciudad del aldeano ([SPEC-MULTI-CITY](../specs/multi-city.md) `RN-CITY-030`, Q3). |
| `EO_CITY_FOUND_STONE` | int | `400` | 1–1000000 | No | No | Piedra que cuesta fundar una segunda ciudad (`RN-CITY-030`, Q3). |

### 3.8 WebSocket

| Variable | Tipo | Default | Rango válido | Secreto | Hot | Efecto |
|---|---|---|---|---|---|---|
| `EO_WS_MAX_MESSAGE_BYTES` | bytes | `16384` | 256–4194304 | No | No | Tamaño máximo de mensaje entrante (16 KiB con el default). Un frame por encima lo corta `SetReadLimit` y la conexión se cierra con el estándar `1009`, sin `system.error`: `MESSAGE_TOO_LARGE` está reservado y ningún camino lo emite (`internal/websocket/server.go`, `ErrReadLimit`). Debe ser ≤ al límite del reverse proxy, o el proxy cortará antes y el cliente verá un cierre opaco en vez del `1009`. |
| `EO_WS_RATE_LIMIT_PER_SECOND` | int | `20` | 1–10000 | No | No | Tasa sostenida de mensajes por conexión. Al agotarse el cubo, el primer mensaje rechazado emite `RATE_LIMITED` y cierra la conexión con `4429`, sin tolerar reincidencia (`internal/websocket/server.go`, `CodeRateLimited`). |
| `EO_WS_RATE_LIMIT_BURST` | int | `40` | 1–20000, y **≥ `EO_WS_RATE_LIMIT_PER_SECOND`** | No | No | Capacidad del *token bucket*: ráfaga tolerada por encima de la tasa sostenida. Cubre el pico legítimo de un jugador arrastrando la vista (`session.view`) sin castigarlo. |
| `EO_WS_OUTBOUND_QUEUE_SIZE` | int | `256` | 8–65536 | No | No | Tamaño de la **cola de salida por conexión**. Es la contrapresión del lado servidor: si un cliente no consume sus deltas y la cola se llena, la sesión se cierra con **4500** y el cliente reconecta pidiendo un snapshot limpio. Subirlo tolera clientes más lentos a costa de memoria por conexión; bajarlo corta antes. **No aparece en `.env.example`**: se toma el default salvo que se declare. |
| `EO_WS_ALLOWED_ORIGINS` | lista | — (vacía: cualquier origen; **obligatoria en producción**) | orígenes `scheme://host[:port]` con `http` o `https`, separados por comas, **sin ruta** | No | No | Lista blanca de la cabecera `Origin` en el upgrade de `/ws` ([ADR-021](../decisions/ADR-021-game-server-perimeter.md)). Un navegador la envía siempre y no deja al script cambiarla: es lo que impide que otra página abierta en el mismo navegador abra sesiones de juego (*cross-site WebSocket hijacking*). Comparación exacta sin distinguir mayúsculas; `null` (iframe aislado, `file://`) no casa nunca. Una petición **sin** `Origin` —`scripts/smoke.mjs`, `curl`, otro servidor— se admite siempre: no es un navegador y no lleva las cookies de nadie. Un origen no listado recibe **403** antes del handshake y un `warn` «origen rechazado en el upgrade de WebSocket». Una entrada con ruta (`https://x/`), sin esquema o con `ws://` es un **error de arranque**: nunca casaría y en producción dejaría fuera a todos los jugadores sin que nada lo dijera. En producción la lista lleva el dominio exacto del frontend; no hay comodines. |
| `EO_WS_MAX_CONNECTIONS` | int | `5000` | 0–1000000; **0 = sin tope** | No | No | Tope de sockets de `/ws` abiertos en el proceso, contados desde **antes** del upgrade y hasta que la goroutine de la conexión termina: un socket que nunca envía `session.hello` también ocupa plaza durante sus 5 s de handshake ([ADR-021](../decisions/ADR-021-game-server-perimeter.md)). Por encima, el upgrade responde **`503 Service Unavailable`** con `Retry-After: 5` y no abre socket; se cuenta en `eo_ws_connections_rejected_total{reason="max_connections"}` y se registra en `warn`. El límite de descriptores del proceso (`ulimit -n`) tiene que quedar por encima de este valor más las conexiones a PostgreSQL y Redis: ver [deployment.md §3.2](./deployment.md#32-composición-en-el-vps). |
| `EO_WS_MAX_CONNECTIONS_PER_IP` | int | `32` | 0–100000; **0 = sin tope** | No | No | Tope de sockets de `/ws` abiertos **por IP**, con el mismo recuento. Por encima, **`429 Too Many Requests`** con `Retry-After: 5`; `reason="max_connections_per_ip"`. La IP es la del socket salvo con `EO_TRUST_PROXY_HEADERS=true`. **Detrás de un reverse proxy, sin esa variable, todas las conexiones comparten la IP del proxy y este tope sería el del servidor entero**: el arranque lo avisa en `warn` en producción. Varios jugadores detrás de una misma NAT (una oficina, una universidad, un operador móvil con CGNAT) comparten el cupo: 32 es holgado para una NAT doméstica y corto para un CGNAT grande; se sube, o se pone a 0, si los logs muestran rechazos legítimos. Es por IP exacta; agregar IPv6 por `/64` es **TBD (fuera de MVP)**. |
| `EO_TRUST_PROXY_HEADERS` | bool | `false` | `true`/`false`, `1`/`0`, `yes`/`no`, `on`/`off` | No | No | Si la IP de una conexión se toma de las cabeceras del proxy (`X-Forwarded-For`, y `X-Real-IP` a falta de ella) en lugar de la del socket. **La misma variable, con el mismo significado y la misma lectura, que `apps/web`** (§3.8-bis): en el Game Server gobierna el tope por IP. De `X-Forwarded-For` se toma el elemento que está `EO_TRUSTED_PROXY_COUNT` posiciones **por la derecha** —el que añadió el último proxy de confianza—, nunca el primero, que escribe quien quiera; con Nginx vale tanto `$remote_addr` como `$proxy_add_x_forwarded_for`. Sólo con un reverse proxy delante. Sin proxy y con `true`, cualquiera elige su IP y se salta el tope. |
| `EO_TRUSTED_PROXY_COUNT` | int | `1` | 1–10 | No | No | Cuántos proxies de confianza añaden su salto a `X-Forwarded-For`; la IP del cliente es el N-ésimo elemento por la derecha. Si la lista es más corta que N, ningún proxy de confianza la escribió y la conexión cuenta por la IP del socket. Declarar más proxies de los que hay deja al atacante elegir la IP que se le atribuye. Sólo tiene efecto con `EO_TRUST_PROXY_HEADERS=true`. La misma variable, con el mismo rango, que lee `apps/web` (§3.8-bis). |

### 3.8-bis Identidad (las lee `apps/web`, no el Game Server)

Desde [ADR-018](../decisions/ADR-018-identity-store-and-ticket-issuer.md) el alta, el login y la sesión web viven
en el servidor de Next.js. Estas variables las lee `apps/web/src/server/config.ts` en tiempo de ejecución,
con los errores reportados todos juntos como `internal/config`; `internal/config` no lee ninguna, y ninguna
lleva el prefijo `NEXT_PUBLIC_`. En desarrollo, `apps/web` carga el `.env` de la raíz sin pisar el entorno.

| Variable | Tipo | Default | Rango válido | Secreto | Efecto |
|---|---|---|---|---|---|
| `EO_AUTH_JWT_SECRET` | string | — | ≥ 32 caracteres; sin `dev-only` en producción | **Sí** | El **mismo** que verifica el Game Server (§3.3): `apps/web` firma con él el game ticket y el token de fundación. |
| `EO_IDENTITY_POSTGRES_URL` | DSN | — (obligatoria) | URL de PostgreSQL | **Sí** | Almacén de identidad: `accounts` y `web_sessions`, en una base y con un rol propios. En local la crea `pnpm run pg:identity` con una contraseña aleatoria que escribe sólo en el `.env`. **TLS se activa en la propia URL**, con la semántica de node-postgres (`pg` 8.23), que no es la de libpq: `?sslmode=verify-full` cifra y verifica el certificado contra las CA del sistema, o contra la indicada con `&sslrootcert=/ruta/ca.pem`; `sslmode=require`, `prefer` y `verify-ca` son hoy alias de `verify-full` con un aviso de obsolescencia y en `pg` 9 dejarán de verificar, así que no los uses; `sslmode=no-verify` cifra sin verificar y `sslmode=disable` (el del cluster local) no cifra. El pool del proceso tiene sus plazos fijados en código (§3.10). |
| `EO_GAME_SERVER_INTERNAL_URL` | URL | `http://localhost:8081` | URL HTTP(S) | No | Base a la que `apps/web` llama `POST /internal/players` y `GET /internal/players/{id}`. Desde [ADR-021](../decisions/ADR-021-game-server-perimeter.md) apunta al **listener interno** (`EO_INTERNAL_ADDR`, `127.0.0.1:8081` por defecto), no al puerto público del juego: contra `8080` esas rutas responden `404`. |
| `EO_AUTH_RATE_LIMIT_PER_MINUTE` | int | `10` | 1–100000 | No | Intentos de alta y login por minuto **por IP**. Cada uno calcula `scrypt`: sin límite, cualquiera hace quemar CPU al servidor web, y en el login es lo único que separa una contraseña de la fuerza bruta. Sólo actúa cuando la IP se conoce (`EO_TRUST_PROXY_HEADERS=true`). **Por proceso**: con varias instancias de Next.js, cada una lleva su cuenta. |
| `EO_AUTH_RATE_LIMIT_BURST` | int | `5` | 1–10000 | No | Capacidad del cubo por IP. Un humano que se equivoca de contraseña dos veces no lo nota; un script sí. |
| `EO_AUTH_RATE_LIMIT_USER_PER_MINUTE` | int | `20` | 1–100000 | No | Intentos de alta y login por minuto **por nombre de usuario** (sin distinguir mayúsculas), vengan de donde vengan. Es lo que frena la fuerza bruta repartida entre muchas direcciones y lo que sigue protegiendo cuando la IP no se conoce. Más amplio que el de una IP para que un atacante no pueda dejar fuera a un jugador con menos tráfico del que ya delata el log. |
| `EO_AUTH_RATE_LIMIT_USER_BURST` | int | `10` | 1–10000 | No | Capacidad del cubo por usuario. |
| `EO_AUTH_RATE_LIMIT_GLOBAL_PER_MINUTE` | int | `120` | 1–100000 | No | Tope de alta y login por minuto **de todo el proceso**: acota el coste total de `scrypt` (`N = 2^15, r = 8, p = 3`, unos 0,25 s de un hilo del *threadpool* y 32 MiB por intento). Dos por segundo mantienen el cálculo lejos de saturar el *pool* de cuatro hilos de Node. Sin proxy es lo único que acota a un solo cliente. Debe ser al menos tan amplio como el cupo por IP y el cupo por usuario: el arranque lo valida. |
| `EO_AUTH_RATE_LIMIT_GLOBAL_BURST` | int | `30` | 1–10000 | No | Capacidad del cubo global: treinta `scrypt` encolados son unos dos segundos de espera para el último. |
| `EO_AUTH_TICKET_RATE_LIMIT_PER_MINUTE` | int | `1200` | 1–100000 | No | Tope de `POST /api/auth/ticket` y `POST /api/auth/logout` por minuto **de todo el proceso**. No calculan `scrypt` pero sí consultan la base: esto acota a veinte consultas por segundo una lluvia de cookies inventadas. Los cupos por sesión (60 / 30) y por IP (240 / 120) son constantes (§3.10). |
| `EO_AUTH_TICKET_RATE_LIMIT_BURST` | int | `600` | 1–10000 | No | Capacidad del cubo global del ticket: absorbe la reconexión de un centenar de jugadores tras un reinicio (cada cliente pide como mucho siete tickets en su primer minuto). |
| `EO_TRUST_PROXY_HEADERS` | bool | `false` | `true`/`false` | No | Si se cree a `X-Forwarded-For` (y a `X-Real-IP` a falta de ella) para conocer la IP del cliente. **Actívalo sólo con un proxy inverso delante.** Sin esto no hay cupo por IP y protegen el global y el de usuario; sin proxy y con esto, cualquiera falsifica la cabecera. El valor por defecto es el seguro. **También la lee el Game Server** (§3.8), para el tope de conexiones por IP, con la misma lectura: es la misma decisión —hay o no un proxy de confianza delante— tomada una vez para los dos procesos. |
| `EO_TRUSTED_PROXY_COUNT` | int | `1` | 1–10 | No | Cuántos proxies de confianza añaden su salto a `X-Forwarded-For`. La IP del cliente es el N-ésimo elemento **por la derecha** de la lista: el primero lo escribe quien quiera, el atacante incluido, y jamás se usa. Si la lista es más corta que N, no se cree ninguno. Declarar más proxies de los que hay deja al atacante elegir la IP que se le atribuye. Sólo tiene efecto con `EO_TRUST_PROXY_HEADERS=true`. **También la lee el Game Server** (§3.8), con el mismo significado. |

Hasta ADR-018, `EO_AUTH_RATE_LIMIT_*` y `EO_TRUST_PROXY_HEADERS` las leía el Game Server, que era quien
calculaba bcrypt; cambiaron de proceso, no de nombre ni de significado. Desde
[ADR-021](../decisions/ADR-021-game-server-perimeter.md), `EO_TRUST_PROXY_HEADERS` y `EO_TRUSTED_PROXY_COUNT`
las leen los dos procesos, y los dos sacan la IP del cliente de la misma forma.

### 3.9 Constantes NO configurables por entorno

Estos cuatro tiempos del transporte WebSocket **están fijados en código** (`internal/config`), no se leen del
entorno y no hay variable `EO_` que los cambie. Cambiarlos exige recompilar, y por eso el reverse proxy tiene
que ser más tolerante que ellos (ver [deployment.md](./deployment.md#43-reglas-de-timeout-que-no-se-negocian)):

| Constante | Valor | Papel |
|---|---|---|
| `WSHandshakeTimeout` | **5 s** | Plazo máximo para que el cliente envíe `session.hello` tras el upgrade. Al agotarse: cierre **4408**. |
| `WSPingInterval` | **15 s** | Cadencia del ping del servidor. Mantiene viva la conexión a través de NAT y proxies. |
| `WSReadTimeout` | **45 s** | Silencio máximo tolerado en la lectura. Da margen para perder dos pings seguidos. |
| `WSWriteTimeout` | **10 s** | Plazo máximo para completar una escritura hacia el cliente. |

Y tres plazos de los servidores HTTP (`net/http`), fijados en `cmd/server` ([ADR-021](../decisions/ADR-021-game-server-perimeter.md)). Acotan lo que un socket puede ocupar sin terminar de hablar; **no** afectan a un WebSocket ya establecido, porque gorilla retira estos plazos del socket al hacer el upgrade y desde ahí mandan los cuatro de arriba:

| Constante | Valor | Papel |
|---|---|---|
| `httpReadHeaderTimeout` | **10 s** | Plazo para recibir las cabeceras de una petición. |
| `httpReadTimeout` | **15 s** | Plazo para recibir la petición entera, cuerpo incluido. |
| `httpIdleTimeout` | **60 s** | Silencio máximo de una conexión keep-alive entre dos peticiones. |

### 3.10 Variables que no son configuración del servidor

| Variable | Ámbito | Notas |
|---|---|---|
| `EO_INTEGRATION` | Solo tests | Gate del nivel *integration*: con `EO_INTEGRATION=1` se ejecutan; sin él, `t.Skip`. Además hace falta la etiqueta de compilación `integration`. **No la lee `internal/config`.** |
| `EO_TEST_POSTGRES_URL` | Solo tests | DSN de la base contra la que corren los tests de integración. Si está vacía se usa el valor por defecto del propio test, `postgres://empires:empires_dev_password@localhost:5432/empires_test?sslmode=disable` (una base aparte de `empires`: los tests vacían todas sus tablas; `internal/persistence/postgres/testenv_integration_test.go`). **No la lee `internal/config`.** |
| `EO_TEST_IDENTITY_POSTGRES_URL` | Solo tests | DSN del almacén de identidad de tests (`empires_identity_test`), para `apps/web/src/server/store.integration.test.ts`. El test se niega si la base no termina en `_test`. |
| `EO_TEST_REDIS_URL` | Solo tests | DSN de Redis para los tests de integración; por defecto `redis://localhost:6379/1` — la base **1**, no la 0 que usa `EO_REDIS_URL`, para no pisar el estado de desarrollo. **No la lee `internal/config`.** |
| `NEXT_PUBLIC_GAME_SERVER_WS_URL` | Solo frontend | URL del WebSocket, tal y como aparece en `.env.example`. Al llevar prefijo `NEXT_PUBLIC_` **se incrusta en el bundle del navegador**: es información pública por construcción y jamás debe contener credenciales. **No forma parte del catálogo `EO_` del Game Server** y `internal/config` no la lee. Ver [deployment.md](./deployment.md#2-frontend-nextjs-en-vercel). |
| `EO_BOT_PASSWORD` | Solo bots | Contraseña de las cuentas `bot_*` de `pnpm run bots` ([SPEC-BOTS](../specs/bots.md) §4.4). Obligatoria: sin ella el proceso no arranca, y no hay valor por defecto. Al menos 12 caracteres. Vive sólo en el `.env` local (los bots leen de él únicamente las `EO_BOT_*`) y nunca se escribe en el registro de una ejecución (`RN-BOT-006`). **No la lee `internal/config`.** |
| `EO_BOT_THINK_MS` | Solo bots | Cada cuánto despierta cada bot a decidir, en ms: `2000` por defecto, entre `500` y `60000`. Con dos comandos por despertar, el valor por defecto es 1 msg/s por bot, lejos de `EO_WS_RATE_LIMIT_PER_SECOND`. **No la lee `internal/config`.** |
| `EO_BOT_WEB`, `EO_BOT_SERVER` | Solo bots | Valores por defecto de `--web` (`http://localhost:3001`) y `--server` (`NEXT_PUBLIC_GAME_SERVER_WS_URL` o `ws://localhost:8080/ws`). **No las lee `internal/config`.** |
| `EO_IMAGE_TAG` | Solo despliegue | Etiqueta (SHA de commit) de la imagen que referencia el `docker-compose.yml` del VPS. Es una variable **de tooling de despliegue**, no de configuración del servidor: el proceso Go no la lee. Ver [deployment.md](./deployment.md#32-composición-en-el-vps). |

Otras constantes que **no** son configuración porque viven en código o en datos: `TILE_W = 64` y
`TILE_H = 32` (proyección isométrica, exclusiva del cliente); √2 en punto fijo `1414214/1000000` para el paso
diagonal; las escalas de coste del A\* `costScaleOrtho = 1000` y `costScaleDiag = 1414`, con la heurística
octile ponderada por `MinTerrainCostUnits = 6` (ROAD); los códigos de cierre WS
`4400/4401/4403/4408/4429/4500`; el TTL de 60 s del *game ticket* y del token de fundación (en `apps/web`), el margen de 30 s de desfase de reloj con que el Game Server verifica su `iat` y su `exp` (`auth.ClockSkew`, [ADR-021](../decisions/ADR-021-game-server-perimeter.md)) y el de 120 s de `ticket:jti:{jti}`; la vida de 7 días de la sesión web y el coste de `scrypt` (`N = 2^15, r = 8, p = 3`); el TTL
de 300 s de `idem:{playerId}:{requestId}`; los cupos de ticket y cierre de sesión de `apps/web` por sesión (60 por
minuto, ráfaga 30, `TICKET_SESSION_POLICY`) y por IP (240 / 120, `TICKET_IP_POLICY`), que fija la política de
reconexión del cliente, y el tope de 4096 bytes del cuerpo del alta y del login; los plazos del pool del almacén de
identidad (`IDENTITY_POOL_OPTIONS` en `apps/web/src/server/store.ts`: 5 conexiones, 5 s para conectar, 30 s de
inactividad, `statement_timeout` de 5 s en el servidor y `query_timeout` de 10 s en el cliente, con *keepalive*; las
migraciones usan una conexión dedicada fuera del pool, sin esos plazos); el tamaño de la cola de comandos del loop (8192); el presupuesto
de apagado ordenado (25 s, con 15 s para drenar la cola de persistencia) y el umbral de 5 s tras el cual
`/ready` marca el game loop como `stale`; y las eras, que viven en la tabla `eras`.

---

## 4. Validación al arrancar: fail-fast

### 4.1 Principio

El proceso **no arranca** con una configuración inválida. Nada de defaults silenciosos para valores
obligatorios, nada de "clamp" callado de un valor fuera de rango, nada de warnings que nadie lee. Un valor
mal puesto tiene que producir un proceso muerto y un mensaje que diga exactamente qué corregir.

La razón es operativa: un Game Server autoritativo que arranca con `EO_TICK_RATE_HZ=0` o con un
`EO_AUTH_JWT_SECRET` vacío no falla de forma visible, falla de forma **sutil** — y en un mundo persistente
las consecuencias se escriben en Postgres antes de que nadie lo note.

### 4.2 Orden de validación

1. **Parseo por tipo y rango individual**, variable a variable, según §3. Un entero que no parsea produce
   `EO_X="…" no es un entero válido`; uno fuera de rango, `EO_X=N fuera del rango permitido [min, max]`; un
   `EO_ENV` fuera de la lista cerrada, `EO_ENV="…" no es un entorno válido (usa development, test, production)`.
   En todos los casos el valor efectivo cae al default y el error queda anotado.
2. **Presencia de obligatorias.** `EO_POSTGRES_URL` y `EO_AUTH_JWT_SECRET`: ausente o vacía → error.
   `EO_REDIS_URL` solo es obligatoria si `EO_ENV=production`.
3. **Las ocho validaciones cruzadas**, las que ninguna variable puede comprobar sola:

   | # | Regla | Por qué existe |
   |---|---|---|
   | 1 | `EO_AUTH_JWT_SECRET` de **al menos 32 caracteres** | Por debajo de eso, HS256 se firma con una clave adivinable. |
   | 2 | `EO_AUTH_JWT_SECRET` **no puede contener `dev-only`** si `EO_ENV=production` | Es la cadena del secreto de `.env.example`: convierte el despliegue accidental de la plantilla en un proceso muerto en vez de en una llave maestra pública. |
   | 3 | `EO_TICK_RATE_HZ` debe **dividir exactamente a 1000** | Si no, el tick no dura un número entero de milisegundos y toda la aritmética temporal del movimiento arrastra un error acumulativo. |
   | 4 | `EO_WORLD_WIDTH` y `EO_WORLD_HEIGHT` deben ser **múltiplos exactos** de `EO_CHUNK_SIZE` | Un mundo que no encaja en chunks enteros deja una franja sin chunk al que suscribirse. |
   | 5 | `EO_PRESENCE_HEARTBEAT_SECONDS` **estrictamente menor** que `EO_PRESENCE_TTL_SECONDS` | Con heartbeat ≥ TTL la presencia expiraría entre latidos y los jugadores conectados parpadearían a ausentes. |
   | 6 | `EO_WS_RATE_LIMIT_BURST` **≥** `EO_WS_RATE_LIMIT_PER_SECOND` | Un *bucket* con capacidad menor que su tasa de recarga no puede sostener siquiera la tasa nominal. |
   | 7 | `EO_WS_ALLOWED_ORIGINS` **no puede estar vacía** si `EO_ENV=production` | Sin lista, el upgrade de `/ws` acepta cualquier `Origin`: cualquier página web abriría sesiones de juego desde el navegador de un jugador que tenga la web abierta ([ADR-021](../decisions/ADR-021-game-server-perimeter.md)). |
   | 8 | `EO_HTTP_ADDR`, `EO_METRICS_ADDR` y `EO_INTERNAL_ADDR` con **puertos distintos** | Dos listeners en el mismo puerto fallan al abrir el segundo, ya en marcha. Se compara sólo el puerto porque `:8080` escucha en todas las interfaces y choca con cualquier `host:8080`. Error: `EO_INTERNAL_ADDR=":8080" repite el puerto 8080 de EO_HTTP_ADDR`. |

**La validación acumula TODOS los errores y los reporta juntos**, no de uno en uno. Arreglar la
configuración de un despliegue con un reinicio por error es tiempo de indisponibilidad regalado.

Reglas que **no** aplica el cargador, y que por tanto son responsabilidad del procedimiento de despliegue
(ver el checklist de [deployment.md](./deployment.md#9-checklist-de-seguridad-previo-a-producción)):
`sslmode=require` en `EO_POSTGRES_URL`, esquema `rediss://` en `EO_REDIS_URL` y `EO_LOG_LEVEL != debug` en
producción. No están automatizadas: si se te olvidan, el proceso arranca. (Que los tres listeners no
compartan puerto sí lo valida el cargador desde [ADR-021](../decisions/ADR-021-game-server-perimeter.md).)

### 4.3 Mensajes de error

Formato: qué variable, qué valor se recibió, qué se esperaba, todo en una lista bajo una sola cabecera. El
valor de una variable secreta **nunca** se imprime.

```text
fallo fatal: configuración inválida:
  - EO_AUTH_JWT_SECRET es obligatoria
  - EO_TICK_RATE_HZ=0 fuera del rango permitido [1, 1000]
  - EO_WORLD_WIDTH (500) y EO_WORLD_HEIGHT (512) deben ser múltiplos exactos de EO_CHUNK_SIZE (32)
```

```text
fallo fatal: configuración inválida:
  - EO_AUTH_JWT_SECRET debe tener al menos 32 caracteres
```

```text
fallo fatal: configuración inválida:
  - EO_AUTH_JWT_SECRET tiene el valor de desarrollo en un entorno de producción
```

El proceso escribe esto en stderr y sale con estado 1. Este comportamiento se testea: `internal/config`
tiene casos para los valores por defecto, para las obligatorias ausentes y para **todas** las validaciones
cruzadas, con la aserción sobre el error devuelto.

### 4.4 Hot reload

**Ninguna variable es recargable en caliente en MVP.** Cambiar cualquier valor exige reiniciar el proceso, y
un reinicio del Game Server tiene un procedimiento propio y consecuencias para los jugadores conectados:
ver [deployment.md](./deployment.md#8-estrategia-ante-reinicio) y
[disaster-recovery.md](./disaster-recovery.md#e1-crash-del-game-server).

Razón de fondo: el struct de configuración es inmutable y compartido sin sincronización con el loop de
simulación. Hacerlo mutable exigiría sincronización en la ruta caliente del tick, o *snapshots* por tick, y
ninguna de las dos cosas se justifica para el único candidato razonable (`EO_LOG_LEVEL`). Un endpoint de
cambio de nivel de log en caliente queda como **TBD (fuera de MVP)**.

---

## 5. Infraestructura frente a gameplay

### 5.1 Dos familias con reglas distintas

| | Configuración de infraestructura | Constantes de gameplay |
|---|---|---|
| Ejemplos | `EO_POSTGRES_URL`, `EO_REDIS_URL`, `EO_HTTP_ADDR`, `EO_METRICS_ADDR`, `EO_LOG_LEVEL`, `EO_ENV`, `EO_WS_OUTBOUND_QUEUE_SIZE` | `EO_TICK_RATE_HZ`, `EO_WORLD_*`, `EO_CHUNK_SIZE`, `EO_INTEREST_RADIUS_CHUNKS`, `EO_PRESENCE_*`, `EO_CITY_OFFLINE_PROTECTION_COOLDOWN_SECONDS`, `EO_PATHFINDING_*`, `EO_FOUNDING_MAX_NEIGHBOR_TILES`, `EO_WS_MAX_MESSAGE_BYTES`, `EO_WS_RATE_LIMIT_*` |
| Difiere entre entornos | Sí, siempre | No: local, staging y producción deben compartir valores |
| Cambiarla altera el comportamiento observable del juego | No | **Sí** |
| Cambiarla invalida tests de simulación | No | **Sí** |
| Requiere ADR para cambiar el default | No | **Sí** |

La distinción importa porque tienen ciclos de vida opuestos. La primera familia *debe* variar por entorno.
La segunda *no debe*: si el cooldown de protección son 300 s en producción y 10 s en local, el
comportamiento que se prueba no es el que se despliega, y los tests de simulación dejan de significar algo.
La forma legítima de acortar tiempos en un test es **inyectar `FakeClock`**, no cambiar la constante.

### 5.2 Por qué ninguna constante de gameplay se hardcodea

1. **Punto único de verdad.** El canon fija que ningún valor de gameplay se hardcodea en más de un lugar.
   Un `300` en el dominio y otro en un test es una divergencia esperando a ocurrir.
2. **Balanceo sin recompilar.** Ajustar el cooldown de protección o el radio de interés es una decisión de
   producto que debe poder tomarse con un reinicio, no con un ciclo de build.
3. **Testabilidad.** Los tests construyen un `config.Config` explícito con los valores del caso. Si el
   dominio leyera literales, no habría manera de probar el borde.
4. **Auditoría.** El valor efectivo se registra al arrancar (log estructurado, secretos redactados), de modo
   que ante un incidente se puede reconstruir con qué reglas corría el mundo en ese momento.

Los valores que **sí** viven en datos, no en configuración, siguen la misma lógica llevada al extremo: las
eras (`STONE_AGE` 20, `BRONZE_AGE` 50, `IRON_AGE` 100, `CASTLE_AGE` 150) están en la tabla `eras`, sembradas
por la migración `000002_seed_catalogs`, no en código ni en variables de entorno; los costes de terreno en
unidades enteras (`GRASSLAND` 10, `FOREST` 16, `HILL` 18, `ROAD` 6; `MOUNTAIN` y `WATER` no transitables) y
el `baseMsPerTile` de cada tipo de unidad (`VILLAGER` = 600 ms) son propiedades del dominio definidas en un
solo sitio. Ver [../database/schema.md](../database/schema.md).

### 5.3 Registro de la configuración efectiva

Al arrancar, y **antes de tocar ninguna dependencia**, el servidor emite una línea de log de nivel `info`
con la configuración de simulación ya validada. Ningún secreto aparece en ella:

```json
{"level":"info","msg":"arrancando Empires Online game server","env":"production","tick_rate_hz":10,"world":"512x512","chunk_size":32}
```

Después llegan las líneas del resto del arranque, útiles para reconstruir un incidente: `migraciones
aplicadas` (con `from` y `to`) o `esquema ya al día`, `mundo generado y persistido` / `mundo existente
cargado` (con `seed`, `tick` y `epoch_ms`), `mundo rehidratado` (con unidades, ciudades, movimientos
reanudados, llegados durante la caída y fallidos), y las dos de escucha con sus direcciones efectivas.

Lo que ese registro **no** incluye hoy es una huella de los secretos que permita comparar dos despliegues
sin revelarlos —por ejemplo, las primeras posiciones del SHA-256 de `EO_AUTH_JWT_SECRET`—. Sería útil
exactamente en el escenario de §6.3 (verificar que emisor y verificador comparten clave tras una rotación);
mientras no exista, esa verificación se hace probando una conexión real. Queda como **TBD (fuera de MVP)**.

---

## 6. Manejo de secretos

Secretos del sistema: `EO_AUTH_JWT_SECRET`, y las credenciales embebidas en `EO_POSTGRES_URL` y
`EO_REDIS_URL`. No hay más en MVP.

### 6.1 Reglas innegociables

1. **Nunca en el repositorio.** Ni en `.env`, ni en `ci.yml`, ni en un comentario, ni en un fixture de test.
   `.env` está en `.gitignore`; lo versionado es `.env.example` con un marcador explícito
   (`dev-only-insecure-secret-change-me-before-any-deployment`), elegido para que contenga la cadena
   `dev-only` y el arranque lo rechace en `EO_ENV=production`. El `docker-compose.yml` de la raíz sí lleva
   la contraseña de desarrollo de Postgres (`empires_dev_password`) en claro: es un valor local por
   definición, no viaja a ningún entorno desplegado.
2. **Nunca en el cliente.** Todo lo que lleva prefijo `NEXT_PUBLIC_` se incrusta en el bundle del navegador.
   `EO_AUTH_JWT_SECRET` se usa **solo** en el runtime del servidor de Next (API route que emite el ticket) y
   en el Game Server. Un secreto en una variable `NEXT_PUBLIC_` es una fuga inmediata y total: cualquiera
   podría firmar tickets para cualquier `playerId`.
3. **Nunca en logs ni en métricas.** El logger redacta; `/metrics` no expone etiquetas derivadas de
   credenciales. Un DSN completo en un mensaje de error de conexión es la fuga más común: los errores de
   conexión se reportan con host y base, sin usuario ni contraseña.
4. **Nunca en la URL.** Ni en query strings, ni en el path del WebSocket. El *game ticket* viaja en el
   **payload** de `session.hello`, no como parámetro de la URL de conexión, precisamente para que no acabe en
   los access logs del reverse proxy.
5. **Distintos por entorno.** Local, staging y producción tienen secretos independientes. Un secreto de
   desarrollo que funcione en producción convierte cada máquina de desarrollo en una llave maestra.

### 6.2 Dónde vive cada secreto

| Entorno | Almacén | Inyección |
|---|---|---|
| Local | Archivo `.env` (ignorado por git), generado por el desarrollador a partir de `.env.example` | Exportado al entorno por la shell o el tooling **antes** de arrancar el proceso; `config.Load()` solo lee el entorno (§2) |
| Vercel (frontend) | *Environment Variables* del proyecto, ámbito Production/Preview/Development | Runtime del servidor de Next |
| VPS (Game Server) | Archivo de entorno con permisos `0600` propiedad de root, referenciado desde la unidad systemd o `--env-file` de Docker | Entorno del proceso |
| Postgres / Redis gestionados | Credenciales generadas por el proveedor | Referenciadas en `EO_POSTGRES_URL` / `EO_REDIS_URL` |

El archivo de entorno del VPS nunca se copia a la imagen Docker. Ver
[deployment.md](./deployment.md#3-game-server-en-vps).

### 6.3 Rotación de `EO_AUTH_JWT_SECRET`

**Lo primero, entender qué se ve afectado y qué no.** El *game ticket* se verifica **una sola vez**, en el
handshake: el servidor comprueba firma, `exp` y `aud`, consume el `jti` en Redis y, a partir de ahí, la
autorización de la conexión reside en la sesión establecida. Por tanto:

- **Las sesiones WebSocket ya establecidas NO se ven afectadas por una rotación.** Nadie es expulsado.
- Lo único afectado son las **conexiones nuevas** durante la ventana de propagación: si el emisor (Next.js)
  y el verificador (Game Server) no comparten el mismo secreto, el ticket falla y la conexión se cierra con
  `4401`, sin mensaje previo ([ADR-019](../decisions/ADR-019-handshake-failure-close-code.md)).
- Como el ticket tiene **TTL de 60 s**, cualquier ticket emitido con el secreto viejo caduca solo. No hay
  arrastre largo.

**Procedimiento (rotación planificada):**

1. Genera el nuevo secreto (**≥ 32 caracteres**, con entropía criptográfica: `openssl rand -base64 48`) y
   anota su huella SHA-256 abreviada en el registro de rotaciones.
2. **Anuncia una ventana corta.** Elige una franja de bajo tráfico. El objetivo es que la ventana en la que
   los dos lados difieren dure segundos, no minutos.
3. Actualiza el secreto en Vercel (emisor) y en el archivo de entorno del VPS (verificador) **antes** de
   reiniciar nada. Escribir la variable no la activa: la activación es el reinicio.
4. Reinicia el Game Server (`docker compose up -d --force-recreate` o `systemctl restart`) y, en paralelo,
   dispara el redeploy del frontend. La ventana efectiva es el desfase entre ambas activaciones.
5. Verifica: `/ready` en 200 y **una conexión de prueba completa** (`session.hello` → `session.welcome`).
   Esa conexión es hoy la única comprobación real de que emisor y verificador comparten clave, porque el
   servidor no registra una huella del secreto (§5.3).
6. Vigila `eo_ws_messages_total` y la tasa de cierres `4401` durante 10 minutos. Un repunte sostenido
   significa que un lado quedó con el secreto viejo.
7. Revoca el secreto anterior en el almacén y registra la rotación con fecha, motivo y huellas.

**Impacto esperado:** los jugadores conectados no notan nada. Un jugador que intente conectar exactamente
dentro de la ventana recibe `4401`; el cliente debe reintentar pidiendo un ticket nuevo con *backoff*, y en
el segundo intento entra. Ese reintento es una obligación del cliente, no un extra.

**Rotación de emergencia (secreto comprometido):** se salta el paso 2, se ejecuta inmediatamente, y además
se invalidan las sesiones activas: reiniciar el Game Server cierra todas las conexiones y fuerza a todo el
mundo a obtener un ticket nuevo con el secreto nuevo. La indisponibilidad es la de un reinicio normal
(ver [deployment.md](./deployment.md#8-estrategia-ante-reinicio)), y es el precio correcto a pagar ante un
compromiso.

**Rotación sin ninguna ventana de fallo** exigiría que el verificador aceptase simultáneamente dos claves
(la actual y la anterior), lo que implicaría una variable adicional que el canon no define. Queda como
**TBD (fuera de MVP)**.

### 6.4 Rotación de credenciales de Postgres y Redis

El proveedor gestionado permite crear un segundo usuario antes de retirar el primero, así que aquí sí hay
solapamiento real:

1. Crea el nuevo rol con los mismos privilegios.
2. Actualiza `EO_POSTGRES_URL` / `EO_REDIS_URL` en el archivo de entorno del VPS.
3. Reinicia el Game Server siguiendo el procedimiento de despliegue.
4. Verifica `/ready` y las métricas `eo_database_latency_seconds` / `eo_redis_latency_seconds`.
5. Elimina el rol antiguo **solo después** de comprobar que no queda ninguna conexión suya activa.

---

## Referencias

- [local-development.md](./local-development.md) — `.env.example` y su derivación.
- [deployment.md](./deployment.md) — inyección de configuración en Vercel y en el VPS.
- [monitoring.md](./monitoring.md) — qué métricas vigilar tras un cambio de configuración.
- [../architecture/game-loop.md](../architecture/game-loop.md) — efecto de `EO_TICK_RATE_HZ` y `EO_PERSISTENCE_FLUSH_INTERVAL_TICKS`.
- [../specs/presence.md](../specs/presence.md) — semántica de las variables `EO_PRESENCE_*` y del cooldown de protección.
- [../decisions/ADR-010-authentication-game-ticket.md](../decisions/ADR-010-authentication-game-ticket.md) — el *game ticket* que firma `EO_AUTH_JWT_SECRET`.
- [../decisions/ADR-007-game-loop-frequency.md](../decisions/ADR-007-game-loop-frequency.md) — por qué `EO_TICK_RATE_HZ=10`.
