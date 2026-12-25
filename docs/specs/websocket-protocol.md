# Protocolo WebSocket v1

Especificación normativa y completa del contrato cliente↔servidor de Empires Online: envelopes, límites, códigos de cierre, catálogo de mensajes v1, errores, idempotencia y ordenamiento.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-PROTOCOL` |
| Estado | Implemented (2026-11-03; ver [README.md](README.md) §4, «Precisión (2026-11-03)») |
| Milestone | M3 Realtime, con los mensajes que añadieron M7 y E1 a E9 |
| Reemplaza a | — |

---

## 1. Objetivo

Definir, sin ambigüedad, el único canal de comunicación en tiempo real entre el cliente web y el Game Server autoritativo (`services/game-server`, módulo Go con `go 1.25.11` como versión mínima). Un ingeniero que llegue nuevo debe poder escribir cliente o servidor únicamente con este documento y los esquemas de `packages/protocol`.

> **Fuente de verdad.** El contrato lo definen los esquemas Zod de `packages/protocol/src/v1/` y su implementación Go en `services/game-server/internal/protocol/`. Este documento describe ese contrato; si difiere del código, **el documento está mal**. Cada ficha de mensaje de las secciones 7 y 8 es un reflejo literal de `internal/protocol/protocol.go` y de `packages/protocol/src/v1/{client,server,common,errors}.ts`.

El cliente web (`apps/web`, Next.js + PixiJS 8) existe y habla este protocolo; las obligaciones del cliente aquí descritas son el contrato, y qué parte de ellas cumple hoy está en [../architecture/frontend.md](../architecture/frontend.md) §3 y en [../architecture/networking.md](../architecture/networking.md) §7.1.

El protocolo materializa el principio no negociable número 1: *client sends intent, server determines truth*. El cliente jamás transmite estado autoritativo (posición final, HP, resultado de pathfinding, ETA, ownership, cooldowns). Envía **intenciones** y recibe **hechos**.

## 2. Scope

Dentro del scope de v1:

- Handshake autenticado por *game ticket* y establecimiento de sesión.
- Keepalive aplicativo (`session.ping` / `session.pong`) además del ping/pong de frames WebSocket.
- Gestión de área de interés por chunk (`session.view`).
- Sincronización del área de interés (`world.snapshot`, terreno incluido) y deltas incrementales (`entity.*`, `city.update`, `territory.update`).
- Ciclo de vida completo del movimiento de unidades (`unit.move`, `unit.cancel_move` y sus cinco mensajes de salida).
- Entrada y salida de la guarnición (`unit.garrison`, `unit.ungarrison`), con la ciudad anfitriona en `garrisonCityId` ([garrison.md](garrison.md), [ADR-017](../decisions/ADR-017-garrison-commands.md)).
- El combate ([combat-raid.md](combat-raid.md)): `unit.attack`, el estado `ATTACKING`, la unidad `WARRIOR` y la muerte (`entity.despawn { DEAD }`).
- La economía de la madera ([economy-wood.md](economy-wood.md)): recolección (`unit.gather`), casa (`city.build`) y entrenamiento (`city.train`); `building.spawn` y `building.update`; `stocks` y `production` en las ciudades; el estado `WORKING` y la carga (`carrying`) de las unidades.
- El agotamiento del bosque ([economy-forest.md](economy-forest.md)): `forests` en el snapshot y `forest.update` (§8.17), los dos aditivos (`R-VER-2`, `R-VER-3`).
- El registro ([event-log.md](event-log.md)): `event_log.fetch` y `event_log.seen` (§7.14), que atiende la conexión sin pasar por la simulación, y `event_log.page` (§8.19).
- El asedio ([combat-siege.md](combat-siege.md)): `unit.demolish` (§7.15), la vida de los edificios (`hp` y `maxHp` en `BuildingView`, `hp` en `building.update`), `building.destroyed` (§8.20) y `besiegedAtMs` en `city.update`.
- La piedra y el avance de era ([economy-stone.md](economy-stone.md)): `unit.gather` también sobre una colina (§7.8), `city.advance` (§7.16), `hills` en el snapshot y `hill.update` (§8.21), `STONE` en `stocks`, `carryingResource` en las unidades, y `era` y `advance` en las ciudades; todo aditivo (`R-VER-2`, `R-VER-3`).
- El comercio ([trade.md](trade.md)): `trade.propose`, `trade.respond` y `trade.cancel` (§7.17), `trade.update` (§8.22), `tradeOffers` en el snapshot, `TRADE` como tipo proponible de `treaty.propose` (§7.13) y las cantidades de los tratos en el registro (`tradeGive`, `tradeGet`); todo aditivo (`R-VER-2`, `R-VER-3`).
- Los avisos en vivo ([live-notices.md](live-notices.md)): `event_log.notice` (§8.23), aditivo (`R-VER-3`).
- Las civilizaciones ([civilizations.md](civilizations.md)): `civilization` en `CityView` (un `CivilizationCode`), obligatorio porque toda ciudad tiene una y fija porque no cambia, así que `city.update` no lo lleva; sin mensajes nuevos. Los rasgos no viajan: los plazos y la vida llegan resueltos ([ADR-035](../decisions/ADR-035-civilization-traits.md) §7).
- Los bienes de civilización ([civilization-goods.md](civilization-goods.md)): `city.craft` (§7.19), `craft` en `CityView` y en `city.update` (`{ good, amount, completesAtMs }` o `null`), `WINE`, `SILK`, `SPICES` y `FURS` en `Stocks` y en las líneas de un trato, y `WORKSHOP` en `BuildingType`; todo aditivo (`R-VER-2`, `R-VER-3`).
- Las caravanas ([caravans.md](caravans.md)): la unidad `CARAVAN` en `UnitType` (no en `city.train`), `caravan.update` (§8.24) y `caravans` en el snapshot, los tipos `CARAVAN_ARRIVED`, `CARAVAN_CAPTURED`, `CARAVAN_INTERCEPTED` y `CARAVAN_LOST` en el registro (los tres últimos también en `event_log.notice`) y `cargo` en los dos; sin mensajes cliente → servidor nuevos: se ataca con `unit.attack`. Todo aditivo (`R-VER-2`, `R-VER-3`).
- La conquista ([territory-conquest.md](territory-conquest.md)): `unit.claim` (§7.18), `claim` en `TerritoryView` con `contested` como «hay una reclamación activa», el estado `CLAIMING`, los tipos `TERRITORY_CLAIMED`, `TERRITORY_LOST` y `TERRITORY_TAKEN` en el registro y en `event_log.notice`, y `territoryId`/`territoryName` en las dos; todo aditivo (`R-VER-2`).
- Los mensajes entre jugadores ([messages.md](messages.md)): `message.send`, `message.list`, `message.fetch`, `message.read` y `message.block` (§7.20), que atiende la conexión sin pasar por la simulación, y `message.new` (§8.25), `message.inbox` (§8.26) y `message.page` (§8.27); todo aditivo (`R-VER-3`).
- Las facciones ([factions.md](factions.md)): `faction.join` (§7.21), `faction` (un `FactionCode`, obligatorio) y `factionJoin` (`{ faction, atMs }` o `null`) en `CityView` y en `city.update`, y `ownerFaction` en `TerritoryView` (un `FactionCode` o `null`, siempre presente); sin mensajes servidor → cliente nuevos (`R-VER-3`).
- Los clanes ([clans.md](clans.md)): `clan.create`, `clan.invite`, `clan.respond`, `clan.leave` y `clan.expel`, que pasan por la simulación, y `clan.lookup`, `clan.chat.send`, `clan.chat.fetch` y `clan.chat.read`, que atiende la conexión (§7.22); `clan.update` (§8.28), `clan.info` (§8.29), `clan.chat.new` (§8.30) y `clan.chat.page` (§8.31); `clan` (`{ id, tag }` o `null`, obligatorio) en `CityView` y en `city.update`; los tipos `CLAN_EXPELLED` (también en `event_log.notice`) y `CLAN_MEMBER_EXPELLED` en el registro; todo aditivo (`R-VER-2`, `R-VER-3`).
- El gobierno del clan ([clan-governance.md](clan-governance.md)): `clan.promote { playerId, officer }` y `clan.transfer { playerId }`, que pasan por la simulación (§7.22); `OFFICER` en `role` de `clan.update` y `clan.info`; los tipos `CLAN_LEADERSHIP_RECEIVED` y `CLAN_LEADERSHIP_INHERITED` (también en `event_log.notice`) y `CLAN_LEADERSHIP_GIVEN` y `CLAN_LEADERSHIP_LOST` en el registro, con `clanTag`. El valor `OFFICER` es nuevo en un enum estricto: el cliente y el servidor lo estrenan juntos.
- Los territorios de clan ([clan-territories.md](clan-territories.md)): `forClan` en `unit.claim` (§7.18), opcional; `ownerClan` (`{ id, name, tag }` o `null`, siempre presente) y `claim.clan` (`{ id, tag }`, opcional) en `TerritoryView` (§8.9); `territories[]` (`{ id, name, x, y }`) en `ClanView` (§8.28) y en `clan.info` (§8.29); `clanTag` en las entradas y los avisos de la conquista (§8.19, §8.23); sin tipos nuevos (`R-VER-2`).
- Las alianzas entre clanes ([clan-alliances.md](clan-alliances.md)): `clan.alliance.propose { clanId }`, `clan.alliance.respond { allianceId, accept }` y `clan.alliance.cancel { allianceId }`, que pasan por la simulación (§7.22); `alliances` (obligatorio) en `ClanView` (§8.28) y en `clan.info` (§8.29); los tipos `CLAN_ALLIANCE_OFFERED`, `CLAN_ALLIANCE_ACCEPTED` y `CLAN_ALLIANCE_BREAK_ANNOUNCED` (también en `event_log.notice`) y `CLAN_ALLIANCE_REJECTED` en el registro, con `clanTag`. El campo nuevo es obligatorio: el cliente y el servidor lo estrenan juntos.
- Las unidades de civilización ([civilization-units.md](civilization-units.md)): `LEGIONARY`, `CATAPHRACT`, `HORSE_ARCHER` y `BERSERKER` en `UnitType` y en el `type` de `city.train` (§7.10); sin mensajes ni campos nuevos. Los valores son nuevos en un enum estricto: el cliente y el servidor los estrenan juntos. Las estadísticas no viajan: el catálogo de presentación `units.json` y `unit` en el de civilizaciones ([ADR-043](../decisions/ADR-043-civilization-units.md) §7).
- La Edad de los Castillos ([castle-age.md](castle-age.md)): `city.advance` desde la Edad de Hierro (§7.16); `CASTLE` en `BuildingType` (también en `city.build`, §7.9); `targetUnitId` (`EntityId | null`, opcional) en `BuildingView` y en `building.update` (§8.16), el objetivo del castillo; los tipos `UNIT_LOST_TO_CASTLE` y `CASTLE_KILL` en el registro y en `event_log.notice` (§8.19, §8.23); sin mensajes nuevos. `CASTLE` y los dos tipos son valores nuevos en enums estrictos: el cliente y el servidor los estrenan juntos ([ADR-044](../decisions/ADR-044-castle-shooting.md) §6 y §7).
- Las guerras entre clanes ([clan-wars.md](clan-wars.md)): `clan.war.declare { clanId }`, `clan.war.peace { warId, offer }` y `clan.war.surrender { warId }`, que pasan por la simulación (§7.22); `wars` y `warRecord` (obligatorios) en `ClanView` (§8.28) y en `clan.info` (§8.29); los tipos `CLAN_WAR_DECLARED`, `CLAN_WAR_PEACE_OFFERED` y `CLAN_WAR_ENDED` en el registro y en `event_log.notice`, con `clanTag`, `startsAtMs` y, en el final, `warResult`, `warReason`, `ourScore` y `theirScore` (opcionales); `breakReason: "WAR"` en la ruptura de un pacto que abrió una guerra (§8.19, §8.23). Los campos de `ClanView` son obligatorios y los tipos, valores nuevos de un enum estricto: el cliente y el servidor los estrenan juntos ([ADR-045](../decisions/ADR-045-clan-wars.md)).
- El árbol tecnológico ([technologies.md](technologies.md)): `city.research { cityId, technology }` (§7.23), el 48.º tipo; `research` (`{ technology, completesAtMs }` o `null`) y `technologies` (lista de códigos), opcionales y sólo en la vista y en el `city.update` del dueño (§8.8); el catálogo de presentación `technologies.json`. `technology` es un código validado por patrón, no un enum estricto: una tecnología nueva no rompe a un cliente viejo ([ADR-046](../decisions/ADR-046-technologies.md) §5). Todo aditivo (`R-VER-2`, `R-VER-3`).
- Los mercados ([markets.md](markets.md)): `market.post { give, want, lots }`, `market.buy { offerId, lots }` y `market.cancel { offerId }`, que pasan por la simulación, y la consulta `market.list { receive?, pay? }`, que atiende la conexión (§7.24), del 49.º al 52.º tipo; `market.update` (§8.32) y `market.listing` (§8.33); `marketOffers[]`, opcional, en `world.snapshot` (§8.4); `MARKET` en `BuildingType` (también en `city.build`, §7.9); `MARKET_SOLD` y `MARKET_EXPIRED` en el registro, con `lots` (opcional), y `otherPlayerId` que pasa a admitir `null`, sólo en `MARKET_EXPIRED` (§8.19). `MARKET`, los dos tipos y el `null` son cambios en enums o campos estrictos: el cliente y el servidor los estrenan juntos ([ADR-047](../decisions/ADR-047-markets.md)).
- Los arietes y las murallas ([siege-engines.md](siege-engines.md)): `WALL` en `BuildingType` (también en `city.build`, §7.9, que sólo la admite en el centro de la ciudad) y `RAM` en `UnitType` y en el `type` de `city.train` (§7.10); `buildingType` (opcional) en las entradas `HOUSE_LOST` y `HOUSE_DESTROYED` del registro (§8.19) y en el aviso `HOUSE_DESTROYED` (§8.23); sin mensajes nuevos, el catálogo se queda en 52 tipos. `WALL` y `RAM` son valores nuevos de enums estrictos: el cliente y el servidor los estrenan juntos ([ADR-048](../decisions/ADR-048-siege-engines-and-wall.md)). El catálogo de presentación `units.json` gana `siegeDamage` y `siegeIntervalMs`.
- La caída de una ciudad ([city-fall.md](city-fall.md)): `unit.assault { unitId, cityId }` (§7.25), el 53.º tipo, hostil; `assault` (`{ playerId, unitId, startedAtMs, endsAtMs }`, opcional) y `fallImmuneUntilMs` (opcional) en `CityView`, y `assault` en `city.update` (la vista al confirmarse un asalto, `null` al romperse); `city.fallen { cityId, ownerPlayerId, byPlayerId, atMs }` (§8.34); `CITY_ASSAULTED`, `CITY_LOST` y `CITY_TAKEN` en `EventLogKind` y en `EventLogNoticeKind`, con `fallsAtMs` (opcional) en la entrada y el aviso. La unidad que asalta viaja con `status: CLAIMING`, sin valor nuevo. Los tres tipos del registro son valores nuevos de enums estrictos: el cliente y el servidor los estrenan juntos ([ADR-050](../decisions/ADR-050-city-fall.md)).
- El multiciudad ([multi-city.md](multi-city.md)): `unit.found_city { unitId }` (§7.26), el 54.º tipo, no hostil; sin mensaje servidor→cliente nuevo: al confirmarse, las sesiones del fundador reciben un `world.snapshot` centrado en la ciudad nueva. `CITY_FOUNDED` en `EventLogKind` (no en `EventLogNoticeKind`), sin otro jugador. `CityView` no cambia: la capital es la de id menor ([ADR-051](../decisions/ADR-051-multi-city-capital.md)). Es un valor nuevo de un enum estricto: el cliente y el servidor lo estrenan juntos.
- La ciudad tomada ([city-taken.md](city-taken.md)): `takenCityId` (opcional) en `city.fallen` (§8.34), la ciudad del vencedor que la tomó; la tomada llega como cualquier ciudad que entra en la vista y sus edificios heredados como `building.spawn` con su `cityId` nuevo, y el vencedor recibe un `world.snapshot` centrado en ella. Aditivo: un cliente que no lo conoce sigue funcionando.
- El comercio desde cualquier ciudad ([trade-from-city.md](trade-from-city.md)): `cityId` (opcional) en `trade.propose` (§7.17), `market.post` y `market.buy` (§7.24), la ciudad propia de la que sale la orden; sin él, la capital. Aditivo: sin tipos nuevos.
- Los avisos de la ciudad tomada ([city-taken-notices.md](city-taken-notices.md)): `taken` (opcional, sólo `true`) en `EventLogEntry` y en `event_log.notice`, en `CITY_LOST` y `CITY_TAKEN` cuando el vencedor se quedó la ciudad. Aditivo.
- Las ciudades propias en el snapshot ([multi-city.md](multi-city.md) §9.1, precisión del 2026-11-26): `ownCities` (`{ id, centerX, centerY, era }[]`, opcional, hasta 4) en `world.snapshot` (§8.4), las ciudades en pie de quien lo recibe aunque no estén en su área, la capital primero: «H» y el tope de «Fundar ciudad» las cuentan todas. Aditivo (`R-VER-2`).
- Errores estables, idempotencia por `requestId`, ordenamiento por `seq`.

### 2.1 No-scope (Fuera de MVP)

No forman parte de v1 y **no deben documentarse ni implementarse como si existieran**: combate y resolución de daño, recursos distintos de la madera, edificios distintos de la casa, chat, caravanas, clanes, ranking, unidades navales, IA de NPC. La fase 4 del tick (`resolve simulation`) está reservada para combate y hoy es un no-op; ver [../architecture/game-loop.md](../architecture/game-loop.md).

Tampoco entran en v1:

- **Compresión** (`permessage-deflate`), binario/CBOR, batching de múltiples envelopes por frame: `TBD (fuera de MVP)`. v1 es JSON UTF-8, un envelope por frame de texto.
- Edificios como un *kind* más de `entity.*`: desde E1 existen (`buildings`), pero viajan por sus propios mensajes, `building.spawn`, `building.update` y, desde E8, `building.destroyed` (§8.15, §8.16, §8.20), y el `TOWN_CENTER` sigue descrito dentro de la ciudad. Unificarlos con las unidades es `TBD (fuera de MVP)`.
- **Cota máxima de waypoints** de una polilínea: `TBD (fuera de MVP)`. Ver la nota de la ficha 8.12.

## 3. Versionado y política de compatibilidad

La versión viaja **en cada mensaje**, en el campo `v` (entero). En v1 el valor es siempre `1` (`protocol.Version`, `PROTOCOL_VERSION`).

| Regla | Detalle |
|---|---|
| R-VER-1 | Un mensaje con `v` distinto de una versión soportada se rechaza con `UNSUPPORTED_VERSION`. En el handshake implica cierre `4400`; ya dentro de la sesión, el mensaje se descarta y la conexión continúa. |
| R-VER-2 | Añadir un **campo opcional** a un payload servidor→cliente es aditivo y NO rompe v1. El cliente antiguo lo ignora. Esta regla es la razón de que los esquemas servidor→cliente no sean estrictos (ver S-7). |
| R-VER-3 | Añadir un **tipo de mensaje nuevo** servidor→cliente es aditivo. El cliente debe descartar silenciosamente los `type` que no conoce, sin cerrar la conexión y sin loguear como error. |
| R-VER-4 | Renombrar o eliminar un campo, cambiar su tipo, cambiar la semántica de un valor existente, volver obligatorio un campo opcional o eliminar un `type` es **incompatible**: obliga a crear v2. |
| R-VER-5 | v1 y v2 **coexisten**. El servidor acepta ambas durante la ventana de migración; la sesión queda fijada a la versión del `session.hello`. Mezclar versiones dentro de una conexión es `UNSUPPORTED_VERSION`. |
| R-VER-6 | Nunca se rompe v1 en silencio. Todo cambio incompatible requiere ADR, bump de major del paquete `@empires-online/protocol` y directorio nuevo `packages/protocol/src/v2/`. |
| R-VER-7 | Los códigos de error de la sección 9 son **estables**: su string jamás cambia. Se pueden añadir códigos nuevos; el cliente trata un código desconocido como `INTERNAL_ERROR` a efectos de UI. |

## 4. Transporte

| Aspecto | Valor v1 |
|---|---|
| Esquema | `wss://` (TLS obligatorio en cualquier entorno que no sea local) |
| Endpoint | `/ws` sobre `EO_HTTP_ADDR` (por defecto `:8080`) → `wss://<host>/ws` |
| Origen | El upgrade comprueba la cabecera `Origin` contra la lista blanca `EO_WS_ALLOWED_ORIGINS` (orígenes exactos `scheme://host[:port]`, sin distinguir mayúsculas). Un origen no listado recibe **`403`** antes del handshake. Una petición **sin** `Origin` no viene de un navegador y se admite siempre. Vacía = cualquier origen, sólo fuera de producción: allí el arranque la exige ([ADR-021](../decisions/ADR-021-game-server-perimeter.md)). |
| Subprotocolo | v1 **no negocia** `Sec-WebSocket-Protocol`. La versión viaja en el campo `v` de cada envelope. Registrar un subprotocolo con nombre es `TBD (fuera de MVP)`. |
| Formato de frame | Frame de **texto**, JSON válido, codificación **UTF-8**. |
| Un frame | Exactamente **un envelope**. No hay *framing* de varios mensajes por frame ni fragmentación aplicativa. |
| Tamaño máximo entrante | **16 KiB** = 16384 bytes (`EO_WS_MAX_MESSAGE_BYTES`), aplicado por `conn.SetReadLimit` sobre el frame entrante. Es un límite del **sentido entrante**: los mensajes salientes no se truncan (ver la nota de tamaño de 8.4). |
| Rate limit entrante | **20 msg/s** (`EO_WS_RATE_LIMIT_PER_SECOND`) con **burst 40** (`EO_WS_RATE_LIMIT_BURST`), token bucket por conexión. |
| Tope de conexiones | **5000** sockets en el proceso (`EO_WS_MAX_CONNECTIONS`) y **32** por IP (`EO_WS_MAX_CONNECTIONS_PER_IP`), contados desde antes del upgrade hasta el cierre, autenticados o no. Por encima, el upgrade responde **`503`** (tope global) o **`429`** (tope de esa IP) con `Retry-After: 5` y no abre socket. La IP es la del socket salvo con `EO_TRUST_PROXY_HEADERS=true` ([ADR-021](../decisions/ADR-021-game-server-perimeter.md)). |
| Cola de salida | **256** mensajes por conexión (`EO_WS_OUTBOUND_QUEUE_SIZE`, rango 8–65536). Si se llena, la sesión se cierra con `4500`. |
| Ping | El servidor envía un ping de control WebSocket cada **15 s**. El cliente debe responder pong (lo hace el navegador de forma automática). |
| Read timeout | **45 s** sin ningún frame recibido del cliente → cierre. Cada frame recibido, incluido el pong de control, renueva el deadline. |
| Write timeout | **10 s** por escritura. Una escritura fallida cierra la sesión con `4500`. |
| Handshake | El primer mensaje debe ser `session.hello` **antes de 5 s** desde el establecimiento del WebSocket; si no, cierre `4408`. |

`WSHandshakeTimeout = 5s`, `WSPingInterval = 15s`, `WSReadTimeout = 45s` y `WSWriteTimeout = 10s` son **constantes de código**, no variables de entorno: no hay ninguna `EO_` que las controle.

### 4.1 Reglas de serialización

| Regla | Detalle |
|---|---|
| S-1 | Los identificadores `bigint GENERATED ALWAYS AS IDENTITY` (`unitId`/`id` de unidad, `movementId`, `cityId`, `territoryId`) se serializan como **número JSON entero**. El esquema los acota a `[1, Number.MAX_SAFE_INTEGER]` (`EntityId`), de modo que ningún id emitido puede perder precisión en el `number` de JavaScript. |
| S-2 | `playerId` y `sessionId` son **UUID** en formato canónico. `playerId` es `players.id` (`uuid` en PostgreSQL); `sessionId` lo genera el servidor en memoria al aceptar la conexión y **no** es un `bigint` de la tabla `sessions`. |
| S-3 | Todo instante absoluto es epoch **milliseconds** UTC en un campo `*Ms` de tipo `number` entero (`serverTimeMs`, `startTimeMs`, `arrivalTimeMs`, `protectionUntilMs`, `ts`). Nunca strings ISO en el canal de tiempo real. `tMs` es la excepción semántica: es un **offset** relativo a `startTimeMs`, no un instante. |
| S-4 | Coordenadas `x`, `y`: enteros `int32` en espacio de **tiles**. El servidor nunca envía píxeles; la proyección isométrica es responsabilidad exclusiva del cliente. |
| S-5 | Un chunk se identifica por el **par `{cx, cy}`** (`ChunkRef`), nunca por un índice lineal: `cx = x / chunkSize`, `cy = y / chunkSize` con `chunkSize = EO_CHUNK_SIZE` (32 en MVP). No existe ningún campo `chunkId` en el protocolo v1. |
| S-6 | En los deltas servidor→cliente, campo **ausente** y `null` **no son equivalentes**: ausente significa "sin cambios en este delta"; `null` significa "el servidor afirma que no hay valor" (p. ej. `protectionUntilMs: null`, `movement: null`, `cityId: null`). |
| S-7 | Los esquemas **cliente→servidor son estrictos** (`.strict()` en Zod → `additionalProperties: false` en el JSON Schema): una propiedad desconocida se rechaza. Los esquemas **servidor→cliente NO son estrictos en el cliente**, deliberadamente: Zod descarta lo que no conoce, y es lo que permite añadir campos opcionales (R-VER-2) sin invalidar a un cliente antiguo que valide lo que recibe. El JSON Schema exportado sí cierra esos objetos (`additionalProperties: false`), y por eso el test de contrato del servidor, que valida con él todo lo que emite, exige que el servidor no emita ningún campo que el contrato no declare: un campo nuevo se declara primero en Zod. La asimetría es intencionada: hacia dentro se cierra la puerta para detectar drift y bloquear estado no contractual (INV-SEC-001); hacia fuera se deja abierta para poder evolucionar. |
| S-8 | El terreno viaja como **base64** de `size*size` bytes en orden fila-mayor, un byte por tile con el valor numérico del tipo de terreno: `GRASSLAND=0`, `FOREST=1`, `HILL=2`, `MOUNTAIN=3`, `WATER=4`, `ROAD=5`. |

### 4.2 Rate limiting

Token bucket por conexión: capacidad `EO_WS_RATE_LIMIT_BURST` (40), recarga `EO_WS_RATE_LIMIT_PER_SECOND` (20) fichas/segundo, un token por frame entrante (los pong de control no consumen token, porque no pasan por el lector de mensajes). Al agotarse, en el mismo paso:

1. El frame se **descarta sin ejecutar**.
2. El servidor emite `system.error` con `code: "RATE_LIMITED"` (sin `requestId`: el frame aún no se había parseado).
3. El servidor **cierra inmediatamente con `4429`**. No hay ronda de gracia.

**No existe ningún sub-límite específico para `session.view`.** Todos los mensajes cliente→servidor comparten el mismo bucket global. Un límite dedicado por tipo de mensaje es `TBD (fuera de MVP)` y, de introducirse, exigiría una variable `EO_` propia en la configuración. **Precisión (2026-11-14, [messages.md](messages.md) `RN-MSG-005` y Q6, [ADR-038](../decisions/ADR-038-player-messages-session-subsystem.md) §5):** desde E16, `message.send` tiene además dos límites propios por jugador, sumando sus sesiones: `EO_MESSAGE_RATE_PER_MINUTE` envíos por minuto y `EO_MESSAGE_NEW_RECIPIENTS_PER_HOUR` conversaciones nuevas por hora. No sustituyen al bucket global: se aplican después, a los frames que ya pasaron por él. Superarlos responde `system.error { RATE_LIMITED }` **con el `requestId` y sin cerrar la conexión**; el bucket global sigue cerrando con `4429`, y el cierre es lo que distingue los dos casos.

## 5. Envelopes

### 5.1 Cliente → Servidor

```ts
interface ClientEnvelope<T extends ClientMessageType, P> {
  v: 1;
  type: T;
  requestId: string;  // UUID
  payload: P;
}
```

```go
// internal/protocol/protocol.go
type Inbound struct {
    V         int             `json:"v"`
    Type      string          `json:"type"`
    RequestID string          `json:"requestId"`
    Payload   json.RawMessage `json:"payload"`
}
```

| Campo | Tipo | Obligatorio | Significado |
|---|---|---|---|
| `v` | `1` | Sí | Versión del protocolo. Distinto de una versión soportada → `UNSUPPORTED_VERSION`. |
| `type` | `string` | Sí | Uno de los cincuenta y cuatro tipos cliente→servidor de v1 (catálogo cerrado `ClientMessageTypes`). Desconocido → `INVALID_MESSAGE`. |
| `requestId` | `string` (UUID) | Sí en los cincuenta y cuatro tipos, según el esquema Zod. El servidor lo **exige** hoy en los comandos de juego (`unit.move`, `unit.cancel_move`, `unit.garrison`, `unit.ungarrison`, `unit.gather`, `city.build`, `city.train`, `city.advance`, `city.craft`, `city.research`, `unit.attack`, `unit.pillage`, `unit.demolish`, `unit.claim`, `unit.assault`, `unit.found_city`, `treaty.propose`, `treaty.respond`, `treaty.cancel`, `trade.propose`, `trade.respond`, `trade.cancel`, `market.post`, `market.buy`, `market.cancel`, `faction.join`, `clan.create`, `clan.invite`, `clan.respond`, `clan.leave` y `clan.expel`), donde es la clave de idempotencia; en los de sesión y en los del registro lo usa sólo para correlacionar la respuesta (I-1) | Correlación y clave de idempotencia. Ver sección 10. |
| `payload` | `object` | Sí | Objeto específico del `type`, **estricto**: ninguna propiedad adicional. Nunca `null`. |

El payload se deja sin decodificar (`json.RawMessage`) hasta después de validar versión, tipo y autorización: no se gasta trabajo en mensajes que van a rechazarse.

### 5.2 Servidor → Cliente

```ts
interface ServerEnvelope<T extends ServerMessageType, P> {
  v: 1;
  type: T;
  seq: number;
  ts: number;
  requestId?: string;  // UUID, sólo si responde a un comando
  payload: P;
}
```

```go
type Outbound struct {
    V         int    `json:"v"`
    Type      string `json:"type"`
    Seq       uint64 `json:"seq"`
    TS        int64  `json:"ts"`
    RequestID string `json:"requestId,omitempty"`
    Payload   any    `json:"payload"`
}
```

| Campo | Tipo | Obligatorio | Significado |
|---|---|---|---|
| `v` | `1` | Sí | Versión del protocolo. |
| `type` | `string` | Sí | Uno de los treinta y cuatro tipos servidor→cliente de v1. |
| `seq` | `number` (uint64) | Sí | Contador **monótono estrictamente creciente por conexión**, empieza en `1`. Se reinicia en cada conexión nueva. Ver sección 11. |
| `ts` | `number` | Sí | Epoch ms del reloj del servidor en el momento de encolar el mensaje. Es la referencia temporal del cliente. |
| `requestId` | `string` | **Se omite** salvo que el mensaje responda a un comando concreto | La etiqueta `json:"requestId,omitempty"` garantiza que el campo **no aparece** cuando no aplica: un broadcast (`entity.*`, `city.update`, `territory.update`, `unit.movement.*` dirigidos al chunk) nunca lleva un `requestId` vacío que el cliente pudiera confundir con una respuesta. Lo verifica el contract test `TestRequestIDSeOmiteCuandoNoAplica`. |
| `payload` | `object` | Sí | Objeto específico del `type`, **no estricto** (S-7). |

## 6. Ciclo de vida de la conexión

```mermaid
sequenceDiagram
    participant C as Cliente
    participant H as apps/web (/api/auth/*)
    participant G as Game Server WS (Go)
    participant R as Redis
    C->>H: POST /api/auth/login { username, password }
    H-->>C: { playerId, ticket, expiresInSeconds: 60 } + cookie eo_session
    C->>G: WSS CONNECT /ws
    Note over G: read deadline de handshake (5 s)
    C->>G: session.hello { ticket }
    G->>R: SETNX ticket:jti:{jti} (TTL 120 s)
    alt firma/exp/aud inválidos o jti ya consumido
        G-->>C: close 4401 (sin system.error)
    else válido
        G-->>C: session.welcome (seq 1, requestId del hello)
        G-->>C: world.snapshot (seq 2, sin requestId)
        loop con cada session.ping
            G->>R: EXPIRE presence:player:{playerId} (TTL 30 s)
        end
    end
```

**Emisión del ticket.** Lo emite `apps/web` ([ADR-018](../decisions/ADR-018-identity-store-and-ticket-issuer.md)): `POST /api/auth/register` y `POST /api/auth/login` devuelven `{ playerId, ticket, expiresInSeconds: 60 }` y dejan una cookie de sesión; cada reconexión pide el siguiente a `POST /api/auth/ticket` con esa cookie. El contrato del ticket es el de [ADR-010](../decisions/ADR-010-authentication-game-ticket.md) —JWT HS256, `aud = "game-server"`, TTL 60 s, `jti` de un solo uso— y un fixture compartido (`internal/auth/testdata/web-tokens.json`) obliga al emisor de TypeScript y al verificador de Go a seguir hablándolo. El game server no ve contraseñas.

Reglas del ciclo de vida:

1. **El primer mensaje de la conexión debe ser `session.hello`.** No hay "estado pre-sesión" en el que quepan otros mensajes: el lector de la sesión autenticada ni siquiera arranca hasta que el handshake termina bien (INV-SEC-002).
2. Durante el handshake el servidor **no envía `system.error`** ni ningún otro mensaje: cierra con el código correspondiente y punto ([ADR-019](../decisions/ADR-019-handshake-failure-close-code.md), que sustituye en esto a ADR-010). `system.error` es un mensaje de sesión y la sesión empieza con el `session.welcome`. Distinguir entre "ticket caducado", "firma inválida" y "jti ya consumido" ayudaría a afinar un ataque, así que los tres se traducen al mismo `4401`.
3. Un `session.hello` posterior a un handshake completado no es un tipo pre-auth válido; el lector lo trata como cualquier otro mensaje y no reabre la sesión.
4. Al establecerse la sesión, el servidor la registra en el `Hub`, marca presencia en Redis (`presence:player:{playerId}` con el `sessionId` como valor, TTL `EO_PRESENCE_TTL_SECONDS` = 30 s) y despacha `PlayerConnected` al game loop, que transiciona la ciudad del jugador a `ONLINE`. Un jugador con varias sesiones abiertas sigue `ONLINE` mientras le quede una.
5. Al cerrarse el WebSocket **no** se destruye ningún estado durable. La ciudad pasa a `OFFLINE_PENDING` cuando el game loop, en RAM, comprueba que el jugador lleva sin sesión más que `DisconnectGrace` (= `EO_PRESENCE_TTL_SECONDS`); la clave de Redis es para observadores externos y para el futuro multiproceso, no la fuente de esa decisión. Ver [../architecture/overview.md](../architecture/overview.md). Los movimientos `ACTIVE` continúan simulándose.
6. La reconexión es un handshake nuevo con un ticket nuevo: `seq` se reinicia en `1` y el cliente **debe** descartar el estado local y reconstruirlo desde el `world.snapshot` entrante. La caché de terreno de la sesión anterior también se pierde: `NeedsTerrain` es estado por sesión, así que la reconexión vuelve a recibir el terreno de sus chunks.

### 6.1 Códigos de cierre

Los seis códigos de aplicación viven en el rango privado 4000–4999 (`protocol.CloseXxx`, `WS_CLOSE` en TypeScript):

| Código | Constante | Cuándo lo emite el servidor | ¿El cliente debe reintentar? |
|---|---|---|---|
| `4400` | `CloseInvalidMessage` / `INVALID_MESSAGE` | Durante el handshake: JSON malformado, payload de `session.hello` ilegible o sin `ticket`, o `v` no soportado | Sí, pero solo tras corregir el emisor; es un bug del cliente |
| `4401` | `CloseUnauthenticated` / `UNAUTHENTICATED` | Durante el handshake: el primer mensaje no es `session.hello`, o el ticket no supera la verificación (firma, `exp`, `aud`, `jti` ya consumido, `sub` inválido) | Sí, pidiendo un **ticket nuevo** |
| `4403` | `CloseForbidden` / `FORBIDDEN` | Reservado: sesión válida sin permiso a nivel de conexión (sesión revocada, jugador suspendido). Ninguna ruta del servidor lo emite hoy | No de forma automática |
| `4408` | `CloseHandshakeTimeout` / `HANDSHAKE_TIMEOUT` | No llegó ningún frame legible dentro de los 5 s del deadline de handshake | Sí, con backoff |
| `4429` | `CloseRateLimited` / `RATE_LIMITED` | El token bucket se agotó | Sí, con backoff exponencial ≥ 5 s |
| `4500` | `CloseInternalError` / `INTERNAL_ERROR` | Cola de salida saturada, error de escritura, ping de control fallido | Sí, con backoff exponencial |

Un cierre limpio por fin de sesión o shutdown planificado usa el código estándar `1001`/`1000`. Un frame entrante que supera `EO_WS_MAX_MESSAGE_BYTES` lo corta el `SetReadLimit` del transporte: la lectura falla y la conexión se cierra con el código estándar `1009` (*message too big*), sin llegar a ningún handler. El código de aplicación `MESSAGE_TOO_LARGE` está **reservado** en el catálogo para el día en que el boundary lo emita explícitamente.

El cliente de `apps/web` reconecta con backoff exponencial y jitter —0,5 s, 1 s, 2 s, 4 s… con tope de 30 s, más hasta un 30 % de jitter— salvo tras `4401` y `4403`, que devuelven al jugador al formulario de entrada ([../architecture/networking.md](../architecture/networking.md) §7.1).

## 7. Mensajes cliente → servidor

Los cincuenta y cuatro tipos de v1, en el orden de `CLIENT_MESSAGE_TYPES`: `session.hello`, `session.ping`, `session.view`, `unit.move`, `unit.cancel_move`, `unit.garrison`, `unit.ungarrison`, `unit.gather`, `city.build`, `city.train`, `city.advance`, `unit.attack`, `unit.pillage`, `unit.demolish`, `treaty.propose`, `treaty.respond`, `treaty.cancel`, `trade.propose`, `trade.respond`, `trade.cancel`, `event_log.fetch`, `event_log.seen`, `unit.claim`, `city.craft`, `faction.join`, `message.send`, `message.list`, `message.fetch`, `message.read`, `message.block`, `clan.create`, `clan.invite`, `clan.respond`, `clan.leave`, `clan.expel`, `clan.lookup`, `clan.chat.send`, `clan.chat.fetch`, `clan.chat.read`, `clan.promote`, `clan.transfer`, `clan.alliance.propose`, `clan.alliance.respond`, `clan.alliance.cancel`, `clan.war.declare`, `clan.war.peace`, `clan.war.surrender`, `city.research`, `market.post`, `market.buy`, `market.cancel`, `market.list`, `unit.assault` y `unit.found_city`. `unit.garrison` y `unit.ungarrison` llegaron con [ADR-017](../decisions/ADR-017-garrison-commands.md); los tres de la economía, con [SPEC-ECON-WOOD](economy-wood.md), `unit.attack`, con [SPEC-COMBAT-RAID](combat-raid.md), `unit.pillage`, con [SPEC-COMBAT-PILLAGE](combat-pillage.md), `unit.demolish`, con [SPEC-COMBAT-SIEGE](combat-siege.md), los tres `treaty.*`, con [SPEC-DIPLOMACY](diplomacy.md), los dos `event_log.*`, con [SPEC-EVENT-LOG](event-log.md), `city.advance`, con [SPEC-ECON-STONE](economy-stone.md), los tres `trade.*`, con [SPEC-TRADE](trade.md), `unit.claim`, con [SPEC-TERRITORY-CONQUEST](territory-conquest.md), `city.craft`, con [SPEC-CIVILIZATION-GOODS](civilization-goods.md), los cinco `message.*`, con [SPEC-MESSAGES](messages.md), `faction.join`, con [SPEC-FACTIONS](factions.md), los nueve primeros `clan.*`, con [SPEC-CLANS](clans.md), `clan.promote` y `clan.transfer`, con [SPEC-CLAN-GOVERNANCE](clan-governance.md), los tres `clan.alliance.*`, con [SPEC-CLAN-ALLIANCES](clan-alliances.md), los tres `clan.war.*`, con [SPEC-CLAN-WARS](clan-wars.md), `city.research`, con [SPEC-TECHNOLOGIES](technologies.md), los cuatro `market.*`, con [SPEC-MARKETS](markets.md), `unit.assault`, con [SPEC-CITY-FALL](city-fall.md), y `unit.found_city`, con [SPEC-MULTI-CITY](multi-city.md). El catálogo es **cerrado** y su cierre está testeado (`TestCatalogoDeComandosEsCerrado`).

### 7.1 `session.hello`

- **Dirección:** cliente → servidor. **Propósito:** autenticar la conexión y establecer la sesión.

```ts
payload: z.object({
  ticket: z.string().min(1).max(4096),
  clientVersion: z.string().max(64).optional(),  // sólo telemetría
}).strict()
```

```json
{
  "v": 1,
  "type": "session.hello",
  "requestId": "0f7a9c1e-6d54-4a1b-9c2e-8b3d5f6a7c10",
  "payload": {
    "ticket": "eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9.eyJzdWIiOiJiNjFmM2E4Mi0zZTQ0LTRkOTAtOTIxYi0wY2FhNzc0YmMxMDIiLCJqdGkiOiI5YTQ0YzUxMi1kMWZlLTRjOTctYjBhMS0wZTFmMjM0NTY3ODkiLCJpYXQiOjE3ODg5NTUxNzAsImV4cCI6MTc4ODk1NTIzMCwiYXVkIjoiZ2FtZS1zZXJ2ZXIifQ.9sTn0oGm3xY1r5v8QeJ2bZk7WcA4pLd6HsUvN0iRxYk",
    "clientVersion": "web/0.1.0"
  }
}
```

**Validaciones del servidor:** primer mensaje de la conexión y dentro de 5 s · JSON válido y `v == 1` · `type == "session.hello"` · payload decodificable con `ticket` no vacío · firma HS256 con `EO_AUTH_JWT_SECRET` · `exp` no vencido e `iat` no futuro, ambos con **30 s de margen** por desfase de reloj entre `apps/web` y el Game Server (`auth.ClockSkew`, [ADR-021](../decisions/ADR-021-game-server-perimeter.md)) · `aud == "game-server"` · `sub` es un UUID de jugador · `jti` presente y no consumido (`SET ticket:jti:{jti} NX EX 120`).

**Fallos:** cierre `4400` (mensaje o payload inválido, versión no soportada) o `4401` (tipo distinto de `session.hello`, o autenticación fallida). **Sin `system.error` previo.**

**Efectos:** crea la sesión en el `Hub` · marca presencia en Redis · despacha `PlayerConnected` (que transiciona la ciudad a `ONLINE`) · emite `session.welcome` (`seq: 1`, con el `requestId` del hello) y a continuación el `world.snapshot` inicial centrado en la ciudad del jugador.

### 7.2 `session.ping`

- **Dirección:** cliente → servidor. **Propósito:** keepalive aplicativo, latido de presencia y estimación de RTT / offset de reloj.

```ts
payload: z.object({ clientTimeMs: z.number().int().min(0) }).strict()
```

```json
{ "v": 1, "type": "session.ping", "requestId": "3c1a77d2-91b4-4f0e-8a55-2d9b6e40aa31", "payload": { "clientTimeMs": 1788955199820 } }
```

**Validaciones:** payload decodificable. El servidor **no** valida la coherencia del reloj del cliente: no es autoritativo, y `clientTimeMs` sólo se devuelve como eco.

**Errores:** `INVALID_MESSAGE` (payload ilegible), `RATE_LIMITED`. **Efectos:** renueva el read deadline, renueva el TTL de la clave de presencia en Redis (un fallo de Redis aquí se loguea y no interrumpe nada) y responde `session.pong`. Cadencia recomendada del cliente: la que anuncia `session.welcome.heartbeatIntervalMs`. No sustituye al ping de control del servidor.

### 7.3 `session.view`

- **Dirección:** cliente → servidor. **Propósito:** mover el centro del área de interés cuando el jugador desplaza la cámara.

```ts
payload: z.object({ center: Tile }).strict()   // Tile = { x, y } en tiles, no píxeles
```

```json
{ "v": 1, "type": "session.view", "requestId": "b2d4e6f8-1a3c-4e5d-9f70-112233445566", "payload": { "center": { "x": 100, "y": 100 } } }
```

**Validaciones:** payload decodificable. El centro **no se rechaza por estar fuera del mundo**: se recorta al rango válido (`clamp`) antes de calcular los chunks. `session.view` nunca produce `TARGET_OUT_OF_BOUNDS`. Está sujeto únicamente al token bucket global (§4.2): no hay ningún sub-límite propio.

**Errores:** `INVALID_MESSAGE`, `RATE_LIMITED`, `INTERNAL_ERROR` (cola de comandos saturada, o el game loop no respondió en 2 s).

**Efectos:** el servidor despacha `RequestSnapshot` al game loop con el nuevo centro, recalcula el conjunto de chunks suscritos (radio `EO_INTEREST_RADIUS_CHUNKS` = 2 alrededor del chunk del centro, 5×5 = 25 chunks en el interior del mundo, menos en los bordes) y responde con un **`world.snapshot` completo del área nueva**, llevando el `requestId` de este comando. El terreno incluido en esa respuesta es **sólo el de los chunks que esta sesión aún no tiene** (§8.4).

**Obligaciones del cliente.** Enviar el centro en tiles enteros, sólo cuando cambia el chunk del centro respecto
del último que conoce el servidor, y como mucho uno por segundo; no enviar nada entre el `session.welcome` y el
snapshot inicial de la sesión, que se sirve centrado en la ciudad del jugador. El cliente de `apps/web` lo
cumple con una cámara desplazable ([../architecture/frontend.md](../architecture/frontend.md) §7.4.1, `EO-122`).

> El MVP recentra con un snapshot, no con deltas. `Hub.Subscribe` ya devuelve los chunks que entran y los que salen, pero emitir `entity.spawn` / `entity.despawn` a partir de esa diferencia está **pendiente**: hoy esos dos conjuntos sólo se registran en el log. Un cliente correcto reemplaza su escena con lo que trae el snapshot. Es la cámara la que se resincroniza así; cuando es una **unidad** la que cruza de chunk, el servidor sí emite `entity.spawn` a quien gana el chunk y `entity.despawn` con `OUT_OF_INTEREST` a quien lo pierde (§8.5, §8.7).

### 7.4 `unit.move`

- **Dirección:** cliente → servidor. **Propósito:** expresar la intención de mover una unidad a un tile destino. Es una **intención**, no una orden garantizada.

```ts
payload: z.object({
  unitId: EntityId,   // número entero
  target: Tile,
}).strict()
```

```json
{ "v": 1, "type": "unit.move", "requestId": "7e2b41c0-5a8d-4b63-8c19-0af3d2e19b74", "payload": { "unitId": 48211, "target": { "x": 103, "y": 102 } } }
```

El cliente **nunca** envía una secuencia de posiciones ni un path: la estructura `UnitMovePayload` no tiene dónde guardarlos y el esquema estricto los rechaza en el boundary (`TestElComandoDeMovimientoNoAdmiteRuta`). El path lo calcula el servidor con A\* octile determinista; ver [./movement.md](./movement.md).

**Validaciones del servidor, en el orden exacto en que las aplica `handleMoveUnit`:**

| # | Validación | Error si falla |
|---|---|---|
| 1 | La unidad existe en el estado del mundo | `UNIT_NOT_FOUND` |
| 2 | `unit.playerId == session.playerId` (ownership antes que nada: INV-SEC-004, INV-PLAYER-001) | `UNIT_NOT_OWNED` |
| 3 | `EnsureCanMove()`: `DEAD` → `UNIT_DEAD`; `GARRISONED` → `UNIT_GARRISONED`; cualquier otro estado no admitido → `UNIT_NOT_MOVABLE` | `UNIT_DEAD` / `UNIT_GARRISONED` / `UNIT_NOT_MOVABLE` |
| 4 | `target` dentro de `[0, EO_WORLD_WIDTH) × [0, EO_WORLD_HEIGHT)` | `TARGET_OUT_OF_BOUNDS` |
| 5 | `target` transitable: terreno `walkable` **y** sin marca en la capa de ocupación (`IsWalkable` comprueba las dos cosas) | `TARGET_NOT_WALKABLE` |
| 6 | El tipo de unidad está en el catálogo (`unit.Lookup`) | `INTERNAL_ERROR` |
| 7 | A\* encuentra camino dentro de `EO_PATHFINDING_MAX_NODES` (50000) y `EO_PATHFINDING_MAX_DISTANCE` (256) | `PATH_NOT_FOUND` / `PATH_TOO_LONG` / `TARGET_OUT_OF_BOUNDS` / `TARGET_NOT_WALKABLE`, según el error del pathfinder; cualquier otro → `INTERNAL_ERROR` |
| 8 | La polilínea temporizada se construye sin error | `INTERNAL_ERROR` |

`IDLE`, `MOVING` y `HIDDEN` **pasan** la validación 3. Que `MOVING` la pase es lo que permite reemplazar una orden en curso. Que `HIDDEN` la pase es deliberado: salir de una Safe Zone es legítimo y moverse revela la unidad.

**Caso especial: el destino es la posición actual.** No es un error. El servidor cancela el movimiento activo si lo había (razón `CANCELLED_BY_PLAYER`) y responde `unit.move.accepted` con **`movementId: 0`**, sin crear ningún movimiento: es idempotente y evita polilíneas degeneradas de un solo punto. El origen contra el que se compara es la posición **autoritativa ahora mismo** —el tile que ocupa según su polilínea si se está moviendo—, no la posición consolidada en la base de datos, que puede ir por detrás.

**Errores adicionales:** `RATE_LIMITED`, `INVALID_MESSAGE` (payload ilegible o `requestId` ausente).

**Efectos en caso de éxito**, todos en la fase 2 del tick y **todos en RAM**:

1. Si la unidad tenía un movimiento activo, se cancela **antes** de registrar el nuevo —en ningún instante existen dos movimientos activos de la misma unidad (INV-MOVE-001)— y se emite `unit.movement.cancelled` con `reason: "REPLACED"`.
2. Se registra el movimiento nuevo en el estado del mundo con su polilínea temporizada completa, `startTimeMs` y `arrivalTimeMs`.
3. `unit.status = MOVING`, y el movimiento recibe su id, que asigna el servidor en ese instante.
4. La escritura durable se **encola** en la cola de persistencia (`Job{Name: "movement.start"}`, con la clave de la unidad) y la ejecuta fuera del tick el worker de esa unidad: hasta **3 intentos** con backoff lineal y, si se agotan, el movimiento se cancela con `reason: "SERVER"` ([ADR-013](../decisions/ADR-013-persistence-pipeline.md)). **El tick nunca ejecuta I/O de PostgreSQL** (canon §6, [../architecture/persistence.md](../architecture/persistence.md)).
5. Se emite `unit.move.accepted` **al jugador solicitante** (a todas sus sesiones, con el `requestId`) y `unit.movement.started` **a los suscriptores del chunk de origen**, incluido el solicitante.

> **Ventana de riesgo documentada.** La confirmación al cliente ocurre antes del COMMIT. Si el proceso muere entre la aceptación y la escritura —típicamente pocas decenas de milisegundos—, ese movimiento se pierde y la unidad queda en su última posición consolidada. Es un RPO conocido y aceptado, no un descuido: el precio de que el tick no bloquee.

En caso de fallo se emite `unit.move.rejected` al solicitante con el `code` correspondiente; no se emite `system.error` adicional (`unit.move.rejected` es el error tipado de este comando).

### 7.5 `unit.cancel_move`

- **Dirección:** cliente → servidor. **Propósito:** detener el movimiento activo de una unidad en el tile alcanzado.

```ts
payload: z.object({ unitId: EntityId }).strict()
```

```json
{ "v": 1, "type": "unit.cancel_move", "requestId": "c9a01b7f-2e44-4d6a-b8f1-77e0c9d31a55", "payload": { "unitId": 48211 } }
```

**Validaciones:** la unidad existe · ownership. A diferencia de `unit.move`, los rechazos de este comando viajan como **`system.error`** (`UNIT_NOT_FOUND`, `UNIT_NOT_OWNED`) con el `requestId` del comando, no como `unit.move.rejected`.

Si la unidad existe y es del jugador pero **no tiene movimiento activo**, la operación es un **no-op silencioso**: no hay error y tampoco se emite `unit.movement.cancelled`, porque no hay ningún movimiento que cancelar.

**Efectos cuando sí había movimiento activo:** la unidad queda **snapeada al waypoint alcanzado** en ese instante (nunca a medio tile), se limpia el movimiento del estado, `unit.status = IDLE`, se encola la escritura durable (`Job{Name: "movement.cancel"}` → `unit_movements.status = CANCELLED`) y se emite `unit.movement.cancelled` con `reason: "CANCELLED_BY_PLAYER"` a los suscriptores del chunk donde se detuvo. La cancelación se aplica en el tick que consume el comando, no en el instante exacto del frame: el tiempo del juego avanza solo en el loop.

### 7.6 `unit.garrison`

- **Dirección:** cliente → servidor. **Propósito:** meter una unidad propia en una ciudad —la propia, o la de un jugador con el que haya un tratado `ACTIVE` que lo permita—. Spec: [garrison.md](garrison.md).

```ts
payload: z.object({ unitId: EntityId, cityId: EntityId }).strict()
```

```json
{ "v": 1, "type": "unit.garrison", "requestId": "5d1e7a02-91c3-4f6e-8a0b-2c4d6e8f0a12", "payload": { "unitId": 48211, "cityId": 1204 } }
```

**Validaciones, en dos fases** (`RN-GARR-020`). En el tick, en este orden: la unidad existe (`UNIT_NOT_FOUND`) · ownership (`UNIT_NOT_OWNED`) · no está ya entrando (`UNIT_NOT_MOVABLE`) · estado: `DEAD` → `UNIT_DEAD`, `GARRISONED` → `UNIT_GARRISONED`, `MOVING` o `HIDDEN` → `UNIT_NOT_MOVABLE` · la ciudad existe (`CITY_NOT_FOUND`) · la unidad toca su zona urbana en las ocho direcciones (`INVALID_TARGET`). Después, en la transacción de la cola de persistencia, el tratado si la ciudad es ajena (`TREATY_REQUIRED`). Todos los rechazos viajan como **`system.error`** con el `requestId` del comando.

**Efectos.** Mientras su transacción no responde, la unidad está **entrando**: sigue `IDLE` pero rechaza toda orden con `UNIT_NOT_MOVABLE`. Aceptada, el dueño recibe `entity.update { id, status: "GARRISONED", garrisonCityId }` con el `requestId` del comando, y los demás observadores del chunk, el anfitrión incluido, `entity.despawn { id, reason: "GARRISONED" }`. La respuesta llega uno o dos ticks después de la orden: el tiempo de una transacción. No hay `city.update`: la unidad sigue contando en la población de su ciudad de origen.

### 7.7 `unit.ungarrison`

- **Dirección:** cliente → servidor. **Propósito:** sacar una unidad propia de la ciudad en la que está guarnecida. El tile de salida lo elige el servidor.

```ts
payload: z.object({ unitId: EntityId }).strict()
```

**Validaciones:** la unidad existe (`UNIT_NOT_FOUND`) · ownership (`UNIT_NOT_OWNED`; el anfitrión no saca lo que aloja) · está guarnecida y no entrando ni saliendo ya (`UNIT_NOT_MOVABLE`). Rechazos como **`system.error`** con el `requestId`.

**Efectos.** El tick elige el primer tile transitable del anillo exterior de la zona urbana en orden `(y, x)` (`RN-GARR-011`), deja la unidad `IDLE` en él y emite al dueño `entity.update { id, status: "IDLE", x, y, garrisonCityId: null }` con el `requestId`, y a los demás observadores del chunk de salida `entity.spawn { unit }`. Si el anillo está cerrado, la salida queda pendiente y se reintenta cada tick; la respuesta llega cuando la unidad sale (`RN-GARR-014`).

### 7.8 `unit.gather`

- **Dirección:** cliente → servidor. **Propósito:** poner a un aldeano propio a recolectar en un tile de bosque (madera) o, desde E9, de colina (piedra): viajes recurso → ciudad hasta que otra orden lo interrumpa. El terreno del tile decide el recurso (`RN-ECON-019`). Specs: [economy-wood.md](economy-wood.md), [economy-stone.md](economy-stone.md).

```ts
payload: z.object({ unitId: EntityId, target: Tile }).strict()
```

```json
{ "v": 1, "type": "unit.gather", "requestId": "0f6a2c4e-1b3d-4e5f-8a7b-9c0d1e2f3a4b", "payload": { "unitId": 48211, "target": { "x": 52, "y": 40 } } }
```

**Validaciones, en este orden** (`RN-ECON-001`, `RN-ECON-002`): la unidad existe (`UNIT_NOT_FOUND`) · ownership (`UNIT_NOT_OWNED`) · el tipo recolecta y la unidad está viva y no guarnecida (`UNIT_NOT_MOVABLE`, `UNIT_DEAD`, `UNIT_GARRISONED`) · no está entrando en una ciudad (`UNIT_NOT_MOVABLE`) · `target` dentro del mundo (`TARGET_OUT_OF_BOUNDS`) y sobre `FOREST` o `HILL` con recurso (`INVALID_TARGET`) · el depósito de la ciudad a no más de `EO_PATHFINDING_MAX_DISTANCE` del tile (`PATH_TOO_LONG`, `RN-ECON-020`) · ruta como la de `unit.move` (`PATH_NOT_FOUND`, `PATH_TOO_LONG`). Los rechazos viajan como **`system.error`** con el `requestId`.

**Efectos.** No hay `*.accepted`: la aceptación se observa en el estado. El tramo al bosque es un movimiento normal (`unit.movement.started`). Al llegar, `entity.update { status: "WORKING" }`; al vencer el trabajo, el tramo de vuelta y `entity.update { carrying: 10, carryingResource }` (`WOOD` o `STONE`); al llegar al depósito, `city.update { stocks }` y `entity.update { carrying: 0 }`, y el viaje siguiente si el dueño está presente (`RN-ECON-005`). Una orden nueva sobre la misma unidad sustituye la tarea; `unit.move` o `unit.cancel_move` la cancelan y la carga se pierde (`RN-ECON-003`, `RN-ECON-006`).

### 7.9 `city.build`

- **Dirección:** cliente → servidor. **Propósito:** encargar un edificio en un tile de la zona urbana 3×3 de una ciudad propia, distinto del centro.

```ts
payload: z.object({ cityId: EntityId, type: BuildingType, x: WorldCoordinate, y: WorldCoordinate }).strict()  // BuildingType = 'HOUSE' | 'WORKSHOP' (E14) | 'CASTLE' (E23) | 'MARKET' (E26) | 'WALL' (E27)
```

**Precisión (2026-11-19), E27.** La muralla (`WALL`, [siege-engines.md](siege-engines.md) §4.1) es la excepción del tile: va **sólo** en el centro de la ciudad, que ningún otro edificio admite; en cualquier otro tile, `INVALID_TARGET`.

**Validaciones, en este orden** (`RN-ECON-007`): la ciudad existe y es propia (`CITY_NOT_FOUND`, igual en los dos casos) · el tile está en el 3×3, no es el centro y no tiene edificio ni encargo (`INVALID_TARGET`) · el stock cubre el coste (`INSUFFICIENT_RESOURCES`). Rechazos como **`system.error`**.

**Precisión (2026-12-24), E48.** Donde esta sección dice «tile de la zona urbana 3×3», desde [city-scale.md](city-scale.md) (`RN-SCALE-003`, [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md)) la zona urbana es un 7 × 7 con ocho huecos alrededor del centro urbano, y `x, y` es el **ancla** de uno libre: el tile a desplazamiento 0 o ±2 del centro en cada eje, sin ser el centro. Cualquier otro tile, aunque caiga dentro de un hueco libre, responde `INVALID_TARGET`. El edificio ocupa el hueco entero. La muralla sigue yendo en el tile del centro. El mensaje no cambia de forma; las huellas salen de la tabla `CITY_LAYOUT` de `packages/protocol`, que un contract test contrasta con el dominio (`RN-SCALE-010`).

**Efectos, en dos fases** ([ADR-023](../decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md)). El tick reserva la madera y el tile; la transacción debita y escribe el edificio. Con éxito, el chunk recibe `building.spawn` (§8.15) y `city.update { stocks }`; con un rechazo de la transacción, el jugador recibe `system.error` y la ciudad `city.update { stocks }` con la madera devuelta. Al completarse, `building.update` (§8.16) y `city.update { populationLimit }`.

### 7.10 `city.train`

- **Dirección:** cliente → servidor. **Propósito:** encargar el entrenamiento de una unidad en una ciudad propia. Una producción por ciudad, sin cola ni cancelación.

```ts
payload: z.object({ cityId: EntityId, type: TrainableUnitType }).strict()
// 'VILLAGER' | 'WARRIOR' | 'LEGIONARY' | 'CATAPHRACT' | 'HORSE_ARCHER' | 'BERSERKER' | 'RAM':
// la caravana no se entrena (E15); las cuatro de civilización, sólo la que la tiene (E22);
// el ariete, desde la Edad de Hierro, con dos plazas (E27)
```

**Validaciones, en este orden** (`RN-ECON-010`, `RN-CIVUNIT-002`): la ciudad existe y es propia (`CITY_NOT_FOUND`) · una unidad exclusiva es la de la civilización del dueño (`INVALID_TARGET`) y la ciudad está en la Edad de Bronce o después (`INVALID_TARGET`) · no tiene producción en curso ni avanza de era (`CITY_BUSY`) · `population + 1 <= populationLimit` (`POPULATION_LIMIT_REACHED`) · el stock cubre el coste, que para una exclusiva es madera, piedra y 10 del bien propio (`INSUFFICIENT_RESOURCES`). Rechazos como **`system.error`**.

**Efectos, en dos fases.** El tick reserva cada recurso del coste y la plaza de población; la transacción debita, reserva y escribe la producción. Con éxito, `city.update { stocks, population, production }`. Al vencer, el aldeano nace en el primer tile libre del anillo de nacimiento cuando la base le da su id: `entity.spawn` al chunk y `city.update { production: null }` (`RN-ECON-011`).

### 7.11 `unit.attack`

- **Dirección:** cliente → servidor. **Propósito:** ordenar a una unidad militar propia atacar a una unidad de otro jugador: la persigue y la golpea hasta que muera o el enfrentamiento termine. Es la primera acción hostil ([ADR-016](../decisions/ADR-016-foreign-territory-actions.md)). Spec: [combat-raid.md](combat-raid.md).

```ts
payload: z.object({ unitId: EntityId, targetUnitId: EntityId }).strict()
```

```json
{ "v": 1, "type": "unit.attack", "requestId": "5b1e7c2a-3d4f-4a6b-9c8d-0e1f2a3b4c5d", "payload": { "unitId": 48211, "targetUnitId": 50102 } }
```

**Validaciones, en este orden** (`RN-COMBAT-001` a `RN-COMBAT-006`): el atacante existe (`UNIT_NOT_FOUND`) · ownership (`UNIT_NOT_OWNED`) · vivo y no guarnecido (`UNIT_DEAD`, `UNIT_GARRISONED`) · no está entrando en una ciudad y su tipo ataca (`UNIT_NOT_MOVABLE`) · el objetivo existe y el jugador lo ve —una unidad `HIDDEN` o `GARRISONED` ajena responde igual que una inexistente— (`UNIT_NOT_FOUND`) · no es propio (`INVALID_TARGET`) · su dueño no está protegido (`CITY_PROTECTED`) · no hay tratado de paz vigente (`INVALID_TARGET`) · ni atacante ni objetivo en Safe Zone (`INVALID_TARGET`) · ruta de aproximación (`PATH_NOT_FOUND`, `PATH_TOO_LONG`). Rechazos como **`system.error`**.

**Efectos.** No hay `*.accepted`. Lejos del objetivo, el atacante se pone en marcha (`unit.movement.started`); al alcanzarlo, `entity.update { status: "ATTACKING" }`; cada golpe, `entity.update { hp }` del objetivo; al morir, `entity.despawn { reason: "DEAD" }`, `city.update { population }` de su ciudad y `entity.update { carrying }` del asesino si hubo botín. Al terminar el enfrentamiento por cualquier causa (`RN-COMBAT-008`), `entity.update { status: "IDLE" }`. `unit.move` y `unit.cancel_move` lo terminan.

### 7.12 `unit.pillage`

- **Dirección:** cliente → servidor. **Propósito:** ordenar a un guerrero propio saquear una ciudad de otro jugador: va hasta su muralla y roba madera del almacén golpe a golpe. Es hostil ([ADR-016](../decisions/ADR-016-foreign-territory-actions.md)). Spec: [combat-pillage.md](combat-pillage.md); persistencia: [ADR-026](../decisions/ADR-026-pillage-two-phase-stock-debit.md).

```ts
payload: z.object({ unitId: EntityId, cityId: EntityId }).strict()
```

```json
{ "v": 1, "type": "unit.pillage", "requestId": "7c2a5b1e-4f3d-4b6a-8c9d-1e0f2a3b4c5d", "payload": { "unitId": 48211, "cityId": 1204 } }
```

**Validaciones, en este orden** (`RN-COMBAT-019` y `RN-COMBAT-020`): el guerrero existe (`UNIT_NOT_FOUND`) · ownership (`UNIT_NOT_OWNED`) · vivo y no guarnecido (`UNIT_DEAD`, `UNIT_GARRISONED`) · no está entrando en una ciudad y su tipo ataca (`UNIT_NOT_MOVABLE`) · la ciudad existe (`CITY_NOT_FOUND`) · no es propia (`INVALID_TARGET`) · ni ella ni el saqueador están protegidos (`CITY_PROTECTED`) · no hay tratado de paz vigente (`INVALID_TARGET`) · el guerrero no está en una Safe Zone (`INVALID_TARGET`) · hay ruta a algún tile transitable del anillo de la muralla (`PATH_NOT_FOUND`, `PATH_TOO_LONG`). Rechazos como **`system.error`**. Un almacén ya en el suelo **no** es un rechazo: la orden se acepta y el primer golpe no roba nada.

**Efectos.** No hay `*.accepted`. Lejos de la muralla, el guerrero se pone en marcha (`unit.movement.started`) hacia el tile del anillo más cercano; al llegar, `entity.update { status: "ATTACKING" }`; cada golpe, `city.update { stocks }` de la víctima al chunk, `entity.update { carrying }` del guerrero y `city.update { pillagedAtMs }` **sólo** a su dueño. Al terminar por cualquier causa (`RN-COMBAT-025`), `entity.update { status: "IDLE" }`. `unit.move` y `unit.cancel_move` lo terminan.

### 7.13 `treaty.propose`, `treaty.respond` y `treaty.cancel`

- **Dirección:** cliente → servidor. **Propósito:** proponer un tratado a otro jugador, aceptar o rechazar una oferta recibida, y retirar la oferta propia o romper un tratado vigente. No son hostiles (`RN-DIPLO-010`). Spec: [diplomacy.md](diplomacy.md); decisión: [ADR-027](../decisions/ADR-027-hot-treaties.md).

```ts
// treaty.propose
payload: z.object({ playerId: Uuid, type: z.enum(['TRADE', 'NON_AGGRESSION', 'ALLIANCE']) }).strict()
// treaty.respond
payload: z.object({ treatyId: EntityId, accept: z.boolean() }).strict()
// treaty.cancel
payload: z.object({ treatyId: EntityId }).strict()
```

```json
{ "v": 1, "type": "treaty.propose", "requestId": "1e0f2a3b-4c5d-4b6a-8c9d-7c2a5b1e4f3d", "payload": { "playerId": "7c9e6679-7425-40de-944b-e07fc1f90ae7", "type": "ALLIANCE" } }
```

**Validaciones** (`RN-DIPLO-001` a `RN-DIPLO-003`, `RN-DIPLO-008`): todo rechazo es `system.error INVALID_TARGET` con un mensaje que dice cuál. `treaty.propose`: otro jugador existente, un tipo proponible, ninguna oferta pendiente entre los dos y, como vigente, sólo uno de un escalón inferior al propuesto (`TRADE` < `NON_AGGRESSION` < `ALLIANCE`, [trade.md](trade.md) §4.1); no dentro de los 10 minutos siguientes a un rechazo. `treaty.respond`: una oferta `PROPOSED` que el jugador no propuso (`INV-DIPLO-001`). `treaty.cancel`: la oferta propia, o un tratado `ACTIVE` de los dos que no esté ya en preaviso. Una segunda orden sobre el mismo par antes de que vuelva la transacción de la primera también se rechaza.

**Efectos.** No hay `*.accepted`: el resultado llega como `treaty.update` (§8.18) a los dos firmantes, con el `requestId` sólo para quien dio la orden. Aceptar un tratado de un escalón superior envía también el que sustituye, en `EXPIRED`. Romper deja el tratado `ACTIVE` con `breaksAtMs`, y al vencer llega en `BROKEN`.

### 7.14 `event_log.fetch` y `event_log.seen`

- **Dirección:** cliente → servidor. **Propósito:** pedir una página del registro del jugador —lo que otros le hicieron y lo que sus unidades hicieron solas— y dar por visto lo leído. Spec: [event-log.md](event-log.md); decisión: [ADR-028](../decisions/ADR-028-event-log-from-world-events.md).

```ts
// event_log.fetch: la página más reciente, o la de los eventos con id menor que beforeId
payload: z.object({ beforeId: EntityId.optional() }).strict()
// event_log.seen
payload: z.object({ upToId: EntityId }).strict()
```

```json
{ "v": 1, "type": "event_log.fetch", "requestId": "3a1f0c2e-5b6d-4e7f-8a9b-0c1d2e3f4a5b", "payload": {} }
```

**No pasan por la simulación.** Los atiende la goroutine de lectura de la sesión, como `session.ping`: no reclaman el `requestId` (leer no tiene efecto, y marcar es monótono), no están en `CommandTypes` y son mensajes de sesión en la clasificación de [ADR-016](../decisions/ADR-016-foreign-territory-actions.md). Ningún campo nombra a un jugador: el registro es siempre el de la sesión (`INV-SEC-009`).

**Efectos.** `event_log.fetch` responde `event_log.page` (§8.19) con el `requestId`, y la sesión guarda el tope marcable de esa página. `event_log.seen` no responde si va bien: deja el cursor de lo visto en `upToId` como mucho, nunca más allá de ese tope y nunca hacia atrás (`RN-LOG-004`, `INV-PERSIST-006`); sin página servida en la sesión, no hace nada. Un id que no es positivo es `INVALID_MESSAGE`; si PostgreSQL no responde en 3 s, `INTERNAL_ERROR` y la sesión sigue (`RN-LOG-006`).

### 7.15 `unit.demolish`

- **Dirección:** cliente → servidor. **Propósito:** ordenar a un guerrero propio derribar una casa de una ciudad de otro jugador: va hasta un tile junto a ella y la golpea hasta destruirla. Es hostil ([ADR-016](../decisions/ADR-016-foreign-territory-actions.md)). Spec: [combat-siege.md](combat-siege.md); persistencia: [ADR-029](../decisions/ADR-029-population-over-limit-and-house-destruction.md).

```ts
payload: z.object({ unitId: EntityId, buildingId: EntityId }).strict()
```

```json
{ "v": 1, "type": "unit.demolish", "requestId": "5d1e2f3a-4b5c-4d6e-8f70-81a2b3c4d5e6", "payload": { "unitId": 48211, "buildingId": 501 } }
```

**Validaciones, en este orden** (`RN-COMBAT-029` y `RN-COMBAT-030`): el guerrero existe (`UNIT_NOT_FOUND`) · ownership (`UNIT_NOT_OWNED`) · vivo y no guarnecido (`UNIT_DEAD`, `UNIT_GARRISONED`) · no está entrando en una ciudad y su tipo ataca (`UNIT_NOT_MOVABLE`) · la casa existe y está en pie (`INVALID_TARGET`: el catálogo no tiene código de edificio) · no es de una ciudad propia (`INVALID_TARGET`) · ni su ciudad ni el atacante están protegidos (`CITY_PROTECTED`) · no hay tratado de paz vigente (`INVALID_TARGET`) · el guerrero no está en una Safe Zone (`INVALID_TARGET`) · hay ruta a algún tile transitable junto a la casa (`PATH_NOT_FOUND`, `PATH_TOO_LONG`). Rechazos como **`system.error`**.

**Efectos.** No hay `*.accepted`. Lejos de la casa, el guerrero se pone en marcha (`unit.movement.started`) hacia el tile junto a ella más cercano; al llegar, `entity.update { status: "ATTACKING" }`; cada golpe, `building.update { hp }` al chunk de la casa y `city.update { besiegedAtMs }` **sólo** al dueño. El golpe que la deja en 0 la derriba: `building.destroyed` (§8.20) y, si estaba completa, `city.update { populationLimit }`. Al terminar por cualquier causa (`RN-COMBAT-036`), `entity.update { status: "IDLE" }`; no pasa solo a otra casa. `unit.move` y `unit.cancel_move` lo terminan.

### 7.16 `city.advance`

- **Dirección:** cliente → servidor. **Propósito:** encargar el avance de una ciudad propia a la era siguiente. En E9 sólo existe el paso de `STONE_AGE` a `BRONZE_AGE`. Spec: [economy-stone.md](economy-stone.md) §4.4; persistencia: [ADR-030](../decisions/ADR-030-stone-layer-and-era-advance.md).

```ts
payload: z.object({ cityId: EntityId }).strict()
```

```json
{ "v": 1, "type": "city.advance", "requestId": "7a1b2c3d-4e5f-4a6b-8c7d-9e0f1a2b3c4d", "payload": { "cityId": 1204 } }
```

**Validaciones, en este orden** (`RN-ECON-024`): la ciudad existe y es propia (`CITY_NOT_FOUND`) · hay avance desde su era (`NOT_IMPLEMENTED` desde `BRONZE_AGE`) · no entrena, no avanza ya ni, desde E25, investiga (`CITY_BUSY`) · el stock cubre **cada** recurso del coste, hoy 400 de madera y 200 de piedra (`INSUFFICIENT_RESOURCES`). Ni la era, ni el coste, ni el tiempo los manda el cliente. Rechazos como **`system.error`**.

**Efectos, en dos fases.** El tick reserva los dos recursos; la transacción los debita todos o ninguno y escribe el avance (`RN-ECON-025`). Con éxito, `city.update { stocks, advance: { era, completesAtMs } }`. Mientras dura, `city.train` responde `CITY_BUSY` (`RN-ECON-026`). Al vencer, `city.update { era, populationLimit, advance: null }`: el límite sube en la diferencia de los `population_cap` de las dos eras (`RN-ECON-027`).

### 7.17 `trade.propose`, `trade.respond` y `trade.cancel`

**Precisión (2026-11-25), E38** ([trade-from-city.md](trade-from-city.md) `RN-TRADE-010`): `trade.propose` admite `cityId` (opcional), la ciudad propia de la que sale lo que da y a la que llega lo que pide; sin él, la capital. Una ciudad que no es del jugador o no está en pie es `CITY_NOT_FOUND`.

- **Dirección:** cliente → servidor. **Propósito:** ofrecer un trato «doy esto, pido aquello» a otro jugador con un tratado vigente, aceptar o rechazar una oferta recibida, y retirar la propia. No son hostiles (`RN-TRADE-008`). Spec: [trade.md](trade.md); decisión: [ADR-032](../decisions/ADR-032-trade-offers-and-two-key-jobs.md).

```ts
// trade.propose: de una a tantas líneas como recursos haya en cada lado
const ResourceAmount = z.object({ resource: ResourceType, amount: z.number().int().min(1).max(1_000_000) }).strict()
payload: z.object({ playerId: Uuid, give: z.array(ResourceAmount).min(1).max(2), want: z.array(ResourceAmount).min(1).max(2) }).strict()
// trade.respond
payload: z.object({ offerId: EntityId, accept: z.boolean() }).strict()
// trade.cancel
payload: z.object({ offerId: EntityId }).strict()
```

```json
{ "v": 1, "type": "trade.propose", "requestId": "4b2a1c0d-9e8f-4a7b-8c6d-5e4f3a2b1c0d", "payload": { "playerId": "7c9e6679-7425-40de-944b-e07fc1f90ae7", "give": [ { "resource": "WOOD", "amount": 300 } ], "want": [ { "resource": "STONE", "amount": 100 } ] } }
```

**Validaciones** (`RN-TRADE-001` a `RN-TRADE-007`). El esquema rechaza con `INVALID_MESSAGE` una lista vacía, una cantidad que no es un entero de 1 a 1 000 000 o un recurso fuera del catálogo. Después: otro jugador existente y que el recurso no se repita ni esté en los dos lados (`INVALID_TARGET`); ninguna oferta pendiente entre los dos en ninguna dirección, ni otra orden en curso sobre el par (`INVALID_TARGET`); un tratado vigente de cualquier escalón, también en preaviso (`TREATY_REQUIRED`); y que la ciudad de quien ofrece tenga lo que da (`INSUFFICIENT_RESOURCES`), sin reservarlo. `trade.respond`: sólo el destinatario, sobre una oferta `PROPOSED` (`INVALID_TARGET`, `INV-TRADE-004`); al aceptar, el tratado todavía vigente (`TREATY_REQUIRED`) y las **dos** partes cubiertas (`INSUFFICIENT_RESOURCES`, y la oferta sigue pendiente). `trade.cancel`: sólo la oferta propia y pendiente.

**Efectos.** No hay `*.accepted`: el resultado llega como `trade.update` (§8.22) a los dos jugadores, con el `requestId` sólo para quien dio la orden. Aceptar es una orden en dos fases: el tick reserva lo que da cada parte y una sola transacción mueve los dos almacenes; con éxito, `trade.update` con `ACCEPTED` y `city.update { stocks }` al chunk de cada ciudad.

**Desde E15** ([caravans.md](caravans.md), [ADR-037](../decisions/ADR-037-caravans-as-units.md)): `trade.propose` y la aceptación exigen además un camino entre los depósitos de las dos ciudades (`PATH_NOT_FOUND`, `PATH_TOO_LONG`). La transacción de la aceptación sólo debita: crea dos caravanas, una por sentido, que llegan como `entity.spawn` de una unidad `CARAVAN` al chunk de cada ciudad y como `caravan.update` (§8.24) a los dos jugadores. Lo que recibe cada uno entra en su almacén (`city.update { stocks }`) cuando llega su caravana.

### 7.18 `unit.claim`

- **Dirección:** cliente → servidor. **Propósito:** un guerrero propio reclama el territorio del tile en que está: se planta y, si aguanta el plazo, el territorio pasa a su dueño. Es hostil contra el dueño del territorio, si lo tiene ([ADR-016](../decisions/ADR-016-foreign-territory-actions.md)). Spec: [territory-conquest.md](territory-conquest.md); persistencia: [ADR-034](../decisions/ADR-034-territory-claims.md).

```ts
payload: z.object({ unitId: EntityId, forClan: z.boolean().optional() }).strict()   // forClan desde E19
```

```json
{ "v": 1, "type": "unit.claim", "requestId": "8b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e", "payload": { "unitId": 48211 } }
```

**Validaciones, en este orden** (`RN-CONQ-001` a `003`): la unidad existe (`UNIT_NOT_FOUND`) · ownership (`UNIT_NOT_OWNED`) · viva y no guarnecida (`UNIT_DEAD`, `UNIT_GARRISONED`) · no está entrando en una ciudad y es un guerrero (`UNIT_NOT_MOVABLE`) · su tile pertenece a un territorio y no está en una Safe Zone ni en una zona urbana (`INVALID_TARGET`) · el territorio no tiene otra reclamación activa (`INVALID_TARGET`) · no es del jugador ni la capital de su dueño (`INVALID_TARGET`) · quien reclama no está protegido y, si el territorio tiene dueño, éste tampoco (`CITY_PROTECTED`) · no hay tratado de paz con el dueño (`INVALID_TARGET`). Ni el territorio ni el plazo los manda el cliente. Rechazos como **`system.error`**.

**Efectos, en dos fases.** El tick aparta el territorio y el guerrero, que se planta donde está (se para si se movía); la transacción escribe la reclamación. Con la confirmación, `entity.update { status: "CLAIMING" }` al chunk del guerrero y `territory.update` con `contested: true` y su `claim` a la huella del territorio; si tiene dueño, `event_log.notice { kind: "TERRITORY_CLAIMED" }` al dueño. Se rompe, sin captura, si el guerrero muere, recibe otra orden (`unit.move`, `unit.cancel_move`, …) o la reclamación queda bloqueada: `entity.update { status: "IDLE" }` y `territory.update` sin `claim`. Al vencer el plazo (`EO_TERRITORY_CLAIM_FREE_SECONDS`, `EO_TERRITORY_CLAIM_SECONDS`) y confirmarse la captura: `territory.update` con el dueño nuevo, `city.update { populationLimit }` a las dos ciudades y, si había dueño, `TERRITORY_LOST` y `TERRITORY_TAKEN`.

**Con un clan de por medio** (desde E19, [clan-territories.md](clan-territories.md), [ADR-041](../decisions/ADR-041-clan-territories.md)). Con `forClan: true` se reclama para el clan del jugador: sin clan, o con el clan disolviéndose, `INVALID_TARGET` («no estás en ningún clan», «tu clan se está disolviendo»); el territorio no puede ser del jugador ni de su clan (`INVALID_TARGET`); la reclamación lleva `claim.clan` y, capturada, deja el territorio con `ownerType: "CLAN"` y su `ownerClan`, sin `city.update { populationLimit }` para el que reclamó, y `clan.update` a cada miembro con la lista nueva. Se rompe además en el tick en que quien reclama deja de ser miembro de ese clan. Reclamar un territorio de un clan es hostil contra todos sus miembros: lo impide la paz con cualquiera de ellos (`INVALID_TARGET`, con el motivo de la primera: «los dos sois de la Orden», «sois del mismo clan» o «un tratado de paz con un miembro de ese clan impide reclamarlo») y la protección sólo si lo están todos (`CITY_PROTECTED`, «todos los miembros del clan dueño están protegidos»); el del propio clan, `INVALID_TARGET` («ese territorio ya es de tu clan»). `TERRITORY_CLAIMED` y `TERRITORY_LOST` van a cada miembro abierto, con `clanTag`; `TERRITORY_TAKEN`, una vez al que lo gana.

### 7.19 `city.craft`

- **Dirección:** cliente → servidor. **Propósito:** encarga al taller de una ciudad propia una elaboración del bien de su civilización. No es hostil. Spec: [civilization-goods.md](civilization-goods.md); persistencia: [ADR-036](../decisions/ADR-036-civilization-goods.md).

```ts
payload: z.object({ cityId: EntityId }).strict()
```

```json
{ "v": 1, "type": "city.craft", "requestId": "4c1d2e3f-5a6b-4c7d-8e9f-0a1b2c3d4e5f", "payload": { "cityId": 1204 } }
```

**Validaciones, en este orden** (`RN-GOODS-004`): la ciudad existe y es propia (`CITY_NOT_FOUND`) · tiene un taller completo (`INVALID_TARGET`) · no elabora ya (`CITY_BUSY`) · el stock cubre 30 de madera y 15 de piedra (`INSUFFICIENT_RESOURCES`). El bien, la cantidad y el plazo no los manda el cliente. Rechazos como **`system.error`**.

**Efectos, en dos fases** ([ADR-023](../decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md)). El tick reserva el coste; la transacción lo debita y escribe la elaboración. Con éxito, `city.update { stocks, craft: { good, amount, completesAtMs } }` al chunk de la ciudad. Al vencer el plazo (30 s con el rasgo `production.speed`), `city.update { stocks, craft: null }` con el bien sumado. Derribar el taller la pierde: `city.update { craft: null }` sin bien.

`city.build` admite desde E14 `type: "WORKSHOP"` (el taller, `RN-GOODS-003`): pide la Edad de Bronce y que la ciudad no tenga otro en pie (`INVALID_TARGET`), y cuesta 100 de madera y 50 de piedra (`INSUFFICIENT_RESOURCES`). `city.advance` desde la Edad de Bronce pasa a la de Hierro y cobra además 60 bienes de otras civilizaciones (`INSUFFICIENT_RESOURCES` si faltan). Desde E23 ([castle-age.md](castle-age.md)), `city.build` admite también `type: "CASTLE"` (`RN-CASTLE-002`: la Edad de los Castillos y ninguno en pie, o `INVALID_TARGET`; 500 de madera y 800 de piedra, o `INSUFFICIENT_RESOURCES`), y `city.advance` desde Hierro pasa a la Edad de los Castillos cobrando 1 600 de madera, 800 de piedra y 120 bienes ajenos (`RN-CASTLE-001`); `NOT_IMPLEMENTED` se responde sólo desde Castillos.

### 7.20 `message.send`, `message.list`, `message.fetch`, `message.read` y `message.block`

- **Dirección:** cliente → servidor. **Propósito:** escribir a otro jugador, leer la bandeja y una conversación, dar por leída una conversación y bloquear o desbloquear a un jugador. Spec: [messages.md](messages.md); decisión: [ADR-038](../decisions/ADR-038-player-messages-session-subsystem.md).

```ts
// message.send: el texto lo recorta y lo cuenta en caracteres el servidor (RN-MSG-003)
payload: z.object({ toPlayerId: Uuid, body: z.string().min(1).max(2 * MESSAGE_MAX_CHARS) }).strict()
// message.list
payload: z.object({}).strict()
// message.fetch: la página más reciente, o la de los mensajes con id menor que beforeId
payload: z.object({ otherPlayerId: Uuid, beforeId: EntityId.optional() }).strict()
// message.read
payload: z.object({ otherPlayerId: Uuid, upToId: EntityId }).strict()
// message.block
payload: z.object({ playerId: Uuid, blocked: z.boolean() }).strict()
```

```json
{ "v": 1, "type": "message.send", "requestId": "5b2c1d0e-3f4a-4b5c-8d6e-7f8091a2b3c4", "payload": { "toPlayerId": "7c9e6679-7425-40de-944b-e07fc1f90ae7", "body": "¿60 de vino por 200 de piedra?" } }
```

**No pasan por la simulación.** Los atiende la goroutine de lectura de la sesión, como los `event_log.*`: no están en `CommandTypes`, son mensajes de sesión en la clasificación de [ADR-016](../decisions/ADR-016-foreign-territory-actions.md) y no crean trabajos de la cola (`RN-MSG-009`). Ningún campo nombra al remitente ni a quien lee: es el jugador de la sesión (`RN-MSG-001`, `INV-SEC-010`); los comandos sólo nombran al otro. El esquema acota el texto en unidades UTF-16, el doble de `MESSAGE_MAX_CHARS` (500), para que quepan 500 caracteres de dos unidades; el servidor lo recorta, convierte `\r\n` en `\n`, exige de 1 a 500 caracteres y rechaza los caracteres de control salvo el salto de línea, y también los de dirección del texto (`INVALID_MESSAGE`).

**Efectos.** `message.send` comprueba el destinatario (inexistente o uno mismo: `INVALID_TARGET`), los bloqueos en los dos sentidos (`INVALID_TARGET`, con el motivo) y los dos límites de ritmo del jugador (`RATE_LIMITED` con el `requestId` y **sin cerrar la conexión**, §4.2), guarda el mensaje y, tras el `COMMIT`, manda `message.new` (§8.25) a todas las sesiones de los dos jugadores; la que lo envió, con su `requestId`. `message.list` responde `message.inbox` (§8.26); `message.fetch`, `message.page` (§8.27), y la sesión apunta el último id servido de esa conversación. `message.read` no responde si va bien: deja lo leído en `upToId` como mucho, nunca más allá de lo que esa sesión recibió de la conversación y nunca hacia atrás (`RN-MSG-008`, `INV-PERSIST-007`); sin nada recibido, no hace nada. `message.block` responde con `message.inbox`. Si PostgreSQL no responde en 3 s, `INTERNAL_ERROR` y la sesión sigue.

### 7.21 `faction.join`

- **Dirección:** cliente → servidor. **Propósito:** un jugador `NEUTRAL` pide unirse a la Orden o al Caos, una vez y para siempre. No es hostil: no lo frena la protección. Spec: [factions.md](factions.md); decisión: [ADR-039](../decisions/ADR-039-faction-peace-and-affinity.md).

```ts
{ faction: 'ORDER' | 'CHAOS' }   // NEUTRAL no es un valor del comando
```

```json
{ "v": 1, "type": "faction.join", "requestId": "5d2e3f4a-6b7c-4d8e-9f0a-1b2c3d4e5f6a", "payload": { "faction": "ORDER" } }
```

**Validaciones, en este orden:** el bando es `ORDER` o `CHAOS` (`INVALID_MESSAGE`, también en Go) · el jugador tiene ciudad, es `NEUTRAL` y no tiene una entrada pendiente ni en vuelo (`INVALID_TARGET`, con el motivo).

**Efectos, en dos fases.** El tick reserva la entrada, la cola la escribe (`faction_join_id`, `faction_join_at`) y al volver por el buzón se confirma: `city.update { factionJoin: { faction, atMs } }` al chunk de la ciudad y al dueño, que la recibe con su `requestId` esté donde esté su vista. `atMs` es el instante de la orden más `EO_FACTION_JOIN_SECONDS` (900). Al vencer, en la fase 5, `city.update { faction, factionJoin: null }` al chunk y al dueño, `territory.update` de cada territorio del jugador con su `ownerFaction` nuevo, y `treaty.update` a los dos firmantes de cada pacto o alianza con el bando contrario, que empieza su preaviso. Desde entonces `unit.attack`, `unit.pillage`, `unit.demolish` y `unit.claim` entre dos de la Orden responden `INVALID_TARGET` («los dos sois de la Orden»), y `treaty.propose` o `treaty.respond` con `accept` de un pacto o alianza entre la Orden y el Caos, `INVALID_TARGET` («la Orden y el Caos no firman la paz»).

### 7.22 `clan.create`, `clan.invite`, `clan.respond`, `clan.leave`, `clan.expel`, `clan.lookup`, `clan.chat.send`, `clan.chat.fetch`, `clan.chat.read`, `clan.promote`, `clan.transfer`, `clan.alliance.*` y `clan.war.*`

- **Dirección:** cliente → servidor. **Propósito:** fundar un clan, invitar o retirar una invitación, aceptarla o rechazarla, salir, expulsar, ver la vista pública de un clan y usar el canal del clan propio. No son hostiles: no los frena la protección. Spec: [clans.md](clans.md); decisión: [ADR-040](../decisions/ADR-040-clans-membership-and-peace.md).

```ts
// clan.create: qué caracteres admite el nombre lo decide el servidor
payload: z.object({ name: z.string().min(3).max(24), tag: z.string().regex(/^[A-Z0-9]{2,4}$/) }).strict()
// clan.invite: invited false retira la invitación
payload: z.object({ playerId: Uuid, invited: z.boolean() }).strict()
// clan.respond
payload: z.object({ clanId: EntityId, accept: z.boolean() }).strict()
// clan.leave
payload: z.object({}).strict()
// clan.expel
payload: z.object({ playerId: Uuid }).strict()
// clan.lookup
payload: z.object({ clanId: EntityId }).strict()
// clan.chat.send: el texto, como en message.send
payload: z.object({ body: z.string().min(1).max(2 * MESSAGE_MAX_CHARS) }).strict()
// clan.chat.fetch: la página más reciente, o la de los mensajes con id menor que beforeId
payload: z.object({ beforeId: EntityId.optional() }).strict()
// clan.chat.read
payload: z.object({ upToId: EntityId }).strict()
// clan.alliance.propose (desde E21): el clan al que se propone
payload: z.object({ clanId: EntityId }).strict()
// clan.alliance.respond
payload: z.object({ allianceId: EntityId, accept: z.boolean() }).strict()
// clan.alliance.cancel: retira la oferta propia o rompe una alianza
payload: z.object({ allianceId: EntityId }).strict()
```

```json
{ "v": 1, "type": "clan.create", "requestId": "6e3f4a5b-7c8d-4e9f-a0b1-2c3d4e5f6a7b", "payload": { "name": "Los Lobos", "tag": "LOB" } }
```

Ningún comando nombra el clan propio, al líder ni al remitente: son los del jugador de la sesión (`INV-SEC-004`).

**Los cinco primeros pasan por la simulación** (la pertenencia decide la paz, ADR-040 §1). Validaciones (`INVALID_MESSAGE` el formato; `INVALID_TARGET` lo demás, con el motivo): fundar, sin clan ni fundación o entrada en vuelo, con un nombre y una sigla libres entre los clanes vivos; invitar, sólo el líder, a un jugador existente, sin clan y sin invitación de este clan, sin pasar de `EO_CLAN_MAX_MEMBERS` contando las invitaciones vivas y las entradas en vuelo, y sin juntar a la Orden y al Caos contando las entradas pendientes; retirar, una invitación viva; responder, una invitación viva (`EO_CLAN_INVITE_HOURS`); aceptar, sin clan, con sitio y sin juntar los bandos; salir, estando en un clan; expulsar, sólo el líder y a otro miembro. Fundar, invitar y aceptar van en dos fases como `faction.join`: el tick reserva, la cola escribe (la clave del jugador al fundar, `clan:<id>` lo demás) y al volver por el buzón se confirma o se deshace con su código. Retirar, rechazar, salir y expulsar son optimistas. La respuesta a cada orden es `clan.update` (§8.28) con su `requestId` a quien la dio, y `clan.update` sin él a los demás afectados; entrar o salir difunde además la ciudad con su `clan` (§8.8). Expulsar manda a quien sale `event_log.notice { kind: "CLAN_EXPELLED" }` (§8.23). Desde la entrada, `unit.attack`, `unit.pillage`, `unit.demolish` y `unit.claim` entre dos miembros, y durante `EO_CLAN_PEACE_GRACE_SECONDS` entre quien salió y quienes eran sus compañeros, responden `INVALID_TARGET` («sois del mismo clan»); `faction.join` de un miembro hacia el bando contrario al de un compañero, `INVALID_TARGET` («tu clan tiene miembros de la Orden»). La última salida no se acepta mientras hay una entrada en vuelo al clan (`INVALID_TARGET`, «inténtalo en un momento»).

**Desde E20** ([clan-governance.md](clan-governance.md)): invitar, retirar y expulsar a un miembro raso los da el líder o un oficial; expulsar a un oficial, sólo el líder; al líder no lo expulsa nadie. `clan.promote { playerId, officer }` (nombrar o quitar oficial) y `clan.transfer { playerId }` (ceder el liderazgo; el anterior queda como oficial) los da sólo el líder, sobre otro miembro, y no en un clan que se está disolviendo. Los dos son optimistas, con la clave `clan:<id>`; la base vuelve a comprobar el rango de quien ordena con el candado del clan (`INV-CLAN-005`) y, si no lo admite o no responde, la simulación lo deshace y responde `INVALID_TARGET` o `INTERNAL_ERROR`. La respuesta es `clan.update` a todos los miembros, con el `requestId` a quien la dio; ceder manda además a quien lo recibe `event_log.notice { kind: "CLAN_LEADERSHIP_RECEIVED", clanTag }`, y la sucesión de un líder ausente, `CLAN_LEADERSHIP_INHERITED`.

**Desde E21** ([clan-alliances.md](clan-alliances.md)): `clan.alliance.propose`, `clan.alliance.respond` y `clan.alliance.cancel` pasan por la simulación y sólo los da el líder de su clan. Van en dos fases, como los tratados: el tick valida y reserva el par de clanes, un trabajo con las claves de los dos clanes escribe con sus dos candados, y la respuesta llega como `clan.update` a los miembros de los dos clanes, con el `requestId` a quien dio la orden. `INVALID_TARGET`, con el motivo: sin ser el líder; con el propio clan, uno que no existe o uno que se disuelve; con una alianza o una oferta ya abierta entre los dos; con el tope (`EO_CLAN_MAX_ALLIES`) lleno en cualquiera de los dos; si juntaría a la Orden y al Caos; antes de `EO_TREATY_RETRY_MINUTES` tras un rechazo; respondiendo a la oferta propia o retirando la ajena; rompiendo una que ya está en preaviso; y lo que la base no admita. Romper deja la alianza `ACTIVE` durante `EO_TREATY_BREAK_NOTICE_MINUTES`; una oferta caduca a las `EO_TREATY_OFFER_HOURS`.

**Desde E24** ([clan-wars.md](clan-wars.md)): `clan.war.declare { clanId }`, `clan.war.peace { warId, offer }` y `clan.war.surrender { warId }` pasan por la simulación y sólo los da el líder de su clan, en dos fases como las alianzas (las claves y los candados de los dos clanes). La respuesta es `clan.update` a los miembros de los dos clanes, con el `requestId` a quien dio la orden. Declarar abre la preparación (`EO_TREATY_BREAK_NOTICE_MINUTES`) y caduca la oferta de alianza entre los dos; `offer: true` ofrece la paz o, si el otro clan ya la ofreció, la acepta y la guerra termina en empate; `offer: false` retira la oferta propia o rechaza la ajena; rendirse da la victoria al otro. `INVALID_TARGET`, con el motivo: sin ser el líder; al propio clan, a uno que no existe o que se disuelve; con una guerra abierta o una alianza activa (también en preaviso) entre los dos; con el tope de declaradas (`EO_CLAN_MAX_WARS`) lleno; durante la tregua (`EO_CLAN_WAR_COOLDOWN_HOURS`); sobre una guerra ajena o terminada; una oferta repetida o una retirada sin oferta; con otra orden de guerra en curso sobre el par; y lo que la base no admita. Desde E24, también `treaty.propose`/`treaty.respond` de un `NON_AGGRESSION` o una `ALLIANCE` y `clan.alliance.propose`/`clan.alliance.respond` entre los dos lados de una guerra abierta se rechazan con «vuestros clanes están en guerra».

**Los cuatro últimos no pasan por la simulación.** Los atiende la goroutine de lectura de la sesión, como los `message.*`, y comprueban la pertenencia en la base con el candado del clan (ADR-040 §5): sin clan, `INVALID_TARGET` («no estás en ningún clan»). `clan.chat.send` valida el texto como `message.send`, gasta del mismo límite por minuto (`RATE_LIMITED` sin cerrar la conexión), guarda y, tras el `COMMIT`, manda `clan.chat.new` (§8.30) a las sesiones de los miembros; la que lo envió, con su `requestId`; un `requestId` repetido recibe el mensaje que ya existía. `clan.chat.fetch` responde `clan.chat.page` (§8.31), sólo con lo escrito desde la entrada de quien lee. `clan.chat.read` no responde si va bien: deja lo leído en `upToId` como mucho, nunca más allá de lo que esa sesión recibió del canal y nunca hacia atrás. `clan.lookup` responde `clan.info` (§8.29) de un clan vivo, o `INVALID_TARGET` («ese clan no existe»). Si PostgreSQL no responde en 3 s, `INTERNAL_ERROR` y la sesión sigue.

### 7.23 `city.research`

- **Dirección:** cliente → servidor. **Propósito:** encarga una investigación en una ciudad propia. No es hostil. Spec: [technologies.md](technologies.md); persistencia: [ADR-046](../decisions/ADR-046-technologies.md).

```ts
payload: z.object({ cityId: EntityId, technology: TechnologyCode }).strict()  // TechnologyCode: /^[A-Z][A-Z0-9_]{0,47}$/
```

```json
{ "v": 1, "type": "city.research", "requestId": "5d2e3f4a-6b7c-4d8e-9f0a-1b2c3d4e5f6a", "payload": { "cityId": 1204, "technology": "GUILDS" } }
```

**Validaciones, en este orden** (`RN-TECH-002` a `RN-TECH-004`): la ciudad existe y es propia (`CITY_NOT_FOUND`) · la tecnología está en el catálogo y es común o de su civilización (`INVALID_TARGET`) · el jugador no la tiene (`INVALID_TARGET`) · la ciudad está en su era (`INVALID_TARGET`) · el jugador tiene sus requisitos (`INVALID_TARGET`) · la ciudad no investiga ni avanza de era (`CITY_BUSY`) · el almacén cubre el coste, con los bienes ajenos en cualquier mezcla o el propio en una exclusiva (`INSUFFICIENT_RESOURCES`). Cada `INVALID_TARGET` lleva su motivo en `message`. Rechazos como **`system.error`**.

**Efectos, en dos fases** ([ADR-023](../decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md)). El tick reserva el coste; la transacción lo debita y escribe la investigación. Con éxito, `city.update { stocks }` al chunk y `city.update { research: { technology, completesAtMs } }` sólo al dueño, por `SendToPlayer`. Al vencer el plazo (el del catálogo con `production.speed`), `city.update { research: null, technologies }` sólo al dueño. Mientras dura, `city.advance` responde `CITY_BUSY`, y una investigación no impide `city.train`, `city.build` ni `city.craft`.

### 7.24 `market.post`, `market.buy`, `market.cancel` y `market.list`

**Precisión (2026-11-25), E38** ([trade-from-city.md](trade-from-city.md) `RN-TRADE-010`): `market.post` y `market.buy` admiten `cityId` (opcional), la ciudad propia que pone la custodia o paga, con su mercado y su ruta; sin él, la capital. Una ciudad que no es del jugador o no está en pie es `CITY_NOT_FOUND`.

- **Dirección:** cliente → servidor. **Propósito:** publicar una oferta en el mercado, comprar lotes de una ajena, retirar la propia y leer el tablón. Ninguno es hostil. Spec: [markets.md](markets.md); persistencia: [ADR-047](../decisions/ADR-047-markets.md).

```ts
// market.post: lo que da y pide cada lote y cuántos lotes; la comisión y la caducidad, del servidor
payload: z.object({ give: ResourceAmount.strict(), want: ResourceAmount.strict(), lots: z.number().int().min(1).max(100) }).strict()
// market.buy
payload: z.object({ offerId: EntityId, lots: z.number().int().min(1).max(100) }).strict()
// market.cancel
payload: z.object({ offerId: EntityId }).strict()
// market.list: filtra por el recurso que se recibe (el que da la oferta) o el que se paga
payload: z.object({ receive: ResourceType.optional(), pay: ResourceType.optional() }).strict()
```

```json
{ "v": 1, "type": "market.post", "requestId": "8b1c2d3e-4f5a-4b6c-8d7e-9f0a1b2c3d4e", "payload": { "give": { "resource": "STONE", "amount": 20 }, "want": { "resource": "WOOD", "amount": 30 }, "lots": 3 } }
```

**Validaciones** (`RN-MARKET-002` a `RN-MARKET-007`): un total de más de 1 000 000 en un lado es `INVALID_MESSAGE`; sin mercado completo, el mismo recurso en los dos lados, 3 ofertas abiertas ya, la oferta propia en `market.buy`, la ajena en `market.cancel`, una oferta cerrada o sin tantos lotes sin reservar, o una retirada con una compra en curso, `INVALID_TARGET` con su motivo; sin almacén para lo ofrecido o lo pagado más la comisión, `INSUFFICIENT_RESOURCES`; sin ruta entre las dos ciudades, `PATH_NOT_FOUND` o `PATH_TOO_LONG`. Rechazos como **`system.error`**.

**Efectos.** `market.post` y `market.buy` van en dos fases ([ADR-023](../decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md)): con éxito, `city.update { stocks }` al chunk y `market.update` (§8.32) al vendedor y, con el `requestId`, a quien dio la orden; la compra pone en camino dos caravanas (`caravan.update`, `entity.spawn`). `market.cancel` y la caducidad son optimistas: la custodia vuelve al almacén en el tick y llega `market.update` con `WITHDRAWN` o `EXPIRED`. `market.list` no pasa por la simulación: la conexión lee la base y responde `market.listing` (§8.33) sólo a quien lo pidió; no reclama el `requestId`, porque leer no tiene efecto.

### 7.25 `unit.assault`

- **Dirección:** cliente → servidor. **Propósito:** una unidad que derriba (no el ariete) asalta una ciudad ajena en brecha: va al tile del anillo más cercano con ruta y planta el estandarte; si aguanta `EO_CITY_ASSAULT_SECONDS`, la ciudad cae. Hostil (ADR-016). Spec: [city-fall.md](city-fall.md); persistencia: [ADR-050](../decisions/ADR-050-city-fall.md).

```ts
payload: z.object({ unitId: EntityId, cityId: EntityId }).strict()
```

```json
{ "v": 1, "type": "unit.assault", "requestId": "4d5e6f70-8192-4a3b-9c4d-5e6f708192a3", "payload": { "unitId": 4211, "cityId": 1204 } }
```

**Validaciones** (`RN-SIEGE-009`, `RN-SIEGE-010`, `RN-COMBAT-041`): los de cualquier orden a una unidad; un aldeano o un ariete, `UNIT_NOT_MOVABLE`; una ciudad que no existe o ya cayó, `CITY_NOT_FOUND`; la propia, amurallada, de la Edad de Piedra, inmune, con otro asalto o cayendo, la paz entre los dos o la unidad en una Safe Zone, `INVALID_TARGET` con su motivo; el asaltado o el asaltante protegidos, `CITY_PROTECTED`; sin ruta al anillo, `PATH_NOT_FOUND` o `PATH_TOO_LONG`. Rechazos como **`system.error`**.

**Efectos.** Si la unidad no está en el anillo, se mueve como con `unit.move` y el asalto empieza al llegar. El asalto va en dos fases: con su fila escrita, `entity.update { status: CLAIMING }` y `city.update { assault }` al chunk, y el aviso `CITY_ASSAULTED` al asaltado. Lo rompen la muerte de la unidad, otra orden, la paz, el asaltante ausente o protegido y la muralla completa (`city.update { assault: null }`). Al vencer el plazo, la caída: `city.fallen` (§8.34), los avisos `CITY_LOST` y `CITY_TAKEN`, y la ciudad nueva del vencido por los caminos de un alta; las sesiones del vencido reciben un `world.snapshot` centrado en ella. **Precisión (2026-11-28, [assault-balance.md](assault-balance.md)):** la muralla completa ya no lo rompe (`RN-SIEGE-015`).

### 7.26 `unit.found_city`

- **Dirección:** cliente → servidor. **Propósito:** un aldeano propio y parado funda una segunda ciudad con su tile como centro, pagando de su ciudad. No hostil. Spec: [multi-city.md](multi-city.md); persistencia: [ADR-051](../decisions/ADR-051-multi-city-capital.md).

```ts
payload: z.object({ unitId: EntityId }).strict()
```

```json
{ "v": 1, "type": "unit.found_city", "requestId": "5e6f7081-92a3-4b4c-8d5e-6f708192a3b4", "payload": { "unitId": 4212 } }
```

**Validaciones** (`RN-CITY-030`, `RN-CITY-031`): los de cualquier orden a una unidad; no `IDLE`, `UNIT_NOT_MOVABLE`; no un aldeano, el jugador con dos ciudades o una fundación en vuelo, la ciudad del aldeano antes de Bronce o cayendo, o el sitio fuera de las reglas de fundación, de un territorio libre o dentro de una Safe Zone, `INVALID_TARGET` con su motivo; sin 800 de madera y 400 de piedra (`EO_CITY_FOUND_WOOD`, `EO_CITY_FOUND_STONE`) en su ciudad, `INSUFFICIENT_RESOURCES`. Rechazos como **`system.error`**; también el de la transacción, si el sitio o el tope cambiaron en vuelo, y lo reservado vuelve.

**Efectos.** Lo pagado se reserva (`city.update { stocks }`) y la fundación va en dos fases. Al confirmarse, la ciudad nueva entra por los caminos de un alta (`city.update` y `entity.spawn` de sus dos aldeanos al chunk), el fundador pasa a ella, la ciudad que paga recibe `city.update { population }` y las sesiones del fundador, un `world.snapshot` centrado en la ciudad nueva. El registro lo cuenta como `CITY_FOUNDED`.

## 8. Mensajes servidor → cliente

Los treinta y cuatro tipos de v1. Ninguno de estos payloads es estricto (S-7).

### 8.1 `session.welcome`

- **Propósito:** confirmar la sesión y entregar la configuración mínima que el cliente necesita para no hardcodear nada. Lleva el `requestId` del `session.hello`. Siempre `seq: 1`.

```ts
payload: z.object({
  sessionId: Uuid,
  playerId: Uuid,
  serverTimeMs: EpochMs,
  tickDurationMs: z.number().int().min(1),
  heartbeatIntervalMs: z.number().int().min(1000),
  world: z.object({
    width: z.number().int().min(1),
    height: z.number().int().min(1),
    chunkSize: z.number().int().min(1),
  }),
})
```

```json
{
  "v": 1, "type": "session.welcome", "seq": 1, "ts": 1788955199950,
  "requestId": "0f7a9c1e-6d54-4a1b-9c2e-8b3d5f6a7c10",
  "payload": {
    "sessionId": "5f0c2b18-7a3d-4e51-9c88-2b41f0e9d7a4",
    "playerId": "b61f3a82-3e44-4d90-921b-0caa774bc102",
    "serverTimeMs": 1788955199950,
    "tickDurationMs": 100,
    "heartbeatIntervalMs": 10000,
    "world": { "width": 512, "height": 512, "chunkSize": 32 }
  }
}
```

`tickDurationMs = 1000 / EO_TICK_RATE_HZ` (100 ms a 10 Hz; la configuración exige que `EO_TICK_RATE_HZ` divida exactamente a 1000, precisamente para que sea un entero). `heartbeatIntervalMs` deriva de `EO_PRESENCE_HEARTBEAT_SECONDS` (10 s) y siempre es estrictamente menor que `EO_PRESENCE_TTL_SECONDS` (30 s). El cliente usa `serverTimeMs` y `ts` para calcular su offset de reloj y **jamás** usa su reloj local como referencia de simulación.

Este payload **no** transporta el radio de interés, los límites de transporte, el estado del jugador (civilización, facción, era, población) ni la vista inicial. El radio de interés es observable en el número de chunks del snapshot; los límites de transporte son los de la sección 4. Publicar límites y perfil de jugador dentro del welcome es `TBD (fuera de MVP)`.

### 8.2 `session.pong`

- **Propósito:** responder a `session.ping` y permitir estimar RTT y offset. Lleva el `requestId` del ping.

```ts
payload: z.object({ clientTimeMs: z.number().int().min(0), serverTimeMs: EpochMs })
```

```json
{ "v": 1, "type": "session.pong", "seq": 87, "ts": 1788955199860, "requestId": "3c1a77d2-91b4-4f0e-8a55-2d9b6e40aa31", "payload": { "clientTimeMs": 1788955199820, "serverTimeMs": 1788955199860 } }
```

Cálculo del cliente: `rtt = nowMs - clientTimeMs`; `offset ≈ serverTimeMs - (clientTimeMs + rtt/2)`. **Errores:** ninguno propio. **Efectos:** ninguno.

### 8.3 `system.error`

- **Propósito:** error genérico no ligado a un comando con respuesta tipada propia. Lleva `requestId` en el envelope si el error es atribuible a un comando concreto.

```ts
payload: z.object({
  code: ErrorCode,                                  // sección 9, estable
  message: z.string().max(512),                     // texto humano, NUNCA usado por la lógica
  details: z.record(z.string(), z.unknown()).optional(),
})
```

```json
{ "v": 1, "type": "system.error", "seq": 12, "ts": 1788955201110, "requestId": "c9a01b7f-2e44-4d6a-b8f1-77e0c9d31a55", "payload": { "code": "UNIT_NOT_OWNED", "message": "la unidad no te pertenece" } }
```

El `requestId` va **en el envelope**, no dentro del payload: el payload sólo tiene `code`, `message` y opcionalmente `details`.

Regla dura: **la lógica de control del cliente usa `code`, jamás `message`**. `details` es informativo y puede cambiar sin romper compatibilidad. Cada emisión incrementa la métrica `eo_protocol_errors_total{code}`.

### 8.4 `world.snapshot`

- **Propósito:** estado del área de interés. Se envía tras el handshake y como respuesta a cada `session.view`. Es el único mensaje que reconstruye estado desde cero.

```ts
payload: z.object({
  serverTimeMs: EpochMs,
  tick: z.number().int().min(0),
  chunks: z.array(ChunkRef),         // { cx, cy }
  terrain: z.array(ChunkTerrain),    // { cx, cy, size, terrain }  terrain = base64
  units: z.array(UnitView),
  cities: z.array(CityView),
  territories: z.array(TerritoryView),
  buildings: z.array(BuildingView),  // E1, §8.15
  forests: z.array(ForestView).optional(),  // E4, §8.17
  // marketOffers: z.array(MarketOfferView).optional(),  // E26, las ofertas OPEN de quien lo recibe (§8.32)
  hills: z.array(HillView).optional(),      // E9, §8.21
  treaties: z.array(TreatyView).optional(), // E6, §8.18: los del jugador que lo recibe
  tradeOffers: z.array(TradeOfferView).optional(), // E10, §8.22: las ofertas pendientes del jugador
  caravans: z.array(CaravanView).optional(), // E15, §8.24: las que el jugador ve con su carga
  ownCities: z.array(OwnCityView).max(4).optional(), // multiciudad, 2026-11-26: las del jugador, en pie, aunque no estén en el área
})
```

`OwnCityView` es `{ id, centerX, centerY, era }`, todos obligatorios: lo que el HUD necesita para que «H» lleve a una
ciudad propia que nunca ha estado en el área de la sesión y para contar el tope de «Fundar ciudad» con todas
([multi-city.md](multi-city.md) §9.1). Va por id, la capital primero, y se omite si el jugador no tiene ninguna.

```ts
// packages/protocol/src/v1/common.ts
interface UnitView {
  id: number;                 // = unitId
  playerId: string;           // uuid del propietario
  cityId: number | null;
  unitType: UnitType;         // VILLAGER, WARRIOR (E2), CARAVAN (E15), las cuatro de civilización (E22) y RAM (E27)
  x: number; y: number;       // tiles, planos: no hay objeto position
  hp: number; maxHp: number;
  status: 'IDLE' | 'MOVING' | 'GARRISONED' | 'HIDDEN' | 'WORKING' | 'ATTACKING' | 'CLAIMING' | 'DEAD';
  movement: ActiveMovement | null;
  garrisonCityId: number | null; // ciudad que la aloja si está GARRISONED; cityId es la de origen
  carrying?: number;          // madera que lleva encima; ausente si nada (E1)
}

interface ActiveMovement {
  movementId: number;
  path: Array<{ x: number; y: number; tMs: number }>;
  startTimeMs: number;
  arrivalTimeMs: number;
  target: { x: number; y: number };
}

interface ChunkTerrain {
  cx: number; cy: number;
  size: number;               // = EO_CHUNK_SIZE (32)
  terrain: string;            // base64 de size*size bytes, fila-mayor
}
```

```json
{
  "v": 1, "type": "world.snapshot", "seq": 2, "ts": 1788955199960,
  "payload": {
    "serverTimeMs": 1788955199960, "tick": 4231000,
    "chunks": [ { "cx": 3, "cy": 3 }, { "cx": 4, "cy": 3 } ],
    "terrain": [ { "cx": 3, "cy": 3, "size": 32, "terrain": "AAAAAQEAAAIC...(1368 caracteres)" } ],
    "units": [
      { "id": 48211, "playerId": "b61f3a82-3e44-4d90-921b-0caa774bc102", "cityId": 1204, "unitType": "VILLAGER", "x": 100, "y": 100, "hp": 40, "maxHp": 40, "status": "IDLE", "movement": null },
      { "id": 48212, "playerId": "b61f3a82-3e44-4d90-921b-0caa774bc102", "cityId": 1204, "unitType": "VILLAGER", "x": 101, "y": 99, "hp": 40, "maxHp": 40, "status": "MOVING",
        "movement": { "movementId": 77301, "path": [ { "x": 100, "y": 99, "tMs": 0 }, { "x": 101, "y": 99, "tMs": 600 }, { "x": 102, "y": 99, "tMs": 1200 } ], "startTimeMs": 1788955198800, "arrivalTimeMs": 1788955200000, "target": { "x": 102, "y": 99 } } }
    ],
    "cities": [ { "id": 1204, "ownerPlayerId": "b61f3a82-3e44-4d90-921b-0caa774bc102", "name": "Roma Nova", "centerX": 98, "centerY": 99, "era": "STONE_AGE", "civilization": "ROMAN", "faction": "NEUTRAL", "factionJoin": null, "clan": null, "population": 3, "populationLimit": 20, "presenceState": "ONLINE", "protectionUntilMs": null } ],
    "territories": []
  }
}
```

**Terreno: una sola vez por chunk y por sesión.** El terreno es inmutable, así que reenviarlo en cada movimiento de cámara sería malgastar ancho de banda. La sesión recuerda qué chunks ya lo recibieron (`NeedsTerrain` / `MarkTerrainSent`) y el servidor filtra `terrain[]` antes de enviar: el primer snapshot trae los 25 chunks completos y los siguientes traen únicamente los chunks nuevos. `chunks[]` sigue listando **todos** los chunks suscritos, tengan terreno adjunto o no.

**Tamaño.** Un chunk de 32×32 son 1024 bytes crudos = 1368 caracteres en base64. Los 25 chunks del primer snapshot rondan por tanto los **35 KB**, por encima de `EO_WS_MAX_MESSAGE_BYTES`. No es una contradicción: ese límite se aplica hoy **al sentido entrante** (`SetReadLimit`), y el snapshot no se trunca. La amortización real la da el filtro de terreno: a partir del segundo snapshot el payload cae a los pocos KB de entidades más los chunks recién descubiertos. Truncar el snapshot y diferir el resto a `entity.spawn` es `TBD (fuera de MVP)`: no hay campo `truncated` en v1.

**Nunca** se retransmite el mundo completo: `world.snapshot` cubre exclusivamente el área de interés (radio 2 chunks; 25 chunks en el interior del mundo, menos en los bordes).

**`requestId`.** El snapshot inicial del handshake se emite **sin `requestId`** (el `requestId` del hello lo lleva el `session.welcome` que lo precede). El snapshot de respuesta a un `session.view` sí lleva el `requestId` de ese comando.

`territories` trae los territorios que solapan los chunks del área de interés, con su control vigente (`TerritoryViews`, M6).

`forests` trae los tiles de bosque del área que no están llenos (E4, [economy-forest.md](economy-forest.md)); un tile `FOREST` que no aparece está lleno, y un servidor anterior a E4 no lo envía. `buildings` trae los edificios confirmados de los chunks del área (E1), y cada `CityView` de `cities[]` lleva además `stocks: { WOOD }` y `production: { unitType, completesAtMs } | null`, el entrenamiento confirmado en curso.

### 8.5 `entity.spawn`

- **Propósito:** una entidad entra en escena. Sin `requestId` (es broadcast al chunk).

```ts
payload: z.object({ unit: UnitView })
```

```json
{ "v": 1, "type": "entity.spawn", "seq": 41, "ts": 1788955203100, "payload": { "unit": { "id": 50877, "playerId": "1c9e2f40-7bb1-4a02-98d5-4d61aa03e7f9", "cityId": 1207, "unitType": "VILLAGER", "x": 118, "y": 104, "hp": 40, "maxHp": 40, "status": "IDLE", "movement": null } } }
```

**No hay campo `reason`.** El payload es exactamente `{ unit }`. Hoy el servidor lo emite en cuatro puntos: al incorporar un jugador al mundo (`IntroducePlayer`), una vez por cada uno de sus 3 aldeanos iniciales; a los terceros del chunk cuando una unidad oculta se revela —al salir de su Safe Zone o al recibir una orden de movimiento—; a los terceros cuando una unidad sale de una guarnición (§7.6); y, cuando una unidad **cambia de chunk**, a las sesiones suscritas al chunk nuevo y no al viejo, con la vista completa y `movement` si está en marcha, para que interpolen desde el primer mensaje ([../architecture/networking.md](../architecture/networking.md) §4.3). Una sesión que observa los dos chunks no recibe spawn: sigue con sus `entity.update`. El spawn por recentrado de la **cámara** sigue siendo un snapshot (nota de 7.3).

El cliente debe tratar un `entity.spawn` de una entidad que ya conoce como **reemplazo total** del estado local de esa entidad (upsert), no como error.

### 8.6 `entity.update`

- **Propósito:** delta parcial de una entidad ya visible. Solo viajan los campos que cambiaron. Sin `requestId`.

```ts
payload: z.object({
  id: EntityId,
  x: WorldCoordinate.optional(),
  y: WorldCoordinate.optional(),
  hp: z.number().int().min(0).optional(),
  status: UnitStatus.optional(),
  cityId: EntityId.nullable().optional(),
  movement: ActiveMovement.nullable().optional(),
  garrisonCityId: EntityId.nullable().optional(),
  carrying: z.number().int().min(0).optional(),   // E1: lo que lleva encima; 0 al depositar o perderlo
  carryingResource: ResourceType.optional(),      // E9: WOOD | STONE, con la carga de una recolección
})
```

```json
{ "v": 1, "type": "entity.update", "seq": 55, "ts": 1788955204000, "payload": { "id": 50877, "x": 119, "y": 104 } }
```

Es un delta de verdad: en Go los campos opcionales son punteros con `omitempty`, y un campo sin cambios **no viaja** (`TestEntityUpdateEsUnDeltaDeVerdad`). Nótese la ausencia de `kind` y de `chunkId`: no existen en v1.

El que responde a `unit.garrison` o `unit.ungarrison` es la excepción a «sin `requestId`»: va sólo al dueño y lleva el `requestId` del comando. `garrisonCityId` sigue la regla S-6: ausente, no cambia; `null`, la unidad sale de la guarnición; un id, entra en esa ciudad (`TestEntityUpdateDistingueEntradaSalidaYSinCambio`).

**Sí se emite durante el movimiento.** En la fase 3 del tick, cada vez que una unidad en movimiento **cambia de tile**, el servidor emite un `entity.update` con `x` e `y` al chunk correspondiente. No es un mensaje por tick —a 10 Hz con pasos de 600 ms la mayoría de los ticks no producen ninguno—, sino un mensaje por tile cruzado. Es la corrección autoritativa que ancla la interpolación del cliente, que entretanto reconstruye la posición analíticamente desde la polilínea de `unit.movement.started`.

### 8.7 `entity.despawn`

- **Propósito:** una entidad deja de ser visible o deja de existir. Sin `requestId`.

```ts
payload: z.object({
  id: EntityId,
  reason: z.enum(['OUT_OF_INTEREST', 'DEAD', 'GARRISONED', 'HIDDEN', 'REMOVED']),
})
```

```json
{ "v": 1, "type": "entity.despawn", "seq": 56, "ts": 1788955204010, "payload": { "id": 50877, "reason": "OUT_OF_INTEREST" } }
```

Las cinco razones son las constantes `protocol.DespawnOutOfInterest`, `DespawnDead`, `DespawnGarrisoned`, `DespawnHidden` y `DespawnRemoved`, y cubren cada caso sin ambigüedad, incluidos el ocultamiento en una Safe Zone (`HIDDEN`) y la entrada en guarnición (`GARRISONED`):

| `reason` | Significado para el cliente |
|---|---|
| `OUT_OF_INTEREST` | Sigue existiendo, ya no la ves. Eliminar de la escena **sin** efectos de destrucción. |
| `DEAD` | Murió. Efectos de destrucción. |
| `GARRISONED` | Entró en una guarnición. Sin efectos de destrucción. |
| `HIDDEN` | Se ocultó (Safe Zone). Sin efectos de destrucción. |
| `REMOVED` | Desapareció del mundo por otra causa (corrección administrativa, recovery). Sin efectos de destrucción. |

El servidor lo emite con tres razones. `HIDDEN`, cuando una unidad se oculta en una Safe Zone ([./safe-zones.md](./safe-zones.md) §12), y `GARRISONED`, cuando entra en una ciudad (§7.6), van sólo a los terceros del chunk —el propietario recibe en su lugar un `entity.update` con el estado—. `OUT_OF_INTEREST` va a las sesiones suscritas al chunk que una unidad acaba de dejar y no al que ha pasado, el propietario incluido si su área no cubre el chunk nuevo: la unidad sigue existiendo y ha dejado de estar a la vista ([../architecture/networking.md](../architecture/networking.md) §4.3). `DEAD` y `REMOVED` están en el contrato y ninguna ruta las emite todavía. El recentrado de la cámara no produce despawns: responde con un snapshot (7.3).

### 8.8 `city.update`

- **Propósito:** delta parcial de una ciudad visible, incluida la máquina de presencia/protección. Sin `requestId`.

```ts
payload: z.object({
  id: EntityId,
  name: z.string().min(1).max(64).optional(),
  population: z.number().int().min(0).optional(),
  populationLimit: z.number().int().min(0).optional(),
  presenceState: PresenceState.optional(),          // ONLINE | OFFLINE_PENDING | PROTECTED
  protectionUntilMs: EpochMs.nullable().optional(),
  stocks: Stocks.optional(),                         // E1: { WOOD }; E9: y STONE, opcional en el esquema
  production: ProductionView.nullable().optional(),  // E1: null cuando termina
  era: EraCode.optional(),                           // E9: la era nueva al terminar un avance
  advance: AdvanceView.nullable().optional(),        // E9: { era, completesAtMs }; null al terminar
  research: ResearchView.nullable().optional(),      // E25: { technology, completesAtMs }; null al terminar; sólo al dueño
  technologies: z.array(TechnologyCode).optional(),  // E25: las del dueño al terminar una; sólo al dueño
  clan: CityClanView.nullable().optional(),          // E18: { id, tag } al entrar en un clan; null al salir
  pillagedAtMs: EpochMs.optional(),                  // E5: último golpe de saqueo, sólo al dueño
  besiegedAtMs: EpochMs.optional(),                  // E8: último golpe de asedio, sólo al dueño
  assault: CityAssaultView.nullable().optional(),    // E31: { playerId, unitId, startedAtMs, endsAtMs }; null al romperse
})
```

```json
{ "v": 1, "type": "city.update", "seq": 63, "ts": 1788955500000, "payload": { "id": 1204, "presenceState": "PROTECTED" } }
```

Es un **delta**, no el estado completo de la ciudad: el estado completo sólo viaja en `world.snapshot.cities[]` como `CityView`, que además incluye `ownerPlayerId`, `centerX`, `centerY` y `era` —campos que `city.update` no puede modificar—. Hoy el servidor emite estas variantes: al incorporar un jugador (`id`, `name`, `population`, `populationLimit`); en cada transición de presencia (`id`, `presenceState`); y, desde E1, en cada depósito o resolución de un encargo (`stocks`, y `population` y `production` en un entrenamiento), al completarse una casa (`populationLimit`) y al nacer el aldeano (`production: null`); desde E5, en cada golpe de saqueo, `stocks` al chunk y `pillagedAtMs` sólo al dueño de la ciudad, por `SendToPlayer` ([combat-pillage.md](combat-pillage.md) `RN-COMBAT-028`); desde E8, en cada golpe de asedio, `besiegedAtMs` sólo al dueño, y al caer una casa completa, `populationLimit` al chunk ([combat-siege.md](combat-siege.md) `RN-COMBAT-033` y `RN-COMBAT-038`); desde E9, al confirmarse un avance de era, `stocks` y `advance`, y al terminar, `era`, `populationLimit` y `advance: null` ([economy-stone.md](economy-stone.md) `RN-ECON-025` y `RN-ECON-027`). `CityView` lleva también `advance`, o `null`, y desde E13 `civilization`, que no cambia y por eso nunca va en `city.update` ([civilizations.md](civilizations.md) §6). Desde E17, `CityView` lleva `faction` y `factionJoin`, y `city.update` lleva `factionJoin` al confirmarse una entrada en un bando y `faction` con `factionJoin: null` al contar, al chunk y por `SendToPlayer` al dueño ([factions.md](factions.md) §6). Desde E18, `CityView` lleva `clan` (`{ id, tag }` o `null`, siempre presente) y `city.update` lo lleva al entrar su dueño en un clan o al salir de él, al chunk y por `SendToPlayer` al dueño, sin `requestId` (la respuesta a la orden es `clan.update`) ([clans.md](clans.md) §6). Desde E25, `CityView` lleva `research` y `technologies` sólo en la ciudad de quien recibe el snapshot (en una ajena no viajan), y `city.update` los lleva sólo al dueño, por `SendToPlayer`: `research` al confirmarse una investigación y `research: null` con `technologies` al terminar ([technologies.md](technologies.md) §6, `RN-TECH-008`). Desde E31, `CityView` lleva `assault` mientras hay un asalto confirmado y `fallImmuneUntilMs` mientras dura la inmunidad de una ciudad recién fundada o refundada, los dos públicos; `city.update` lleva `assault` al chunk al confirmarse un asalto y `assault: null` al romperse ([city-fall.md](city-fall.md) §6). Un depósito es un `city.update` por viaje, unos tres por minuto y aldeano: no uno por tick.

El estado de presencia lo decide **exclusivamente el servidor** (transición a `PROTECTED` tras `EO_CITY_OFFLINE_PROTECTION_COOLDOWN_SECONDS` = 300 s). El cliente lo observa; nunca lo propone.

### 8.9 `territory.update`

- **Propósito:** geometría y control de un territorio visible. Geometría rectangular en MVP. Sin `requestId`.

```ts
payload: z.object({ territory: TerritoryView })

interface TerritoryView {
  id: number;
  name: string;
  minX: number; minY: number; maxX: number; maxY: number;
  ownerType: 'NONE' | 'PLAYER' | 'CLAN' | 'FACTION';
  ownerId: string | null;      // consistente con ownerType: NONE ⟺ null
  ownerFaction: 'ORDER' | 'CHAOS' | 'NEUTRAL' | null;  // desde E17: el bando del jugador dueño; null sin jugador por dueño
  ownerClan: { id: number; name: string; tag: string } | null;  // desde E19: el clan dueño; null sin clan por dueño
  contested: boolean;          // desde E12: true exactamente mientras hay una reclamación activa
  claim?: {                    // la reclamación activa (SPEC-TERRITORY-CONQUEST §6); aditivo
    playerId: string; cityId: number | null; cityName: string | null;
    startedAtMs: number; endsAtMs: number;
    clan?: { id: number; tag: string };  // desde E19: el clan para el que se reclama
  };
}
```

```json
{ "v": 1, "type": "territory.update", "seq": 64, "ts": 1788955500100, "payload": { "territory": { "id": 310, "name": "Latium", "minX": 96, "minY": 96, "maxX": 127, "maxY": 127, "ownerType": "NONE", "ownerId": null, "ownerFaction": null, "ownerClan": null, "contested": false } } }
```

El payload envuelve el estado completo bajo la clave `territory`; no es un delta parcial. `ownerType = 'NONE'` ⟺ `ownerId = null` es la misma consistencia que impone el CHECK de `territory_control` en la base de datos. Hoy lo emite la fundación de un jugador, que reclama el territorio de su ciudad (`IntroducePlayer`), a los suscriptores de los chunks que el territorio solapa; desde E12, cada cambio de una reclamación o de su dueño, y desde E17, la entrada de su dueño en un bando. Desde E19, `ownerType: "CLAN"` tiene escritor: una reclamación para un clan; `ownerId` es entonces el `id` del clan en decimal y `ownerFaction`, `null`. La disolución de un clan deja libres sus territorios y los difunde con su `territory.update`.

### 8.10 `unit.move.accepted`

- **Propósito:** acuse **al solicitante** de que la intención fue validada y el movimiento existe. Lleva siempre `requestId`.

```ts
payload: z.object({ unitId: EntityId, movementId: EntityId })
```

```json
{ "v": 1, "type": "unit.move.accepted", "seq": 101, "ts": 1788955200000, "requestId": "7e2b41c0-5a8d-4b63-8c19-0af3d2e19b74", "payload": { "unitId": 48211, "movementId": 77345 } }
```

Es deliberadamente mínimo: **no duplica la polilínea** ni repite tiempos. La geometría llega en `unit.movement.started`, que el solicitante también recibe por ser suscriptor del chunk de origen. Así el broadcast tiene una sola forma canónica y el ack no paga el coste de serializar la polilínea dos veces.

`movementId: 0` es el valor reservado para el caso "el destino ya es la posición actual" (§7.4): la orden se acepta, pero no se creó ningún movimiento. **Precisión (2026-11-23, [bots-assault.md](bots-assault.md)):** el esquema Zod pedía un `EntityId` (1 o más) y el cliente rechazaba este acuse con `INVALID_MESSAGE`; ningún e2e lo emitía. Lo encontraron los bots de E32 en vivo. Ahora el esquema admite 0 en `unit.move.accepted` y lo cubren el test de Zod y `TestMoverAlTileActualSeAceptaConMovementIdCero`.

Se envía con `SendToPlayer`, es decir **a todas las sesiones del jugador**, no sólo a la que emitió el comando: si el jugador tiene dos pestañas abiertas, ambas ven el acuse.

### 8.11 `unit.move.rejected`

- **Propósito:** la intención no pasó validación. Error tipado del comando `unit.move`. Lleva siempre `requestId`.

```ts
payload: z.object({
  unitId: EntityId,
  code: ErrorCode,          // UNIT_NOT_FOUND | UNIT_NOT_OWNED | UNIT_DEAD | UNIT_GARRISONED |
                            // UNIT_NOT_MOVABLE | TARGET_OUT_OF_BOUNDS | TARGET_NOT_WALKABLE |
                            // PATH_NOT_FOUND | PATH_TOO_LONG | INTERNAL_ERROR
  message: z.string().max(512),
})
```

```json
{ "v": 1, "type": "unit.move.rejected", "seq": 102, "ts": 1788955200100, "requestId": "7e2b41c0-5a8d-4b63-8c19-0af3d2e19b74", "payload": { "unitId": 48211, "code": "TARGET_NOT_WALKABLE", "message": "el destino no es transitable" } }
```

El payload **no tiene `details`**: sólo `unitId`, `code` y `message`. Como `unit.move.accepted`, se entrega a todas las sesiones del jugador.

Ningún rechazo modifica estado: si `unit.move` es rechazado, el movimiento previo de la unidad (si existía) **sigue intacto**. La cancelación del movimiento anterior solo ocurre cuando la orden nueva ya ha superado todas las validaciones y su polilínea está construida.

### 8.12 `unit.movement.started`

- **Propósito:** hecho consumado `UnitMovementStarted`. Contiene **toda** la información necesaria para que el cliente anime el trayecto completo sin volver a preguntar. Broadcast a los suscriptores del chunk de **origen**; sin `requestId`.

```ts
payload: z.object({
  unitId: EntityId,
  movement: ActiveMovement,   // { movementId, path[], startTimeMs, arrivalTimeMs, target }
})
```

```json
{
  "v": 1, "type": "unit.movement.started", "seq": 103, "ts": 1788955200000,
  "payload": {
    "unitId": 48211,
    "movement": {
      "movementId": 77345,
      "path": [
        { "x": 0, "y": 0, "tMs": 0 },
        { "x": 1, "y": 0, "tMs": 600 },
        { "x": 2, "y": 1, "tMs": 1449 },
        { "x": 3, "y": 1, "tMs": 2409 },
        { "x": 4, "y": 1, "tMs": 2769 }
      ],
      "startTimeMs": 1788955200000,
      "arrivalTimeMs": 1788955202769,
      "target": { "x": 4, "y": 1 }
    }
  }
}
```

El ejemplo es el **caso numérico canónico** del modelo de movimiento: GRASSLAND ortogonal (600) → GRASSLAND diagonal (849) → FOREST ortogonal (960) → ROAD ortogonal (360), acumulados. Nótese que el payload **no** lleva `from` ni `tick`: el origen es `path[0]` y el instante es `ts`.

**Por qué la polilínea completa viaja en un solo mensaje.** Es la decisión de diseño central del protocolo y no es negociable:

1. **Cero chatter.** Sin ella, el servidor tendría que emitir un delta por tile con toda la geometría implícita: con cientos de unidades visibles, el coste de serialización crece con la duración del movimiento. Con ella, un trayecto de 200 tiles cuesta **un** mensaje geométrico más un `entity.update` mínimo por tile cruzado.
2. **Interpolación local exacta.** La posición autoritativa en el instante `T` es el último waypoint con `tMs <= (T - startTimeMs)`; entre waypoints el cliente interpola visualmente. Cliente y servidor calculan lo mismo con la misma fórmula, sin adivinar y sin *client-side prediction* especulativa.
3. **Reconstrucción analítica.** El modelo de movimiento exige que la posición sea derivable sin replay de ticks. El mensaje es el reflejo exacto de lo que se persiste en `unit_movements.path` (`jsonb` con `[{"x":int,"y":int,"tMs":int}, ...]`); tras un reinicio del servidor, el estado que se recarga y el que el cliente ya tiene coinciden.
4. **Tolerancia a jitter.** Un pico de latencia de 800 ms no rompe la animación: el cliente sigue teniendo el trayecto entero y solo corrige el offset de reloj.

**Restricciones de la polilínea:** `path` nunca está vacío (`TimedPath` exige `min(1)`); `path[0]` es siempre el origen con `tMs = 0`; `tMs` es estrictamente creciente; `arrivalTimeMs = startTimeMs + path[last].tMs`; `target` coincide con el último waypoint.

**No hay cota máxima de waypoints.** `EO_PATHFINDING_MAX_DISTANCE` (256) acota la distancia Chebyshev origen→destino y `EO_PATHFINDING_MAX_NODES` (50000) el trabajo del A\*, pero **ninguno acota la longitud del camino**: un rodeo alrededor de un obstáculo entre dos tiles vecinos puede producir decenas de waypoints. Una cota explícita de la polilínea es `TBD (fuera de MVP)`; ver [../decisions/ADR-011-movement-timed-polyline.md](../decisions/ADR-011-movement-timed-polyline.md).

**Duración de cada segmento** (aritmética exacta, `movement.StepDurationMs`), redondeando **cada** segmento al milisegundo más cercano antes de acumular —truncar regalaría casi un segundo de ventaja en mil pasos—:

```
ms = (baseMsPerTile * costUnits + 5) / 10
si diagonal:  ms = (ms * 1414214 + 500000) / 1000000
si ms < 1:    ms = 1
```

Para `VILLAGER` (`baseMsPerTile = 600`): GRASSLAND (costUnits 10) 600 / 849 · FOREST (16) 960 / 1358 · HILL (18) 1080 / 1527 · ROAD (6) 360 / 509, en ortogonal / diagonal.

### 8.13 `unit.movement.completed`

- **Propósito:** hecho consumado `UnitMovementCompleted`. La unidad llegó al destino. Broadcast al chunk de llegada; sin `requestId`.

```ts
payload: z.object({ unitId: EntityId, movementId: EntityId, finalPosition: Tile })
```

```json
{ "v": 1, "type": "unit.movement.completed", "seq": 118, "ts": 1788955202770, "payload": { "unitId": 48211, "movementId": 77345, "finalPosition": { "x": 4, "y": 1 } } }
```

El campo es `finalPosition`, no `position`; y no hay `arrivalTimeMs`, ni `tick`, ni `chunkId` en el payload: el instante de emisión es `ts` y el `arrivalTimeMs` ya lo conocía el cliente desde `unit.movement.started`.

Se emite en el **primer tick cuyo tiempo de simulación alcanza o supera `arrivalTimeMs`**, por lo que `ts` puede ser hasta un período de tick (100 ms) posterior a la llegada teórica. El cliente debe usar `arrivalTimeMs` para la animación y `finalPosition` como verdad.

**Efectos:** se limpia el movimiento del estado en RAM, `unit.status = IDLE`, y se encola **una** escritura durable, `Job{Name: "movement.complete"}`, que en una sola transacción cierra la fila de `unit_movements` como `COMPLETED` y deja `units` en el tile final con `IDLE` ([ADR-013](../decisions/ADR-013-persistence-pipeline.md) §2.3). Va por la cola de persistencia, en el worker de la clave de la unidad, nunca dentro del tick. La base no llega a tener el movimiento cerrado con la unidad a medio camino.

Tras un reinicio, un movimiento cuyo `arrival_time_ms <= now` se completa al arrancar (snap al tile final) y su fila queda como `COMPLETED`; un movimiento aún en curso se reanuda desde la polilínea; una polilínea inválida cierra el movimiento como `FAILED` y la unidad se queda donde estaba —nunca se teletransporta a nadie por un dato dudoso—.

### 8.14 `unit.movement.cancelled`

- **Propósito:** hecho consumado de cancelación. Broadcast al chunk donde la unidad se detuvo; **sin `requestId`**, incluso cuando la causa es un `unit.cancel_move` del propio jugador (es un broadcast al chunk, no una respuesta dirigida).

```ts
payload: z.object({
  unitId: EntityId,
  movementId: EntityId,
  stoppedAt: Tile,
  reason: z.enum(['REPLACED', 'CANCELLED_BY_PLAYER', 'PATH_BLOCKED', 'UNIT_DEAD', 'SERVER']),
})
```

```json
{ "v": 1, "type": "unit.movement.cancelled", "seq": 130, "ts": 1788955201500, "payload": { "unitId": 48211, "movementId": 77345, "stoppedAt": { "x": 2, "y": 1 }, "reason": "CANCELLED_BY_PLAYER" } }
```

`movementId` **nunca es `null`**: el mensaje solo se emite si existía un movimiento activo que cancelar. La cancelación de una unidad sin movimiento activo es un no-op silencioso (§7.5).

Las cinco razones son las constantes de `movement.CancelReason`:

| `reason` | Cuándo |
|---|---|
| `REPLACED` | Una orden `unit.move` aceptada reemplaza al movimiento anterior. Llega inmediatamente **antes** del `unit.movement.started` de la orden nueva. |
| `CANCELLED_BY_PLAYER` | `unit.cancel_move` explícito, o `unit.move` cuyo destino ya era la posición actual. |
| `PATH_BLOCKED` | La ruta dejó de ser válida durante la simulación. |
| `UNIT_DEAD` | La unidad murió con un movimiento en curso. |
| `SERVER` | Cancelación de oficio del servidor (recovery, compensación de una escritura fallida). |

`stoppedAt` es siempre un tile completo, el waypoint alcanzado en el instante de la cancelación, nunca una fracción. El estado `FAILED` de `unit_movements` no tiene mensaje propio en v1: un fallo interno durante la simulación se reporta como `system.error INTERNAL_ERROR` más el `entity.update` correctivo.

### 8.15 `building.spawn`

- **Propósito:** un edificio aparece: recién encargado (§7.9) o, en el snapshot, al entrar en el área. Sin `requestId` (es broadcast al chunk del edificio).

```ts
payload: z.object({ building: BuildingView })

interface BuildingView {
  id: number; cityId: number;
  type: 'HOUSE';
  x: number; y: number;
  status: 'UNDER_CONSTRUCTION' | 'COMPLETE';
  completesAtMs: number;      // instante absoluto en que termina (o terminó) la obra
  hp?: number; maxHp?: number; // E8: vida frente a un asedio; con hp < maxHp, dañada (§8.16)
}
```

```json
{ "v": 1, "type": "building.spawn", "seq": 88, "ts": 1788955210000, "payload": { "building": { "id": 501, "cityId": 1204, "type": "HOUSE", "x": 97, "y": 98, "status": "UNDER_CONSTRUCTION", "completesAtMs": 1788955225000 } } }
```

**Precisión (2026-12-24), E48.** `x, y` es el ancla del hueco que ocupa el edificio, no su único tile (`RN-SCALE-003`, [city-scale.md](city-scale.md) §4.7): la huella se deduce del centro de la ciudad y del ancla con `CITY_LAYOUT`. El de la muralla sigue siendo el centro de su ciudad. No hay campo nuevo.

Se emite cuando la transacción del encargo confirma el edificio, no en el tick que lo valida: nada se anuncia antes de existir ([ADR-023](../decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md) §2).

### 8.16 `building.update`

- **Propósito:** cambio de un edificio conocido: que se completa o, desde E8, su vida en un asedio, con el estado que ya tenía. Sin `requestId`.

```ts
payload: z.object({
  id: EntityId, status: BuildingStatus,
  hp: z.number().int().min(0).optional(),
  targetUnitId: EntityId.nullable().optional(),   // desde E23: el objetivo del castillo, o null
})
```

```json
{ "v": 1, "type": "building.update", "seq": 140, "ts": 1788955225000, "payload": { "id": 501, "status": "COMPLETE" } }
```

Lo acompaña un `city.update { populationLimit }` con el bono de la casa (`RN-ECON-009`). Cada golpe de asedio emite uno con `hp` al chunk de la casa, y también el olvido del daño, con la vida entera (`RN-COMBAT-032`). Desde E23, un castillo emite uno con `targetUnitId` cada vez que cambia de objetivo, y con `targetUnitId: null` cuando deja de apuntar ([castle-age.md](castle-age.md) §6); `BuildingView` lleva el objetivo actual, si lo hay.

### 8.17 `forest.update`

- **Propósito:** cambió la madera de un tile de bosque: una carga lo vació un poco, o volvió a crecer ([economy-forest.md](economy-forest.md) §6). Al chunk del tile, sin `requestId`. Aditivo en v1 (`R-VER-3`).

```ts
payload: ForestView // { x, y, remaining, regrowsAtMs: EpochMs | null }
```

```json
{ "v": 1, "type": "forest.update", "seq": 141, "ts": 1788955226000, "payload": { "x": 279, "y": 7, "remaining": 90, "regrowsAtMs": 1789041626000 } }
```

Con `regrowsAtMs: null` y `remaining` igual a la capacidad (100), el tile vuelve a estar lleno y el cliente lo saca de su capa. El terreno no cambia nunca: la capa de madera es aparte ([ADR-025](../decisions/ADR-025-forest-wood-layer.md)).

### 8.18 `treaty.update`

- **Propósito:** cambió un tratado del jugador: una oferta nueva, una respuesta, un preaviso o su fin ([diplomacy.md](diplomacy.md) §6). Sólo a los dos firmantes, por `SendToPlayer`, cada uno con su vista; con `requestId` para quien dio la orden. Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({ treaty: TreatyView })
// TreatyView: { id, otherPlayerId, otherCityId: EntityId | null, otherCityName: string | null,
//               type: NON_AGGRESSION | ALLIANCE | TRADE,
//               status: PROPOSED | ACTIVE | EXPIRED | BROKEN | REJECTED | WITHDRAWN,
//               proposedByMe: boolean, breaksAtMs: EpochMs | null }
```

```json
{ "v": 1, "type": "treaty.update", "seq": 212, "ts": 1788955226000, "payload": { "treaty": { "id": 31, "otherPlayerId": "7c9e6679-7425-40de-944b-e07fc1f90ae7", "otherCityId": 12, "otherCityName": "Vecinópolis", "type": "ALLIANCE", "status": "ACTIVE", "proposedByMe": false, "breaksAtMs": 1788956126000 } } }
```

Un estado distinto de `PROPOSED` y `ACTIVE` dice que el tratado terminó, y el cliente lo saca de su lista. La lista completa viaja en `world.snapshot.treaties`, que la reemplaza ([ADR-027](../decisions/ADR-027-hot-treaties.md) §5). Desde [trade.md](trade.md), `type` puede ser también `TRADE`, que deja comerciar y no da paz.

### 8.19 `event_log.page`

- **Propósito:** una página del registro, en respuesta a `event_log.fetch` y sólo para la sesión que la pidió, con su `requestId` ([event-log.md](event-log.md) §6). Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({
  entries: z.array(EventLogEntry),
  seenUpToId: z.number().int().min(0),   // el cursor de lo visto al servirla
  nextBeforeId: EntityId.nullable(),     // el beforeId de la siguiente; null si no hay más
})
// EventLogEntry: { id, kind, firstAtMs, lastAtMs, count, otherPlayerId (null sólo en MARKET_EXPIRED, E26),
//                  otherCityId: EntityId | null, otherCityName: string | null,
//                  unitType?, buildingType? (E27, en HOUSE_LOST y HOUSE_DESTROYED), amount?, treatyType?,
//                  proposedByMe?, x?, y?, breaksAtMs? }
// kind: UNIT_LOST | ENEMY_KILLED | PILLAGED | PILLAGE_DONE | TREATY_OFFERED | TREATY_WITHDRAWN
//     | TREATY_ACCEPTED | TREATY_REJECTED | TREATY_OFFER_EXPIRED | TREATY_BREAK_ANNOUNCED | TREATY_ENDED
//     | … (los de E8 a E21) | UNIT_LOST_TO_CASTLE | CASTLE_KILL (E23, las muertes que causa un castillo)
//     | CLAN_WAR_DECLARED | CLAN_WAR_PEACE_OFFERED | CLAN_WAR_ENDED (E24, las guerras entre clanes)
//     | MARKET_SOLD | MARKET_EXPIRED (E26, al vendedor: la venta de lotes y la caducidad)
// desde E24, opcionales: breakReason ("WAR", en TREATY_BREAK_ANNOUNCED), startsAtMs, warResult
//   (WON | LOST | DRAWN), warReason (SURRENDER | PEACE | TIMEOUT | DISSOLVED), ourScore, theirScore
// desde E26, opcional: lots (los vendidos en MARKET_SOLD o devueltos en MARKET_EXPIRED), con lo que
//   salió y lo que entra en tradeGive y tradeGet
```

```json
{ "v": 1, "type": "event_log.page", "seq": 9, "ts": 1788955226000, "requestId": "3a1f0c2e-5b6d-4e7f-8a9b-0c1d2e3f4a5b", "payload": { "entries": [ { "id": 4120, "kind": "PILLAGED", "firstAtMs": 1788950000000, "lastAtMs": 1788950024000, "count": 17, "otherPlayerId": "7c9e6679-7425-40de-944b-e07fc1f90ae7", "otherCityId": 12, "otherCityName": "Vecinópolis", "amount": 85, "x": 451, "y": 179 } ], "seenUpToId": 3990, "nextBeforeId": null } }
```

Cada entrada agrupa los sucesos del mismo tipo con el mismo otro jugador, sin huecos de más de `EO_EVENT_LOG_GROUP_GAP_MINUTES`; `id` es el de su evento más reciente, y las de `id` mayor que `seenUpToId` son nuevas. La página se corta por eventos, así que un grupo en el borde sale en dos entradas, una en cada página ([ADR-028](../decisions/ADR-028-event-log-from-world-events.md) §5).

### 8.20 `building.destroyed`

- **Propósito:** un edificio derribado por un asedio ([combat-siege.md](combat-siege.md) `RN-COMBAT-033`). El cliente lo quita, como `entity.despawn` quita una unidad muerta. Al chunk de la casa, sin `requestId`. Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({ id: EntityId, cityId: EntityId })
```

```json
{ "v": 1, "type": "building.destroyed", "seq": 301, "ts": 1788955300000, "payload": { "id": 501, "cityId": 1204 } }
```

Va en un mensaje propio, no como un estado más de `BuildingStatus`: la casa deja de existir para el cliente, igual que una unidad muerta sale con `entity.despawn`. Si estaba completa, lo acompaña un `city.update { populationLimit }` con el límite rebajado.

### 8.21 `hill.update`

- **Propósito:** cambió la piedra de un tile de colina: una carga la gastó o volvió a crecer ([economy-stone.md](economy-stone.md) `RN-ECON-021`). Al chunk del tile, sin `requestId`. Aditivo en v1 (`R-VER-3`). Es el gemelo de `forest.update` (§8.17), con la misma forma.

```ts
payload: HillView  // { x, y, remaining, regrowsAtMs: EpochMs | null }
```

```json
{ "v": 1, "type": "hill.update", "seq": 412, "ts": 1788955400000, "payload": { "x": 312, "y": 140, "remaining": 90, "regrowsAtMs": 1789041800000 } }
```

Con `remaining` igual a la capacidad y `regrowsAtMs` nulo, el tile vuelve a estar lleno y sale de la capa del cliente. El snapshot trae los tiles de colina a medias del área en `hills`.

### 8.22 `trade.update`

- **Propósito:** cambió una oferta de comercio del jugador: una nueva, una respuesta, una retirada o su caducidad ([trade.md](trade.md) §6). Sólo a los dos jugadores, por `SendToPlayer`, cada uno con su vista; con `requestId` para quien dio la orden. Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({ offer: TradeOfferView })
// TradeOfferView: { id, otherPlayerId, otherCityId: EntityId | null, otherCityName: string | null,
//                   give: ResourceAmount[], get: ResourceAmount[],
//                   status: PROPOSED | ACCEPTED | REJECTED | WITHDRAWN | EXPIRED,
//                   proposedByMe: boolean, expiresAtMs: EpochMs }
```

```json
{ "v": 1, "type": "trade.update", "seq": 318, "ts": 1788955500000, "payload": { "offer": { "id": 17, "otherPlayerId": "7c9e6679-7425-40de-944b-e07fc1f90ae7", "otherCityId": 12, "otherCityName": "Vecinópolis", "give": [ { "resource": "STONE", "amount": 100 } ], "get": [ { "resource": "WOOD", "amount": 300 } ], "status": "PROPOSED", "proposedByMe": false, "expiresAtMs": 1789041900000 } } }
```

`give` es lo que saldría del almacén de quien recibe el mensaje y `get` lo que entraría, sea quien sea el que propuso. Un estado distinto de `PROPOSED` dice que la oferta se cerró, y el cliente la saca de su lista. Las pendientes viajan en `world.snapshot.tradeOffers`, que la reemplaza.

### 8.23 `event_log.notice`

- **Propósito:** un aviso en vivo: algo que les pasó a las unidades del jugador fuera de su vista, en el tick en que la simulación lo decidió ([live-notices.md](live-notices.md) §6). A todas las sesiones del jugador del suceso, por `SendToPlayer`, sin `requestId`. Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({
  kind: EventLogNoticeKind,   // UNIT_LOST | ENEMY_KILLED | PILLAGE_DONE | HOUSE_DESTROYED | … | UNIT_LOST_TO_CASTLE | CASTLE_KILL (E23) | CLAN_WAR_* (E24)
  atMs: EpochMs,              // el instante del suceso en la simulación
  otherPlayerId: Uuid,
  otherCityId: EntityId.nullable(),
  otherCityName: z.string().min(1).max(64).nullable(),
  unitType: UnitType.optional(),               // en las muertes
  buildingType: BuildingType.optional(),       // en el derribo: qué edificio cayó (E27)
  amount: z.number().int().min(0).optional(),  // en el saqueo: la madera de ese golpe
  x: WorldCoordinate.optional(),               // dónde ocurrió
  y: WorldCoordinate.optional(),
})
```

```json
{ "v": 1, "type": "event_log.notice", "seq": 520, "ts": 1788955600000, "payload": { "kind": "UNIT_LOST", "atMs": 1788955600000, "otherPlayerId": "7c9e6679-7425-40de-944b-e07fc1f90ae7", "otherCityId": 12, "otherCityName": "Vecinópolis", "unitType": "VILLAGER", "x": 312, "y": 140 } }
```

Desde E12 (`R-VER-2`), `kind` admite también `TERRITORY_CLAIMED`, `TERRITORY_LOST` y `TERRITORY_TAKEN`, y el payload lleva `territoryId` y `territoryName` en ellos ([territory-conquest.md](territory-conquest.md) §6). Desde E15, `CARAVAN_CAPTURED`, `CARAVAN_INTERCEPTED` y `CARAVAN_LOST`, con `cargo` (lo que llevaba la caravana) y `x`/`y` ([caravans.md](caravans.md) §6); la llegada (`CARAVAN_ARRIVED`) va sólo al registro. Desde E19, los tres de la conquista llevan `clanTag` cuando hay un clan de por medio: el del clan dueño en `TERRITORY_CLAIMED` y `TERRITORY_LOST`, y el del clan para el que se ganó en `TERRITORY_TAKEN` ([clan-territories.md](clan-territories.md) §6). La entrada del registro (§8.19) lleva el mismo campo. Desde E24, los tres de la guerra entre clanes llevan `clanTag` (el otro clan) y `startsAtMs` o, en el final, `warResult`, `warReason`, `ourScore` y `theirScore`, como su entrada ([clan-wars.md](clan-wars.md) §6). Desde E31, `CITY_ASSAULTED` (al asaltado, con `fallsAtMs` y `x`/`y` del centro de su ciudad), `CITY_LOST` (al vencido, con `x`/`y` del centro de su ciudad nueva) y `CITY_TAKEN` (al vencedor, con `x`/`y` de la arrasada), como sus entradas ([city-fall.md](city-fall.md) §6).

**No es una entrada del registro** (`RN-NOTICE-004`, [ADR-033](../decisions/ADR-033-live-notices-ephemeral.md)): no tiene `id` ni recuento, no mueve el cursor de lo visto y el cliente no lo mete en la lista, que sigue saliendo de `event_log.page` (§8.19). `kind` es un subconjunto de los tipos de entrada: lo que hoy no llega a quien mira otra parte del mapa. Lo que la víctima de un saqueo o de un asedio ya recibe (`pillagedAtMs`, `besiegedAtMs` en `city.update`) no se repite. Un golpe de saqueo es un aviso; el cliente los agrupa. El servidor lo manda en todos los tipos con `x`/`y`, también en `HOUSE_DESTROYED` (el tile de la casa). Efímero: no se guarda ni se reenvía al reconectar.

### 8.24 `caravan.update`

- **Propósito:** cambió una caravana del jugador: salió, la capturaron, llegó o se perdió ([caravans.md](caravans.md) §6). Sólo a sus implicados —el dueño de ahora, quien la mandó, el destinatario original y el dueño de su destino—, por `SendToPlayer`, sin `requestId`. Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({ caravan: CaravanView })
// CaravanView: { id, unitId, ownerPlayerId, senderPlayerId,
//                fromCityId, fromCityName: string | null, toCityId, toCityName: string | null,
//                originalToCityId, cargo: ResourceAmount[] (≥ 1),
//                status: IN_TRANSIT | DELIVERED | LOST, arrivesAtMs: EpochMs | null }
```

```json
{ "v": 1, "type": "caravan.update", "seq": 640, "ts": 1788955700000, "payload": { "caravan": { "id": 5, "unitId": 9001, "ownerPlayerId": "7c9e6679-7425-40de-944b-e07fc1f90ae7", "senderPlayerId": "7c9e6679-7425-40de-944b-e07fc1f90ae7", "fromCityId": 12, "fromCityName": "Vecinópolis", "toCityId": 3, "toCityName": "Testópolis", "originalToCityId": 3, "cargo": [ { "resource": "SILK", "amount": 30 } ], "status": "IN_TRANSIT", "arrivesAtMs": 1788955900000 } } }
```

La caravana es además una unidad `CARAVAN` del mapa, que viaja en `entity.spawn`, `entity.update` y `entity.despawn` a todo su chunk **sin la carga** (`RN-CARAVAN-009`). `toCityId` distinto de `originalToCityId` dice que la capturaron; una captura cambia el dueño de la unidad, y el chunk la recibe otra vez entera (`entity.despawn { REMOVED }` y `entity.spawn`), porque `entity.update` no lleva el dueño. Un estado distinto de `IN_TRANSIT` dice que la caravana terminó (y su unidad sale con `entity.despawn { REMOVED }`); el cliente la saca de su lista. Las que siguen en camino viajan en `world.snapshot.caravans`, que la reemplaza.

### 8.25 `message.new`

- **Propósito:** un mensaje entre dos jugadores recién guardado ([messages.md](messages.md) §6). A todas las sesiones de los dos jugadores de este proceso, por el Hub; la sesión que lo envió lo recibe con su `requestId`, que es su confirmación, y las demás sin él. Un reintento con el mismo `requestId` recibe el mensaje que ya existía, sólo en esa sesión. Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({ message: MessageView })
// MessageView: { id, fromPlayerId, toPlayerId, otherPlayerId,
//                otherCityId: EntityId | null, otherCityName: string | null,
//                body, sentAtMs }
```

«El otro» es siempre el jugador que no es el de la sesión, nombrado por su ciudad (`RN-MSG-010`).

```json
{ "v": 1, "type": "message.new", "seq": 710, "ts": 1788955800000, "requestId": "5b2c1d0e-3f4a-4b5c-8d6e-7f8091a2b3c4", "payload": { "message": { "id": 31, "fromPlayerId": "3f2504e0-4f89-41d3-9a0c-0305e82c3301", "toPlayerId": "7c9e6679-7425-40de-944b-e07fc1f90ae7", "otherPlayerId": "7c9e6679-7425-40de-944b-e07fc1f90ae7", "otherCityId": 12, "otherCityName": "Vecinópolis", "body": "¿60 de vino por 200 de piedra?", "sentAtMs": 1788955800000 } } }
```

### 8.26 `message.inbox`

- **Propósito:** la bandeja, en respuesta a `message.list` o a `message.block` y sólo para la sesión que la pidió, con su `requestId`. Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({ conversations: z.array(ConversationView), blocked: z.array(BlockedPlayerView) })
// ConversationView: { otherPlayerId, otherCityId, otherCityName, lastBody (≤ 80 caracteres),
//                     lastFromMe, lastAtMs, unread, blockedByMe }
// BlockedPlayerView: { playerId, cityId, cityName }
```

Las conversaciones con algún mensaje de los últimos `EO_MESSAGE_MAX_DAYS` días, de la más reciente a la más antigua, 200 como mucho; `unread` cuenta los del otro con id mayor que lo leído.

### 8.27 `message.page`

- **Propósito:** una página de una conversación, en respuesta a `message.fetch` y sólo para la sesión que la pidió, con su `requestId`. Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({
  otherPlayerId: Uuid, otherCityId: EntityId | null, otherCityName: string | null,
  messages: z.array(MessageView),          // de más antiguo a más reciente
  readUpToId: number,                      // lo leído por quien mira al servirla
  nextBeforeId: EntityId | null,           // el beforeId de la página anterior
  blockedByMe: boolean,
})
```

Hasta `EO_MESSAGE_PAGE_SIZE` mensajes (50) de los últimos `EO_MESSAGE_MAX_DAYS` días. `blockedByMe` dice si quien mira tiene bloqueado al otro; si el otro le bloqueó a él, sólo lo sabe al escribirle (Q5).

### 8.28 `clan.update`

- **Propósito:** el clan de un jugador y sus invitaciones recibidas ([clans.md](clans.md) §6). A todas sus sesiones cuando cambian, con el `requestId` a la que dio la orden, y a la sesión que conecta, justo después de su primer `world.snapshot` (no tras un `session.view`). Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({ clan: ClanView.nullable(), invitations: z.array(ClanInvitationView) })
// ClanView: { id, name, tag, leaderId, members: ClanMemberView[] (≥ 1),
//             sentInvitations: ClanSentInvitationView[] (vacía salvo para el líder y, desde E20, los oficiales),
//             territories: ClanTerritoryView[],           // desde E19
//             alliances: ClanAllianceView[],              // desde E21
//             wars: ClanWarView[], warRecord: ClanWarRecordView }  // desde E24
// ClanTerritoryView: { id, name, x, y }   // x, y: su tile central, para llevar la cámara
// ClanAllianceView: { id, clanId, name, tag, status: PROPOSED | ACTIVE, proposedByUs, breaksAtMs | null }
//   clanId, name y tag son los del otro clan; las ofertas (PROPOSED), sólo para el líder y los oficiales
// ClanWarView: { id, clanId, name, tag, declaredByUs, status: DECLARED | ACTIVE, startsAtMs, endsAtMs | null,
//                ourScore, theirScore, peaceOfferedByUs, peaceOfferedByThem }
//   clanId, name y tag son los del otro clan; las dos marcas de la paz, siempre false salvo al líder y los oficiales
// ClanWarRecordView: { won, lost, drawn }
// ClanMemberView: { playerId, cityId, cityName, faction, role: LEADER | OFFICER | MEMBER, joinedAtMs }  // OFFICER desde E20
// ClanSentInvitationView: { playerId, cityId, cityName, expiresAtMs }
// ClanInvitationView: { clanId, name, tag, expiresAtMs }
```

Los miembros, por antigüedad; los territorios, por `id`, y desde E19 un cambio en ellos vuelve a mandar `clan.update` a cada miembro. Las alianzas, por `id`; desde E21 cada cambio de una alianza manda `clan.update` a los miembros de los dos clanes. Las guerras, por `id`; desde E24 cada cambio de una guerra (declaración, comienzo, oferta, final) manda `clan.update` a los miembros de los dos clanes, y el marcador que cambia, como mucho uno cada `EO_CLAN_WAR_SCORE_PUSH_SECONDS`. `clan` es `null` sin clan; una invitación caducada deja de venir pero no se avisa: el cliente la oculta por `expiresAtMs`.

### 8.29 `clan.info`

- **Propósito:** la vista pública de un clan vivo, en respuesta a `clan.lookup` y sólo para la sesión que la pidió, con su `requestId` (`RN-CLAN-008`). Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({ clanId: EntityId, name: ClanName, tag: ClanTag, members: z.array(ClanMemberView),
                   territories: z.array(ClanTerritoryView),     // territories desde E19
                   alliances: z.array(ClanPublicAllianceView),   // desde E21: sólo las activas, por id de clan
                   wars: z.array(ClanPublicWarView), warRecord: ClanWarRecordView }) // desde E24
// ClanPublicAllianceView: { clanId, name, tag, breaksAtMs | null }
// ClanPublicWarView: { clanId, name, tag, declaredByUs, status, startsAtMs, endsAtMs | null, ourScore, theirScore }
//   el marcador, sumado de los eventos que puntúan (ADR-045 §4): puede ir un instante por detrás del de clan.update
```

### 8.30 `clan.chat.new`

- **Propósito:** un mensaje del canal de un clan recién guardado. A todas las sesiones de los miembros abiertos al confirmar el envío, de este proceso; la que lo envió, con su `requestId`. Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({ message: ClanMessageView })
// ClanMessageView: { id, clanId, fromPlayerId, fromCityId: EntityId | null,
//                    fromCityName: string | null, body, sentAtMs }
```

### 8.31 `clan.chat.page`

- **Propósito:** una página del canal del clan propio, en respuesta a `clan.chat.fetch` y sólo para la sesión que la pidió, con su `requestId`. Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({
  clanId: EntityId,
  messages: z.array(ClanMessageView),      // de más antiguo a más reciente
  readUpToId: number,                      // lo leído por quien mira al servirla
  nextBeforeId: EntityId | null,           // el beforeId de la página anterior
})
```

Hasta `EO_MESSAGE_PAGE_SIZE` mensajes de los últimos `EO_MESSAGE_MAX_DAYS` días, sólo los posteriores a la entrada de quien lee (`INV-SEC-012`).

### 8.32 `market.update`

- **Propósito:** cambió una oferta del mercado del jugador: publicada, lotes vendidos, retirada o caducada. La reciben las sesiones del vendedor y, con su `requestId`, quien dio la orden, también el comprador ([markets.md](markets.md) §6). Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({ offer: MarketOfferView })
// MarketOfferView: { id, playerId, cityId, cityName: string | null, civilization: CivilizationCode | null,
//                    cityX: number | null, cityY: number | null, give: ResourceAmount, want: ResourceAmount,
//                    lotsTotal, lotsLeft, lotsSold, status: OPEN | SOLD_OUT | WITHDRAWN | EXPIRED, expiresAtMs }
```

`give` y `want` son lo que da y pide **cada lote**. En una oferta retirada o caducada, `lotsLeft` son los lotes que volvieron al almacén. La ciudad lleva su posición, no la de su depósito ([ADR-047](../decisions/ADR-047-markets.md) §6).

### 8.33 `market.listing`

- **Propósito:** el tablón del mercado, en respuesta a `market.list` y sólo para la sesión que lo pidió, con su `requestId`: hasta 100 ofertas `OPEN` de **otros** jugadores, las más recientes primero. Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({ offers: z.array(MarketOfferView).max(100) })
```

Lo lee la conexión de la base, sin pasar por la simulación: puede ir unos milisegundos por detrás, y una compra de una oferta que ya no admite esos lotes se rechaza en el tick con su motivo.

### 8.34 `city.fallen`

- **Propósito:** una ciudad cayó ([city-fall.md](city-fall.md) `RN-CITY-026`). El cliente la quita, con sus edificios, como `building.destroyed` quita un edificio. Al chunk de la ciudad y, por `SendToPlayer`, a su dueño, sin `requestId`. Aditivo en v1 (`R-VER-3`).

```ts
payload: z.object({ cityId: EntityId, ownerPlayerId: Uuid, byPlayerId: Uuid, atMs: EpochMs,
  takenCityId: EntityId.optional() })
```

```json
{ "v": 1, "type": "city.fallen", "seq": 812, "ts": 1788956400000, "payload": { "cityId": 1204, "ownerPlayerId": "7c9e6679-7425-40de-944b-e07fc1f90ae7", "byPlayerId": "3f2504e0-4f89-41d3-9a0c-0305e82c3301", "atMs": 1788956400000 } }
```

La ciudad nueva de su dueño llega como cualquier ciudad que entra en la vista (`city.update` al incorporarse, como un alta, o el snapshot); al vencido, tras `city.fallen`, el servidor le manda un `world.snapshot` centrado en ella por el camino del handshake ([ADR-050](../decisions/ADR-050-city-fall.md) §5).

Desde E36 ([city-taken.md](city-taken.md), [ADR-052](../decisions/ADR-052-city-taken.md)), si el vencedor tenía hueco, `takenCityId` es su ciudad nueva en el mismo centro: llega antes de `city.fallen` como `city.update` de un alta, con sus edificios heredados en `building.spawn` (su `cityId` es ya el de la tomada, así que `city.fallen` no se los lleva), y el vencedor recibe un `world.snapshot` centrado en ella. Arrasada, la clave no viaja.

## 9. Códigos de error

El catálogo es de **24 códigos** y es cerrado. Vive en `errors.ts` (`ErrorCode`) y en `codes.go` (`AllErrorCodes`); un contract test en Go (`TestCatalogoDeErroresCoincideConElExportado`) compara ambos contra `error-codes.json` y rompe la CI si divergen.

El formato es siempre `{ code, message, details? }` dentro de `system.error`, o `{ unitId, code, message }` dentro de `unit.move.rejected`. La columna "análogo" es orientativa para logging y métricas: **el protocolo no usa códigos HTTP**.

| `code` | Análogo HTTP / WS | Cierra la conexión | Cuándo se emite |
|---|---|---|---|
| `UNAUTHORIZED` | 401 / WS `4401` | Sí (`4401`) | Reservado. Un fallo de autenticación en el handshake cierra con `4401` **sin** enviar el mensaje ([ADR-019](../decisions/ADR-019-handshake-failure-close-code.md)); ninguna ruta del WebSocket lo emite. Las rutas HTTP de `apps/web` sí responden `401 UNAUTHORIZED` |
| `FORBIDDEN` | 403 / WS `4403` | Solo si es a nivel de sesión | Reservado: sesión válida, operación no permitida para ese jugador |
| `INVALID_MESSAGE` | 400 / WS `4400` | Solo en el handshake | JSON malformado, `type` desconocido, payload que no decodifica, `requestId` ausente en un comando durable, propiedad desconocida (esquema estricto). Dentro de la sesión se emite como `system.error` y la conexión **continúa** |
| `UNSUPPORTED_VERSION` | 426 / WS `4400` | Solo en el handshake | `v` distinto de las versiones soportadas |
| `RATE_LIMITED` | 429 / WS `4429` | Sí (`4429`) | Token bucket agotado (20/s, burst 40). El `system.error` y el cierre son simultáneos |
| `MESSAGE_TOO_LARGE` | 413 / WS `1009` | Sí | Reservado. Hoy el exceso lo corta `SetReadLimit` y el cierre lleva el código estándar `1009` |
| `UNIT_NOT_FOUND` | 404 | No | `unitId` inexistente en `unit.move` (→ `unit.move.rejected`) o en `unit.cancel_move`, `unit.garrison` y `unit.ungarrison` (→ `system.error`) |
| `UNIT_NOT_OWNED` | 403 | No | La unidad existe pero no pertenece al jugador de la sesión |
| `UNIT_NOT_MOVABLE` | 409 | No | El estado actual de la unidad no admite la orden: moverse o guarnecerse estando `MOVING`/`HIDDEN`, cualquier orden mientras entra en una ciudad, o sacar una unidad que no está guarnecida |
| `UNIT_DEAD` | 409 | No | `unit.status == DEAD` |
| `UNIT_GARRISONED` | 409 | No | `unit.status == GARRISONED`; requiere salir de la guarnición primero |
| `INVALID_TARGET` | 400 | No | `unit.garrison` con una unidad que no toca la zona urbana de la ciudad; `unit.gather` sobre un tile que no es `FOREST`; `city.build` en un tile que no es el ancla de un hueco de la ciudad (E48; antes, fuera del 3×3 o en el centro) o en una con edificio. El caso "destino igual a la posición actual" de `unit.move` **no** lo usa: se acepta con `movementId: 0` (§7.4) |
| `TARGET_OUT_OF_BOUNDS` | 400 | No | Tile fuera de `[0, EO_WORLD_WIDTH) × [0, EO_WORLD_HEIGHT)`. **No** aplica a `session.view`, cuyo centro se recorta |
| `TARGET_NOT_WALKABLE` | 409 | No | Terreno `MOUNTAIN`/`WATER` o tile marcado en la capa de ocupación. El MVP **rechaza**, no busca tile cercano |
| `PATH_NOT_FOUND` | 409 | No | A\* agotó el frontier sin alcanzar el destino (destino encerrado) |
| `PATH_TOO_LONG` | 409 | No | Se excedió `EO_PATHFINDING_MAX_NODES` (50000) o `EO_PATHFINDING_MAX_DISTANCE` (256) |
| `CITY_NOT_FOUND` | 404 | No | `unit.garrison` con una ciudad inexistente; `city.build` o `city.train` sobre una ciudad inexistente o ajena (misma respuesta: no se revela su existencia) |
| `CITY_PROTECTED` | 409 | No | Reservado: operación bloqueada por `presence_state = PROTECTED` |
| `TREATY_REQUIRED` | 409 | No | `unit.garrison` en una ciudad ajena sin `treaty` `ACTIVE` con `allows_garrison`; lo decide la transacción (§7.6) |
| `POPULATION_LIMIT_REACHED` | 409 | No | `city.train` con `population + 1 > population_limit` |
| `INSUFFICIENT_RESOURCES` | 409 | No | El stock de la ciudad no cubre el coste de `city.build` o `city.train` (E1), de `city.advance` (E9), de una oferta de `trade.propose` (E10), de `city.craft` (E14) o de `city.research` (E25) |
| `CITY_BUSY` | 409 | No | `city.train` con una producción en curso (E1) o durante un avance de era (E9); `city.advance` con un entrenamiento, un avance o, desde E25, una investigación en curso; `city.craft` con una elaboración en curso (E14); `city.research` con otra investigación o un avance en curso (E25) |
| `INTERNAL_ERROR` | 500 / WS `4500` | Solo si es irrecuperable | Cola de comandos saturada, el game loop no responde en 2 s, tipo de unidad no catalogado, polilínea no construible. El `message` nunca expone detalles internos ni credenciales |
| `NOT_IMPLEMENTED` | 501 | No | `city.advance` desde la última era del catálogo, `CASTLE_AGE` desde E23 (`RN-ECON-024`) |

Los códigos marcados **Reservado** están definidos y estables en v1, pero ninguna ruta del servidor los emite todavía: sus comandos naturales (asedio, revocación de sesión, la primera acción hostil) están fuera de MVP. `CITY_PROTECTED` no lo emite la guarnición, que no es una acción hostil ([ADR-016](../decisions/ADR-016-foreign-territory-actions.md)).

## 10. Idempotencia

La idempotencia se apoya **hoy exclusivamente en Redis**: `IdempotencyStore` reserva la clave `idem:{playerId}:{requestId}` con `SETNX` y TTL de **300 s** antes de ejecutar el comando (INV-SEC-007).

| Regla | Detalle |
|---|---|
| I-1 | Los esquemas exigen `requestId` con formato UUID en los cincuenta y cuatro tipos. El servidor lo **hace cumplir** hoy en `unit.move`, `unit.cancel_move`, `unit.garrison`, `unit.ungarrison`, `unit.gather`, `city.build`, `city.train`, `city.advance`, `city.craft`, `city.research`, `unit.attack`, `unit.pillage`, `unit.demolish`, `unit.claim`, `unit.assault`, `unit.found_city`, `treaty.propose`, `treaty.respond`, `treaty.cancel`, `trade.propose`, `trade.respond`, `trade.cancel`, `market.post`, `market.buy`, `market.cancel`, `faction.join`, `clan.create`, `clan.invite`, `clan.respond`, `clan.leave` y `clan.expel`: `requestId` vacío → `system.error INVALID_MESSAGE` y el comando no se ejecuta. La validación del **formato** UUID en Go es `TBD (fuera de MVP)`: hoy la garantiza el esquema estricto del cliente. |
| I-2 | La deduplicación se aplica **sólo a los comandos durables** (39: los once `unit.*` —`unit.move`, `unit.cancel_move`, `unit.garrison`, `unit.ungarrison`, `unit.gather`, `unit.attack`, `unit.pillage`, `unit.demolish`, `unit.claim`, `unit.assault`, `unit.found_city`—, `city.build`, `city.train`, `city.craft`, `city.advance`, `city.research`, los tres `treaty.*`, los tres `trade.*`, `faction.join`, los trece `clan.*` de la simulación —`clan.create`, `clan.invite`, `clan.respond`, `clan.leave`, `clan.expel`, `clan.promote`, `clan.transfer`, los tres `clan.alliance.*` y los tres `clan.war.*`— y `market.post`, `market.buy` y `market.cancel`). `market.post` y `market.buy` guardan además su `requestId` en la fila de su efecto, con `UNIQUE (player_id, request_id)` en `market_offers` y `UNIQUE (buyer_player_id, request_id)` en `market_purchases`. `city.craft` guarda también su `requestId` en la fila de `city_crafts`. `city.build` y `city.train` guardan además su `requestId` en la fila de su efecto, con `UNIQUE`, para que el reintento de la cola de persistencia no debite dos veces ([ADR-014](../decisions/ADR-014-command-idempotency.md), [ADR-023](../decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md)). `session.hello`, `session.ping`, `session.view`, los dos `event_log.*` y `market.list` no reservan clave: los primeros no crean efectos durables, `event_log.fetch` y `market.list` sólo leen (la conexión, de la base) y `event_log.seen` es monótono. **Precisión (2026-11-19):** hasta el repaso de E26 esta lista se había quedado en E19: no nombraba `city.advance`, `city.research`, los `trade.*`, los `clan.*` de las alianzas y las guerras ni los comandos del mercado, aunque el servidor ya los deduplicaba. Los `message.*` tampoco: `message.send` guarda su `requestId` en la fila del mensaje, con `UNIQUE (sender_player_id, request_id)`, y el reintento recibe el mensaje original aunque Redis no responda o el ritmo esté agotado; su `requestId` se valida como UUID en Go (`INVALID_MESSAGE`); `message.list` y `message.fetch` sólo leen, `message.read` es monótono y `message.block` es idempotente ([ADR-038](../decisions/ADR-038-player-messages-session-subsystem.md) §4). `clan.chat.send` tampoco: guarda su `requestId` con `UNIQUE (sender_player_id, request_id)` como `message.send`; `clan.chat.fetch` y `clan.lookup` sólo leen y `clan.chat.read` es monótono. |
| I-3 | El alcance de la deduplicación es `(playerId, requestId)`. Dos jugadores distintos pueden usar el mismo `requestId` sin interferir. |
| I-4 | El marcador `"pending"` reserva la clave **antes** de ejecutar. Si dos copias del mismo comando llegan a la vez, sólo una gana el `SETNX`. |
| I-5 | Un `requestId` repetido dentro de la ventana **no re-ejecuta** el comando. Si el original ya tuvo respuesta directa —`unit.move.accepted`, `unit.move.rejected` o un `system.error` con ese `requestId`—, el duplicado **recibe esa misma respuesta** otra vez, con el mismo payload: es lo que necesita el cliente que reintenta tras perder la conexión justo cuando el servidor contestaba. La respuesta se guarda en la clave `idem:{playerId}:{requestId}` en sustitución del marcador `"pending"`, sin bloquear el game loop, y conserva el TTL de 300 s. Un duplicado que llega mientras el original sigue en curso, o de un comando que no tiene respuesta directa (un `unit.cancel_move` que sale bien sólo produce el `unit.movement.cancelled` del chunk), no recibe nada. |
| I-6 | Un `requestId` reutilizado con un **payload distinto** dentro de la ventana se descarta igual: es un bug del cliente, no una vía para reordenar intención. |
| I-7 | Pasados los 300 s, el mismo `requestId` se trata como comando nuevo. El cliente **debe** generar un UUID por intención, no reutilizarlos. |
| I-8 | Los reintentos tras reconexión son seguros: reenviar `unit.move` con el mismo `requestId` no crea un segundo movimiento. Es el mecanismo previsto para redes inestables. El duplicado recibe la respuesta original cuando la hubo (I-5); el estado del mundo lo da en cualquier caso el `world.snapshot` de la reconexión. |
| I-9 | **Si Redis no responde, el comando se ejecuta igualmente.** Se prefiere dejar jugar a bloquear al jugador por una caída de la caché. El fallo se registra con nivel `warn`. Es una decisión consciente: durante una indisponibilidad de Redis la garantía de I-5 queda suspendida y un reintento puede duplicar el efecto. |
| I-10 | Un comando que la cola del game loop no admite (saturación) **no se ejecutó**: se responde `system.error INTERNAL_ERROR` con su `requestId` y la reserva se libera, de modo que el reintento con el mismo `requestId` sí se ejecuta. Sin liberarla, el reintento se descartaría como duplicado de algo que nunca ocurrió. |

**No hay variante durable, por diseño** ([ADR-014](../decisions/ADR-014-command-idempotency.md)): la deduplicación es sólo Redis, y se pierde si Redis se vacía. La tabla `idempotency_keys`, que la preveía y nunca se escribió, se eliminó en `000004`. Un comando futuro con efectos durables no repetibles guardará su `requestId` en la fila de su efecto, con `UNIQUE`. Lo mismo vale para la tabla `sessions`: existe en el esquema, pero la sesión vive en RAM y en la clave `presence:player:{playerId}` de Redis.

## 11. Ordenamiento y entrega

- `seq` es **uint64 monótono estrictamente creciente por conexión**, empieza en `1`, sin huecos, y se reinicia en cada conexión. `session.welcome` es siempre `seq: 1` y el snapshot inicial `seq: 2`.
- WebSocket sobre TCP garantiza orden y entrega dentro de la conexión. Un hueco en `seq` indica un bug del servidor: el cliente lo loguea y **reconecta** para forzar un `world.snapshot` limpio.
- **Regla del cliente:** mantener `lastSeenSeq`; descartar todo mensaje con `seq <= lastSeenSeq`. Esto absorbe duplicados y hace inocuo cualquier reintento del writer.
- El orden dentro de un tick es determinista y sigue el orden de fases del loop: comandos (fases 1–2) → avance del movimiento (fase 3) → simulación, hoy no-op (fase 4) → temporizadores y presencia (fase 5) → encolado de persistencia (fase 8). No existe una fase separada de "emisión de deltas": cada hecho se emite dentro de la fase que lo produce. Concretamente, para una orden aceptada que reemplaza otra: `unit.movement.cancelled(REPLACED)` → `unit.move.accepted` → `unit.movement.started`.
- El cliente **no** debe reordenar por `ts`: dos mensajes del mismo tick pueden compartir `ts`. `seq` es el único criterio de orden.
- No hay ACK aplicativo del cliente hacia el servidor ni reenvío selectivo. La única recuperación ante desincronización es reconectar.
- **Contrapresión.** Si la cola de comandos del loop está llena, el comando se descarta y el cliente recibe `INTERNAL_ERROR`. Si la cola de salida de una sesión (256 mensajes) se llena, la sesión se cierra con `4500` y el cliente reconecta con un snapshot limpio: bloquear el envío propagaría la lentitud de un solo cliente al game loop entero.

## 12. Invariantes y persistencia

Este documento no define invariantes propios: materializa los de la familia `INV-SEC` del registro de [../invariants/security.md](../invariants/security.md), que es su única sede.

| Invariante | Cómo lo materializa este protocolo |
|---|---|
| [INV-SEC-001](../invariants/security.md#inv-sec-001) — el estado del cliente nunca muta el estado autoritativo | Los cincuenta y cuatro payloads cliente→servidor son **estrictos** (S-7) y ninguno tiene campo para posición, HP, ruta, ETA ni ownership (§7.4) |
| [INV-SEC-002](../invariants/security.md#inv-sec-002) — ninguna conexión ejecuta comandos antes de autenticarse | El lector de la sesión no arranca hasta que el handshake termina; `session.hello` es el único tipo pre-auth (§6, §7.1) |
| [INV-SEC-003](../invariants/security.md#inv-sec-003) — un ticket solo puede canjearse una vez | `SET ticket:jti:{jti} NX EX 120` en el handshake (§7.1) |
| [INV-SEC-004](../invariants/security.md#inv-sec-004) — todo comando valida ownership antes de ejecutarse | Validación 2 de `unit.move` y de `unit.cancel_move`, `unit.garrison` y `unit.ungarrison`, antes que cualquier lectura de estado (§7.4–§7.7) |
| [INV-SEC-005](../invariants/security.md#inv-sec-005) — los mensajes fuera de límite se rechazan sin procesarse | `SetReadLimit(EO_WS_MAX_MESSAGE_BYTES)` y token bucket, ambos antes de deserializar (§4, §4.2) |
| [INV-SEC-006](../invariants/security.md#inv-sec-006) — las credenciales de infraestructura no salen del servidor | Ningún payload servidor→cliente transporta configuración de infraestructura; `INTERNAL_ERROR` nunca expone detalles internos (§9) |
| [INV-SEC-007](../invariants/security.md#inv-sec-007) — un `requestId` repetido no produce un segundo efecto | Reserva `SETNX` de `idem:{playerId}:{requestId}` antes de despachar el comando (§10) |

**Persistencia asociada al protocolo.** Qué se escribe, cuándo, y qué es reconstruible:

| Dato | Sede | Cuándo se escribe | ¿Reconstruible? |
|---|---|---|---|
| Anti-replay del ticket | Redis `ticket:jti:{jti}`, TTL 120 s | En el handshake, antes de crear la sesión | No, y no hace falta: expira solo |
| Presencia del jugador | Redis `presence:player:{playerId}`, TTL 30 s | Al establecer la sesión y con cada `session.ping` | Sí: la verdad de presencia la lleva el game loop en RAM |
| Deduplicación de comandos | Redis `idem:{playerId}:{requestId}`, TTL 300 s | Antes de despachar `unit.move`, `unit.cancel_move`, `unit.garrison` o `unit.ungarrison` | No; su pérdida sólo reabre la ventana de duplicado |
| Movimiento aceptado | PostgreSQL `unit_movements` (`path` en `jsonb`, `start_time_ms`, `arrival_time_ms` en `bigint`) | Encolado en la fase 2, escrito por los workers fuera del tick | Sí, desde la polilínea, en `simulation.Hydrate` |
| Posición consolidada | PostgreSQL `units.(x, y)` | Volcado periódico de sucios (`EO_PERSISTENCE_FLUSH_INTERVAL_TICKS` = 50) | Sí, desde el movimiento vigente o su último waypoint |
| Sesión | Tabla `sessions` **sin uso todavía**; la sesión vive en RAM y en Redis | — | Sí: una sesión perdida se rehace reconectando |

## 13. Fuente de verdad del schema

```
packages/protocol/
├── src/v1/
│   ├── common.ts            # Tile, Waypoint, TimedPath, UnitView, CityView, TerritoryView, ChunkRef, ChunkTerrain
│   ├── errors.ts            # ErrorCode como z.enum, exactamente los 24 códigos, y WS_CLOSE
│   ├── client.ts            # los 54 mensajes cliente→servidor, TODOS .strict()
│   ├── server.ts            # los 34 mensajes servidor→cliente, ninguno .strict()
│   ├── civilizations.ts     # catálogo de presentación de las civilizaciones (ADR-035 §7)
│   └── index.ts             # export público de @empires-online/protocol
├── src/scripts/export-schema.ts
└── schema/v1/               # JSON Schema GENERADO — artefacto de build, nunca editado a mano
    ├── client-message.schema.json
    ├── server-message.schema.json
    ├── error-codes.json     # { version: 1, codes: [...] }
    └── civilizations.json   # { version: 1, civilizations: [...] }; un test de integración lo ata a la tabla
```

Cadena de propagación:

```
Zod (TS)  --pnpm run protocol:build-->  JSON Schema  --go:embed-->  internal/protocol (contract tests)
   |                                          |
   v                                          v
apps/web (tipos + validación Zod)          validación manual en Go (runtime, por rendimiento)
```

`export-schema.ts` escribe en **dos** destinos y ambos se versionan en git: `packages/protocol/schema/v1/` y `services/game-server/internal/protocol/schema/v1/`. El espejo existe porque `go:embed` no puede salir del módulo Go.

| Regla | Detalle |
|---|---|
| SC-1 | Los esquemas Zod de `packages/protocol/src/v1/` son la única fuente de verdad. Ningún tipo del protocolo se declara a mano en el cliente: se importan de `@empires-online/protocol`. |
| SC-2 | `pnpm run protocol:build` regenera ambos destinos; `pnpm run protocol:check` (`export-schema.ts --check`) falla si hay deriva. CI lo ejecuta: un schema desactualizado en el repo es un check rojo. |
| SC-3 | El Game Server embebe los JSON Schema con `go:embed` en `internal/protocol` (`schema.go`) y los usa **solo en tests**: los contract tests de `internal/protocol`, y los e2e de `internal/websocket`, que validan contra `server-message.schema.json` cada mensaje que el servidor real emite (`schema_e2e_test.go`). La validación en runtime está escrita a mano en Go por rendimiento; los tests garantizan que ambas coinciden. |
| SC-4 | `error-codes.json` declara su `version`; `ExportedErrorCodes()` rechaza un artefacto cuya versión no sea la que habla el servidor, antes incluso de comparar el catálogo. |
| SC-5 | Guardar los ejemplos JSON de este documento como *golden files* validados en CI es `TBD (fuera de MVP)`: hoy no existe `services/game-server/testdata/`. La cobertura equivalente la dan los contract tests de `internal/protocol` y los tests de `packages/protocol`. |
| SC-6 | `v2` no modifica `src/v1/`: crea `src/v2/` y `schema/v2/`. Los dos árboles coexisten mientras haya clientes v1 en producción. |

## 14. Tests esperados del protocolo

Los marcados **EN VERDE** ya existen y pasan. Los demás están diseñados y pendientes. Los de nivel `e2e` levantan el servidor WebSocket real sobre `httptest` con el game loop conducido a mano (`internal/websocket`); no necesitan PostgreSQL ni Redis.

| Nivel | Test | Criterio de aceptación | Estado |
|---|---|---|---|
| contract | El catálogo de 24 códigos de Go coincide con el exportado por `packages/protocol` | `ElementsMatch` exacto | **EN VERDE** (`TestCatalogoDeErroresCoincideConElExportado`) |
| contract | Los 54 tipos de `ClientMessageTypes` y los 34 servidor→cliente declarados en Go aparecen en los JSON Schema embebidos (`TestTiposDeMensajePresentesEnElEsquema`) | Los 88 presentes | **EN VERDE** |
| contract | El envelope saliente serializa `v`, `type`, `seq`, `ts`, `requestId`, `payload` | Campos exactos | **EN VERDE** |
| contract | `requestId` se **omite** cuando no aplica | La cadena `requestId` no aparece en el JSON | **EN VERDE** |
| contract | `entity.update` es un delta: los campos sin cambios no viajan | Sólo `id` y lo modificado | **EN VERDE** |
| contract | `unit.movement.started` lleva la polilínea completa y sobrevive al round-trip | `path` íntegro, `tMs` preservados | **EN VERDE** |
| contract | `unit.move` no admite que el cliente aporte una ruta | `DecodeStrict` la rechaza | **EN VERDE** (`TestElComandoDeMovimientoNoAdmiteRuta`) |
| contract | El decodificador Go es tan estricto como el JSON Schema (S-7) | El esquema declara `additionalProperties: false` en todo objeto cliente→servidor, y una propiedad de más en el envelope, el payload o un objeto anidado se rechaza en los quince mensajes | **EN VERDE** (`TestElDecodificadorEsTanEstrictoComoElEsquema`) |
| contract | Sólo `session.hello` es pre-auth; el catálogo de comandos es cerrado (10) | Los otros nueve rechazados como pre-auth | **EN VERDE** |
| contract | Los comandos de guarnición y `garrisonCityId` coinciden con el esquema | Campos exactos y obligatorios; `UnitView` siempre lo lleva; `entity.update` distingue ausente, `null` e id | **EN VERDE** (`TestLosComandosDeGuarnicionSonLosDelEsquema`, `TestUnitViewLlevaLaCiudadAnfitrionaSiempre`, `TestEntityUpdateDistingueEntradaSalidaYSinCambio`) |
| contract | Los comandos de economía, `building.*`, `stocks`, `production`, `WORKING` y `carrying` coinciden con el esquema | Campos exactos y obligatorios; tipos de edificio y de entrenamiento del catálogo del dominio; los dos códigos nuevos en los dos catálogos | **EN VERDE** (`economy_contract_test.go`: `TestLosComandosDeEconomiaSonLosDelEsquema`, `TestLosMensajesDeEdificioSonLosDelEsquema`, `TestLaCiudadLlevaSuStockYSuProduccion`, `TestElEstadoWorkingYLaCargaEstanEnElEsquema`, `TestLosCodigosDeLaEconomiaEstanEnElCatalogo`) |
| contract | Los seis códigos de cierre están en el rango privado 4000–4999 | Verificado | **EN VERDE** |
| unit (TS) | Envelope cliente→servidor: tipo desconocido, versión no soportada, `requestId` no UUID, coordenadas no enteras, campo extra rechazado | Cada caso con su fallo esperado | **EN VERDE** |
| unit (TS) | `system.error` acepta cada uno de los 24 códigos y rechaza uno fuera del catálogo | Verificado | **EN VERDE** |
| unit (TS) | El JSON Schema exportado no ha derivado de los esquemas Zod | Mismo resultado que `--check` de CI | **EN VERDE** |
| unit (TS) | Los límites de transporte coinciden con los valores por defecto `EO_WS_*` | 16384 / 20 / 40 | **EN VERDE** |
| unit | Rechazo de `unit.move` / `unit.cancel_move` sin `requestId` | `INVALID_MESSAGE`, sin ejecución | Pendiente |
| unit | Tabla completa de las validaciones de `unit.move`, una por código | El `code` exacto esperado, y **sin** mutación de estado | **EN VERDE** (6 rechazos en `internal/game/simulation`) |
| unit | `seq` estrictamente creciente sin huecos en 10 000 mensajes | Monotonía verificada | Pendiente |
| e2e | Handshake sin `session.hello` dentro del plazo | Cierre `4408` | **EN VERDE** (`TestSinHandshakeEnPlazoSeCierraCon4408`) |
| e2e | Ticket con `jti` reutilizado | Cierre `4401`, sin sesión | **EN VERDE** (`TestTicketNoSePuedeReutilizarEnOtraConexion`) |
| e2e | Ticket ilegible, o un comando como primer mensaje | La **primera** lectura es el cierre `4401`: ningún mensaje antes ([ADR-019](../decisions/ADR-019-handshake-failure-close-code.md)) | **EN VERDE** (`TestTicketInvalidoCierraLaConexion`, `TestNoSeAceptanComandosSinAutenticar`) |
| e2e | Primer mensaje con JSON malformado, sin `ticket` o con `v: 2` | La primera lectura es el cierre `4400` | **EN VERDE** (`TestUnHandshakeIlegibleCierraCon4400SinMensaje`) |
| unit | Ticket expirado (TTL 60 s) | La verificación lo rechaza; el cierre `4401` es el mismo camino que el de un ticket inválido | **EN VERDE** (`TestTicketCaducado` en `internal/auth`, `TestTicketInvalidoCierraLaConexion`) |
| e2e | 60 mensajes en ráfaga | `system.error RATE_LIMITED` y, después, cierre `4429` | **EN VERDE** (`TestUnaRafagaPorEncimaDelBurstCierraCon4429`) |
| e2e | Un frame por encima de `EO_WS_MAX_MESSAGE_BYTES`, antes y después del handshake | Cierre `1009` sin leer el frame | **EN VERDE** (`TestUnMensajeDemasiadoGrandeCierraCon1009`) |
| e2e | `unit.move` duplicado con el mismo `requestId`, en la misma sesión y tras reconectar | Un solo movimiento; el duplicado recibe la respuesta original cuando la hubo (I-5) | **EN VERDE** (`TestComandoDuplicadoSeIgnora`, `TestUnDuplicadoTrasReconectarRecibeLaRespuestaOriginal`) |
| e2e | Guarnecer y salir con dos jugadores conectados | El dueño recibe la respuesta con su `requestId`; el tercero, `entity.despawn GARRISONED` y luego `entity.spawn`; un duplicado reproduce la respuesta; ningún snapshot ajeno trae la unidad guarnecida | **EN VERDE** (`TestLaGuarnicionPorLaRedSoloLaVeSuDueno`) |
| e2e | `unit.garrison` en una ciudad ajena sin tratado, y sobre una unidad ajena | `TREATY_REQUIRED` y `UNIT_NOT_OWNED` con el `requestId` | **EN VERDE** (`TestGuarnecerEnUnaCiudadAjenaSinTratadoLlegaComoTreatyRequired`) |
| e2e | Los tres flujos de la economía | `unit.gather` → `unit.movement.started` → `entity.update { WORKING }` → `city.update { stocks }`; `city.build` → `building.spawn` → `building.update { COMPLETE }` + `city.update { populationLimit }`; `city.train` → `entity.spawn`; rechazos `INVALID_TARGET`, `INSUFFICIENT_RESOURCES` y `CITY_BUSY` con su `requestId` | **EN VERDE** (`TestRecolectarPorLaRedLlegaAlStockDeLaCiudad`, `TestConstruirUnaCasaPorLaRed`, `TestEntrenarUnAldeanoPorLaRed`) |
| e2e | La unidad de civilización (E22) | `city.train` de la propia en la Edad de Piedra y de la ajena → `INVALID_TARGET` con su `requestId`; la propia en Bronce → `city.update { production, stocks }` con los tres recursos debitados | **EN VERDE** (`TestEntrenarUnLegionarioPorLaRed`) |
| contract | `UnitType` y `TrainableUnitType` son el catálogo de unidades de Go, y `units.json` coincide con él campo a campo (E22) | Mismo orden, mismos tipos entrenables, mismas estadísticas | **EN VERDE** (`TestLosTiposDeUnidadDelEsquemaSonLosDelCatalogo`, `TestElCatalogoDeUnidadesEsElDePresentacion`, `TestCadaCivilizacionDePresentacionTieneSuUnidad`) |
| e2e | El combate | `unit.attack` → `unit.movement.started` → `entity.update { ATTACKING }` → `entity.update { hp }` → `entity.despawn { DEAD }`; un objetivo propio llega como `INVALID_TARGET` con su `requestId` | **EN VERDE** (`TestAtacarPorLaRedMataAlObjetivo`) |
| e2e | La Edad de los Castillos (E23) | `city.build CASTLE` en Hierro → `INVALID_TARGET`; `city.advance` desde Hierro → `city.update { advance: CASTLE_AGE }` con los bienes ajenos debitados → `city.update { era, populationLimit: 150 }`; otra vez, `NOT_IMPLEMENTED`; `city.build CASTLE` → `building.spawn`; un castillo que dispara a un sitiador: `building.update { targetUnitId }`, `entity.update { hp }`, `event_log.notice` `UNIT_LOST_TO_CASTLE` y `CASTLE_KILL`, y `targetUnitId: null` | **EN VERDE** (`TestLaEdadDeLosCastillosPorLaRed`, `TestElCastilloDisparaPorLaRed`) |
| contract | `CASTLE` en `BuildingType` y `targetUnitId` opcional y anulable (E23) | El enum es el catálogo de edificios de Go; la vista lo omite sin objetivo y `building.update` lo manda `null` al dejar de apuntar | **EN VERDE** (`TestElTipoDeEdificioIncluyeElCastillo`, `TestElObjetivoDelCastilloEsOpcionalYAnulable`) |
| e2e | El asedio | `unit.demolish` sobre una casa propia → `INVALID_TARGET`; sobre la ajena, `unit.movement.started` → `building.update { hp }` al chunk y `city.update { besiegedAtMs }` sólo al dueño → `building.destroyed` → `city.update { populationLimit }`; el snapshot trae `hp` y `maxHp` | **EN VERDE** (`TestDerribarPorLaRedQuitaLaCasaYAvisaAlDueno`) |
| e2e | `unit.move` con la cola del loop llena | `system.error INTERNAL_ERROR` con su `requestId`, y el reintento con el mismo `requestId` se ejecuta (I-10) | **EN VERDE** (`TestConLaColaLlenaElComandoRespondeYSePuedeReintentar`) |
| e2e | Redis caído durante un `unit.move` | El comando se ejecuta igualmente y se registra `warn` | Pendiente |
| e2e | `session.view` que desplaza el área 2 chunks | Nuevo `world.snapshot` con el `requestId` del comando y terreno **sólo** de los chunks nuevos | **EN VERDE** (`TestSessionViewRecentraConUnSnapshotDelAreaNueva`) |
| e2e | Una unidad cruza de chunk con tres sesiones de áreas distintas, colocadas con `session.view` | Quien sólo observa el chunk nuevo recibe `entity.spawn` con `movement` y después los `entity.update`; quien sólo observa el viejo, `entity.despawn OUT_OF_INTEREST` y nada más; quien observa los dos, sólo `entity.update`. Ida y vuelta | **EN VERDE** (`TestUnaUnidadQueCruzaDeChunkApareceYDesapareceEnElAreaDeOtraSesion`) |
| contract (e2e) | Todo mensaje servidor→cliente que emite el servidor real valida contra `server-message.schema.json`, y los 34 tipos aparecen al menos una vez | Un mensaje fuera de contrato, o un tipo que ningún e2e emite, falla el paquete | **EN VERDE** (`schema_e2e_test.go`, `contract_e2e_test.go`) |
| simulation | `unit.move` con `FakeClock` sobre el trayecto canónico | `path` exacto `[0, 600, 1449, 2409, 2769]`, `arrivalTimeMs` exacto | **EN VERDE** |
| simulation | Reconstrucción de la posición desde la polilínea (`PositionAt`) | Coincide con la posición autoritativa del servidor | **EN VERDE** |
| simulation | Segunda orden sobre una unidad en movimiento | `unit.movement.cancelled(REPLACED)` antes de `unit.move.accepted` y `unit.movement.started` | **EN VERDE** |
| simulation | `unit.move` cuyo destino es la posición actual | `unit.move.accepted` con `movementId: 0`, sin movimiento creado | **EN VERDE** |
| recovery | Restart con movimiento `ACTIVE` y `arrival_time_ms` futuro | El movimiento se reanuda con la misma polilínea | **EN VERDE** (3 tests de recuperación) |
| recovery | Restart con `arrival_time_ms <= now` | Snap al tile final y movimiento `COMPLETED` | **EN VERDE** |
| recovery | Restart con polilínea inválida | Movimiento `FAILED`, unidad donde estaba | **EN VERDE** |

## 15. Documentos relacionados

- [../architecture/overview.md](../architecture/overview.md) — capas de estado, presencia y protección.
- [../architecture/game-loop.md](../architecture/game-loop.md) — orden de fases del tick y momento exacto de emisión de cada delta.
- [../architecture/networking.md](../architecture/networking.md) — interest management, tamaños y contrapresión.
- [../architecture/persistence.md](../architecture/persistence.md) — cola de persistencia y por qué el tick no hace I/O.
- [./movement.md](./movement.md) — A\*, coste por terreno, polilínea temporizada y persistencia en `unit_movements`.
- [./presence.md](./presence.md) — autómata de presencia y protección de ciudad.
- [../decisions/ADR-006-websocket-protocol.md](../decisions/ADR-006-websocket-protocol.md) — por qué JSON versionado sobre WebSocket.
- [../decisions/ADR-009-shared-protocol-package.md](../decisions/ADR-009-shared-protocol-package.md) — Zod como fuente única y su exportación a JSON Schema.
- [../decisions/ADR-010-authentication-game-ticket.md](../decisions/ADR-010-authentication-game-ticket.md) — emisión y consumo del game ticket.
- [../decisions/ADR-011-movement-timed-polyline.md](../decisions/ADR-011-movement-timed-polyline.md) — por qué la polilínea completa viaja en un mensaje.
- [../invariants/security.md](../invariants/security.md) — registro de `INV-SEC-001..007`.
