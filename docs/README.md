# Documentación de Empires Online

Índice maestro y punto de entrada único a la documentación técnica del MMORTS persistente **Empires Online**.

Este árbol `docs/` es el contrato escrito del proyecto. **Ya existe código**: el game server Go de
`services/game-server`, el paquete de protocolo `packages/protocol` y el cliente `apps/web` están
escritos y con sus tests unitarios en verde. La documentación describe por tanto dos cosas a la vez,
y la sección [5. Estado actual del proyecto](#5-estado-actual-del-proyecto) dice exactamente cuál es
cuál: lo ya implementado y verificado, y el **diseño objetivo** todavía no ejecutado. Cuando un
documento describa algo que aún no está construido, lo hace en presente de especificación ("el servidor
valida…"), y marca explícitamente como `Fuera de MVP` aquello que no entra en el primer vertical slice.

La fuente única de verdad de nombres (tablas, tipos de mensaje, códigos de error, variables de entorno,
constantes y valores por defecto) es el **canon técnico**. Si un documento contradice al canon, el canon
gana y el documento se corrige.

---

## 1. Árbol de documentación

```
docs/
├── README.md                  <- este archivo
├── product/                   Qué construimos y para quién
├── architecture/              Cómo está partido el sistema y por qué
├── specs/                     Contratos funcionales por sistema
├── invariants/                Verdades que nunca pueden romperse
├── database/                  Esquema, migraciones, índices, persistencia
├── operations/                Cómo se despliega, configura y opera
├── testing/                   Cómo se verifica todo lo anterior
├── decisions/                 ADRs: decisiones con fecha y consecuencias
└── roadmap/                   Orden de construcción y backlog
```

---

## 2. Índice por carpeta

### 2.1 `product/` — Producto

Define el juego antes que la máquina. Nadie debería escribir una spec sin haber leído esta carpeta.

| Documento | Contenido |
|---|---|
| [product/vision.md](product/vision.md) | Qué es Empires Online, para quién, qué experiencia entrega y qué explícitamente **no** es. |
| [product/game-pillars.md](product/game-pillars.md) | Los pilares de diseño y el sistema técnico concreto que sostiene cada uno. |
| [product/glossary.md](product/glossary.md) | Glosario canónico: todo término del dominio con definición precisa y enlace a su spec. |
| [product/mvp-scope.md](product/mvp-scope.md) | Scope exacto del primer vertical slice: tabla IN/OUT, flujo end-to-end y criterios de aceptación. |

### 2.2 `architecture/` — Arquitectura

Cómo se descompone el sistema, qué responsabilidad tiene cada pieza y dónde vive el estado.

| Documento | Contenido |
|---|---|
| [architecture/overview.md](architecture/overview.md) | Vista global: componentes, flujos principales y capas de estado (PostgreSQL / Redis / RAM). |
| [architecture/system-context.md](architecture/system-context.md) | Contexto C4 nivel 1: actores externos, sistemas vecinos y fronteras de confianza. |
| [architecture/frontend.md](architecture/frontend.md) | Cliente Next.js 15 + React 19 + PixiJS 8: render isométrico, interpolación visual, estado de UI. |
| [architecture/game-server.md](architecture/game-server.md) | Servicio Go autoritativo: paquetes internos, concurrencia, ciclo de vida del proceso. |
| [architecture/persistence.md](architecture/persistence.md) | Cómo se reparte el estado entre durable, caliente y reconstruible; workers de persistencia. |
| [architecture/networking.md](architecture/networking.md) | Capa WebSocket: sesiones, envelopes, secuencia, rate limiting, interest management por chunk. |
| [architecture/game-loop.md](architecture/game-loop.md) | Tick determinista a 10 Hz y su orden fijo de fases. |
| [architecture/pathfinding.md](architecture/pathfinding.md) | A\* sobre grid de 8 direcciones, heurística octile, límites y desempate determinista. |
| [architecture/scalability.md](architecture/scalability.md) | Límites conocidos del diseño de un solo proceso y las vías de crecimiento previstas. |

### 2.3 `specs/` — Especificaciones funcionales

Cada spec sigue la misma plantilla: Objetivo · Scope y no-scope · Actores · Inputs · Outputs ·
Reglas de negocio · Estados y transiciones · Errores · Invariantes · Persistencia · Eventos ·
Contratos de red · Tests esperados.

| Documento | Contenido |
|---|---|
| [specs/README.md](specs/README.md) | Plantilla obligatoria de spec y estado de cada especificación. |
| [specs/player.md](specs/player.md) | Alta de jugador, identidad, `Civilization` y `Global Faction` como ejes ortogonales. |
| [specs/city.md](specs/city.md) | Ciudad inicial, población, `population_limit` derivado de la era. |
| [specs/presence.md](specs/presence.md) | Máquina `ONLINE → OFFLINE_PENDING → PROTECTED` y protección offline. |
| [specs/unit.md](specs/unit.md) | Unidades, `units.status` y el tipo `VILLAGER` del MVP. |
| [specs/movement.md](specs/movement.md) | `unit.move`, polilínea temporizada, cancelación y recuperación tras crash. |
| [specs/safe-zones.md](specs/safe-zones.md) | `DENSE_FOREST` y `CAVERN`: seguridad calculada y validada por el servidor. |
| [specs/garrison.md](specs/garrison.md) | Guarnición de unidades en ciudad ajena condicionada a tratado `ACTIVE`. |
| [specs/territory.md](specs/territory.md) | Territorios rectangulares y control de territorio como tabla separada. |
| [specs/websocket-protocol.md](specs/websocket-protocol.md) | Protocolo v1 completo: envelopes, mensajes, errores, idempotencia y códigos de cierre. |

### 2.4 `invariants/` — Invariantes

Propiedades que el sistema garantiza en todo momento. Tienen ID estable y test asociado.
Una violación de invariante es un bug de severidad máxima, no una discusión de diseño.

| Documento | Contenido |
|---|---|
| [invariants/README.md](invariants/README.md) | Qué es un invariante aquí, cómo se numera y cómo se verifica. |
| [invariants/world.md](invariants/world.md) | `INV-WORLD-*`: límites del grid, chunks, determinismo del mapa. |
| [invariants/player.md](invariants/player.md) | `INV-PLAYER-*`: identidad, unicidad, civilización y facción. |
| [invariants/city.md](invariants/city.md) | `INV-CITY-*`: población, límite poblacional, estados de presencia. |
| [invariants/units.md](invariants/units.md) | `INV-UNIT-*`: ownership, estados válidos y transiciones legales. |
| [invariants/movement.md](invariants/movement.md) | `INV-MOVE-*`: como máximo un movimiento `ACTIVE` por unidad, monotonía de la polilínea. |
| [invariants/persistence.md](invariants/persistence.md) | `INV-PERSIST-*`: qué es durable, qué es reconstruible y qué nunca se pierde. |
| [invariants/security.md](invariants/security.md) | `INV-SEC-*`: autoridad del servidor, idempotencia, no confianza en el cliente. |
| [invariants/territory.md](invariants/territory.md) | `INV-TERR-*` e `INV-SAFE-*`: geometría de territorios, control de territorio y ocultamiento en zonas seguras. |
| [invariants/diplomacy.md](invariants/diplomacy.md) | `INV-GARR-*`: guarnición de unidades, autorización por tratado y visibilidad de la unidad guarnecida. |

### 2.5 `database/` — Base de datos

| Documento | Contenido |
|---|---|
| [database/schema.md](database/schema.md) | Tablas canónicas, columnas, tipos, `CHECK`s y relaciones. |
| [database/migrations.md](database/migrations.md) | Convención `NNNNNN_nombre.up.sql` / `.down.sql` (seis dígitos) y control vía `schema_migrations`. |
| [database/indexing.md](database/indexing.md) | Índices por patrón de acceso real (consultas por chunk, por owner, por estado). |
| [database/persistence-strategy.md](database/persistence-strategy.md) | Write-through inmediato, dirty-flag + flush y estado reconstruible. |

### 2.6 `operations/` — Operación

| Documento | Contenido |
|---|---|
| [operations/deployment.md](operations/deployment.md) | Artefactos, imágenes, orden de arranque y comprobaciones de salud. |
| [operations/local-development.md](operations/local-development.md) | Puesta en marcha en Windows 10 con pnpm scripts, con o sin Docker; siembra de desarrollo (sin Makefile). |
| [operations/configuration.md](operations/configuration.md) | Todas las variables `EO_*`, su valor por defecto y su efecto. |
| [operations/backups.md](operations/backups.md) | Copias de PostgreSQL, política de retención y prueba de restauración. |
| [operations/monitoring.md](operations/monitoring.md) | Métricas Prometheus `eo_*`, logging estructurado y endpoints `/health` y `/ready`. |
| [operations/disaster-recovery.md](operations/disaster-recovery.md) | Reinicio del mundo tras caída: recuperación de movimientos y consistencia. |

### 2.7 `testing/` — Verificación

| Documento | Contenido |
|---|---|
| [testing/strategy.md](testing/strategy.md) | Pirámide de tests, gates de CI y criterio de "listo para merge". |
| [testing/unit-tests.md](testing/unit-tests.md) | Dominio puro con `Clock` y `RandomSource` falsos. |
| [testing/integration-tests.md](testing/integration-tests.md) | PostgreSQL y Redis reales, activados con `EO_INTEGRATION=1` y sólo contra una base `*_test`. |
| [testing/contract-tests.md](testing/contract-tests.md) | Validación de mensajes contra el JSON Schema exportado por `@empires-online/protocol`. |
| [testing/simulation-tests.md](testing/simulation-tests.md) | Loop determinista con `FakeClock`: avanzar N segundos y asertar estado exacto. |
| [testing/load-tests.md](testing/load-tests.md) | Carga con k6. **Diferido**: no bloquea el MVP. |

### 2.8 `decisions/` — Registro de decisiones (ADR)

Un ADR es inmutable: no se edita, se supersede. Los títulos autorizados viven en el índice de la carpeta;
si esta tabla y ese índice difieren, manda [decisions/README.md](decisions/README.md). Son cincuenta y seis, del 001
al 056, y el nombre de fichero es siempre `ADR-NNN-slug-en-ingles.md`. No hay ADR para el monorepo pnpm,
para el determinismo con `Clock`/`RandomSource`, para el *interest management* por chunk ni para la
elección de A\*: son decisiones del canon y de `architecture/`, no del registro.

| Documento | Contenido |
|---|---|
| [decisions/README.md](decisions/README.md) | Índice, formato y estado (`Propuesto` / `Aceptado` / `Sustituido por ADR-NNN` / `Rechazado`) de cada ADR. |
| [decisions/ADR-001-game-server-language.md](decisions/ADR-001-game-server-language.md) | Go 1.23 como lenguaje del game server autoritativo, y el coste de mantener dos lenguajes. |
| [decisions/ADR-002-authoritative-server.md](decisions/ADR-002-authoritative-server.md) | Servidor autoritativo: el cliente envía intención, nunca estado, y no hay zonas de confianza. |
| [decisions/ADR-003-postgresql-source-of-truth.md](decisions/ADR-003-postgresql-source-of-truth.md) | PostgreSQL como único almacén durable; sus `CHECK` e índices parciales son parte del dominio. |
| [decisions/ADR-004-redis-hot-state.md](decisions/ADR-004-redis-hot-state.md) | Redis solo para estado caliente y transitorio; perderlo entero nunca pierde estado durable. |
| [decisions/ADR-005-pixijs-renderer.md](decisions/ADR-005-pixijs-renderer.md) | PixiJS 8 como renderer del mundo isométrico, con su ciclo de vida fuera del árbol de React. |
| [decisions/ADR-006-websocket-protocol.md](decisions/ADR-006-websocket-protocol.md) | WSS con JSON UTF-8 y `"v": 1` explícito, más el criterio medible para migrar a binario. |
| [decisions/ADR-007-game-loop-frequency.md](decisions/ADR-007-game-loop-frequency.md) | Game loop de tick fijo a 10 Hz (`EO_TICK_RATE_HZ`) y política ante un tick que se pasa de tiempo. |
| [decisions/ADR-008-grid-coordinate-system.md](decisions/ADR-008-grid-coordinate-system.md) | Grid cartesiano de enteros, chunks de 32×32 y vecindad de 8 sin corner cutting. |
| [decisions/ADR-009-shared-protocol-package.md](decisions/ADR-009-shared-protocol-package.md) | Zod como fuente de verdad del protocolo, JSON Schema exportado y embebido en Go con `go:embed`. |
| [decisions/ADR-010-authentication-game-ticket.md](decisions/ADR-010-authentication-game-ticket.md) | Autenticación por *game ticket* JWT de 60 s consumible una sola vez mediante `jti` en Redis. |
| [decisions/ADR-011-movement-timed-polyline.md](decisions/ADR-011-movement-timed-polyline.md) | Movimiento persistido como polilínea temporizada en lugar de replay de ticks. |
| [decisions/ADR-012-database-migrations.md](decisions/ADR-012-database-migrations.md) | Migraciones SQL versionadas con golang-migrate, embebidas en el binario del game server. |
| [decisions/ADR-013-persistence-pipeline.md](decisions/ADR-013-persistence-pipeline.md) | La simulación asigna los ids de movimiento; la cola de persistencia ordena por entidad; el inicio y el cierre de un movimiento escriben la unidad en su transacción. |
| [decisions/ADR-014-command-idempotency.md](decisions/ADR-014-command-idempotency.md) | La deduplicación de comandos vive sólo en Redis; un efecto durable no repetible lleva su `requestId` con `UNIQUE` en su propia fila. |
| [decisions/ADR-015-tick-continuity.md](decisions/ADR-015-tick-continuity.md) | El tick se reancla al reloj en cada arranque: ningún número de tick se repite tras una caída. |
| [decisions/ADR-016-foreign-territory-actions.md](decisions/ADR-016-foreign-territory-actions.md) | El territorio ajeno no restringe ninguna acción del MVP; toda acción de mundo se clasifica y un test exige clasificar cada comando nuevo. |
| [decisions/ADR-017-garrison-commands.md](decisions/ADR-017-garrison-commands.md) | `unit.garrison` y `unit.ungarrison`: el tick valida, la transacción decide el tratado; `units.city_id` no cambia; la unidad guarnecida sólo la ve su dueño. |
| [decisions/ADR-018-identity-store-and-ticket-issuer.md](decisions/ADR-018-identity-store-and-ticket-issuer.md) | La identidad vive en Next.js con su propio almacén; Next.js emite el ticket y el game server sólo funda al jugador (`POST /internal/players`). |
| [decisions/ADR-019-handshake-failure-close-code.md](decisions/ADR-019-handshake-failure-close-code.md) | Un handshake fallido se comunica sólo con el código de cierre (`4401`, `4400`, `4408`, `1009`), sin `system.error` previo. Sustituye en parte a ADR-010. |
| [decisions/ADR-020-stale-pending-accounts.md](decisions/ADR-020-stale-pending-accounts.md) | Una cuenta `PENDING` abandonada (último intento de fundación de hace más de una hora) se resuelve preguntando al game server si su jugador existe: se activa, se borra o se deja. |
| [decisions/ADR-021-game-server-perimeter.md](decisions/ADR-021-game-server-perimeter.md) | El perímetro del Game Server tras la auditoría del 2026-10-26: `Origin` contra `EO_WS_ALLOWED_ORIGINS`, 30 s de margen de reloj en el ticket, topes de conexiones con `503`/`429`, `/internal/players` en su propio listener y `EO_ENV` cerrado. |
| [decisions/ADR-022-durable-write-retry-and-loop-inbox.md](decisions/ADR-022-durable-write-retry-and-loop-inbox.md) | Ninguna escritura durable ni comando del sistema se pierde en silencio: toda escritura declara compensación, el volcado reencola lo descartado y el loop tiene un buzón propio que se drena antes que los comandos. |
| [decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md](decisions/ADR-023-economy-stock-deltas-and-two-phase-orders.md) | El stock se escribe por deltas versionados (el volcado sólo suma depósitos; el encargo resta en la transacción de su efecto) y `city.build`, `city.train` y el nacimiento del aldeano son órdenes en dos fases. |

### 2.9 `roadmap/` — Plan

| Documento | Contenido |
|---|---|
| [roadmap/roadmap.md](roadmap/roadmap.md) | Secuencia M0…M7 y lo que viene después del vertical slice. |
| [roadmap/milestones.md](roadmap/milestones.md) | Cada milestone con su criterio de salida verificable. |
| [roadmap/backlog.md](roadmap/backlog.md) | Ideas aceptadas pero no planificadas, con su razón de espera. |

---

## 3. Cómo leer esta documentación

La documentación está ordenada de intención a implementación. Leerla en orden inverso produce
decisiones sin contexto.

**Ruta corta (primer día, ~60 minutos).**

1. [product/vision.md](product/vision.md) — qué juego es.
2. [product/game-pillars.md](product/game-pillars.md) — qué restricciones impone ese juego a la ingeniería.
3. [product/mvp-scope.md](product/mvp-scope.md) — qué se construye primero y qué no.
4. [architecture/overview.md](architecture/overview.md) — cómo se reparte el trabajo entre procesos.
5. [product/glossary.md](product/glossary.md) — usar como referencia permanente, no como lectura lineal.

**Ruta por rol.**

| Rol | Orden recomendado |
|---|---|
| Backend / gameplay (Go) | `architecture/game-server.md` → `architecture/game-loop.md` → `specs/movement.md` → `architecture/pathfinding.md` → `invariants/movement.md` → `database/persistence-strategy.md` |
| Frontend (Next.js + PixiJS) | `architecture/frontend.md` → `specs/websocket-protocol.md` → `architecture/networking.md` → `product/glossary.md` (entradas *Isometric Projection*, *Render Position*, *Delta*) |
| Base de datos | `database/schema.md` → `database/migrations.md` → `database/indexing.md` → `invariants/persistence.md` |
| Operaciones | `operations/local-development.md` → `operations/configuration.md` → `operations/monitoring.md` → `operations/disaster-recovery.md` |
| Nuevo en el proyecto, sin rol asignado | Ruta corta completa, después `specs/README.md` y `invariants/README.md` |

**Reglas de lectura.**

- Si una spec y un invariante se contradicen, el invariante manda y la spec es un bug documental.
- Si un documento y el canon técnico se contradicen, el canon manda.
- Un documento sin la marca `Fuera de MVP` describe algo que el vertical slice debe entregar.
  No hay tercera categoría implícita.
- Los identificadores (tablas, tipos de mensaje, códigos de error, variables `EO_*`) se escriben
  siempre en inglés y exactamente como figuran en el canon. La prosa va en español.

---

## 4. Metodología: Spec-Driven Development

Ninguna funcionalidad empieza por código. El ciclo es obligatorio y se recorre entero, en orden,
para cada unidad de trabajo (típicamente una spec o una parte acotada de ella).

```mermaid
flowchart LR
  R[Requirement] --> S[Specification]
  S --> I[Invariants]
  I --> A[Architecture]
  A --> M[Implementation]
  M --> U[Unit]
  U --> IT[Integration]
  IT --> C[Contract]
  C --> D[Documentation]
  D --> V[Review]
  V -->|hallazgos| S
```

| Paso | Qué produce | Dónde vive |
|---|---|---|
| **Requirement** | El problema de producto en una frase verificable, atado a un pilar. | `product/`, `roadmap/backlog.md` |
| **Specification** | Objetivo, scope y no-scope, actores, inputs, outputs, reglas, estados, errores, eventos, contratos de red, tests esperados. | `specs/*.md` |
| **Invariants** | Las propiedades que no pueden romperse, con ID estable (`INV-MOVE-001`…). | `invariants/*.md` |
| **Architecture** | Componentes afectados, ubicación del estado, y ADR si la decisión es estructural o difícil de revertir. | `architecture/*.md`, `decisions/ADR-*.md` |
| **Implementation** | Código en `services/game-server`, `apps/web` o `packages/protocol` que respeta lo anterior. | Repositorio |
| **Unit** | Tests de dominio puro, con `Clock` y `RandomSource` inyectados; sin red ni base de datos. | `testing/unit-tests.md` |
| **Integration** | Tests contra PostgreSQL y Redis reales (`EO_INTEGRATION=1`), con o sin Docker. | `testing/integration-tests.md` |
| **Contract** | Mensajes validados contra el JSON Schema exportado desde los esquemas Zod del protocolo. | `testing/contract-tests.md` |
| **Documentation** | Actualización de la spec, del glosario y de los invariantes afectados. | `docs/` |
| **Review** | Revisión humana contra la Definition of Done. Los hallazgos vuelven a *Specification*, no al código directamente. | Pull request |

El paso *Architecture* corresponde al paso *Design* del canon: son el mismo paso con dos nombres.
Los niveles **simulation**, **recovery** y **load** de la estrategia de pruebas se enganchan tras
*Integration*; `load` está diferido y no bloquea el MVP.

### 4.1 Definition of Done

Una unidad de trabajo está terminada solo si cumple **todos** estos puntos. No hay "casi terminado":

- [ ] Spec escrita y actualizada.
- [ ] Invariantes declarados, con ID estable.
- [ ] ADR redactado, si la decisión lo amerita.
- [ ] Implementación completa.
- [ ] Tests **unit**.
- [ ] Tests **integration**.
- [ ] Tests **contract**.
- [ ] Errores testeados (cada código de error alcanzable tiene su test).
- [ ] Documentación actualizada.
- [ ] Logs y métricas emitidos.
- [ ] CI en verde.
- [ ] Sin violaciones de invariantes.

Un pull request con cualquier check obligatorio en rojo no es válido, independientemente de la urgencia.

La versión operativa de esta lista —qué tests pide cada cambio, qué docs toca cada uno, el flujo de un slice y la
verificación (`pnpm run verify:full`)— está en [AGENTS.md](../AGENTS.md), que leen los agentes al empezar; un hook de
commit (`scripts/hooks/pre-commit-dod.sh`) bloquea el código de producción que llega sin tests ni docs.

---

## 5. Estado actual del proyecto

Esta sección existe para que nadie confunda una spec con un hecho. Se actualiza cuando cambia el
código, no cuando cambia la intención. Fecha de la última verificación: **2026-10-21**, ejecutando la
suite completa —unit, integration con `-race`, contract, y la de Vitest del cliente con la integración del
almacén de identidad— y la comprobación de humo contra el game server y la web vivos.

### 5.1 Implementado y con tests en verde

| Área | Qué hay | Verificación |
|---|---|---|
| `packages/protocol` | Esquemas Zod del protocolo v1, exportación a JSON Schema y catálogo de códigos de error. | Vitest; la CI comprueba además que el esquema exportado no ha derivado. |
| Mundo y pathfinding | `internal/game/world` (grid, chunks, terreno, ocupación, generador determinista) e `internal/pathfinding` (A\* de 8 direcciones sin corner cutting). | `go test` |
| Dominio | `movement`, `city` (presencia y protección), `territory`, `safezone`, `diplomacy`, `garrison` y, desde E1, `economy`, `building`, `production` y `task`; desde E4, `forest`; desde E7, `eventlog` (qué fila cuenta para quién, la agrupación y el corte de la página). En `internal/domain`. | `go test` |
| Simulación | `internal/game/simulation`: vertical slice, órdenes, presencia, recuperación, territorios, ocultamiento en Safe Zones, caducidad de tratados y, desde E1, la economía de la madera (recolección, casa, aldeano) con su golden `madera`; desde E2 y E3, el combate (incursión y respuesta automática); desde E4, el agotamiento del bosque con su golden `tala`; desde E5, el saqueo del almacén con su golden «saqueo»; desde E6, los tratados en caliente con su golden «alianza». | `go test` |
| Bordes | `internal/auth`, `internal/config`, `internal/protocol` (contract), `internal/websocket` (e2e contra un servidor real, que valida contra el JSON Schema cada mensaje que emite; desde E7, atiende el registro sin pasar por el loop), `internal/httpapi` (la fundación, probada desde la suite de integración), `internal/persistence/memory`. | `go test` |
| Persistencia | `internal/persistence/postgres` e `internal/persistence/redis`, contra PostgreSQL 16 y Redis reales. | Integración con `-race`: en la CI y en local sin Docker ([operations/local-development.md](operations/local-development.md) §3-bis). |
| Esquema | Migraciones `000001` a `000010`, embebidas y aplicadas con golang-migrate ([ADR-012](decisions/ADR-012-database-migrations.md)). | Las aplican el arranque del servidor y la suite de integración. |
| `apps/web` | Cliente Next.js 15 + React 19 + PixiJS 8: proyección isométrica, interpolación, estado del mundo, cliente WebSocket, overlay de territorios y, desde E1, madera, casa, aldeano y recolección en el HUD y la escena; desde E2, el guerrero, la orden de ataque y la vida; desde E4, el bosque talado en su propia capa; desde E5, el clic de saqueo y su aviso en el HUD; desde E6, la barra de diplomacia; desde E7, la ventana «Mientras no estabas» y el botón «Registro». | Vitest y `next build` en la CI. |
| `apps/bots` | Bots sin interfaz que juegan por el WebSocket v1 como un cliente, con la red y el estado de `apps/web`, para poblar el mundo y medir el equilibrio ([SPEC-BOTS](specs/bots.md), [ADR-049](decisions/ADR-049-bots-as-protocol-clients.md)). | Vitest (paso «Tests de los bots») y typecheck en la CI. |
| Despliegue de punta a punta | Alta, handshake, snapshot, movimiento, desconexión y reconexión contra un servidor vivo; desde E1, un viaje de recolección completo; con `--incursion`, una incursión con un guardia que responde solo (E2, E3), con `--tala`, un tile agotado en vivo (E4), con `--saqueo`, un saqueo con su aviso a la víctima (E5), con `--asedio`, una casa derribada con su aviso y el límite rebajado (E8), con `--diplomacia`, un pacto firmado, la paz que impide el saqueo y su ruptura con preaviso (E6), y con `--registro`, el registro de los dos jugadores y lo visto que sobrevive a una reconexión (E7). | `pnpm run smoke`. |

El estado por milestone, entregable a entregable, está en [roadmap/milestones.md](roadmap/milestones.md).
`go.mod` declara `go 1.25.11` como versión **mínima**, impuesta por las dependencias; el toolchain de la
máquina de desarrollo es Go 1.27.0.

Matices que conviene no maquillar:

- **E1 a E45 están en `main`**; de E1 a E4 ([roadmap/milestones.md](roadmap/milestones.md)): madera, incursión, respuesta
  automática y agotamiento del bosque, cada uno con su suite en verde, la CI en verde y una prueba en vivo con el
  humo y el navegador. Sus cuatro specs están en `Implemented` desde el 2026-11-03, igual que las anteriores a E1
  que seguían en `Draft` ([specs/README.md](specs/README.md) §4, «Precisión (2026-11-03)»).
- **E5 Saqueo está en `main`** desde `82f3db8`, con la CI en verde y una prueba en vivo con el humo `--saqueo` y el
  navegador el 2026-11-03; [SPEC-COMBAT-PILLAGE](specs/combat-pillage.md) está en `Implemented`.
- **E6 Diplomacia está en `main`** desde `800a269`, con la CI en verde desde `7943e87` y una prueba en vivo con el
  humo `--diplomacia` y el navegador el 2026-11-03; [SPEC-DIPLOMACY](specs/diplomacy.md) está en `Implemented`.
- **E7 Registro está en `main`** desde `a0e2096`, con la CI en verde y una prueba en vivo con el humo `--registro`
  y el navegador el 2026-11-03; [SPEC-EVENT-LOG](specs/event-log.md) está en `Implemented`.
- **E8 Asedio está en `main`** desde `3b1cd48`, con la CI en verde y una prueba en vivo con el humo `--asedio` y el
  navegador el 2026-11-04; [SPEC-COMBAT-SIEGE](specs/combat-siege.md) está en `Implemented`, con la migración
  `000011` y [ADR-029](decisions/ADR-029-population-over-limit-and-house-destruction.md).
- **E9 Piedra está en `main`** desde `d12db5e`, con la CI en verde y una prueba en vivo con el humo `--piedra` y
  `--avance` y el navegador el 2026-11-04; [SPEC-ECON-STONE](specs/economy-stone.md) está en `Implemented`, con la
  migración `000012`, [ADR-030](decisions/ADR-030-stone-layer-and-era-advance.md) y
  [ADR-031](decisions/ADR-031-pathfinding-node-cap-50k.md), que sube el tope de nodos del A\* a 50 000.
- **E10 Comercio está en `main`** desde `84e6f67`, con la CI en verde y una prueba en vivo con el humo `--comercio` y
  `--diplomacia` y el navegador el 2026-11-04; [SPEC-TRADE](specs/trade.md) está en `Implemented`, con la migración
  `000013` y [ADR-032](decisions/ADR-032-trade-offers-and-two-key-jobs.md). No se comprobó en el navegador el
  formulario «Ofrecer trato» sobre una ciudad ajena ([roadmap/milestones.md](roadmap/milestones.md) §E10).
- **E11 Avisos está en `main`** desde `d2f7d88`, con la CI en verde y una prueba en vivo con el humo `--saqueo`,
  `--asedio` y `--registro` y el navegador el 2026-11-04; [SPEC-LIVE-NOTICES](specs/live-notices.md) está en
  `Implemented`, sin migración, con [ADR-033](decisions/ADR-033-live-notices-ephemeral.md). No se comprobó en el
  navegador que «Ir» mueva la cámara ni que el título de la pestaña se borre al volver
  ([roadmap/milestones.md](roadmap/milestones.md) §E11).
- **E12 Conquista está en `main`** desde `a2c3378`, con la CI en verde el 2026-11-05 y una prueba en vivo con el humo
  `--territorio` y el navegador el 2026-11-04; [SPEC-TERRITORY-CONQUEST](specs/territory-conquest.md) está en
  `Implemented`, con la migración `000014` y [ADR-034](decisions/ADR-034-territory-claims.md). No se comprobó en el
  navegador el botón «Reclamar territorio» ni el territorio en disputa en ámbar
  ([roadmap/milestones.md](roadmap/milestones.md) §E12).
- **E13 Civilizaciones está en `main`** desde `e3e9db1`, con la CI en verde el 2026-11-05 y una prueba en vivo con el
  humo `--civilizacion` y el navegador ese mismo día; [SPEC-CIVILIZATION](specs/civilizations.md) está en
  `Implemented`, con la migración `000015`, la 3 del almacén de identidad y
  [ADR-035](decisions/ADR-035-civilization-traits.md). Los jugadores anteriores siguen `ROMAN`, y no pueden cambiarla
  ([roadmap/milestones.md](roadmap/milestones.md) §E13).
- **E14 Bienes está en `main`** desde `da11ac2`, con la CI en verde el 2026-11-10 y una prueba en vivo con el humo
  `--comercio --bienes` y el navegador ese mismo día; [SPEC-CIVILIZATION-GOODS](specs/civilization-goods.md) está en
  `Implemented`, con la migración `000016` y [ADR-036](decisions/ADR-036-civilization-goods.md). Hasta que haya
  jugadores de otras civilizaciones, la Edad de Hierro sólo se alcanza con los bienes de smoke_norse o de una cuenta
  nueva ([roadmap/milestones.md](roadmap/milestones.md) §E14).
- **E15 Caravanas está en `main`** desde `38faac9`, con la CI en verde el 2026-11-13 y una prueba en vivo con el humo
  `--comercio --bienes --caravana` y el navegador ese mismo día; [SPEC-CARAVANS](specs/caravans.md) está en
  `Implemented`, con la migración `000017` y [ADR-037](decisions/ADR-037-caravans-as-units.md). Un trato ya no entrega
  en el acto: sus dos caravanas tardan unos minutos entre las ciudades del humo y se pueden capturar
  ([roadmap/milestones.md](roadmap/milestones.md) §E15).
- **E16 Mensajes está en `main`** desde `04eed8a`, con la CI en verde el 2026-11-14 y una prueba en vivo con el humo
  `--mensajes` y el navegador ese mismo día; [SPEC-MESSAGES](specs/messages.md) está en `Implemented`, con la
  migración `000018` y [ADR-038](decisions/ADR-038-player-messages-session-subsystem.md). Los jugadores se escriben
  mensajes directos, guardados y entregados en vivo o al volver, sin pasar por el tick; la única moderación es bloquear
  ([roadmap/milestones.md](roadmap/milestones.md) §E16).
- **E17 Facciones está en `main`** desde `21b3dbe`, con la CI en verde el 2026-11-15 y una prueba en vivo con el humo
  `--faccion` y el navegador ese mismo día; [SPEC-FACTIONS](specs/factions.md) está en `Implemented`, con la migración
  `000019` y [ADR-039](decisions/ADR-039-faction-peace-and-affinity.md). Todo jugador nace `NEUTRAL` y puede unirse
  una vez a la Orden o al Caos; dos de la Orden no se agreden, la Orden y el Caos no firman la paz, y la tierra del
  propio bando reduce el daño que reciben las unidades ([roadmap/milestones.md](roadmap/milestones.md) §E17).
- **E18 Clanes está en `main`** desde `b228fdf`, con la CI en verde el 2026-11-15 y una prueba en vivo con el humo
  `--clan` y el navegador ese mismo día; [SPEC-CLANS](specs/clans.md) está en `Implemented`, con la migración `000020`
  y [ADR-040](decisions/ADR-040-clans-membership-and-peace.md). Los jugadores fundan clanes con nombre y sigla, entran
  por invitación del líder y quedan en paz entre sí (con 15 minutos de paz residual al salir), sin juntar a la Orden y
  al Caos, y con un canal propio ([roadmap/milestones.md](roadmap/milestones.md) §E18).
- **E19 Territorios de clan está en `main`** desde `f21911a`, con la CI en verde el 2026-11-16 y una prueba en vivo con
  el humo `--territorio-clan` y el navegador ese mismo día; [SPEC-CLAN-TERRITORIES](specs/clan-territories.md) está en
  `Implemented`, con la migración `000021` y [ADR-041](decisions/ADR-041-clan-territories.md). Un miembro conquista un
  territorio para su clan, que es tierra afín para todos sus miembros, se disputa contra todos ellos y queda libre al
  disolverse el clan ([roadmap/milestones.md](roadmap/milestones.md) §E19).
- **E20 Gobierno del clan está en `main`** desde `983035e`, con la CI en verde el 2026-11-16 y una prueba en vivo con el
  humo `--clan` y el navegador ese mismo día; [SPEC-CLAN-GOVERNANCE](specs/clan-governance.md) está en `Implemented`,
  con la migración `000022` y sin ADR nuevo. Un clan tiene oficiales que invitan y expulsan a los rasos, el líder cede
  el liderazgo y, si lleva 7 días sin jugar, el liderazgo pasa a quien siga jugando
  ([roadmap/milestones.md](roadmap/milestones.md) §E20).
- **E21 Alianzas entre clanes está en `main`** desde `57690c9`, con la CI en verde el 2026-11-16 y una prueba en vivo
  con el humo `--clan --alianza-clan` y el navegador ese mismo día; [SPEC-CLAN-ALLIANCES](specs/clan-alliances.md) está
  en `Implemented`, con [ADR-042](decisions/ADR-042-clan-alliances.md) y la migración `000023`. Los líderes de dos clanes
  firman una alianza que pone en paz a todos sus miembros, con el preaviso de un tratado, como mucho dos por clan y sin
  juntar a la Orden y al Caos ([roadmap/milestones.md](roadmap/milestones.md) §E21).
- **E22 Unidades de civilización está en `main`** desde `6fde18f`, con la CI en verde el 2026-11-17 y una prueba en
  vivo con el humo `--unidad-civilizacion` y el navegador ese mismo día;
  [SPEC-CIVILIZATION-UNITS](specs/civilization-units.md) está en `Implemented`, con
  [ADR-043](decisions/ADR-043-civilization-units.md) y la migración `000024`. Cada civilización entrena desde la Edad de
  Bronce una unidad propia (legionario, catafracto, arquero a caballo, berserker) que se suma al guerrero, paga parte
  con su bien y lucha con las mismas reglas ([roadmap/milestones.md](roadmap/milestones.md) §E22).
- **E23 Edad de los Castillos está en `main`** desde `0d818fe`, con la CI en verde el 2026-11-17 y una prueba en vivo
  con el humo `--castillo` y el navegador ese mismo día; [SPEC-CASTLE-AGE](specs/castle-age.md) está en `Implemented`,
  con [ADR-044](decisions/ADR-044-castle-shooting.md) y la migración `000025`. De Hierro se avanza a la Edad de los
  Castillos pagando 120 bienes ajenos, y el castillo de la zona urbana golpea a quien ataca a su dueño
  ([roadmap/milestones.md](roadmap/milestones.md) §E23).
- **E24 Guerras entre clanes está en `main`** desde `66ad94b`, con la CI en verde el 2026-11-17 y una prueba en vivo con
  el humo `--guerra-clan` y el navegador ese mismo día; [SPEC-CLAN-WARS](specs/clan-wars.md) está en `Implemented`,
  con [ADR-045](decisions/ADR-045-clan-wars.md) y la migración `000026`. El líder de un clan declara la guerra a otro,
  los pactos entre sus miembros terminan, un marcador público suma bajas, derribos y conquistas, y la guerra termina en
  paz, rendición o plazo con un resultado en el historial ([roadmap/milestones.md](roadmap/milestones.md) §E24).
- **E25 Árbol tecnológico está en `main`** desde `ab7bcb0`, con la CI en verde el 2026-11-18 y una prueba en vivo con
  el humo `--tecnologia` y el navegador ese mismo día; [SPEC-TECHNOLOGIES](specs/technologies.md) está en
  `Implemented`, con [ADR-046](decisions/ADR-046-technologies.md) y la migración `000027`. La ciudad investiga una
  tecnología a la vez, nunca durante un avance de era; doce tecnologías, ocho comunes y una exclusiva por civilización,
  mejoran para siempre al jugador con efectos que se componen con los rasgos de su civilización
  ([roadmap/milestones.md](roadmap/milestones.md) §E25).
- **E26 Mercados está en `main`** desde `afbf0ee`, con la CI en verde el 2026-11-19 y una prueba en vivo con el humo
  `--mercado` y el navegador el 2026-11-18; [SPEC-MARKETS](specs/markets.md) está en `Implemented`, con
  [ADR-047](decisions/ADR-047-markets.md) y la migración `000028`. Una ciudad con mercado publica ofertas públicas en
  lotes de un recurso por otro, con lo ofrecido en custodia y una comisión de la décima parte por lote, y cualquiera con
  mercado las compra sin tratado; cada compra viaja en dos caravanas ([roadmap/milestones.md](roadmap/milestones.md) §E26).
- **E27 Arietes y murallas está en `main`** desde `9922439`, con la CI en verde y una prueba en vivo con el humo
  `--ariete-completo` el 2026-11-19; [SPEC-SIEGE-ENGINES](specs/siege-engines.md) está en `Implemented`, con
  [ADR-048](decisions/ADR-048-siege-engines-and-wall.md) y la migración `000029`. Una ciudad levanta desde la Edad de
  Bronce una muralla de piedra que protege sus edificios: con ella en pie sólo el ariete, desde la Edad de Hierro, daña
  la ciudad, y sólo a la muralla; derribada, la ciudad queda en brecha. Las siluetas de la muralla y del ariete se
  vieron en el navegador el 2026-11-20, en el repaso de E28 ([roadmap/milestones.md](roadmap/milestones.md) §E28).
- **E28 Bots está en `main`** desde `ade9b58`, con la CI en verde y dos pasadas en vivo el 2026-11-19;
  [SPEC-BOTS](specs/bots.md) está en `Implemented`, con [ADR-049](decisions/ADR-049-bots-as-protocol-clients.md) y sin
  migración. `pnpm run bots` da de alta unas cuentas `bot_*` que juegan por el WebSocket como un cliente (economía,
  eras, saqueo y asedio entre bots) y deja un registro JSONL con su resumen para medir el equilibrio. El repaso
  (fusión `b9cc961`, 2026-11-20) arregló los guerreros que el saqueador dejaba varados y los vio en el mapa
  recolectando y saqueando; siguen sin comprobar en el navegador una obra en curso y las siluetas del catafracto y
  del arquero a caballo ([roadmap/milestones.md](roadmap/milestones.md) §E28).
- **E29 Bots que comercian está en `main`** desde `e781dee`, con la CI en verde y la prueba en vivo del 2026-11-21 y
  el 2026-11-22; [SPEC-BOTS-TRADE](specs/bots-trade.md) está en `Implemented`, sin ADR ni migración. Los bots firman
  tratados, cierran tratos y usan el mercado, y la partida de saqueo se reúne antes de atacar; en el servidor, un
  guerrero que saquea o asedia responde a los golpes (`RN-COMBAT-039`, `RN-COMBAT-040`). Medida: sin sembrar, dos
  constructores llegan a Hierro en 1 h 51 min y 2 h 36 min con bienes comerciados; el tercero, sin ruta de caravana
  hasta los otros bots de la ejecución, no comercia y se queda en Bronce ([roadmap/milestones.md](roadmap/milestones.md)
  §E29).
- **E30 Al alcance del comercio está en `main`** desde `ab34622`, con la CI en verde y la prueba en vivo del
  2026-11-23; [SPEC-TRADE-REACH](specs/trade-reach.md) está en `Implemented`, sin ADR ni migración. Si ya hay
  ciudades, una nueva nace a ≤ `EO_FOUNDING_MAX_NEIGHBOR_TILES` (96) de alguna y con ruta de caravana entre los
  depósitos ([INV-CITY-019](invariants/city.md#inv-city-019)), y los bots apartan para toda la ejecución la pareja
  sin ruta (`RN-BOT-013`). En el mundo de desarrollo, ya denso, la regla no cambia ningún sitio: actúa en un mundo que
  empieza vacío ([roadmap/milestones.md](roadmap/milestones.md) §E30).
- **E31 La caída de una ciudad está en `main`** desde `9b31ae2`, con la CI en verde y la prueba en vivo del
  2026-11-23; [SPEC-CITY-FALL](specs/city-fall.md) está en `Implemented`, con
  [ADR-050](decisions/ADR-050-city-fall.md) y la migración `000030`. Una unidad asalta una ciudad en brecha y, si
  aguanta el plazo, la ciudad cae: se arrasa y su dueño refunda en el acto, lejos, con su era y sus tecnologías; nadie
  se queda sin ciudad ni con dos ([INV-CITY-020](invariants/city.md#inv-city-020)). Es el último paso de la fase
  Sieges ([roadmap/milestones.md](roadmap/milestones.md) §E31).
- **E32 Bots que asaltan está en `main`** desde `0465eba`, con la CI en verde y las pasadas cortas del 2026-11-23 y
  2026-11-24; [SPEC-BOTS-ASSAULT](specs/bots-assault.md) está en `Implemented`, sin ADR ni migración. El saqueador,
  desde Hierro, entrena arietes, abre la muralla y asalta ciudades de otros bots, y el vencido sigue jugando desde la
  refundada (`RN-BOT-014` a `RN-BOT-017`). La ejecución larga de 3 h a velocidad real (2026-11-25) da 0,67 caídas por
  hora; falta el asalto visto en el navegador ([roadmap/milestones.md](roadmap/milestones.md) §E32).
- **E33 El asalto en el mapa está en `main`** desde `1bebacd`, con la CI en verde y la prueba en el navegador del
  2026-11-24; [SPEC-ASSAULT-MAP](specs/assault-map.md) está en `Implemented`, sin ADR ni migración. La escena dibuja el
  estandarte de quien asalta o reclama, el contorno y la cuenta atrás de la ciudad bajo asalto con un tono según quién
  mira, y la ciudad que se desvanece al caer (`RN-SIEGE-012` a `RN-SIEGE-014`); sólo cliente
  ([roadmap/milestones.md](roadmap/milestones.md) §E33).
- **E34 Multiciudad está en `main`** desde `0e5ea92`, con la CI en verde; [SPEC-MULTI-CITY](specs/multi-city.md) está en
  `Implemented`, con [ADR-051](decisions/ADR-051-multi-city-capital.md) y la migración `000031`. Un aldeano funda una
  segunda ciudad (dos como máximo), la capital es la de id menor y la caída de una de dos no refunda. Sus once
  decisiones de producto las tomó el agente por delegación en una sesión desatendida; sin comprobar en el navegador
  ([roadmap/milestones.md](roadmap/milestones.md) §E34).
- **E35 a E39 están en `main`** desde las fusiones `c915715`, `7171d45`, `0378885`, `731656e` y `1a47f3e`, con la CI en
  verde; sus cinco specs están en `Implemented` y las decisiones de producto las tomó el agente por delegación en una
  sesión desatendida. [SPEC-BOTS-FOUND](specs/bots-found.md): el constructor funda y juega su segunda ciudad.
  [SPEC-CITY-TAKEN](specs/city-taken.md), con [ADR-052](decisions/ADR-052-city-taken.md) y la migración `000032`: la
  caída se queda la ciudad si el vencedor tiene hueco. [SPEC-MORE-CITIES](specs/more-cities.md), con la migración
  `000033`: el tope sube con la era de la capital, de 1 a 4. [SPEC-TRADE-FROM-CITY](specs/trade-from-city.md): el
  comercio sale de la ciudad propia que se elija. [SPEC-CITY-TAKEN-NOTICES](specs/city-taken-notices.md): el registro y
  el aviso dicen si la ciudad se tomó. Sin comprobar en el navegador ([roadmap/milestones.md](roadmap/milestones.md)
  §E35 a §E39).
- **E40 está en `main`** desde la fusión `5807630`, con la CI en verde; [SPEC-CITY-NAMES](specs/city-names.md) está en
  `Implemented` y la persona usuaria aceptó sus seis decisiones: cada ciudad nueva toma el primer nombre libre de la
  serie de su dueño (`<usuario>polis`, `II`, `III`, `IV`), la tomada conserva el suyo salvo que el vencedor ya tenga
  otra igual y la refundada lleva el nombre base. Sin ADR ni migración.
- **E41 está en `main`** desde la fusión `1f9ecd6`, con la CI en verde; [SPEC-BOTS-ALL-CITIES](specs/bots-all-cities.md)
  está en `Implemented` y la persona usuaria aceptó sus ocho decisiones: cada bot juega todas sus ciudades en pie (la
  capital con su perfil, las demás como colonias con su conexión), el constructor funda hasta el tope de la era de su
  capital y, si falta población a la vista, el bot barre el mapa y cada varado vuelve a su ciudad. Sin ADR, migración
  ni cambios en el servidor.
- **E42 está en `main`** desde la fusión `5c5c3ff`, con la CI en verde; [SPEC-BOTS-FOUND-SITE](specs/bots-found-site.md)
  está en `Implemented` y la persona usuaria aceptó sus tres decisiones: el constructor busca el sitio de su siguiente
  ciudad en el anillo de 28 a 96 de cada ciudad propia en pie, con lo que ven todas sus conexiones y lo que el espejo
  olvida al mover la vista; el aldeano sigue saliendo de la capital. Sin ADR, migración ni cambios en el servidor.
- **E43 está en `main`** desde la fusión `34ef49e`, con la CI en verde; [SPEC-ASSAULT-BALANCE](specs/assault-balance.md)
  está en `Implemented` y la persona usuaria aceptó sus siete decisiones: la muralla que se completa durante un asalto
  ya no lo rompe ([ADR-053](decisions/ADR-053-wall-does-not-break-assault.md), `INV-CITY-026`), y los bots sostienen
  su asalto con la ciudad amurallada. Lo motivan dos ejecuciones largas de los bots, y una tercera lo midió. Sin
  migración ni cambios en el protocolo.
- **E44 está en `main`** desde la fusión `cdbb706`, con la CI en verde; [SPEC-BOTS-RAM-STONE](specs/bots-ram-stone.md)
  está en `Implemented` y la persona usuaria aceptó sus cinco decisiones: el saqueador aparta lo que cuestan sus
  arietes antes de elaborar y de comerciar, y la partida no derriba nada mientras sostiene su asalto. Medido en una
  pasada corta y en la larga del 2026-11-30. Sin ADR, migración ni cambios en el servidor.
- **E45 está en `main`** desde la fusión `de29006`, con la CI en verde; [SPEC-BOTS-DEFENSE](specs/bots-defense.md)
  está en `Implemented` y la persona usuaria aceptó sus seis decisiones: el constructor tiene guardias según su era, en
  su puesto, los entrena antes que nada en alarma y los manda a por el portaestandarte. Medido en una pasada corta; la
  ejecución larga espera al 2026-12-03. Sin ADR, migración ni cambios en el servidor.
- **E46 está en `main`** desde la fusión `4738e64`, con la CI en verde; [SPEC-WORLD-LOOK](specs/world-look.md) está en
  `Implemented`: el terreno, los edificios y las unidades tienen dibujo propio y animaciones, hechos por código en el cliente
  (estilo B, elegido por la persona usuaria). Los fps se midieron y el repaso se completó el 2026-12-30. Sin ADR,
  migración ni cambios en el servidor.
- **E47 a E51 están en `main`** desde las fusiones `44eeb28`, `3086ed2`, `0edb183`, `694c428` y `c4a4ec9`, con la CI en
  verde, y sus specs en `Implemented`: [SPEC-WORLD-SPRITES](specs/world-sprites.md) (el catálogo pinta imágenes, con
  [ADR-054](decisions/ADR-054-art-asset-pipeline.md)), [SPEC-CITY-SCALE](specs/city-scale.md) (el bloque de 7 × 7, con
  [ADR-055](decisions/ADR-055-city-footprint-and-slots.md) y su migración), [SPEC-UNIT-SPRITES](specs/unit-sprites.md)
  (las ocho unidades), [SPEC-BUILDING-SPRITES](specs/building-sprites.md) (el castillo, el taller y la muralla) y
  [SPEC-GROUND](specs/ground.md) (el suelo continuo, con fronteras y orilla, con
  [ADR-056](decisions/ADR-056-ground-layers-and-textures.md)). Las imágenes siguen tras `?arte=imagen`: los fps
  medidos el 2026-12-30 lo permiten, y encenderlas para todos espera la decisión de la persona usuaria. El suelo continuo se ve ya sin ellas, con texturas por código.
- **E52 está en `main`** desde la fusión `c62c6a2`, con la CI en verde; [SPEC-FOREST-DECOR](specs/forest-decor.md) está
  en `Implemented`: seis árboles del tamaño del género por rodales, los adornos ordenados con unidades y edificios, la
  silueta de la unidad tapada, adornos en el prado, y rocas y peñascos con imagen. Sin ADR, migración ni cambios en el
  servidor. El bosque pegado a una ciudad tapa su muralla: despejarlo está por decidir (Q9).
- **E53 está en `main`** desde la fusión `a9bd226`, con la CI en verde; [SPEC-BUILDING-VARIANTS](specs/building-variants.md)
  está en `Implemented`: cuatro casas distintas por hueco, la de siempre también girada, la teja y la piedra con
  desgaste, y el daño de la casa y la ruina del mercado rehechos. El tope de descarga sube a 5 MB. Sin ADR, migración ni
  cambios en el servidor. Falta ver en vivo un asedio hasta la ruina.

- **La identidad vive en `apps/web`** desde [ADR-018](decisions/ADR-018-identity-store-and-ticket-issuer.md): un
  almacén propio (base `empires_identity`), contraseñas con `scrypt`, una cookie de sesión y el ticket firmado en
  Next.js. El game server sólo funda al jugador. El límite de tasa del alta es por proceso de Next.js. Una cuenta
  `PENDING` abandonada se resuelve preguntando al game server si su jugador existe
  ([ADR-020](decisions/ADR-020-stale-pending-accounts.md)), al chocar un alta con su nombre o con
  `pnpm run identity:sweep`; el barrido necesita que el despliegue lo programe.
- **El cliente es más pequeño que su diseño.** [architecture/frontend.md](architecture/frontend.md) marca sección
  por sección qué existe y qué es objetivo: entre lo que no existe, la cola de comandos pendientes, la detección
  de huecos de `seq` y la sincronización de reloj con ventana de muestras. La cámara desplazable y el envío de
  `session.view` existen desde `EO-122`.
- **La observabilidad promete más de lo que mide** ([operations/monitoring.md](operations/monitoring.md)):
  `eo_redis_latency_seconds` no se observa, los rechazos de negocio no se cuentan por código, y los logs de la
  simulación no llevan `request_id`.
- **Hay paquetes sin test propio**: `internal/clock` e `internal/observability`, ejercitados indirectamente;
  `internal/httpapi`, cuyos tests viven en la suite de integración de `internal/persistence/postgres`; y los
  `cmd/*`, que se verifican arrancándolos (`pnpm run smoke`).

### 5.2 Lo que no se puede verificar desde la máquina de desarrollo

| Área | Por qué |
|---|---|
| Imagen del contenedor | Construirla exige un daemon de Docker, descartado en esa máquina. Sólo la construye la CI. |
| Despliegue real | Nunca se ha desplegado en Vercel ni en un VPS: [operations/deployment.md](operations/deployment.md) describe el diseño. |
| Carga | Los tests de k6 están fuera de MVP. |

### 5.3 Entidades creadas en la migración 000001 y su mecánica

Las tablas `territories`, `territory_control`, `safe_zones`, `treaties` y `garrisons` existen desde
la migración `000001`. Su mecánica se escribió después y hoy está viva:

| Tablas | Código | Lo que todavía no existe |
|---|---|---|
| `territories`, `territory_control` | `internal/domain/territory` (M6): índice en RAM, cambio de dueño transaccional, `territory.update` | Restricciones en territorio ajeno: ninguna en el MVP, por decisión ([ADR-016](decisions/ADR-016-foreign-territory-actions.md)) |
| `safe_zones` | `internal/domain/safezone` (M5): índice en RAM, ocultamiento en la fase 5 y filtrado por destinatario | Las zonas del mundo canónico: la tabla está vacía y su siembra es `TBD` |
| `treaties`, `garrisons` | `internal/domain/diplomacy` e `internal/domain/garrison` (M7), caducidad en la fase 5, y los comandos `unit.garrison` / `unit.ungarrison` ([ADR-017](decisions/ADR-017-garrison-commands.md)) | Comandos de red para los tratados: se crean por vía administrativa (`DEBT-14`) |

El detalle, invariante por invariante, está en [invariants/territory.md](invariants/territory.md) e
[invariants/diplomacy.md](invariants/diplomacy.md). Todas las familias están reconciliadas con la suite
(`EO-118`, y `INV-GARR` con los comandos de guarnición).

La migración `000006` añade `city_stocks`, `unit_tasks`, `buildings` y `city_productions` con su mecánica desde
el primer día ([specs/economy-wood.md](specs/economy-wood.md), [invariants/economy.md](invariants/economy.md)).

Fuera de MVP y sin código: combate, recursos distintos de la madera, edificios distintos de la casa, progresión de eras más allá de las semillas
del catálogo, y los tests de carga con k6 de [testing/load-tests.md](testing/load-tests.md).

---

## 6. Entorno de trabajo asumido

La documentación operativa asume el entorno real de la máquina de desarrollo de referencia:

| Elemento | Estado |
|---|---|
| Sistema operativo | Windows 10 Pro, PowerShell + Git Bash; WSL 1 con Ubuntu 22.04 |
| Node.js / pnpm / git | v22.17.1 / 10.25.0 / 2.38.1 |
| Go | 1.27.0 en Windows y en WSL. `go.mod` declara `go 1.25.11` como versión mínima |
| PostgreSQL | Cluster propio en `.pgdata/`, puerto 5433, con `pnpm run pg:*`. Hay otro PostgreSQL en el 5432 que no es del proyecto |
| Redis | En WSL, puerto 6379. Opcional en desarrollo |
| Docker | **Descartado**: su consumo de memoria provoca pantallazos azules en esa máquina |
| Task runner | **pnpm scripts**. No hay Makefile |

En otra máquina con Docker funcionando, el camino de `docker compose` sigue siendo válido. Los dos
caminos están en [operations/local-development.md](operations/local-development.md).
