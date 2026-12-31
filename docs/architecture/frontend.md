# Arquitectura del cliente (apps/web)

Propósito: definir el diseño objetivo del cliente de **Empires Online** —Next.js 15 (App Router) + React 19 + TypeScript + PixiJS 8— y en particular la separación estricta entre transporte de red, estado replicado del mundo y capa de render, así como el tratamiento del tiempo, la interpolación y las transformaciones de coordenadas.

> **Estado (2026-10-21): `apps/web` existe y este documento mezcla código y diseño objetivo.** El cliente
> real es más pequeño que el árbol de §11 y lo reparte así:
>
> | Fichero | Papel |
> |---|---|
> | `app/page.tsx`, `app/layout.tsx` | Alta, entrada y HUD en una sola página |
> | `src/net/client.ts`, `src/net/auth.ts` | Capa 1: transporte WebSocket, handshake, latido, reconexión con backoff y jitter, desfase de reloj; alta, login y ticket por la cookie de sesión |
> | `src/state/world.ts` | Capa 2: store Zustand, réplica de sólo lectura aplicada desde los mensajes |
> | `src/state/interpolation.ts` | Posición autoritativa e interpolada de una polilínea (§5.1, §5.2) |
> | `src/render/reconciler.ts` | Corrección gradual de las discontinuidades (§5.3) |
> | `src/render/iso.ts`, `src/render/scene.ts`, `src/components/GameCanvas.tsx` | Capa 3: proyección, escena PixiJS y su montaje en React |
> | `src/render/camera.ts`, `src/state/viewSync.ts` | Cámara desplazable y cuándo enviar `session.view` (§7.4.1) |
> | `app/api/auth/*/route.ts`, `src/server/*`, `identity/*`, `instrumentation.ts` | Servidor de Next.js: alta, login, sesión web, emisión del ticket y almacén de identidad ([ADR-018](../decisions/ADR-018-identity-store-and-ticket-issuer.md)) |
>
> Cada sección empieza con una línea **Estado** que dice qué parte es código y qué parte es diseño objetivo,
> comprobada contra `apps/web` el 2026-10-21. En resumen:
>
> | Sección | Estado |
> |---|---|
> | §1 Principio rector, §6.5, §10 | **Se cumplen** en el código. |
> | §2 Las tres capas | Las capas existen con otros nombres (`src/net`, `src/state`, `src/render`, `src/components`); sus módulos internos son objetivo. |
> | §3.1 Envelopes | Existe, con diferencias: el cliente valida con Zod **todo** mensaje también en producción y emite también `unit.garrison` y `unit.ungarrison`. |
> | §3.2 Handshake | **Ajustada al código.** |
> | §3.3–§3.7 Reconexión, `seq`, cola de comandos, errores, reloj | **Objetivo.** Cada una dice qué hace hoy `src/net/client.ts`, que es bastante menos. |
> | §4 Store | Existe en lo esencial (réplica de sólo lectura, snapshot que reemplaza, terreno que se fusiona, mapas estables con la señal `changes` de qué ids tocó cada delta); la forma del estado y los reducers separados son objetivo. |
> | §5 Posición autoritativa y de render | **Ajustada al código.** |
> | §6 Coordenadas | Las fórmulas existen; el anclaje del rombo y el acotado del clic difieren (§6.2, §6.4). |
> | §7.1–§7.2, §7.5–§7.6 Escena, profundidad, picking, presupuesto | **Objetivo**, con lo que existe dicho en cada una; el HUD por selector de valor de §7.6 sí se cumple. |
> | §7.4 Culling | **Ajustada al código** desde 2026-10-27 (`src/render/culling.ts`), con las diferencias que dice su Estado. |
> | §7.4.1 Cámara desplazable y `session.view` | **Ajustada al código** (`EO-122`). |
> | §7.3 Bucle de frame | **Ajustada al código**: la escena recibe sólo lo que cambió y por frame mueve sólo las unidades activas. |
> | §8 React frente a PixiJS | El reparto existe; minimapa, paneles y `next/dynamic` no. |
> | §9 React Query | **No existe**: el cliente no tiene esa dependencia. |
> | §11 Estructura de carpetas | **Objetivo.** El árbol real es el de la tabla de arriba. |
> | §12 Tests | §12.3 **ajustada al código**; las demás, objetivo cubierto en parte por los ficheros reales. |
>
> Los tests reales están en `apps/web/src/**/*.test.ts` (y `identity/*.test.ts`, `scripts/*.test.ts`) y los
> ejecuta la CI.

Documentos relacionados: [`./game-loop.md`](./game-loop.md) · [`./overview.md`](./overview.md) · [`../specs/websocket-protocol.md`](../specs/websocket-protocol.md) · [`../specs/movement.md`](../specs/movement.md) · [`../specs/player.md`](../specs/player.md) · [`../testing/strategy.md`](../testing/strategy.md)

---

## 1. Principio rector

> **Estado: se cumple.** El cliente sólo envía intenciones y dibuja lo que replica. Las que hoy emite la
> interfaz son `unit.move`, `unit.garrison` (clic sobre la zona urbana de una ciudad con una unidad
> seleccionada), `unit.ungarrison` (botón del HUD) y `session.view` (al desplazar la cámara a otro chunk,
> §7.4.1); `GameClient` tiene también `cancelMove`, que ninguna parte de la interfaz llama.

El cliente es un **terminal de observación e intención**. Envía intenciones (`unit.move`, `unit.cancel_move`, `session.view`) y renderiza una réplica de solo lectura de la verdad que emite el Game Server en Go. No calcula posiciones finales, ni HP, ni recursos, ni resultados de combate, ni ETAs, ni paths: *client sends intent, server determines truth*.

La única cosa que el cliente calcula por su cuenta y que el servidor no conoce son **píxeles**. El servidor jamás maneja píxeles; la proyección isométrica es responsabilidad exclusiva del cliente.

Corolario operativo: cualquier función del cliente que produzca un número que después se envíe al servidor debe producir **coordenadas de mundo en tiles enteros** (`int32`), nunca píxeles.

---

## 2. Las tres capas

> **Estado: las capas existen; su forma interna es objetivo.** En el código la capa 1 es `src/net`
> (`client.ts`, `auth.ts`), la 2 es `src/state` (`world.ts`, `interpolation.ts`), la 3 es `src/render`
> (`iso.ts`, `reconciler.ts`, `scene.ts`) y React vive en `app/` y `src/components`. Las reglas de dependencia
> de la tabla se cumplen con esos nombres: `src/state` no importa ni Pixi ni la red, y `src/render` no envía
> nada (la escena devuelve los clics a React por *callbacks*). No existen `ClockSync`, la cola de comandos
> pendientes ni el control de `seq` como piezas separadas: ver §3.3–§3.7. Fuera de las tres capas, el servidor
> de Next.js pone las cabeceras de seguridad de la web —una `Content-Security-Policy` con nonce por petición
> desde `middleware.ts` y las fijas desde `next.config.mjs`— y por eso la página se renderiza en cada petición;
> la política y cómo comprobarla están en
> [../operations/deployment.md](../operations/deployment.md#24-cabeceras-de-seguridad).

```mermaid
flowchart TB
  subgraph L1["Capa 1 — Transporte y estado de red (src/net)"]
    WS["GameSocket<br/>WebSocket + backoff + jitter"]
    PQ["Cola de comandos pendientes<br/>(requestId, token bucket)"]
    CK["ClockSync<br/>offset cliente↔servidor"]
    SQ["Control de seq<br/>(monótono por conexión)"]
  end

  subgraph L2["Capa 2 — Store del mundo (src/world)"]
    RD["Reducers de mensajes<br/>snapshot + deltas"]
    ST["worldStore (Zustand)<br/>REPLICADO · SOLO LECTURA"]
    MV["Modelo de movimiento<br/>polilínea temporizada"]
  end

  subgraph L3["Capa 3 — Render (src/render)"]
    PX["PixiJS 8 · escena isométrica"]
    CM["Cámara · culling · picking"]
    IN["Interpolación + reconciliación<br/>(renderPosition, fuera del store)"]
  end

  RE["React 19 — HUD, menús, formularios, auth"]

  WS --> RD --> ST
  PQ --> WS
  CK --> IN
  SQ --> WS
  ST -->|"lectura por frame (getState)"| IN --> PX
  ST -->|"suscripción por selector"| RE
  RE -->|"intención de usuario"| PQ
  CM -->|"tile pickeado (int32)"| PQ
  CM -->|"centro de vista (chunk)"| PQ
```

Reglas de dependencia, verificadas en revisión de código:

| Capa | Puede importar de | **No** puede importar de |
|---|---|---|
| `src/net` | `@empires-online/protocol`, `src/lib` | `src/world`, `src/render`, `src/ui` |
| `src/world` | `src/net` (tipos), `@empires-online/protocol` | `src/render`, `pixi.js`, cualquier API de DOM |
| `src/render` | `src/world` (lectura), `pixi.js` | `src/net` (nunca envía directamente), `src/ui` |
| `src/ui` (React) | `src/world`, `src/net` (fachada de comandos) | internals de `src/render` |

La capa 2 no conoce píxeles. La capa 3 no conoce WebSockets. La capa 1 no conoce ni tiles ni sprites: solo *envelopes*.

---

## 3. Capa 1 — Transporte y estado de red

### 3.1 Envelopes y versión

> **Estado: existe, con dos diferencias.** `GameClient.handleRaw` valida **todo** mensaje entrante con
> `v1.parseServerMessage` (Zod) también en producción, no sólo el envelope: lo que no valida, incluido un
> `type` desconocido, se descarta y se notifica por `onError` sin cerrar la sesión. Y además de los tipos de
> abajo el cliente emite `unit.garrison` y `unit.ungarrison` (ADR-017).

El cliente habla **protocolo WebSocket v1** sobre WSS, JSON UTF-8, con `"v": 1` explícito en cada mensaje.

- Cliente → servidor: `{ v, type, requestId, payload }`, con `requestId` = UUIDv4 obligatorio en comandos.
- Servidor → cliente: `{ v, type, seq, ts, requestId?, payload }`, con `seq` = uint64 monótono **por conexión** y `ts` = epoch ms del servidor.

Tipos que el cliente **emite** en v1: `session.hello`, `session.ping`, `session.view`, `unit.move`, `unit.cancel_move`. Tipos que el cliente **consume**: `session.welcome`, `session.pong`, `system.error`, `world.snapshot`, `entity.spawn`, `entity.update`, `entity.despawn`, `city.update`, `territory.update`, `unit.move.accepted`, `unit.move.rejected`, `unit.movement.started`, `unit.movement.completed`, `unit.movement.cancelled`. Cualquier `type` desconocido se registra y se descarta sin romper la sesión (compatibilidad hacia adelante).

Los tipos TypeScript y los validadores se importan de `@empires-online/protocol` (Zod es la fuente de verdad del protocolo). El cliente validará con Zod **todo** mensaje entrante en desarrollo (`process.env.NODE_ENV !== 'production'`); en producción validará solo el envelope y confiará en el `type` para el *narrowing*, porque el coste de validar un `world.snapshot` completo por conexión es medible. Las variables `EO_*` son del servidor y **no** llegan al navegador.

Asimetría del protocolo que el cliente debe conocer, porque está implementada así en los esquemas: los mensajes **cliente→servidor son estrictos** (`additionalProperties: false`; un campo de más se rechaza), mientras que los **servidor→cliente no lo son**, para poder añadir campos opcionales sin romper clientes antiguos. Por eso descartar un `type` desconocido es seguro, pero enviar un campo extra no lo es.

### 3.2 Handshake

> **Estado: ajustada al código** (`src/net/client.ts`, `src/net/auth.ts`). Un handshake fallido llega sólo
> como código de cierre, sin `system.error` ([ADR-019](../decisions/ADR-019-handshake-failure-close-code.md)).

1. React pide un **game ticket** (JWT HS256, TTL **60 s**, `aud: "game-server"`). El ticket es de un solo uso: su `jti` se consume en Redis del lado servidor.
2. `GameSocket` abre `<ws|wss>://<host>/ws`.
3. Primer mensaje, **antes de 5 s** o el servidor cierra con `4408`: `session.hello { ticket }`.
4. El servidor responde `session.welcome` con `{ sessionId, playerId, serverTimeMs, tickDurationMs, heartbeatIntervalMs, world: { width, height, chunkSize } }`; a partir de ahí llega `world.snapshot` y luego deltas.

Consecuencia de diseño: **el ticket nunca se cachea**. Con TTL de 60 s, cada intento de (re)conexión pide un ticket nuevo. Un reintento de reconexión es siempre `fetch ticket → open socket → session.hello`.

> **De dónde sale el ticket.** De `apps/web`, en el mismo origen que la página
> ([ADR-018](../decisions/ADR-018-identity-store-and-ticket-issuer.md)). El alta (`POST /api/auth/register`) y el
> login (`POST /api/auth/login`) responden con el primer ticket y dejan una cookie de sesión `HttpOnly`; cada
> reconexión pide el siguiente a `POST /api/auth/ticket`, que sólo necesita esa cookie. El cliente no guarda la
> contraseña: `src/net/auth.ts` (`ticketProvider`) usa el ticket del alta para la primera conexión y la cookie
> para las demás. El código de servidor —almacén de identidad, `scrypt`, firma del ticket— vive en
> `apps/web/src/server/`, bajo `server-only`, y nunca llega al bundle del navegador.

> **Entrar, recargar y salir** (2026-11-03). Al cargar, la página no enseña el formulario: pide un ticket con la
> cookie (`resumeSession` en `src/net/auth.ts`) mientras dice «Recuperando tu sesión…». Con la cookie viva conecta
> directamente con ese ticket; con `401` enseña el formulario; cualquier otro fallo (red, `429`, `500`) también
> enseña el formulario, con «No se pudo recuperar la sesión (código): entra de nuevo.», porque no prueba que la
> sesión haya muerto. El intento es uno solo aunque Strict Mode monte la página dos veces. El botón «Salir» del
> HUD llama primero a `POST /api/auth/logout` y, sólo cuando responde `204`, cierra el WebSocket con `1000`,
> vacía el store y vuelve al formulario; si el logout falla, la partida sigue y el HUD muestra «No se pudo cerrar
> la sesión: inténtalo de nuevo.», porque con la cookie viva una recarga volvería a entrar. Cerrar el WebSocket
> es una desconexión normal: la ciudad sigue el camino de [SPEC-PRESENCE](../specs/presence.md) hacia
> `OFFLINE_PENDING` y `PROTECTED`. Otra pestaña con la misma cookie sigue conectada hasta su próxima reconexión,
> que ya no consigue ticket y la lleva al formulario (§3.3). Tests: `src/net/auth.test.ts`.

### 3.3 Reconexión: backoff exponencial con jitter

> **Estado: objetivo.** Lo que hace hoy `GameClient` (`src/net/client.ts`), sin módulo `backoff.ts`:
>
> - Retardo del intento `n` = `min(500 · 2^n, 30 000)` ms **más** un jitter uniforme de hasta el 30 % de ese
>   valor (no *full jitter*). Constantes `BASE_BACKOFF_MS = 500` y `MAX_BACKOFF_MS = 30 000`. El contador
>   vuelve a 0 con cada `session.welcome`.
> - Cada intento pide un ticket nuevo (`ticketProvider`: el del alta o el login la primera vez, después
>   `POST /api/auth/ticket` con la cookie). Si pedirlo falla por red o con `429`/`500`, notifica
>   `UNAUTHORIZED` y programa otro intento con el mismo backoff. Si `/api/auth/ticket` responde `401` o `403`
>   —la sesión web caducó o se cerró— el error lleva `code` `UNAUTHORIZED`/`FORBIDDEN` (`AuthError`) y el
>   cliente **no reintenta**: pasa a `closed` y la página vuelve al formulario de entrada con «Tu sesión ha
>   caducado o ya no es válida. Vuelve a entrar.», también si la sesión caduca a mitad de una reconexión.
> - Política por código: un cierre pedido por el propio cliente (`disconnect`) no reconecta; `4401` y `4403`
>   **no reconectan** —el estado pasa a `closed` y la página vuelve al formulario de entrada con el error—;
>   cualquier otro código, incluidos `4400`, `4408`, `4429` y `4500`, reconecta con el backoff normal.
> - No hay `RECONNECT_*` ni `PRESENCE_GRACE_MS`, y `4429` no arranca en el máximo.
>
> Lo que la tabla de abajo pide y el código no hace: reintentar `4401` con un ticket nuevo antes de volver al
> login, un único reintento para `4400` y el arranque de `4429` en el máximo.

Los parámetros de reconexión son constantes del cliente en `src/net/backoff.ts`. **No son valores de gameplay** y por tanto no pertenecen a la superficie de configuración `EO_*`; se eligen anclados a constantes reales del servidor:

| Constante | Valor | Justificación |
|---|---|---|
| `RECONNECT_BASE_MS` | 250 | Suficientemente rápido para que varios intentos quepan dentro de la ventana de gracia de presencia. |
| `RECONNECT_FACTOR` | 2 | Backoff exponencial clásico. |
| `RECONNECT_MAX_MS` | 15000 | Igual al intervalo de ping del servidor (15 s): no tiene sentido reintentar más lento que el latido del transporte. |
| `PRESENCE_GRACE_MS` | 30000 | Espejo de `EO_PRESENCE_TTL_SECONDS = 30`. Reconectar dentro de esta ventana evita la transición a `OFFLINE_PENDING`. |

Retardo del intento `n` (0-indexado), **full jitter**:

```ts
const delayMs = Math.random() * Math.min(
  RECONNECT_MAX_MS,
  RECONNECT_BASE_MS * Math.pow(RECONNECT_FACTOR, attempt),
);
```

El jitter completo (uniforme en `[0, cap]`, no `cap/2 + rand`) es deliberado: evita el *thundering herd* de miles de clientes reconectando en fase tras un reinicio del Game Server.

Política por código de cierre:

| Código | Significado | Acción del cliente |
|---|---|---|
| `1000` / `1001` | Cierre normal / navegación | No reconectar si el cierre lo inició el cliente. |
| `1006` | Cierre anómalo (red) | Reconectar con backoff. |
| `4400` | Mensaje inválido | Bug del cliente. Log en `error`, un solo reintento, y reporte en HUD. |
| `4401` | No autenticado | Ticket expirado o inválido: pedir ticket nuevo y reintentar. Dos fallos seguidos → volver al flujo de login. |
| `4403` | No autorizado | **No** reconectar. Estado terminal, mensaje explícito al usuario. |
| `4408` | Timeout de handshake | Reconectar con backoff (probable ticket llegado tarde). |
| `4429` | Rate limited | Reconectar arrancando el backoff ya en `RECONNECT_MAX_MS`. Indica bug de emisión en el cliente: el servidor **cierra en cuanto se agota el bucket**, sin tolerancia progresiva. Log en `warn`. |
| `4500` | Error interno del servidor | Reconectar con backoff. Causa más probable: **la cola de salida de la sesión se llenó** porque el cliente no consumía al ritmo del servidor (`EO_WS_OUTBOUND_QUEUE_SIZE`, 256 mensajes). Si se repite, el problema es de rendimiento del cliente, no de red. |

Al reconectar, `seq` **se reinicia** (es monótono por conexión, no por jugador): `lastSeq` vuelve a `null` y el store se reemplaza íntegramente con el `world.snapshot` de la nueva sesión.

### 3.4 Control de `seq` y detección de huecos

> **Estado: objetivo.** Hoy `GameClient` guarda el último `seq` como `number` (el esquema Zod lo declara
> `z.number().int().min(0)`, no `bigint`) y **descarta** cualquier mensaje con `seq` menor o igual, salvo
> `session.welcome`, que lo reinicia. No detecta huecos ni resincroniza: un hueco pasaría inadvertido. Al
> reconectar no vacía el store; el `world.snapshot` de la nueva sesión reemplaza unidades, ciudades y
> territorios y fusiona el terreno (§4.3), así que el efecto es el mismo salvo para el terreno, que sigue
> en memoria.

`seq` es monótono creciente por conexión. Como el transporte es TCP/WSS ordenado, un hueco (`seq !== lastSeq + 1n`) no puede deberse a reordenamiento: significa pérdida real de un delta. Un cliente que sigue aplicando deltas sobre un estado con un hueco diverge silenciosamente, que es el peor fallo posible en un sistema autoritativo.

Política MVP: **ante un hueco, resincronizar por reconexión**. El protocolo v1 no define un mensaje de resincronización a petición del cliente: un `world.snapshot` llega al abrir la sesión, como respuesta a `session.view` y, desde E31, al vencido tras `city.fallen`, con su ciudad refundada. Ante un hueco, por tanto, el cliente cierra el socket con `1000`, limpia el store y ejecuta el flujo de reconexión inmediatamente (sin backoff en el primer intento, porque no es un fallo de red). El evento se cuenta y se registra: un hueco recurrente es un bug de servidor que debe verse.

Se usa `bigint` para `seq`, no `number`: es `uint64` en el protocolo (`seq` monótono por conexión) y `Number.MAX_SAFE_INTEGER` no lo cubre.

### 3.5 Cola de comandos pendientes y `requestId`

> **Estado: objetivo; no existe cola.** `GameClient.send` genera un `requestId` UUIDv4 nuevo por comando
> (`crypto.randomUUID()`) y lo envía si la sesión está `ready`; si no, **descarta** el comando y lo notifica
> con `INTERNAL_ERROR`, a propósito, para no reproducir órdenes viejas tras reconectar. No correlaciona
> respuestas por `requestId`, no reenvía nada, no tiene *token bucket* ni comprueba el tamaño antes de enviar.
>
> Lo que sí ha cambiado del lado servidor respecto al punto 2: un duplicado del mismo `requestId` **sí** recibe
> la respuesta original cuando la hubo (I-5, `TestUnDuplicadoTrasReconectarRecibeLaRespuestaOriginal`), y
> la reserva en Redis es `SET NX` con TTL de 300 s ([ADR-014](../decisions/ADR-014-command-idempotency.md)).

`PendingCommands` cumple tres funciones:

1. **Correlación.** Cada comando se guarda por `requestId` con su `type`, `payload`, `createdAtMs` y `sentAtMs`. Las respuestas correlacionadas (`unit.move.accepted`, `unit.move.rejected`, `system.error` con `requestId`) resuelven la entrada. Las respuestas del servidor sin `requestId` son deltas de mundo y no tocan la cola.
2. **Idempotencia en reintentos.** Un comando reenviado tras una reconexión conserva **el mismo `requestId`**. El servidor reserva ese `requestId` en Redis con `SET NX` y TTL 300 s antes de ejecutar; si ya estaba reservado, no lo re-ejecuta y le **reemite la respuesta original** si la hubo (I-5). Generar un `requestId` nuevo al reintentar sería un bug: duplicaría órdenes. La contrapartida que el cliente debe asumir: si el original todavía no había respondido, el reenvío no recibe nada, así que la entrada de la cola debe caducar por tiempo, no esperar indefinidamente una confirmación. Y si Redis no responde, el servidor **ejecuta igualmente** el comando: prefiere jugar a bloquear al jugador.
3. **Respeto del rate limit.** El cliente mantiene su propio *token bucket* de **20 msg/s con burst 40**, espejo de `EO_WS_RATE_LIMIT_PER_SECOND` / `EO_WS_RATE_LIMIT_BURST`. Nunca debe provocar un cierre `4429`: si el bucket está vacío, el comando espera en la cola. Igualmente, antes de enviar se comprueba que el JSON serializado no supere **16384 bytes** (`EO_WS_MAX_MESSAGE_BYTES`); un comando que lo supere se rechaza localmente como bug, no se envía.

Reglas de caducidad, distinguiendo dos situaciones:

- **Comandos en vuelo** (ya enviados, sin respuesta cuando cayó el socket): se reenvían tras `session.welcome`, con el mismo `requestId`. Es seguro y necesario: puede que el servidor los ejecutara y perdiéramos la respuesta.
- **Comandos creados con el socket caído**: se encolan y se envían al reconectar **solo si** la reconexión completa dentro de `PRESENCE_GRACE_MS` (30 s). Pasada esa ventana, una orden de movimiento emitida hace medio minuto ya no representa la intención del jugador: se descarta y el HUD lo informa. El invariante "una unidad tiene como máximo un movimiento `ACTIVE`, y una nueva orden cancela la anterior" hace que reproducir órdenes rancias sea semánticamente válido pero jugablemente sorprendente; se prefiere descartar.

Tamaño máximo de la cola: 64 entradas. Al desbordar se descarta la más antigua y se registra en `warn`.

### 3.6 Errores

> **Estado: objetivo.** Hoy `system.error` y `unit.move.rejected` dejan `{ code, message }` en
> `lastError` del store y la página lo muestra encima del mapa, al pie, durante 8 s (`src/ui/errorTimeout.ts`; desde
> el 2026-12-01: antes iba en un pie que el lienzo tapaba y no caducaba); los avisos del transporte
> (`onError`: mensaje que no valida, comando sin conexión, cierre `4401`, ticket rechazado) se muestran en el
> formulario de entrada: un `UNAUTHORIZED` del transporte se traduce a una frase para el jugador («Tu sesión ha
> caducado o ya no es válida. Vuelve a entrar.») y el resto sale con su código. No hay más tratamiento por grupo
> de códigos, ni toasts, ni reversión de feedback optimista (no lo hay).
> Lo que sí se cumple: ninguna decisión del cliente mira el texto del mensaje.

`system.error` llega con `{ code, message, requestId?, details? }`. **La lógica del cliente conmuta siempre sobre `code`, nunca sobre `message`.** El texto humano es para el log y, traducido, para el HUD.

Mapeo de códigos a comportamiento de UI. Son los **22 códigos** del catálogo cerrado que exporta `@empires-online/protocol` y que un contract test en Go verifica contra `internal/protocol/codes.go`:

| Grupo | Códigos | Tratamiento |
|---|---|---|
| Sesión | `UNAUTHORIZED`, `FORBIDDEN` | Terminal: cerrar sesión de juego, volver a login. |
| Protocolo | `INVALID_MESSAGE`, `UNSUPPORTED_VERSION`, `MESSAGE_TOO_LARGE` | Bug del cliente: log `error`, banner de "versión incompatible" para `UNSUPPORTED_VERSION`. |
| Presión | `RATE_LIMITED` | Frenar emisión, no reintentar en bucle. |
| Orden de movimiento | `UNIT_NOT_FOUND`, `UNIT_NOT_OWNED`, `UNIT_NOT_MOVABLE`, `UNIT_DEAD`, `UNIT_GARRISONED`, `INVALID_TARGET`, `TARGET_OUT_OF_BOUNDS`, `TARGET_NOT_WALKABLE`, `PATH_NOT_FOUND`, `PATH_TOO_LONG` | Feedback puntual sobre el cursor/tile; revertir cualquier indicación optimista de la UI. |
| Dominio | `CITY_NOT_FOUND`, `CITY_PROTECTED`, `TREATY_REQUIRED`, `POPULATION_LIMIT_REACHED` | Mensaje contextual en el panel correspondiente. |
| Genéricos | `INTERNAL_ERROR`, `NOT_IMPLEMENTED` | Toast genérico; `NOT_IMPLEMENTED` además oculta el control que lo provocó. |

### 3.7 Sincronización de reloj

> **Estado: objetivo.** Hoy `GameClient` mantiene un único `clockOffsetMs` sobre `Date.now()` (no sobre el
> reloj monótono): lo fija el `session.welcome` (`serverTimeMs − now`) y lo recalcula cada `session.pong` con
> el estimador de medio RTT (`serverTimeMs + rtt/2 − now`), sin ventana de muestras, sin elegir la de RTT
> mínimo y sin suavizado. Envía `session.ping` cada `heartbeatIntervalMs` del `welcome` (10 s por defecto,
> `EO_PRESENCE_HEARTBEAT_SECONDS`), sin ráfaga inicial. `serverTimeMs()` es lo que reciben la escena y el
> reconciliador; no hay `quality()` y se interpola desde el primer frame. Los saltos que produce un cambio de
> desfase los absorbe el reconciliador (§5.3).

Todo instante del dominio viaja en **epoch milliseconds del servidor**: el `ts` del envelope, el `start_time_ms` y el `arrival_time_ms` de los movimientos, los `tMs` de la polilínea. El reloj de pared del cliente (`Date.now()`) puede estar desviado minutos y además salta (ajustes NTP, suspensión). Interpolar contra él produce unidades que van adelantadas o atrasadas de forma permanente.

`ClockSync` mantiene un **offset estimado** entre el reloj monótono local y el reloj del servidor:

```ts
// t0: monotónico local al enviar session.ping
// t1: envelope.ts del session.pong (epoch ms del servidor)
// t2: monotónico local al recibir
const rttMs    = t2 - t0;
const offsetMs = t1 - (t0 + t2) / 2;   // estimador NTP simple
```

- Base monotónica: `performance.timeOrigin + performance.now()`, no `Date.now()`. Así el offset no salta si el usuario cambia la hora del sistema.
- Se mantiene una ventana deslizante de 8 muestras y se adopta el `offsetMs` de la muestra con **RTT mínimo** (el mínimo RTT es el menos contaminado por encolado). Ese valor se aplica con suavizado exponencial para no producir saltos visuales.
- Frecuencia de muestreo: `session.ping` cada **15 s**, alineado con el ping del transporte; ráfaga de 3 pings al arrancar la sesión para converger rápido.
- Cada mensaje servidor→cliente lleva `ts`, así que además se usa como límite inferior: `serverNow()` nunca puede quedar por detrás del `ts` del último mensaje recibido.

API expuesta a la capa de render:

```ts
interface ClockSync {
  serverNowMs(): number;  // epoch ms del servidor, estimado, monótono
  rttMs(): number;
  offsetMs(): number;
  quality(): 'UNSYNCED' | 'COARSE' | 'GOOD';
}
```

Mientras `quality() === 'UNSYNCED'` (antes del primer `session.pong`), el render dibuja las unidades en su `authoritativePosition` discreta, sin interpolar. Interpolar con un offset desconocido es peor que no interpolar.

---

## 4. Capa 2 — Store del mundo

### 4.1 Naturaleza del store

> **Estado: existe en lo esencial.** `useWorldStore` (`src/state/world.ts`, Zustand) es una réplica de sólo
> lectura que sólo cambia por `applyServerMessage` (y `applyWelcome` / `applySnapshot`, que ella llama), y no
> hay predicción de movimiento. Diferencias: también guarda la selección (`selectedUnitId`, `selectUnit`) y el
> último error (`lastError`), porque no hay `uiStore` separado; y `reset()` existe pero la reconexión no lo
> llama (§3.4). Desde 2026-10-27 **un delta cuesta lo que cambia**: los mapas de entidades son de referencia
> estable y se mutan en sitio, cada entidad es un objeto inmutable que se reemplaza entero, y cada `set` que
> toca el mundo publica en `changes` qué ids tocó (§4.2). Antes, cada `entity.update` copiaba el `Map` de
> unidades entero.

`worldStore` (Zustand) contiene **estado autoritativo replicado y de solo lectura**. Su única vía de escritura es el reductor que consume mensajes del servidor:

```ts
// src/world/worldStore.ts
export const useWorldStore = create<WorldState>()(/* ... */);

// ÚNICA función que muta el store. No se exportan setters granulares.
export function applyServerMessage(msg: ServerEnvelope): void;
export function resetWorld(reason: ResetReason): void;   // reconexión / hueco de seq
```

No existe `setUnitPosition`, ni `moveUnitLocally`, ni ninguna forma de predicción del lado cliente que escriba estado del mundo. El MVP **no hace predicción de movimiento**: al pulsar sobre un tile no se mueve nada hasta que llega `unit.move.accepted` + `unit.movement.started`. Con `baseMsPerTile = 600 ms` para `VILLAGER` y un tick de 100 ms, la latencia percibida de arranque es aceptable y evita toda la complejidad de rollback. Predicción optimista: **Fuera de MVP**.

El estado *de interfaz* (selección de unidades, panel abierto, hover) vive en un store distinto, `uiStore`. Mezclarlos haría imposible el `resetWorld` limpio de la reconexión.

### 4.2 Forma del estado

> **Estado: objetivo en la forma; ajustado en el terreno.** El estado real es `{ playerId, sessionId, world,
> tick, units, cities, territories, terrain, changes, selectedUnitId, lastError }`: sin `connection` (el estado
> de la conexión lo lleva `GameClient` y la página) ni `view`. Cada unidad es un `UnitView` con `x`, `y` (la
> posición autoritativa consolidada), `movement`, `cityId` y `garrisonCityId`; el terreno es un `Map` por
> clave `"cx:cy"` con los bytes ya decodificados. Lo que dicen los dos párrafos sobre cómo llega el terreno —una
> vez por sesión (`NeedsTerrain` / `MarkTerrainSent`), fusionado y nunca borrado por un snapshot— es exacto.
>
> Los cuatro mapas se exponen como `ReadonlyMap` y son **los mismos objetos durante toda la pestaña**: un
> snapshot o un `reset` los vacían y rellenan en sitio. Por eso su referencia no sirve para detectar cambios;
> lo que se compara es `changes: WorldChanges` —`revision` creciente, `all` (snapshot, welcome, reset), los
> ids de `units`, `cities` y `territories` tocados (en `units`, también la unidad que entra y la que sale de la
> selección) y `terrain` (llegaron chunks)—, que se reemplaza en cada `set` que toca el mundo y no en los que
> sólo dejan `lastError`. Medido en `src/state/world.perf.test.ts` (informativo, 2 000 unidades y 1 000
> `entity.update`): unos 4 µs por delta frente a 133–145 µs cuando se copiaba el mapa.

Los identificadores siguen los tipos del paquete de protocolo: `EntityId` es un **entero positivo** (`number`, acotado a `Number.MAX_SAFE_INTEGER`) para unidades, ciudades, movimientos y territorios; `Uuid` es un **string** y se usa para `playerId` y `sessionId`. No hay ids de entidad como cadena.

```ts
type UnitStatus = 'IDLE' | 'MOVING' | 'GARRISONED' | 'HIDDEN' | 'DEAD';

type EntityId = number;   // entero >= 1
type Uuid = string;

interface Waypoint { readonly x: number; readonly y: number; readonly tMs: number }

interface ActiveMovement {
  readonly movementId: EntityId;
  readonly startTimeMs: number;    // epoch ms del servidor
  readonly arrivalTimeMs: number;  // epoch ms del servidor
  readonly waypoints: readonly Waypoint[];  // [0] = origen con tMs = 0
}

interface UnitState {
  readonly id: EntityId;
  readonly ownerId: Uuid;
  readonly unitType: 'VILLAGER';
  readonly status: UnitStatus;
  readonly hp: number;
  /** Verdad del servidor: tile entero. Nunca se escribe desde el render. */
  readonly authoritativePosition: { readonly x: number; readonly y: number };
  readonly movement: ActiveMovement | null;
}

interface WorldState {
  readonly connection: {
    status: 'IDLE' | 'AUTHENTICATING' | 'CONNECTING' | 'HANDSHAKING' | 'READY' | 'RECONNECTING' | 'FATAL';
    attempt: number;
    lastSeq: bigint | null;
    lastCloseCode: number | null;
  };
  readonly self: { sessionId: Uuid; playerId: Uuid; cityId: EntityId | null } | null;
  readonly world: { width: number; height: number; chunkSize: number } | null;  // de session.welcome
  readonly units: ReadonlyMap<EntityId, UnitState>;
  readonly cities: ReadonlyMap<EntityId, CityState>;        // incluye presenceState
  readonly territories: ReadonlyMap<EntityId, TerritoryState>;
  readonly chunks: ReadonlyMap<number, ChunkTerrain>;       // clave = chunkId
  readonly view: { centerX: number; centerY: number };      // tiles, no píxeles
}
```

`ChunkTerrain` guarda los **1024 bytes** de un chunk 32×32, con `TerrainType` como `uint8` (`GRASSLAND` 0, `FOREST` 1, `HILL` 2, `MOUNTAIN` 3, `WATER` 4, `ROAD` 5). Disposición fila-mayor; índice dentro del chunk: `(y % chunkSize) * chunkSize + (x % chunkSize)`. Identificación: `chunkX = x / chunkSize`, `chunkY = y / chunkSize`, `chunkId = chunkY * chunksPerRow + chunkX`, con `chunksPerRow = width / chunkSize = 16` en la configuración por defecto (512 / 32), 256 chunks en total. El `chunkSize`, el ancho y el alto llegan en `session.welcome.payload.world`: el cliente **no** los codifica como constantes ni asume desplazamientos de bits sobre 32.

**Cómo llega el terreno, con exactitud.** El protocolo v1 sí transporta terreno: `world.snapshot.payload` es `{ serverTimeMs, tick, chunks[], terrain[], units[], cities[], territories[] }`, y cada entrada de `terrain[]` lleva sus `chunkSize*chunkSize` bytes **codificados en base64**. Dos consecuencias para el cliente:

- El terreno de un chunk se envía **una sola vez por sesión**. El servidor recuerda qué chunks ya lo recibieron (`NeedsTerrain` / `MarkTerrainSent`) y los filtra de los snapshots siguientes, porque el terreno es inmutable. Por tanto un `world.snapshot` posterior puede traer `terrain: []` y eso **no** significa que el terreno haya desaparecido: el reducer debe **conservar** los `ChunkTerrain` ya conocidos y reemplazar solo entidades. Es la única excepción a la regla "un snapshot reemplaza" de §4.3.
- Tras una reconexión el servidor no recuerda nada, así que el primer snapshot de la nueva sesión vuelve a traer todo el terreno del área. Como `resetWorld` vacía los chunks, el cliente queda coherente sin trabajo extra.

Volumen: con `EO_INTEREST_RADIUS_CHUNKS = 2` el área son 5×5 = 25 chunks = 25 600 bytes en crudo, unos 34 KB en base64. Eso excede `EO_WS_MAX_MESSAGE_BYTES` (16384), pero ese límite se aplica a los mensajes **entrantes** al servidor, no a los que él emite, así que el snapshot inicial viaja entero. El diseño del cliente es en cualquier caso independiente del troceado: `ChunkTerrain` se llena chunk a chunk y el render reacciona a cada chunk completo que llega. Ver [`../specs/websocket-protocol.md`](../specs/websocket-protocol.md).

### 4.3 Reducers

> **Estado: el efecto de cada mensaje existe; los reducers separados, no.** Un único `switch` en
> `applyServerMessage` hace lo que dice la tabla para el snapshot, `entity.*`, `city.update`,
> `territory.update` (que trae el territorio completo y por eso **añade** uno desconocido) y
> `unit.movement.*`. Diferencias: `entity.update` sobre una entidad desconocida se ignora sin contarse; no hay
> cola que resolver, así que `unit.move.accepted` no hace nada y `unit.move.rejected` y `system.error` sólo
> dejan `lastError`; `unit.movement.cancelled` deja además la unidad en `IDLE`; y `session.pong` lo consume
> `GameClient`, no el store. Cada caso muta su entrada del mapa y publica en `changes` el id tocado (§4.2); un
> delta sobre una entidad desconocida no publica nada. Tests: `src/state/world.test.ts` (también qué ids
> señala cada mensaje y que el mapa y las entidades no tocadas conservan su objeto).

Un reducer puro por familia de mensajes, todos con firma `(state, payload, envelope) => state`:

| Mensaje | Efecto sobre el store |
|---|---|
| `session.welcome` | Fija `self` (`sessionId`, `playerId`), guarda `tickDurationMs`, `heartbeatIntervalMs` y las dimensiones del mundo (`width`, `height`, `chunkSize`), pasa `connection.status` a `READY` y resetea `lastSeq`. |
| `world.snapshot` | **Reemplaza** unidades, ciudades y territorios del área de interés: no hace *merge*, un snapshot es una verdad completa del área. Los chunks de terreno son la excepción: se **fusionan**, porque el servidor envía el terreno de cada chunk una sola vez por sesión (§4.2). |
| `entity.spawn` | Inserta la entidad. Si ya existía, la reemplaza (idempotencia). |
| `entity.update` | Aplica campos cambiados. Si la entidad no existe, **se ignora** y se cuenta: es señal de un hueco o de una entidad fuera del área de interés. |
| `entity.despawn` | Elimina la entidad. Elimina también su registro de render (la capa 3 lo detecta por diferencia). El `reason` (`OUT_OF_INTEREST`, `DEAD`, `GARRISONED`, `HIDDEN`, `REMOVED`) distingue "salió de mi vista" de "murió": solo el segundo justifica un efecto visual. |
| `city.update` | Actualiza la ciudad, incluido `presence_state` (`ONLINE` / `OFFLINE_PENDING` / `PROTECTED`). El cliente solo observa; nunca decide el estado. |
| `territory.update` | Actualiza el rectángulo (`min_x`, `min_y`, `max_x`, `max_y`) y su control. |
| `unit.move.accepted` | Resuelve el `requestId` en la cola. **No** cambia posiciones. |
| `unit.move.rejected` | Resuelve el `requestId` con el `code` de error. Revierte feedback optimista de UI. |
| `unit.movement.started` | Fija `unit.movement` con `{ movementId, path, startTimeMs, arrivalTimeMs, target }` y pasa `status` a `MOVING`. |
| `unit.movement.completed` | Fija `authoritativePosition` a `finalPosition`, limpia `movement`, `status` a `IDLE`. |
| `unit.movement.cancelled` | Limpia `movement` y fija `authoritativePosition` a `stoppedAt`. El `reason` (`REPLACED`, `CANCELLED_BY_PLAYER`, `PATH_BLOCKED`, `UNIT_DEAD`, `SERVER`) decide si se avisa al jugador: `REPLACED` es rutina —su propia orden nueva canceló la anterior— y no merece toast. |
| `session.pong` | No toca el mundo: alimenta `ClockSync`. |
| `system.error` | No toca el mundo salvo por la resolución de la cola de comandos. |

Los reducers son funciones puras en módulos sin dependencias de DOM ni de Pixi: son la parte del cliente más barata de testear y la que más se rompe en refactors.

### 4.4 Economía: órdenes, HUD y escena (SPEC-ECON-WOOD)

> **Estado (2026-10-27): implementado y con tests de lo puro**; la escena y el HUD, sin verificar en el
> navegador (se hace con un servidor vivo desde el checkout principal).

Lo que llega y cómo se guarda:

- `world.snapshot` trae `buildings[]` y cada ciudad con `stocks` y `production`; el store guarda los
  edificios en un mapa propio (`buildings`, de referencia estable como los demás) y señala en
  `changes.buildings` los ids que toca cada `building.spawn` o `building.update`. Una ciudad sin `stocks`
  (un servidor anterior a E1) vale `{ WOOD: 0 }`.
- `city.update` aplica `stocks` y `production` como el resto de campos opcionales: `production: null` es «deja
  de entrenar», no «sin cambio». `entity.update` aplica `status: WORKING` y `carrying`.
- `building.spawn` trae la vista completa y **añade** un edificio desconocido (como `territory.update`);
  `building.update` sobre uno desconocido se ignora.
- **Bosque** ([economy-forest.md](../specs/economy-forest.md)): `forests` guarda, por `forestKey(x, y)`, sólo los tiles
  que no están llenos. El snapshot la reemplaza entera; `forest.update` la cambia tile a tile, y con `regrowsAtMs`
  nulo saca el tile. Es aparte del terreno, que sigue inmutable: la escena la dibuja en su propia capa, encima del
  suelo, y la redibuja entera cuando `changes.forests` lo señala (son pocos tiles y cambian despacio).
- **Colina** ([economy-stone.md](../specs/economy-stone.md), desde E9): `hills` es el gemelo de `forests` para la
  piedra, con `hill.update` y `changes.hills`; la escena la dibuja en su propia capa (`paintHills`): roca clara con
  cascotes si está agotada, el mismo tono tanto más opaco cuanta menos piedra le queda. Una ciudad sin `STONE` en
  `stocks` (un servidor anterior a E9) vale 0, y un `city.update` sin `STONE` conserva la que había. `city.update`
  aplica también `era` y `advance` (`null`: el avance terminó), y `entity.update`, `carryingResource`.

Las decisiones del cliente son intenciones, puras y probadas en `src/state/economy.ts`:

| Decisión | Criterio | Por qué |
|---|---|---|
| Clic en el mapa con una unidad propia seleccionada | Sobre una casa de una ciudad **ajena** con un `WARRIOR` → `unit.demolish` (desde E8, [combat-siege.md](../specs/combat-siege.md) Q10); en el resto del bloque de una ciudad ajena con un `WARRIOR` → `unit.pillage` (desde E5, [combat-pillage.md](../specs/combat-pillage.md)); dentro del bloque de cualquier otra ciudad → `unit.garrison`; si no, sobre un tile `FOREST` (byte 1 del terreno ya cargado) o, desde E9, `HILL` (byte 2) con un `VILLAGER` → `unit.gather`, y el servidor decide por el terreno si es madera o piedra; en cualquier otro caso → `unit.move` (`decideTileOrder`). Con una `CARAVAN` seleccionada, ninguna orden (`none`, desde E15: la caravana no admite órdenes, [caravans.md](../specs/caravans.md) `RN-CARAVAN-003`). Desde E22, «con un `WARRIOR`» es «con una unidad que ataca» (`unitAttacks`, del catálogo de presentación): el guerrero y las cuatro de civilización ([civilization-units.md](../specs/civilization-units.md) `RN-CIVUNIT-005`). | Es la orden contextual de la referencia: el destino decide la orden. La zona urbana va primero porque es muralla: no hay bosque que recolectar ahí. Un aldeano que ya recolecta y recibe un clic en otro bosque cambia de bosque (RN-ECON-006); en hierba deja de recolectar (RN-ECON-003). |
| Botón «Casa» | Pide construir en el ancla del **primer hueco libre** de los ocho de alrededor del centro, en orden `(y, x)`, según los edificios que el store conoce (`firstFreeHouseTile`), sin pedir clic. Sin huecos, no envía nada. | Un clic en la zona urbana ya significa «guarnecerse»: pedir un segundo modo de clic sobre los mismos tiles añadiría un estado de interfaz para elegir entre ocho huecos equivalentes en este slice. Si otro encargo ocupa el hueco entre tanto, el servidor responde `INVALID_TARGET`. |
| Botón «Aldeano» | `city.train { VILLAGER }`; deshabilitado mientras `production` no es `null`. | El servidor respondería `CITY_BUSY`; deshabilitarlo ahorra el viaje, no decide nada. |
| Costes | **No** se muestran ni se comprueban en el cliente, salvo dos excepciones: el `title` del botón «Guerrero» dice su coste, y desde E9 el botón «Edad de Bronce» dice el suyo y se desactiva con lo que falta (`BRONZE_AGE_COST`, `advanceBlockReason`), porque la spec pide explicarlo (SPEC-ECON-STONE §6). | Viven en los catálogos del servidor (spec §4.5) y cambian sin tocar el cliente; el servidor responde `INSUFFICIENT_RESOURCES`. **Precisión (2026-11-04).** `BRONZE_AGE_COST` es una copia del catálogo de `internal/domain/advance`: si el servidor lo cambiara sin tocar el cliente, el botón podría desactivarse con recursos suficientes. Que el servidor mande el coste en el protocolo está pendiente. |

Desde E48 ([SPEC-CITY-SCALE](../specs/city-scale.md)) la ciudad es un bloque de 7 × 7 y un edificio ocupa un hueco
entero, pero viaja sólo con su ancla. La huella sale de la tabla del protocolo (`CITY_LAYOUT`, `cityRectContaining`,
`inUrbanBlock`), la misma que un test del servidor contrasta: `cityAt` y `buildingAt` (`src/state/economy.ts`) dicen
qué ciudad y qué edificio hay bajo un clic, y la reclamación de territorios usa la misma `cityAt`.

Desde E5, `city.update` aplica también `pillagedAtMs`, que sólo llega al dueño: mientras el último golpe de saqueo
sea de hace menos de cinco segundos (`pillageAlertActive`, medido con el reloj del servidor), el HUD muestra
«¡Están saqueando tu ciudad!» junto a la madera, y un temporizador lo apaga al caducar. Con un guerrero
seleccionado, un clic en una ciudad ajena ya no es guarnecerse: hoy no hay tratados en caliente (backlog Q-04),
así que esa guarnición sólo acababa en `TREATY_REQUIRED`.

Desde E8 ([combat-siege.md](../specs/combat-siege.md)), con un guerrero seleccionado, un clic sobre una casa de una
ciudad ajena es `unit.demolish` (`decideTileOrder` con `buildingAt`) y el resto de su bloque sigue siendo saquear. La
casa trae su vida (`hp`, `maxHp`) en la vista y en `building.update`, y la escena le pone una barra cuando está dañada,
como a una unidad herida; `building.destroyed` la quita del store y la escena la retira por su id. `city.update` aplica
`besiegedAtMs`, sólo para el dueño, y el HUD muestra «¡Están derribando tus casas!» durante cinco segundos
(`siegeAlertActive`). Con más población que límite, la población del HUD se pone en rojo (`overPopulationLimit`), y los
botones de entrenar se desactivan con el motivo en su `title` (`trainBlockReason`), también con la población al tope.

Desde E9 ([economy-stone.md](../specs/economy-stone.md)), un clic con un aldeano sobre una colina es recoger piedra. El
HUD suma la piedra junto a la madera y nombra la era en castellano (`eraLabel`). En la Edad de Piedra, sin avance en
curso, muestra el botón «Edad de Bronce» (`city.advance`), con su coste en el `title` o, desactivado, con lo que
falta (`advanceBlockReason`). Mientras la ciudad avanza, una cuenta atrás hasta `advance.completesAtMs` con el reloj
del servidor, y los botones de entrenar desactivados con «La ciudad está avanzando de era» (`trainBlockReason`). La
unidad seleccionada dice si lleva madera o piedra (`carryingResource`).

El HUD muestra la madera (y, desde E9, la piedra) de la ciudad propia, los botones y, mientras entrena, la cuenta atrás hasta
`production.completesAtMs` medida con el reloj del servidor (§3.7), refrescada una vez por segundo sólo
mientras hay producción. Los códigos `INSUFFICIENT_RESOURCES`, `CITY_BUSY`, `POPULATION_LIMIT_REACHED` e
`INVALID_TARGET` se muestran con un texto para personas (`readableError`); el resto, con su código.

En la escena (§7.1), los edificios son primitivas como las unidades y las ciudades: en obras, el contorno; completos,
relleno con tejado; color propio o ajeno según la ciudad del edificio. Una unidad `WORKING` lleva el borde marrón
y grueso, y una que carga madera, un tronco a la espalda.


---

### 4.5 Diplomacia: ofertas, tratados y preaviso (SPEC-DIPLOMACY)

> **Estado (2026-11-03): implementado y con tests de lo puro** (`src/state/diplomacy.ts`).

- El store guarda `treaties`, los tratados `PROPOSED` y `ACTIVE` del jugador, como una **lista inmutable** que se
  sustituye en cada cambio, a diferencia de los mapas estables de §4.4: sólo la lee el HUD. `world.snapshot.treaties`
  la reemplaza entera; `treaty.update` la cambia tratado a tratado y, con un estado que no es `PROPOSED` ni
  `ACTIVE`, saca el tratado (`applyTreatyUpdate`).
- **Proponer.** Un clic en el bloque de una ciudad ajena **sin unidad seleccionada** abre una barra con los
  tratados que tiene sentido proponerle (`treaty.propose` con el `ownerPlayerId` de la ciudad). Con una unidad
  seleccionada, el clic sigue siendo la orden de §4.4.
  **Precisión (2026-11-04, [../specs/trade.md](../specs/trade.md) §4.1).** Los botones salen de la escalera de
  tratados (`proposableTypes`): sin tratado, «Proponer comercio», «Proponer pacto» y «Proponer alianza»; con uno
  vigente, sólo los de un escalón superior; ninguno con una oferta pendiente o en preaviso. Antes de E10 la barra
  enseñaba siempre el pacto y la alianza y el servidor rechazaba lo que no cabía.
- **Responder, retirar y romper.** La barra lista cada tratado con su texto (`treatyLabel`) y sus órdenes
  (`treatyActions`): una oferta recibida, «Aceptar» y «Rechazar»; la propia, «Retirar»; una vigente, «Romper», que
  pide confirmación porque no se deshace. En preaviso no hay botón y el texto lleva la cuenta atrás hasta
  `breaksAtMs`, medida con el reloj del servidor y refrescada una vez por segundo sólo mientras haya alguna.
- Los rechazos llegan como `system.error INVALID_TARGET` y se muestran en el pie con su mensaje (§3.6).

### 4.6 Registro: «Mientras no estabas» (SPEC-EVENT-LOG)

> **Estado (2026-11-03): implementado y con tests de lo puro** (`src/state/eventLog.ts`).

- **Cuándo se pide.** El cliente manda `event_log.fetch` al quedar la sesión `ready` (también tras reconectar) y al
  volver a la pestaña tras un minuto o más oculta (`REFETCH_AFTER_HIDDEN_MS`, `RN-LOG-007`); al abrir el botón
  «Registro» y con «Ver más», la página siguiente. El servidor no empuja entradas: los avisos en vivo van aparte
  (§4.8) y no tocan la lista.
- **Qué guarda.** El store guarda `eventLog`, sustituido en cada página como `treaties`. Sólo aplica las páginas que
  pidió, por `requestId` (`expectEventLogPage`): la primera **sustituye** la lista, porque un grupo que crece cambia
  de `id`; una anterior se añade si sigue donde se quedó (`applyEventLogPage`). `reset` la vacía.
- **Qué es nuevo.** Una entrada es nueva si su `id` pasa del mayor de dos cursores: `seenUpToId`, el del servidor, y
  `localSeenUpToId`, el de la pestaña. El servidor no marca lo de los últimos 25 s ([ADR-028](../decisions/ADR-028-event-log-from-world-events.md)
  §6); la pestaña sí, así que no vuelve a enseñarlo, y la próxima sesión puede repetirlo.
- **La ventana.** Con entradas nuevas y el panel cerrado, una ventana «Mientras no estabas» las lista con su texto
  (`entryText`, siempre desde el punto de vista del jugador y con el otro por su ciudad) y cuánto hace (`timeAgo`);
  las pérdidas en rojo. «Entendido» manda `event_log.seen` con el mayor `id` nuevo y lo marca en la pestaña.
- **El botón «Registro».** Lleva el número de entradas nuevas y abre el historial de siete días, con las nuevas en
  negrita y «Ver más» mientras haya `nextBeforeId`. Al cerrarlo, lo da por visto como «Entendido».

### 4.7 Comercio: ofertas y tratos (SPEC-TRADE)

> **Estado (2026-11-04): implementado y con tests de lo puro** (`src/state/trade.ts`).

- El store guarda `tradeOffers`, las ofertas `PROPOSED` del jugador, como `treaties`: una lista inmutable que
  `world.snapshot.tradeOffers` reemplaza entera y `trade.update` cambia oferta a oferta; con un estado que no es
  `PROPOSED`, la oferta sale (`applyTradeUpdate`). Cada oferta viene **desde el punto de vista de quien la recibe**:
  `give` es lo que saldría de su almacén y `get` lo que entraría.
- **Ofrecer.** En la barra de la ciudad ajena (§4.5), si hay un tratado vigente con su dueño (`canTradeWith`: los
  tres escalones, también en preaviso) y ninguna oferta pendiente entre los dos (`pendingWith`), aparece el
  formulario «Doy [cantidad] [madera | piedra] y pido [cantidad] [el otro recurso]» con «Ofrecer trato». Con dos
  recursos, ofrecer uno es pedir el otro (`otherResource`, Q4). El botón se desactiva con su motivo
  (`offerBlockReason`) si una cantidad no es un entero de 1 a la cota técnica o si el almacén propio no tiene lo que
  se da: el mismo patrón que «Casa» y «Aldeano» (§4.4). El cliente no reserva nada ni decide si alcanza al aceptar.
- **Responder y retirar.** La misma barra lista cada oferta con su texto (`tradeLabel`, con lo que caduca en horas o
  minutos) y sus órdenes (`tradeActions`): la recibida, «Aceptar» y «Rechazar»; la propia, «Retirar». Al aceptarse,
  el almacén cambia por el `city.update { stocks }` de siempre. **Desde E15** el almacén propio sólo baja al aceptar:
  lo que se recibe llega con su caravana (§4.12).
- Los rechazos (`INVALID_TARGET`, `TREATY_REQUIRED`, `INSUFFICIENT_RESOURCES`) llegan como `system.error` y se
  muestran en el pie con su mensaje (§3.6). El registro (§4.6) cuenta los tratos con sus cantidades.

### 4.8 Avisos en vivo (SPEC-LIVE-NOTICES)

> **Estado (2026-11-04): implementado y con tests de lo puro** (`src/state/notices.ts`).

- **Qué llega.** `event_log.notice` (protocolo §8.23), en el tick en que el servidor decide el suceso y esté
  mirando el jugador donde esté: sus unidades muertas (`UNIT_LOST`) y lo que las suyas matan, saquean o derriban
  (`ENEMY_KILLED`, `PILLAGE_DONE`, `HOUSE_DESTROYED`). **No es una entrada del registro**
  ([ADR-033](../decisions/ADR-033-live-notices-ephemeral.md)): el store lo guarda en `notices`, aparte de
  `eventLog`, y no toca ni la lista ni el cursor.
- **Agrupación** (`applyNotice`). Por tipo, otro jugador y tipo de unidad, la clave del registro sin el lado del
  cursor; un aviso se suma a su grupo si llega antes de que pasen `NOTICE_VISIBLE_MS` (8 s) desde el último del
  grupo, con los instantes de la simulación. El grupo suma su recuento y su madera y se queda con el tile del último.
  El texto es el del registro (`noticeText` llama a `entryText` sobre una entrada equivalente), con las pérdidas en
  rojo.
- **La franja.** Encima del lienzo, arriba a la derecha (`NoticeStrip` en `app/page.tsx`): los grupos que se ven
  (`visibleNotices`), tres como mucho y los más recientes primero. Se apaga sola: un `setTimeout` hasta el siguiente
  vencimiento (`nextNoticeExpiry`), como el aviso de saqueo. Queda por encima del lienzo (`zIndex` 5) y por debajo
  de «Mientras no estabas» (10); fuera de sus tarjetas no captura el puntero, así que el mapa sigue respondiendo.
- **«Ir».** Con tile, el aviso lleva un botón que centra la cámara allí (prop `focus` de `GameCanvas`); la cámara
  nunca se mueve sola. El siguiente frame avisa del centro nuevo y `ViewSync` manda el `session.view` de siempre
  (§7.4.1).
- **El punto en «Registro».** Mientras haya avisos llegados desde que se abrió el registro (`hasUnreadNotices`).
  Abrirlo pide la primera página, que trae lo avisado, y borra el punto (`markNoticesOpened`).
- **El título de la pestaña.** Con la pestaña oculta (`setTabHidden`, desde `visibilitychange`), cada grupo que
  recibe algo suma uno: «(2) Empires Online» (`documentTitle`); un saqueo de treinta golpes cuenta uno. Al volver se
  borra.

### 4.9 Conquista: reclamar un territorio (SPEC-TERRITORY-CONQUEST)

> **Estado (2026-11-04): implementado y con tests de lo puro** (`src/state/conquest.ts`).

- **Qué llega.** `TerritoryView` trae `contested` y, mientras hay una reclamación activa, `claim` (quién, su ciudad y
  cuándo vence). El store lo guarda tal cual en `territories`; cada `territory.update` sustituye la vista entera, así
  que una reclamación que termina desaparece sola. `CLAIMING` es un estado más de las unidades.
- **El HUD.** Con un guerrero propio seleccionado, la cabecera dice en qué territorio está (`territoryAt`) y de quién
  es (`territoryOwnerLabel`: «libre», «tuyo» o la ciudad de su dueño) o, si está en disputa, la reclamación con su
  cuenta atrás (`claimLabel`, refrescada cada segundo mientras dura). Al lado, «Reclamar territorio», deshabilitado con
  su motivo (`claimBlockReason`) como «Casa» y «Aldeano» (§4.4): no es un guerrero, ya reclama, no hay territorio, ya
  hay una reclamación, es suyo, es la capital de su dueño, un tratado de paz, su dueño protegido, dentro de una ciudad.
  Lo que el cliente no sabe (una Safe Zone, la protección de una ciudad que no tiene cargada) lo dice el servidor con
  su `system.error`. La orden es `GameClient.claimTerritory(unitId)`.
- **El overlay.** Un territorio en disputa se dibuja ámbar y con el borde grueso, sea de quien sea (`territoryStyle`
  en `src/render/scene.ts`; la firma de la forma incluye `contested`, así que cambia sin redibujar los demás).
- **Avisos y registro.** `TERRITORY_CLAIMED`, `TERRITORY_LOST` y `TERRITORY_TAKEN` llegan como avisos en vivo (§4.8),
  agrupados además por territorio (`noticeKey`), y en el registro con el nombre del territorio (`entryText`); los dos
  primeros se resaltan como pérdidas.

### 4.10 Civilizaciones: la elección y lo que se ve (SPEC-CIVILIZATION)

> **Estado (2026-11-05): implementado y con tests de lo puro** (`src/state/civilizations.ts`).

- **El formulario.** Además del nombre y la contraseña, cuatro opciones con su nombre y lo que da y cuesta cada una
  en porcentajes (`traitLines`: ventajas en verde primero, costes en rojo, sin los rasgos neutros), sin ninguna
  elegida. «Fundar imperio» está deshabilitado hasta elegir, con un `title` que dice que no se puede cambiar
  después; «Entrar» no la necesita. El alta manda `civilization` (`register` de `src/net/auth.ts`).
- **De dónde salen los textos.** Del catálogo de presentación `v1.CIVILIZATIONS` de `@empires-online/protocol`, que
  un test de integración del Game Server ata a la tabla `civilizations`. El cliente no aplica ningún rasgo: los
  plazos de obras, entrenamientos y movimientos y la vida de las casas (`maxHp`) llegan resueltos (ADR-035 §7).
- **El HUD.** La cabecera dice «ciudad — civilización — era», con el resumen de rasgos (`traitSummary`) en el
  `title` de la civilización; desde E17 añade el bando (§4.14).
- **La ciudad ajena.** La barra de diplomacia que abre un clic en una ciudad ajena (§4.5) dice su nombre, su
  civilización y su era, con los rasgos en el `title`: la civilización es pública (RN-CIV-009).

### 4.11 Bienes de civilización: el taller, la elaboración y Hierro (SPEC-CIVILIZATION-GOODS)

> **Estado (2026-11-10): implementado y con tests de lo puro** (`src/state/economy.ts`, `src/state/civilizations.ts`,
> `src/state/trade.ts`).

- **El almacén.** `CityStocks` lleva los seis recursos; los que un servidor anterior no manda valen lo que había, o 0
  (`stocksFrom`). La ciudad lleva su `craft` (o `null`), que `city.update` empieza con una vista y termina en `null`.
- **El HUD.** Tras la madera y la piedra, el bien propio siempre y los ajenos si hay (`goodOf`, `goodLabel`). Junto a
  «Casa», «Taller» en el primer hueco libre, deshabilitado con su motivo (`workshopBlockReason`: sin Bronce, ya hay
  uno, sin hueco, faltan recursos); con el taller en pie, «Elaborar (5 de vino)» con su motivo (`craftBlockReason`) o,
  mientras elabora, su cuenta atrás. Las órdenes son `GameClient.buildWorkshop` y `GameClient.craft`.
- **El avance.** Un solo botón para la era siguiente (`nextEra`): a Bronce o a Hierro. El de Hierro dice cuántos bienes
  ajenos lleva (`foreignGoods`, sin el propio) y su `title`, en qué orden se cobran; `advanceBlockReason` dice qué falta.
- **El trato.** El formulario elige el recurso que se da y el que se pide entre los seis (`TRADE_RESOURCES`), y no deja
  pedir lo mismo que se da (`offerBlockReason`).

### 4.12 Caravanas: en camino, en el mapa y capturadas (SPEC-CARAVANS)

> **Estado (2026-11-13): implementado y con tests de lo puro** (`src/state/caravans.ts`, `src/state/economy.ts`,
> `src/state/eventLog.ts`, `src/render/projection.ts`).

- **El store** guarda `caravans`, las caravanas en camino que el jugador ve con su carga (las suyas, las que le traen
  algo y las que capturó), como `tradeOffers`: `world.snapshot.caravans` la reemplaza y `caravan.update` la cambia una a
  una (`applyCaravanUpdate`); con un estado que no es `IN_TRANSIT`, la caravana sale.
- **«Caravanas en camino».** Una barra bajo la de diplomacia lista cada una con su texto desde el punto de vista del
  jugador (`caravanLabel`: la suya, la que le traen, la que capturó o la que le capturaron) y lo que falta para su
  llegada (`formatEta`), con un segundero mientras haya alguna. «Ir» lleva la cámara a la unidad si está en el área
  cargada, o a la ciudad de la que salió.
- **En el mapa** la caravana es una unidad `CARAVAN` más, que la escena dibuja como un carro con su carga encima y dos
  ruedas (`SceneUnit.caravan`), del color de su dueño. Sin carga en su vista: la carga sólo está en la lista.
- **Órdenes.** Con una caravana propia seleccionada, un clic en el mapa no manda nada (`decideTileOrder` → `none`) y la
  ayuda lo dice; un clic en una caravana ajena con un guerrero seleccionado es `unit.attack`, como en cualquier unidad
  enemiga, y la ayuda del guerrero dice que así se captura. El formulario del trato no puede saber si hay camino entre
  las dos ciudades: el servidor lo rechaza con `PATH_NOT_FOUND` o `PATH_TOO_LONG`, y el pie lo explica
  (`readableError`).
- **Registro y avisos.** Las entradas `CARAVAN_ARRIVED`, `CARAVAN_CAPTURED`, `CARAVAN_INTERCEPTED` y `CARAVAN_LOST`
  cuentan la carga; las tres últimas se resaltan como pérdidas y llegan también como avisos en vivo, con su carga.

### 4.13 Mensajes: la bandeja, la conversación y «Escribir» (SPEC-MESSAGES)

> **Estado (2026-11-14): implementado y con tests de lo puro** (`src/state/messages.ts`, `src/state/world.ts`,
> `src/state/notices.ts`, `src/net/client.ts`).

- **El store** guarda `messages`: la bandeja (`message.inbox`), la conversación abierta (`message.page`, sólo las
  pedidas, con `expectMessagePage`), el aviso del último mensaje recibido con su conversación cerrada y la línea de
  «Mientras no estabas». `message.new` sube su conversación al principio de la bandeja, entra en la conversación
  abierta si es la suya (sin repetir) y, si es ajeno y la conversación está cerrada, suma un no leído y da el aviso
  (`applyNewMessage`). Un `system.error` cuyo `requestId` es el de un envío (`expectMessageSend`) va al cuadro de texto
  de su conversación (`sendError`), no al pie del HUD.
- **El botón «Mensajes»** de la cabecera lleva el total de no leídos (`unreadTotal`) y abre el panel, que pide la
  bandeja. La bandeja lista cada conversación con la ciudad del otro, el último mensaje («Tú: …» si es propio), los no
  leídos y la hora, y debajo los bloqueados con «Desbloquear». La conversación pinta los mensajes como texto (con sus
  saltos de línea, nunca como HTML), «Ver anteriores» si hay página anterior, «Bloquear» o «Desbloquear», y un cuadro
  de texto con el contador de caracteres (`bodyLength`, en puntos de código como el servidor) y «Enviar», que se
  deshabilita con su motivo (`sendBlockReason`); Intro envía y Mayús+Intro salta de línea.
- **Cerrar el panel** cierra también la conversación (`closeConversation`): lo que llegue después cuenta como no leído
  y avisa. **Precisión (2026-11-14):** la primera versión sólo ocultaba el panel, y la prueba en vivo vio que un
  mensaje llegado así no sumaba al contador.
- **Lo leído.** Con la conversación abierta y la pestaña visible, cada vez que cambia su último mensaje el cliente
  manda `message.read` hasta él (`readTarget`) y pone a cero sus no leídos en la bandeja local; el servidor acota a lo
  que recibió esa sesión.
- **«Escribir»** abre el panel en la conversación con ese jugador (`openConversation`, que pide su primera página):
  en la barra de una ciudad ajena (junto a «Proponer…» y «Ofrecer trato»), en cada tratado y cada oferta de comercio,
  en cada entrada del registro, en cada aviso en vivo y en «Caravanas en camino» (con el otro jugador de la caravana,
  `caravanCounterpart`).
- **El aviso.** Un mensaje que llega con su conversación cerrada sale en la franja de avisos como «Villa Norte te ha
  escrito» con «Leer», durante `MESSAGE_NOTICE_MS` (8 s); con la pestaña oculta suma al contador del título
  (`documentTitle` recibe los mensajes además de los avisos).
- **«Mientras no estabas»** se abre también con mensajes sin leer en la primera bandeja de la conexión, con la línea
  «Tienes N mensajes sin leer de …» y «Leer» (`whileAwayText`); «Entendido» la quita junto con lo visto del registro.
- **Al conectar y al volver a la pestaña** tras un rato fuera, el cliente pide la bandeja, como la página del
  registro (`RN-LOG-007`).

### 4.14 Facciones: el bando, «Elegir bando» y la tierra afín (SPEC-FACTIONS)

> **Estado (2026-11-15): implementado y con tests de lo puro** (`src/state/factions.ts`, `src/state/world.ts`,
> `src/net/client.ts`).

- **El store** guarda en cada ciudad `faction` y `factionJoin` (de `CityView` y de `city.update`), y en cada territorio
  `ownerFaction`. El cliente no decide nada del bando: la paz, los tratados y el daño los aplica el servidor.
- **El HUD.** La cabecera dice «ciudad — civilización — era — bando». Con una entrada pendiente, «Te unes a la Orden
  en 12:30» (`joinLabel`, con su segundero); un `NEUTRAL` sin entrada tiene el botón «Elegir bando»
  (`canJoinFaction`).
- **«Elegir bando»** abre una ventana con los dos bandos y lo que da y cuesta cada uno (`FACTION_CHOICES`), los pactos y
  alianzas que se romperán con el elegido (`treatiesBrokenByJoining`) y la confirmación «Unirme a … para siempre», que
  manda `faction.join`.
- **La barra de una ciudad ajena** dice su bando y su entrada pendiente, y no ofrece «Proponer pacto» ni «Proponer
  alianza» cuando los bandos lo impiden (`treatyForbidden`).
- **El clic de ataque.** Un clic sobre una unidad ajena con un guerrero propio seleccionado no manda `unit.attack` si
  los dos son de la Orden (`orderPeace`): pone en el pie el mismo motivo que daría el servidor, «los dos sois de la
  Orden».
- **El territorio** del guerrero seleccionado dice el bando de su dueño y, si es tierra afín, el 20 % menos de daño
  (`territoryFactionLine`); el porcentaje es una copia del catálogo del servidor (`AFFINE_DAMAGE_PERCENT`).

### 4.15 Clanes: el botón «Clan», su panel, el canal y la sigla (SPEC-CLANS)

> **Estado (2026-11-15): implementado y con tests de lo puro** (`src/state/clans.ts`, `src/state/world.ts`,
> `src/net/client.ts`, `src/render/projection.ts`).

- **El store** guarda en cada ciudad su `clan` (`{ id, tag }` o `null`, de `CityView` y de `city.update`) y, en
  `clans`, el clan propio y las invitaciones de cada `clan.update` (el primero llega tras el snapshot de la
  conexión), el canal (sólo las páginas pedidas, como el registro), la vista pública de «Ver clan» y el rechazo del
  último envío al canal, que va a su cuadro de texto y no al pie. Otro clan, o ninguno, tira el canal que hubiera.
- **El botón «Clan»** de la cabecera dice la sigla del propio clan y cuenta las invitaciones vivas y los mensajes del
  canal sin leer de otros (`clanBadge`); con clan, el canal se pide al conectar para ese contador. Abre el panel:
  sin clan, las invitaciones con «Aceptar» y «Rechazar» y «Fundar un clan» (nombre y sigla, con las mismas reglas que
  el servidor: `nameProblem`, `tagProblem`); con clan, los miembros (ciudad, bando y rango), el canal con «Ver
  anteriores» y su cuadro de texto, «Salir del clan» con la advertencia de la paz residual y, para el líder, «Expulsar»
  y las invitaciones enviadas con «Retirar». **Desde E20** (SPEC-CLAN-GOVERNANCE): cada miembro con «Líder», «Oficial»
  o «Miembro» (`roleLabel`); los botones según el rango de quien mira (`myRole`): «Expulsar» donde `canExpel` lo
  permite, las invitaciones enviadas para el líder y los oficiales (`managesInvitations`) y, sólo para el líder,
  «Nombrar oficial» o «Quitar oficial» (`GameClient.promoteInClan`) y «Ceder el liderazgo» con su confirmación en línea
  (`transferWarning`, `GameClient.transferClan`). Una línea explica la sucesión por ausencia (`LEADER_INACTIVE_DAYS`,
  copia del valor por defecto del servidor). Con el panel abierto lo que llega queda leído (`clan.chat.read` con el
  último id recibido).
- **La barra de una ciudad ajena** dice su sigla delante del nombre, «Ver clan» (`clan.lookup`) si tiene clan e
  «Invitar al clan» si quien mira es líder u oficial y la ciudad no tiene clan ni invitación viva (`canInvite`).
- **El mapa**: la etiqueta de cada ciudad lleva la sigla delante del nombre («[LOB] Roma», `withTag` en la
  proyección).
- **El clic de ataque** no manda `unit.attack` contra un compañero de clan (`sameClan`) y pone en el pie «sois del
  mismo clan». La paz residual no se ve en el cliente: la dice el servidor.

### 4.16 Territorios de clan (SPEC-CLAN-TERRITORIES)

> **Estado (2026-11-16): implementado y con tests de lo puro** (`src/state/conquest.ts`, `src/state/factions.ts`,
> `src/state/eventLog.ts`, `src/render/projection.ts`).

- **Qué llega.** `TerritoryView.ownerClan` (`{ id, name, tag }` o `null`) y, en una reclamación para un clan,
  `claim.clan`; `ClanView.territories` y `clan.info.territories` (`{ id, name, x, y }`, con el tile central); `clanTag`
  en los avisos y en las entradas de la conquista.
- **El HUD.** Con un guerrero propio seleccionado y el jugador en un clan, junto a «Reclamar territorio» sale
  «Reclamar para el clan [TAG]» (`GameClient.claimTerritory(unitId, true)`), deshabilitado con su motivo
  (`claimBlockReason` con `forClan`: sin clan, o el territorio ya es del clan o del propio jugador). La línea del
  territorio dice «de tu clan [TAG]» o «del clan Nombre [TAG]» (`territoryOwnerLabel`), la reclamación «para [TAG]» y
  «¡… reclama X, de tu clan!» (`claimLabel`), y la tierra afín incluye la del propio clan (`isAffine`,
  `territoryFactionLine`, que para un territorio de clan sólo dice si es afín: un clan no tiene bando). La paz con los
  miembros de otro clan y su protección las decide el servidor.
- **El overlay.** No hay etiquetas de territorio en el mapa: el territorio del propio clan se pinta azul y el de otro
  clan violeta (`territoryStyle`, con `isOwnClan` en la firma de la forma). Entrar o salir de un clan vuelve a proyectar
  los territorios de clan cargados (el `clan.update` que cambia de clan los marca como cambiados).
- **El panel del clan** lista «Territorios del clan» con «Ir» (lleva la cámara a su tile central, esté cargado o
  no), y «Ver clan» añade los territorios del clan ajeno.
- **Avisos y registro.** Con `clanTag`: «X reclamó Y, de tu clan [TAG]», «X le quitó a tu clan [TAG] Y» y «Tus
  guerreros ganaron Y para tu clan [TAG], a X» (`entryText`; los avisos agrupados copian `clanTag`). Desde E20, el
  liderazgo recibido, cedido, heredado o perdido, también con `clanTag`; perderlo se resalta (`isLoss`).

### 4.17 Alianzas entre clanes (SPEC-CLAN-ALLIANCES)

> **Estado (2026-11-16): implementado y con tests de lo puro** (`src/state/clans.ts`, `src/state/eventLog.ts`,
> `src/net/client.ts`, `app/page.tsx`).

- **Qué llega.** `ClanView.alliances` (`{ id, clanId, name, tag, status, proposedByUs, breaksAtMs }`, del otro clan; las
  ofertas sólo para el líder y los oficiales) y `clan.info.alliances` (las activas). No hay mensajes nuevos: cada cambio
  de una alianza llega como `clan.update` a los miembros de los dos clanes.
- **El panel del clan** tiene la sección «Alianzas»: «[TAG] tiene N de 2» (`MAX_CLAN_ALLIES`, copia del valor por
  defecto del servidor), cada alianza activa con su cuenta atrás si está en preaviso (`allianceCountdown`) y, para el
  líder, «Romper» con su confirmación en línea (`breakAllianceWarning`, `GameClient.cancelClanAlliance`); las ofertas
  recibidas y enviadas (`allianceOffers`) las ven el líder y los oficiales, y sólo el líder tiene «Aceptar»,
  «Rechazar» (`GameClient.respondClanAlliance`) y «Retirar».
- **La vista pública** de «Ver clan» lista sus aliados y, para el líder, «Proponer alianza»
  (`GameClient.proposeClanAlliance`), deshabilitado con su motivo (`allianceProblem`: no es el líder, es el propio
  clan, ya están aliados o hay una oferta, o el tope está lleno). Los bandos y el plazo tras un rechazo los dice el
  servidor.
- **La barra de una ciudad ajena** de un clan aliado dice «Aliado de [TAG]» (`isAlly`), y el clic de ataque contra ella
  no sale y pone en el pie «vuestros clanes están aliados». La paz residual con un aliado no se ve en el cliente.
- **Avisos y registro.** La oferta, la aceptación, el rechazo y el preaviso, con la sigla del otro clan; el preaviso se
  resalta (`isLoss`) y, sin `breaksAtMs` (el aviso en vivo no lo trae), dice «en 15 minutos» (`ALLIANCE_BREAK_MINUTES`).

### 4.18 Unidades de civilización (SPEC-CIVILIZATION-UNITS)

> **Estado (2026-11-17): implementado y con tests de lo puro** (`src/state/units.ts`, `src/state/economy.ts`,
> `src/state/conquest.ts`, `src/state/eventLog.ts`, `src/render/scene.ts`, `app/page.tsx`).

- **Qué llega.** Ningún mensaje nuevo: los cuatro tipos (`LEGIONARY`, `CATAPHRACT`, `HORSE_ARCHER`, `BERSERKER`) en
  `UnitView.unitType`, en la producción y en las muertes del registro y de los avisos. Lo demás sale del catálogo de
  presentación de `@empires-online/protocol`: `v1.UNITS` (nombre, si ataca, costes, bien propio, plazo, era y perfil)
  y `CivilizationInfo.unit` ([ADR-043](../decisions/ADR-043-civilization-units.md) §7).
- **Capacidad, no tipo.** `unitAttacks(type)` sustituye a «es un `WARRIOR`» en `decideTileOrder` (saquear, derribar),
  `decideUnitClick` (atacar), `claimBlockReason` (reclamar: «Sólo un guerrero o tu unidad propia reclaman
  territorios») y la ayuda de la unidad seleccionada (`helpFor`). La escena recibe el tipo (`SceneUnit.unitType`, en
  lugar de los booleanos `warrior` y `caravan`).
- **Entrenar.** Tras «Aldeano» y «Guerrero», un tercer botón con la unidad propia y su coste («Legionario (80 de
  madera, 40 de piedra y 10 de vino)», `civilizationUnit`, `trainCostText`), deshabilitado con su motivo
  (`civilizationUnitBlockReason`: la era, lo de `trainBlockReason` y cada recurso que falta, también el bien propio;
  los ajenos no cuentan). Sólo aparece la propia.
- **Siluetas** (`paintUnitBody`). Sin imágenes: el legionario es el rombo del guerrero con un escudo delante; el
  berserker, el rombo con dos hachas cruzadas; el catafracto y el arquero, un caballo con su jinete, con lanza o con
  arco. El color de propio y ajeno, la barra de vida, la carga y el borde de ataque son los de siempre.
- **Textos.** El panel de selección dice «Legionario · Romanos» (`unitTitle`); el registro y los avisos usan el
  plural de cada una (`unitPlural`: «arqueros a caballo», «berserkers»). En el registro de alta, cada civilización
  añade «Unidad propia: legionario, aguanta casi el doble que un guerrero» (`civilizationUnitLine`).

### 4.19 La Edad de los Castillos (SPEC-CASTLE-AGE)

> **Estado (2026-11-17): implementado y con tests de lo puro** (`src/state/economy.ts`, `src/state/eventLog.ts`,
> `src/state/world.ts`, `src/render/projection.ts`, `src/render/scene.ts`, `src/net/client.ts`, `app/page.tsx`).

- **El avance.** `nextEra` lleva de Hierro a Castillos; el botón de avanzar en una ciudad de Hierro dice «Edad de los
  Castillos (n/120 bienes)», su `title` el coste y que abre el castillo, y `advanceBlockReason` qué falta con
  `CASTLE_AGE_COST`. En Castillos el botón desaparece, como desaparecería cualquier botón sin era siguiente.
- **El castillo.** En las ciudades de Hierro y de Castillos, «Castillo» en el primer hueco libre, como «Taller»,
  deshabilitado con su motivo (`castleBlockReason`: sin la Edad de los Castillos, ya hay uno, sin hueco, faltan
  recursos). La orden es `GameClient.buildCastle`.
- **En el mapa** (`paintCastleBody`). Sin imágenes: un muro de piedra con almenas, dos torres con un remate del color
  de propio o ajeno y una puerta; en obras, el contorno. Con daño, su barra de vida, como una casa.
- **El disparo.** El store guarda `targetUnitId` de la vista del edificio (`building.update` lo cambia; `null` lo
  borra, ausente no lo toca), la proyección lo pasa a `SceneBuilding.targetUnitId`, y la escena dibuja en una capa
  encima de todo (`shotLayer`) una línea del castillo a la posición interpolada de su objetivo mientras apunta. Sólo
  recorre los castillos que apuntan (`aiming`): sin ellos, no cuesta nada por frame.
- **Registro y avisos.** `UNIT_LOST_TO_CASTLE` («El castillo de Villa Norte mató a uno de tus guerreros», resaltada
  como pérdida) y `CASTLE_KILL` («Tu castillo mató a 3 guerreros de Villa Norte»).

### 4.20 Guerras entre clanes (SPEC-CLAN-WARS)

> **Estado (2026-11-17): implementado y con tests de lo puro** (`src/state/clans.ts`, `src/state/eventLog.ts`,
> `src/state/notices.ts`, `src/net/client.ts`, `app/page.tsx`).

- **Qué llega.** `ClanView.wars` (`{ id, clanId, name, tag, declaredByUs, status, startsAtMs, endsAtMs, ourScore,
  theirScore, peaceOfferedByUs, peaceOfferedByThem }`, del otro clan; las dos marcas de la paz sólo para el líder y los
  oficiales) y `ClanView.warRecord` (`{ won, lost, drawn }`); `clan.info.wars` (sin las ofertas) y `clan.info.warRecord`.
  No hay mensajes nuevos: cada cambio de una guerra, y el marcador cada pocos segundos, llega como `clan.update`.
- **El panel del clan** tiene la sección «Guerras»: el historial (`warRecordText`), y cada guerra abierta con quién la
  declaró, el marcador («[LOB] 12 – 7 [OSO]», `warScore`) y su cuenta atrás («Empieza en 9 min», «Termina en 2 d 4 h»,
  `warCountdown`). El líder y los oficiales ven las ofertas de paz; sólo el líder tiene «Ofrecer la paz», «Retirar la
  oferta», «Aceptar la paz» y «Rechazar» (`GameClient.clanWarPeace`) y «Rendirse», con su confirmación en línea
  (`surrenderWarning`, `GameClient.surrenderClanWar`).
- **La vista pública** de «Ver clan» lista sus guerras abiertas con el marcador y su historial y, para el líder,
  «Declarar la guerra» con su confirmación (`declareWarWarning`, `GameClient.declareClanWar`), deshabilitado con su
  motivo (`warProblem`: no es el líder, es el propio clan, ya hay una guerra abierta, son aliados o el clan ya tiene su
  guerra declarada, `MAX_CLAN_WARS`). La tregua la dice el servidor.
- **La barra de una ciudad ajena** de un clan en guerra con el propio dice «En guerra con [TAG]» (`isAtWarWith`). La
  guerra no cambia el clic de ataque: no da paz ni la quita.
- **Avisos y registro.** La declaración (con la hora de comienzo, o «en 15 minutos» sin ella), la oferta de paz y el
  final (resultado, marcador y motivo), con la sigla del otro clan; la declaración y la derrota se resaltan (`isLoss`).
  La ruptura de un pacto que abrió una guerra lo dice (`breakReason: "WAR"`). Los avisos llevan los campos de la guerra
  hasta el texto (`notices.ts`).
- **Los rechazos.** Desde E24, `readableError` muestra el motivo que manda el servidor con un `INVALID_TARGET` («No se
  puede: …»): es lo único que dice la tregua, los bandos o el rango. Sin motivo, el texto general de siempre.

### 4.21 El árbol tecnológico (SPEC-TECHNOLOGIES)

> **Estado (2026-11-18): implementado y con tests de lo puro** (`src/state/technologies.ts`, `src/state/world.ts`,
> `src/state/economy.ts`, `src/net/client.ts`, `app/page.tsx`).

- **Qué llega.** La vista de la ciudad propia trae `research` (`{ technology, completesAtMs }` o `null`) y
  `technologies` (códigos); una ajena no los trae, y el store los deja en `null` y `[]`. `city.update` los cambia sólo
  para el dueño (`research` al confirmarse, `research: null` con `technologies` al terminar); ausentes no tocan nada.
- **El catálogo** es el de presentación de `@empires-online/protocol` (`TECHNOLOGIES`, de `technologies.json`): el
  cliente no copia ningún número. `technologiesFor` da las ocho comunes y la exclusiva de la civilización, por era;
  `effectText` («+10 % de daño en cada golpe») y `costText` («300 de madera, 200 de piedra y 30 bienes de otras
  civilizaciones») las explican, y `researchSeconds` calcula el plazo con `production.speed` compuesto como el
  servidor (`productionSpeed`).
- **El panel «Tecnologías»**, que abre su botón del HUD («Tecnologías (n)»): por era, cada tecnología con su efecto,
  su coste y su plazo; «✓ La tienes», «Investigando: n s» o «Investigar» (`GameClient.researchTechnology`),
  deshabilitado con su motivo (`researchBlockReason`: otra civilización, ya la tiene, la era, el requisito, otra
  investigación, un avance en curso, lo que falta del almacén). El rechazo del servidor llega con su motivo, como
  cualquier `INVALID_TARGET` (§4.20).
- **En el HUD**, «Investigando Gremios: n s» junto a la cuenta atrás del avance de era, y el avance dice «La ciudad
  está investigando» mientras dura (`advanceBlockReason`).
- **Los efectos** no tienen interfaz propia: se ven en los números que ya se ven (el plazo de una obra, la vida de una
  casa, la carga de un aldeano).

### 4.22 El mercado (SPEC-MARKETS)

> **Estado (2026-11-18): implementado y con tests de lo puro** (`src/state/market.ts`, `src/state/world.ts`,
> `src/state/eventLog.ts`, `src/net/client.ts`, `src/render/scene.ts`, `app/page.tsx`).

- **Qué llega.** `world.snapshot` trae en `marketOffers` las ofertas abiertas propias, que sustituyen la lista del
  store (`market.own`). `market.update` añade o sustituye una propia mientras está `OPEN` y la quita al cerrarse; una
  ajena (el comprador la recibe tras comprar) actualiza su fila del tablón o la quita si se agotó (`applyMarketUpdate`).
  `market.listing` sustituye el tablón (`market.board`, `null` hasta que se pide).
- **El edificio.** «Construir mercado» desde la Edad de Bronce, mientras la ciudad no tenga uno, en el primer hueco de
  la zona urbana como el taller (`GameClient.buildMarket`), deshabilitado con su motivo (`marketBuildBlockReason`). En
  el mapa, un puesto con mostrador y toldo a rayas del color de propio o ajeno (`paintMarketBody`).
- **El panel «Mercado»**, que abre su botón del HUD desde Bronce («Mercado (n)», con las ofertas propias) y pide el
  tablón al abrirse (`GameClient.listMarket`), con tres pestañas:
  - **Comprar**: las ofertas de los demás con su ciudad, su civilización, su distancia en Chebyshev desde la ciudad
    propia (`offerDistance`, con la posición de la ciudad, no del depósito), lo que da y pide cada lote, los lotes que
    quedan y la caducidad; un campo de lotes y «Comprar (n de madera)» con el total y la comisión (`buyCost`),
    deshabilitado con su motivo (`buyBlockReason`: sin mercado, es tuya, quedan menos lotes, fuera de alcance a más de
    256, falta lo que se paga). «Actualizar» vuelve a pedir el tablón: no se refresca solo.
  - **Vender**: qué da y pide cada lote, cuántos lotes, y lo que sale del almacén en custodia y en comisión
    (`postCost`); «Publicar» (`GameClient.postMarketOffer`) deshabilitado con su motivo (`postBlockReason`: sin mercado,
    3 abiertas, lo mismo en los dos lados, enteros fuera de rango, la cota por lado, falta lo que se da).
  - **Mis ofertas**: las abiertas, con los vendidos y los que quedan (`ownOfferLabel`), la caducidad y «Retirar»
    (`GameClient.cancelMarketOffer`).
- **El registro** cuenta las ventas y las caducidades (`MARKET_SOLD`, `MARKET_EXPIRED`). La caducidad no tiene otro
  jugador: su entrada llega con `otherPlayerId: null` y no ofrece «Escribir».
- **Lo comprado y lo vendido** viaja en caravanas: aparece en «Caravanas en camino», como un trato (§4.12).

### 4.23 Arietes y murallas (SPEC-SIEGE-ENGINES)

> **Estado (2026-11-19): implementado y con tests de lo puro** (`src/state/economy.ts`, `src/state/units.ts`,
> `src/state/eventLog.ts`, `src/state/notices.ts`, `src/net/client.ts`, `src/render/scene.ts`, `app/page.tsx`; los
> tests en `src/state/siegeEngines.test.ts`).

- **«Muralla»** desde la Edad de Bronce, en el centro de la ciudad (`GameClient.buildWall`), deshabilitada con su
  motivo (`wallBlockReason`: «La muralla pide la Edad de Bronce», «La ciudad ya tiene una muralla», lo que falta de
  `WALL_COST`). En el mapa, su fila está en el centro pero se pinta como un anillo de piedra con almenas alrededor del
  bloque, agrietado según su vida y con su barra (`paintWallBody`).
- **«Ariete»** desde la Edad de Hierro (`GameClient.trainUnit(…, 'RAM')`), deshabilitado con su motivo
  (`ramBlockReason`: la era, lo de cualquier unidad, las dos plazas y su coste). En el mapa, un tejadillo de madera con
  el tronco asomando y cuatro ruedas (`paintUnitBody`). `isSiegeEngine` es la pregunta del cliente por él.
- **El clic** (`decideTileOrder`): con el ariete, sobre una ciudad ajena amurallada, la muralla pulse donde pulse en su
  bloque; en brecha, el edificio del hueco; sin edificio, `blocked` con su motivo; sobre la ciudad propia, nada (no entra
  en guarnición). Con un guerrero, una casa de una ciudad amurallada es `blocked` («La muralla está en pie: sólo un
  ariete la derriba») y no se manda; el centro sigue siendo saquear. Un `blocked` va a `lastError` sin tocar la red.
- **El registro y los avisos** dicen «tu muralla» cuando `buildingType` es `WALL` (`entryText`), y el aviso de la
  muralla tiene su propia clave de grupo (`noticeKey`). El aviso de asedio del HUD pasa a «¡Están asediando tu
  ciudad!», porque también salta con los golpes a la muralla.

### 4.24 Un segundo consumidor: los bots (SPEC-BOTS)

> **Estado (2026-11-19): implementado.** `apps/bots` ([SPEC-BOTS](../specs/bots.md),
> [ADR-049](../decisions/ADR-049-bots-as-protocol-clients.md)) importa por ruta relativa `src/net/client.ts` y los
> módulos puros de `src/state`; el test del store por bot está en `src/state/world.test.ts`.

- **`createWorldStore()`** (`src/state/world.ts`) monta el mismo estado y los mismos reductores que `useWorldStore`
  en un store de `zustand/vanilla`, sin React: cada bot tiene uno por conexión, porque varios jugadores en un proceso
  no pueden compartir el del navegador. `useWorldStore` sigue siendo el de siempre: los dos salen del mismo
  `createWorldState`.
- **El `GameClient`** se usa tal cual, con el `WebSocket` de Node 22. El alta, la entrada y los tickets no pasan por
  `src/net/auth.ts`, que depende de las cookies del navegador: el bot guarda la cookie `eo_session` en memoria
  (`apps/bots/src/auth.ts`).
- **Los motivos del HUD** (`trainBlockReason`, `advanceBlockReason`, `workshopBlockReason`, `wallBlockReason`,
  `craftBlockReason`, `researchBlockReason`, `civilizationUnitBlockReason`, `firstFreeHouseTile`) son también los del
  bot: lo que el HUD deshabilita, el bot no lo envía (`RN-BOT-002`).
- **Desde E29** ([SPEC-BOTS-TRADE](../specs/bots-trade.md)) el comercio de los bots (`apps/bots/src/commerce.ts`)
  usa también los de los paneles de diplomacia, comercio y mercado: `proposableTypes` (`diplomacy.ts`),
  `treatyForbidden` (`factions.ts`), `canTradeWith`, `pendingWith` y `offerBlockReason` (`trade.ts`), y
  `marketBuildBlockReason`, `postBlockReason`, `buyBlockReason`, `postCost`, `buyCost` y `commission` (`market.ts`)
  (`RN-BOT-009`). Lee `treaties`, `tradeOffers` y `market` del store de su conexión de casa, sin reductores nuevos.
- **Desde E30** ([SPEC-TRADE-REACH](../specs/trade-reach.md)) el decisor aparta para toda la ejecución la pareja y
  la oferta del mercado sin ruta de caravana (`RN-BOT-013`): es memoria del bot (`unreachablePlayers`,
  `unreachableOffers` en `apps/bots/src/decide.ts`), sin nada nuevo en `src/net` ni en `src/state`.
- **Desde E32** ([SPEC-BOTS-ASSAULT](../specs/bots-assault.md)) el saqueador asalta: usa `ramBlockReason`
  (`economy.ts`) para entrenar arietes y `assaultBlockReason` y `walled` (`cityFall.ts`) para elegir el blanco y
  plantar el estandarte (`RN-BOT-014`); como el motivo de la muralla va antes que la inmunidad y los demás,
  lo pide con la muralla quitada de los edificios (`reasonBeyondWall`, precisión del 2026-11-27), y envía
  `assaultCity` (`src/net/client.ts`). Desde E43 ([SPEC-ASSAULT-BALANCE](../specs/assault-balance.md)) la partida
  sostiene su asalto aunque la ciudad vuelva a estar amurallada (`RN-SIEGE-015`). Lee `CityView.assault` y
  `fallImmuneUntilMs`, y el `city.fallen` y el `world.snapshot` de la refundada que el store ya aplica: el bot vencido
  cambia de ciudad sin reconectar (`RN-BOT-017`). La partida que sale de la vista de las dos conexiones desaparece
  del store (`entity.despawn OUT_OF_INTEREST`): el decisor apunta dónde vio a cada uno y la conexión de campaña va a
  mirar allí (`whereabouts`, `lookAt`). Nada nuevo en `src/net` ni en `src/state`.
- **Desde E35** ([SPEC-BOTS-FOUND](../specs/bots-found.md)) el constructor funda: usa `FOUND_COST`, `MAX_OWN_CITIES`
  y `ownCitiesOf` (`multiCity.ts`), los territorios del store para el sitio, y envía `foundCity` (`src/net/client.ts`).
  La segunda ciudad tiene su propia conexión (un `GameClient` y un store más, con la vista en ella) y la casa vuelve a
  la capital tras el `world.snapshot` de la fundación, que llega centrado en la nueva. El bot recuerda los centros de
  sus ciudades como `ownCityHomes`. Nada nuevo en `src/net` ni en `src/state`. Desde el repaso del 2026-11-26, el
  aldeano que va a fundar lejos lo sigue la conexión de campaña (`fieldFocus` con `Founding.waypoint`), y el
  directorio de los bots guarda el sitio de cada uno para que no vayan dos al mismo; los aldeanos propios parados lejos
  que ve la exploración vuelven a casa por tramos (`strays`), también con la campaña.
- **Desde E41** ([SPEC-BOTS-ALL-CITIES](../specs/bots-all-cities.md)) el bot juega todas sus ciudades en pie: lee
  `ownCityHomes` del store (el `ownCities` del snapshot, también las de fuera de la vista) y abre una conexión de
  colonia, con su `GameClient` y su store, por cada ciudad que no es la capital (`Bot.colonies`, hasta cinco
  conexiones por bot). El constructor funda hasta `maxOwnCities` de la era de su capital (`multiCity.ts`). Si tras la
  exploración falta población a la vista, la casa barre el mapa entero (`sweepCenters`, `missingPopulation`) y cada
  varado vuelve a su propia ciudad. Nada nuevo en `src/net` ni en `src/state`.
- **Desde E42** ([SPEC-BOTS-FOUND-SITE](../specs/bots-found-site.md)) el decisor de la capital lee con `terrainAt`
  (`world.ts`) el terreno, y los bosques, de los stores de todas las conexiones, las colonias incluidas: el sitio de
  la siguiente ciudad se busca alrededor de cualquier ciudad propia (`chooseFoundSiteFrom`). Nada nuevo en `src/net`
  ni en `src/state`.
- **Desde E44** ([SPEC-BOTS-RAM-STONE](../specs/bots-ram-stone.md)) el saqueador aparta lo que cuestan sus arietes
  (`ramReserve` en `apps/bots/src/decide.ts`, con `unitInfoOf('RAM')` de `units.ts`) antes de elaborar y de comerciar:
  `craftBlockReason` y la aceptación de tratos ven el almacén del plan sin esa reserva. El resumen lee `CRAFT_COST`
  (`economy.ts`) para la piedra de la elaboración. Nada nuevo en `src/net` ni en `src/state`.
- **Desde E45** ([SPEC-BOTS-DEFENSE](../specs/bots-defense.md)) el constructor defiende su ciudad: lee `CityView.assault`
  y `besiegedAtMs` (`world.ts`), entrena sus guardias antes que nada en alarma, los mantiene en su puesto y los manda a
  por el portaestandarte con `GameClient.attackUnit` (`alarmRule` y `guardRule` en `apps/bots/src/decide.ts`). Al caer
  la capital, las unidades del último despertar se apuntan como varados. Nada nuevo en `src/net` ni en `src/state`.
- **Desde E48** ([SPEC-CITY-SCALE](../specs/city-scale.md)) sus distancias a una ciudad salen de `CITY_LAYOUT` del
  protocolo: el depósito y su anillo, los puestos de guardia (entre el anillo y el radio de respuesta, a 5 y 6 tiles),
  la escolta (a 5), «en casa» (a 8) y el entorno despejado de un sitio (9 × 9). El hueco de cada edificio es el de
  `firstFreeHouseTile`.
- **Consecuencia:** `src/net` y `src/state` tienen que seguir sin DOM ni React en lo que el bot importa. Un cambio que
  lo rompa lo detectan el typecheck y los tests de `apps/bots`, que corren con los del workspace.
- `tsx` carga los `.ts` de `apps/web` como CommonJS (el paquete no declara `"type": "module"`); por eso
  `@empires-online/protocol` exporta también la condición `default`, que Node 22 resuelve haciendo `require` del
  módulo ESM.

### 4.25 La caída de una ciudad (SPEC-CITY-FALL)

> **Estado (2026-11-23): implementado y con tests de lo puro** (`src/state/cityFall.ts`, `src/state/world.ts`,
> `src/state/eventLog.ts`, `src/state/notices.ts`, `src/net/client.ts`, `app/page.tsx`; los tests en
> `src/state/cityFall.test.ts`).

- **«Asaltar»**: con una unidad propia seleccionada a 12 tiles o menos de una ciudad ajena (`assaultTargetNear`), el HUD
  ofrece «Asaltar <ciudad>» (`GameClient.assaultCity`), deshabilitado con el motivo del servidor cuando lo sabe
  (`assaultBlockReason`: sólo un guerrero o la unidad propia, la muralla en pie, la Edad de Piedra, «Ciudad recién
  fundada: se podrá asaltar en 2 d 4 h», otro asalto, la protección, la paz de la Orden o un tratado). La paz del clan y
  una zona segura las dice el servidor.
- **La cuenta atrás** (`assaultLabel`): junto al botón, la del asalto sobre esa ciudad; en la barra de la ciudad propia,
  «¡Están asaltando tu ciudad! Cae en 14:32», en rojo. `CityView.assault` llega en el snapshot y en `city.update`
  (`null` lo cierra); `fallImmuneUntilMs`, sólo en el snapshot.
- **La caída**: `city.fallen` quita la ciudad y sus edificios del store. Al vencido, el servidor le manda después un
  `world.snapshot` con su ciudad nueva, que reemplaza el estado como cualquier snapshot; la cámara no se mueve sola: el
  aviso `CITY_LOST` dice dónde refundó y su «Ir» lleva allí, como «H».
- **El registro y los avisos**: `CITY_ASSAULTED` (con la hora a la que cae), `CITY_LOST` (dónde refundó) y `CITY_TAKEN`
  (`entryText`); los dos primeros son pérdidas (`isLoss`).
- **El asalto en el mapa** (desde E33, [SPEC-ASSAULT-MAP](../specs/assault-map.md)): la proyección lleva
  `SceneCity.assault` (`endsAtMs` y el tono) y `SceneUnit.standard` (el tono del estandarte de quien está en
  `CLAIMING`, sea un asalto o una reclamación de territorio), calculados con `assaultTone` y `standardTone`
  (`cityFall.ts`). El tono depende de quién mira: `loss` (rojo) para el dueño de la ciudad o del territorio, `own`
  (dorado) para lo propio, `other` (naranja) para un tercero. Un `city.update` con el asalto vuelve a proyectar a su
  portaestandarte, y un `territory.update`, a toda unidad en `CLAIMING`. `city.fallen` marca la ciudad en
  `changes.fallenCities` y la proyección en `SceneUpdate.fallenCities`: la escena la desvanece en 1 s si está a la
  vista. El HUD no cambia: la cuenta atrás sigue en la barra de la ciudad propia y junto a «Asaltar».

### 4.26 El multiciudad (SPEC-MULTI-CITY)

> **Estado (2026-11-24): implementado.** [SPEC-MULTI-CITY](../specs/multi-city.md),
> [ADR-051](../decisions/ADR-051-multi-city-capital.md).

- `src/state/multiCity.ts`: `ownCitiesOf` (las ciudades propias por id, la capital primero), `nextHome` (adónde lleva
  «H»: la capital y, pulsada otra vez, la siguiente), `shownCity` (la que muestra el panel) y `foundCityBlockReason`
  (por qué el aldeano seleccionado no puede fundar: no es un aldeano, ya hay dos, guarnecido, no parado, su ciudad no
  está a la vista, antes de Bronce o sin 800 de madera y 400 de piedra). El sitio lo decide el servidor.
- El store gana `homeCityId` (la ciudad a la que llevó «H» por última vez; estado de interfaz, la escena no lo lee) y
  `setHomeCity`. `computeHud` devuelve `ownCities` y, en `ownCity`, la de `homeCityId` o la capital: todo el HUD de la
  ciudad (construir, entrenar, avanzar, investigar) cuelga de ella.
- El store recuerda además `ownCityHomes`: el centro de cada ciudad propia vista, aunque salga del área de interés,
  hasta su `city.fallen` o un `reset` (precisión de la spec §9.1). **Precisión (2026-11-26):** desde el pase en el
  navegador, las dice todas el snapshot (`ownCities`), también las que la sesión nunca ha visto.
- **Precisión (2026-11-25), E36** ([SPEC-CITY-TAKEN](../specs/city-taken.md)): `city.fallen` puede traer `takenCityId`;
  el store no lo necesita, porque la tomada y sus edificios (con su `cityId` nuevo) llegan antes que `city.fallen`.
- **Precisión (2026-11-25), E37** ([SPEC-MORE-CITIES](../specs/more-cities.md)): `maxOwnCities(era)` da el tope de la
  era de la capital y `foundCityBlockReason` lo usa; `MAX_OWN_CITIES` es el techo, 4. Los bots siguieron en dos (su propia
  constante en `apps/bots/src/decide.ts`) hasta E41, que usa `maxOwnCities` ([SPEC-BOTS-ALL-CITIES](../specs/bots-all-cities.md)).
- **Precisión (2026-11-25), E38** ([SPEC-TRADE-FROM-CITY](../specs/trade-from-city.md)): `proposeTrade`,
  `postMarketOffer` y `buyMarketOffer` (`src/net/client.ts`) admiten `cityId`; el HUD les pasa `commerceCityId`, la
  ciudad del panel si no es la capital.
- **Precisión (2026-11-25), E39** ([SPEC-CITY-TAKEN-NOTICES](../specs/city-taken-notices.md)): `entryText`
  (`src/state/eventLog.ts`) escribe la toma con `taken` en `CITY_LOST` y `CITY_TAKEN`.
- **Precisión (2026-11-26), el pase en el navegador** ([SPEC-MULTI-CITY](../specs/multi-city.md) §9.1): cada
  `world.snapshot` trae `ownCities`, y `applySnapshot` reemplaza con ellas `ownCityHomes`, que guarda ahora el centro y
  la era (`OwnCityHome`); `city.update` pone al día la era. `capitalOf(own, homes)` (`multiCity.ts`) da la capital (la de
  id menor de todas), su era y cuántas hay; `foundCityBlockReason` y `commerceCityId` la usan, y el HUD les pasa
  `ownCityHomes`. En `conquest.ts`, `cityOf` prefiere la ciudad del dueño con el centro en el territorio.
- `GameCanvas`: la cámara arranca en la capital, y «H» alterna entre las ciudades recordadas (`homesOf`, por id).
- `src/net/client.ts`: `foundCity(unitId)` manda `unit.found_city`; la confirmación llega como un `world.snapshot`
  nuevo centrado en la ciudad nueva. `CITY_FOUNDED` tiene su texto en `entryText`.
- Los bots (`apps/bots/src/bot.ts`) juegan con su capital (`capitalOf`, la propia de id menor), sea cual sea el orden
  del store. **Precisión (2026-11-25):** desde E35 el constructor funda y juega también la segunda ciudad
  ([SPEC-BOTS-FOUND](../specs/bots-found.md), §4.24). **Precisión (2026-11-27):** desde E41, todas
  ([SPEC-BOTS-ALL-CITIES](../specs/bots-all-cities.md)), y sabe de las de fuera de la vista por `ownCityHomes`.

## 5. Posición autoritativa frente a posición de render

> **Estado: ajustada al código** (`src/state/interpolation.ts`, `src/render/reconciler.ts`, y sus tests).
> En la tabla, «`worldStore`» es `useWorldStore`, y la posición autoritativa de una unidad quieta son sus
> `x`, `y`.

Esta distinción es el corazón del cliente y no admite atajos.

| | `authoritativePosition` | `renderPosition` |
|---|---|---|
| Tipo | Tile entero (`int32`, `int32`) | Coordenada de mundo continua (`float`, `float`) |
| Origen | Servidor (mensajes) o derivación analítica de la polilínea | Interpolación + suavizado local |
| Dónde vive | `worldStore` | Registro mutable en `src/render`, **fuera del store** |
| Frecuencia de cambio | ≤ 10 Hz (tasa de deltas) | Cada frame (hasta 60 Hz) |
| Uso | Lógica, HUD, destino de comandos, distancias | Únicamente `sprite.position` |
| ¿Se envía al servidor? | Sí (como target de `unit.move`) | **Jamás** |

`renderPosition` no está en Zustand a propósito: escribir 60 veces por segundo en un store al que React está suscrito provoca un torrente de renders. La capa 3 lee el store con `useWorldStore.getState()` dentro del `ticker` de Pixi (lectura sin suscripción) y mantiene sus propios registros mutables por entidad.

### 5.1 Reconstrucción analítica de la posición

El servidor define la posición autoritativa en el instante `T` como *el último waypoint con `tMs <= (T - startTimeMs)`* (`movement.PositionAt`, con búsqueda binaria; antes de 0 → origen, después del último `tMs` → destino). Eso es exactamente reproducible en el cliente, sin replay de ticks (`src/state/interpolation.ts`):

```ts
/** Posición AUTORITATIVA en un instante: el último waypoint alcanzado. */
export function authoritativePosition(movement: ActiveMovement, serverTimeMs: number): RenderPosition {
  const elapsed = serverTimeMs - movement.startTimeMs;
  // antes del inicio → origen; tras el último tMs → destino
  const wp = movement.path[waypointIndexAt(movement.path, elapsed)];   // búsqueda binaria
  return { x: wp.x, y: wp.y };
}
```

### 5.2 Interpolación sub-tile (visual)

La interpolación sub-tile es **exclusivamente visual**. El servidor razona en tiles; el cliente dibuja el tramo intermedio.

```ts
/** Posición INTERPOLADA para dibujar: entre el waypoint alcanzado y el siguiente. */
export function renderPosition(movement: ActiveMovement, serverTimeMs: number): RenderPosition {
  const elapsed = serverTimeMs - movement.startTimeMs;
  const index = waypointIndexAt(movement.path, elapsed);
  const from = movement.path[index];
  const to = movement.path[index + 1];
  if (!to) return { x: from.x, y: from.y };
  const segmentMs = to.tMs - from.tMs;
  const alpha = segmentMs > 0 ? (elapsed - from.tMs) / segmentMs : 1;   // sin división por cero
  return { x: from.x + (to.x - from.x) * alpha, y: from.y + (to.y - from.y) * alpha };
}
```

(Abreviado: el código real resuelve antes los extremos —antes del inicio y tras la llegada— igual que
`authoritativePosition`.)

Notas de implementación:

- Los segmentos son siempre entre tiles **adyacentes en 8 direcciones**, así que `b - a` está en `{-1, 0, 1}` por eje. La interpolación lineal es correcta; no hace falta *spline*.
- La duración de segmento la fija el servidor con aritmética entera: `ms = (baseMsPerTile*costUnits + 5) / 10` y, si el paso es diagonal, `ms = (ms*1414214 + 500000) / 1000000` — es decir, **se redondea cada segmento al milisegundo más cercano y solo después se acumula**. El cliente **no recalcula** esa fórmula; lee los `tMs` que vienen en la polilínea. Duplicarla en el cliente crearía una segunda fuente de verdad que se desviaría en el primer cambio de balance. Ver [`../specs/movement.md`](../specs/movement.md).
- `waypointIndexAt` hace una búsqueda binaria en cada llamada, `O(log L)` con `L` ≤ 256 waypoints. Un cursor por unidad que la evite en régimen normal es una optimización **no hecha** y sin medición que la pida.
- Con `elapsed` posterior al último `tMs` la función devuelve el último waypoint. Ese es también el comportamiento correcto tras una recuperación de caída del servidor: si el movimiento venció mientras el servidor estaba abajo, `simulation.Hydrate` coloca la unidad en el destino y cierra el movimiento como `COMPLETED`, y el cliente ya está dibujando ahí.

### 5.3 Reconciliación suave

La posición dibujada es continua mientras nada cambie: es `renderPosition` evaluada en el reloj del
servidor. Pero el objetivo puede **saltar** entre dos frames, y dibujar el salto tal cual se ve como un
tirón. Las discontinuidades que el cliente corrige, y el delta o el hecho que las produce:

| Discontinuidad | Origen | Tamaño típico |
|---|---|---|
| Una orden nueva sustituye a la que estaba en curso | `unit.movement.started` (con su `unit.movement.cancelled` de `reason: REPLACED`) | Menos de un tile hacia atrás: la ruta nueva parte del último tile alcanzado, y el dibujo iba ya camino del siguiente |
| Cancelación | `unit.movement.cancelled` (`CANCELLED_BY_PLAYER`, `PATH_BLOCKED`, `SERVER`…) | Ídem: `stoppedAt` es el último waypoint alcanzado |
| Llegada anunciada antes de que el reloj local la alcance | `unit.movement.completed` | Unos milisegundos de trayecto, si el desfase de reloj estimado va por detrás |
| Posición corregida sin movimiento | `entity.update` con `x`/`y` o `movement` (la unidad que una ciudad nueva aparta de su muralla, `RN-CITY-022`) | Uno o dos tiles |
| Reconexión | `world.snapshot`, que reemplaza el estado y trae la posición resuelta a `now` | Lo que haya avanzado la unidad mientras tanto |
| Corrección del reloj | `session.pong`, que recalcula el desfase | Decenas de ms de trayecto |
| La pestaña vuelve del segundo plano | El *ticker* de Pixi acota cada frame a 100 ms; el reloj del servidor no | Lo que avanzó la unidad con la pestaña oculta |

**Mecanismo: un desfase que decae, no una persecución.** Por cada unidad dibujada, un registro mutable fuera
del store (`RenderReconciler`, en `src/render/reconciler.ts`, sin Pixi ni DOM) guarda las entradas con las
que se dibujó el frame anterior —`x`, `y` y `movement`— y un **desfase** `(ox, oy)`. En cada frame:

1. **Continuidad.** Se calcula dónde estaría la unidad si nada hubiera cambiado: las entradas anteriores
   evaluadas en `tAnterior + dt`, más el desfase anterior. `dt` es el del *ticker*, no la diferencia de
   relojes: así una corrección del reloj o un salto por la pestaña oculta cuentan como discontinuidad.
2. **Objetivo.** Las entradas de ahora, evaluadas en el reloj del servidor de ahora (`t`).
3. El desfase pasa a ser `continuidad − objetivo`. Si nada cambió, es el anterior: el dibujo sigue la
   interpolación **exactamente**, sin retraso, aunque la unidad se mueva.
4. El desfase decae hacia cero con `reconcile(desfase, 0, 1 − e^(−dt/τ), RECONCILE_SNAP_TILES)`.
5. Se dibuja en `objetivo + desfase`.

Constantes de render, exportadas por `src/render/reconciler.ts` y ancladas al período de tick de 100 ms
(`EO_TICK_RATE_HZ = 10`):

| Constante | Valor | Justificación |
|---|---|---|
| `RECONCILE_TAU_MS` | 60 | Constante de tiempo del decaimiento exponencial: ~95 % de convergencia en 180 ms, menos de 2 ticks. |
| `RECONCILE_MAX_MS` | 300 | Cota dura (3 ticks): un desfase que lleva 300 ms corrigiéndose se anula de golpe. «Suave» nunca significa «indefinido»; con τ = 60 ms lo que queda entonces de un desfase de 2 tiles es 0,013 tiles, menos de un píxel. |
| `RECONCILE_SNAP_TILES` | 2 | Una discontinuidad de más de 2 tiles en algún eje (distancia de Chebyshev, la de un grid de 8 direcciones) no es un desfase de render: es una corrección grande o una recuperación. Deslizar ahí la unidad la haría atravesar terreno intransitable; se salta. |
| `RECONCILE_EPS_TILES` | 0,01 | Sub-píxel a zoom 1 (0,01 tile = 0,64 px en X). Un desfase por debajo se anula y el registro deja de corregir. |

El uso de `1 − e^(−dt/τ)` en lugar de un factor fijo por frame es deliberado: con un factor fijo la velocidad
de convergencia dependería de los FPS, y el juego se vería distinto en un portátil que en una máquina de
escritorio.

**Por qué un desfase y no perseguir el objetivo.** El diseño anterior de esta sección suavizaba la posición
dibujada hacia el objetivo en cada frame. Con una unidad en marcha eso deja el dibujo permanentemente
retrasado —a 600 ms por tile y τ = 60 ms, una décima de tile— y el error nunca baja de `EPS`, así que la cota
de 300 ms provocaba un salto cada 300 ms durante todo el trayecto: el tirón que la reconciliación existe para
evitar. Con el desfase, el movimiento normal no se suaviza porque no hay nada que suavizar, y sólo las
discontinuidades entran en la cota.

Casos donde el *teleport* visual es correcto y esperado, y que el registro produce por construcción: la
**primera vez** que se dibuja una unidad (`entity.spawn`, primer `world.snapshot`) no hay continuidad
de la que partir; una unidad que deja de dibujarse —`entity.despawn`, guarnecida u oculta— pierde su registro,
así que **reaparece** donde diga el servidor; y una discontinuidad de más de `RECONCILE_SNAP_TILES`, como la
de un `unit.movement.completed` tras una recuperación de caída del servidor, se salta.

El picking (§7.5) usa la posición **dibujada**, la que el jugador ve.

---

## 6. Coordenadas: mundo, isométrico, pantalla

### 6.1 Las tres representaciones

> **Estado de §6: las fórmulas existen; el anclaje y el acotado, no como aquí.** `src/render/iso.ts` tiene
> `worldToIso`, `isoToWorld`, `isoToTile`, `worldToScreen` y `screenToTile` con las fórmulas de §6.2–§6.4, y
> la cámara se aplica como `position` + `scale` del contenedor raíz. Tres diferencias con lo que sigue: el
> rombo de un tile se dibuja **centrado** en `worldToIso(x, y)` —no colgado de su vértice superior—, por eso
> `isoToTile` redondea (`floor(w + 0.5)`) en lugar de truncar; el zoom va por pasos (§6.4) y la cámara la mueve el
> `CameraController` de §7.4.1, con su centro en tiles; y el tile pulsado **no** se acota al mundo antes de enviarlo. §6.5 se cumple.
> Tests: `src/render/iso.test.ts` (fórmulas, inversa, redondeo, picking con zoom), sin el recorrido
> exhaustivo de 512×512 de §12.1.

```
 MUNDO (tiles, int32)        ISOMÉTRICO (px de escena)        PANTALLA (px de viewport)
 x: 0..511 este                                                depende de cámara, zoom,
 y: 0..511 sur                origen fijo, sin cámara           tamaño de ventana y DPR
        |                              |                                 |
        |  proyección isométrica       |   cámara + zoom + centrado      |
        +----------------------------->+-------------------------------->+
        <-----------------------------+<--------------------------------+
                inversa (picking)                inversa de cámara
```

### 6.2 Mundo → isométrico

Fórmulas de proyección, con `TILE_W = 64` y `TILE_H = 32` (píxeles CSS, no de dispositivo):

```ts
export const TILE_W = 64;
export const TILE_H = 32;

export function worldToIso(x: number, y: number): Vec2 {
  return {
    x: (x - y) * (TILE_W / 2),   // (x - y) * 32
    y: (x + y) * (TILE_H / 2),   // (x + y) * 16
  };
}
```

Convención de anclaje: `worldToIso(x, y)` devuelve el **vértice superior** del rombo del tile `(x, y)`. El rombo ocupa entonces `[isoX - 32, isoX + 32]` en X y `[isoY, isoY + 32]` en Y. Los sprites de tile se dibujan con `anchor = (0.5, 0)`; los sprites de entidad, con el pie sobre el centro del rombo, es decir con `anchor = (0.5, 1)` y desplazamiento `+TILE_H/2` en Y.

Estas fórmulas aceptan `x`, `y` **continuos**: se aplican tanto a la `authoritativePosition` entera como a la `renderPosition` fraccionaria, sin caso especial.

### 6.3 Isométrico → mundo (inversa, para picking)

Despejando el sistema `isoX = (x - y)·32`, `isoY = (x + y)·16`:

```
x - y = isoX / (TILE_W/2)
x + y = isoY / (TILE_H/2)
=>  x = isoX / TILE_W + isoY / TILE_H
    y = isoY / TILE_H - isoX / TILE_W
```

```ts
export function isoToWorld(isoX: number, isoY: number): Vec2 {
  const a = isoX / TILE_W;   // = (x - y) / 2
  const b = isoY / TILE_H;   // = (x + y) / 2
  return { x: a + b, y: b - a };
}

export function isoToTile(isoX: number, isoY: number): { x: number; y: number } {
  const w = isoToWorld(isoX, isoY);
  return { x: Math.floor(w.x), y: Math.floor(w.y) };
}
```

Verificación rápida (debe estar en los tests): el centro del rombo del tile `(0,0)` está en `iso = (0, 16)`; `isoToWorld(0, 16) = (0.5, 0.5)`, cuyo `floor` es `(0, 0)`. El tile `(1, 0)` ancla en `iso = (32, 16)` y `isoToWorld(32, 16) = (1.0, 0.0)`. La composición `isoToTile(worldToIso(x, y) + (0, TILE_H/2)) === (x, y)` para todo tile del mundo es una propiedad testeable exhaustivamente sobre 512×512.

Tras el `floor`, el tile resultante se **acota al mundo** (`0 <= x < EO_WORLD_WIDTH`, `0 <= y < EO_WORLD_HEIGHT`) antes de usarse. Si el clic cae fuera, no se envía comando: se evita provocar `TARGET_OUT_OF_BOUNDS` desde el cliente cuando es trivialmente detectable en local. El cliente **no** replica las validaciones de transitabilidad más allá de un aviso visual: aunque conozca el terreno, la decisión de rechazar con `TARGET_NOT_WALKABLE` es del servidor.

### 6.4 Cámara: isométrico → pantalla

```ts
interface Camera { isoX: number; isoY: number; zoom: number }   // centro de la cámara en px de escena

function isoToScreen(cam: Camera, vw: number, vh: number, isoX: number, isoY: number): Vec2 {
  return { x: (isoX - cam.isoX) * cam.zoom + vw / 2, y: (isoY - cam.isoY) * cam.zoom + vh / 2 };
}

function screenToIso(cam: Camera, vw: number, vh: number, sx: number, sy: number): Vec2 {
  return { x: (sx - vw / 2) / cam.zoom + cam.isoX, y: (sy - vh / 2) / cam.zoom + cam.isoY };
}
```

En PixiJS esto se implementa como transformación del contenedor raíz del mundo (`position` + `scale`), no recalculando cada sprite. Rango de zoom: 0.5 a 2.0, con paso discreto; fuera de ese rango los atlas se ven mal y el culling deja de compensar.

> **El zoom (2026-12-23, [SPEC-WORLD-SPRITES](../specs/world-sprites.md) §4.8, E47).** Pasos fijos 0,5 · 0,75 · 1 ·
> 1,5 · 2 (`ZOOM_STEPS`, `src/render/zoom.ts`, puro); arranca en 1 y no se guarda. La rueda sobre el lienzo (un
> listener `{ passive: false }` que llama a `preventDefault`) y las teclas `+`/`=` y `-` cambian un paso; las teclas se
> ignoran con el foco en un campo o con `Ctrl`/`Meta`/`Alt`, como las de desplazamiento. La rueda va por gestos
> (`WheelZoom`): acumula 50 px y da un paso, e ignora el resto del gesto hasta una pausa de 200 ms, para que la inercia
> de un trackpad no salte varios pasos. Con la rueda, el punto bajo el cursor no se mueve (`zoomAround`); con el
> teclado, el centro. El cambio es instantáneo siempre, también sin `prefers-reduced-motion`. El zoom vive en el
> `CameraController` (`zoomStep`, `setViewport`), y la escena coloca y escala su contenedor raíz con `rootTransform`
> (`src/render/iso.ts`), probado contra `worldToScreen` a cada paso. El paso más lejano se acota con la ventana: un paso por debajo de
> 1 sólo se ofrece si las esquinas de la vista quedan dentro de los 5 × 5 chunks que manda el servidor, esté donde esté
> el centro en su chunk (`allowedZooms`: `medio alto / TILE_H + medio ancho / TILE_W ≤ radio · chunkSize − ½`, con el
> radio por defecto del servidor, 2, porque el protocolo no lo dice). De 1 en adelante siempre se ofrecen: acercar no
> enseña más. Al cambiar el tamaño del hueco, si el paso actual deja de caber, sube al siguiente que quepa; en
> 1920 × 1080 con chunks de 32, 0,5 no cabe. Los atlas (el pintado por código y los de imagen) llevan reducciones
> (`autoGenerateMipmaps`). Los nombres de las ciudades y su cuenta atrás conservan su tamaño en pantalla a cualquier
> paso (se contraescalan); las barras, peanas y enseñas escalan con el mundo. El filtro de la capa de sombras va a la
> resolución de la pantalla (`'inherit'`), para que no se emborrone a 2. El retraso de `session.view` (hasta 1 s)
> sigue como antes: deprisa, el borde vacío puede asomar un instante, también a zoom 1.

Pipeline completo de un clic:

```
pointerdown (clientX, clientY)
   → coordenadas locales del canvas (restar bounding rect, dividir por DPR si procede)
   → screenToIso(camera, vw, vh)
   → isoToTile()
   → clamp a [0, EO_WORLD_WIDTH) × [0, EO_WORLD_HEIGHT)
   → tile entero (int32, int32)  ← ÚNICO valor que puede cruzar hacia la capa 1
   → unit.move { unitId, target: { x, y } }
```

### 6.5 Por qué las coordenadas de pantalla nunca son estado

1. **Son derivadas y volátiles.** Dependen de la cámara, el zoom, el tamaño de la ventana y el *device pixel ratio*. Un `resize` o una rueda del ratón las invalida todas a la vez. Guardarlas equivale a mantener una caché sin invalidación.
2. **Crean una segunda fuente de verdad.** Si un panel del HUD dibuja distancias en píxeles y la lógica razona en tiles, las dos divergen en cuanto cambia el zoom.
3. **El servidor no las entiende.** El servidor nunca maneja píxeles: razona en tiles enteros. Un píxel que llegara al servidor sería un error de protocolo, no una unidad válida.
4. **Rompen el determinismo del testeo.** Los tests de coordenadas deben poder ejecutarse sin DOM ni canvas; si los píxeles fueran estado, testear implicaría un navegador.

Regla práctica: los píxeles nacen en la capa 3, viven un frame y mueren en la capa 3. La única excepción es el instante del picking, donde se convierten **inmediatamente** a tiles antes de tocar cualquier otra capa.

---

## 7. Capa 3 — Render con PixiJS 8

### 7.1 Grafo de escena

> **Los dibujos (2026-12-01, [SPEC-WORLD-LOOK](../specs/world-look.md), E46).** Desde E46 hay atlas: `src/render/art/`
> tiene un catálogo de dibujos por nombre (`catalog.ts`), hechos por código sobre un contexto 2D, que `ArtTextures`
> (`textures.ts`) pinta al montar la escena en un solo lienzo y reparte en texturas. El terreno de un chunk es una malla
> (cuatro vértices por tile) y sus adornos —árboles, rocas, picos—, otra, en `decorLayer` (hasta E52; ver «El bosque y los adornos»): encima del territorio y debajo
> de las entidades, para que ningún árbol tape una unidad. La malla de adornos se rehace sólo en los chunks donde cambia
> lo talado o lo picado, o donde aparece o se va una ciudad (su bloque va despejado y, desde el 2026-12-31, también el bosque de los dos tiles de delante: `frontTiles`, `RN-LOOK-037`). Las ciudades y los edificios son
> sprites; la muralla, dos, con media por detrás y media por delante. Sin atlas (o con un nombre sin dibujo) se pintan
> las siluetas de antes. Las unidades son sprites con fotogramas: `frames.ts` decide, sin Pixi, qué animación, qué
> fotograma y hacia dónde mira cada una, con la hora del servidor y no con los fps, y la escena sólo recorre por frame las
> que tienen algo que animar (`animated`), como ya hacía con las que se mueven. El store marca las unidades que mueren
> (`WorldChanges.deadUnits`, de `entity.despawn` con `DEAD`) para desvanecerlas; un golpe recibido las tiñe 150 ms; las
> obras cambian de dibujo al pasar de tramo (`SceneBuilding.completesAtMs`). Las olas son tres mallas por chunk de las que
> se ve una. Lo puro tiene tests (`art.test.ts`, `frames.test.ts`, `projection.test.ts`); la integración en `scene.ts`,
> no: pide un navegador.
>
> **El bosque y los adornos (2026-12-30, [SPEC-FOREST-DECOR](../specs/forest-decor.md), E52).** Los adornos ya no van
> en una capa propia debajo de las entidades (`decorLayer` desaparece): `decorRows` (`art/chunkMesh.ts`) los da por
> filas, una por diagonal del mundo, y cada fila es un contenedor de `entityLayer` con `zIndex = decorDepth(x + y)`,
> así que un árbol queda detrás de la unidad o el edificio que tiene delante y tapa a los de detrás. Un tile de bosque
> lleva un árbol (`speciesOf`: seis especies por rodales), un tocón a su lado por debajo de la mitad de su madera y
> sólo tocones agotado; cada adorno dice su dibujo por código (`name`) y su imagen (`img`), y se pinta con ella si su
> clase está completa. `occlusion.ts` (puro) decide si un árbol tapa el cuerpo de una unidad (`hiddenByTree`), y la
> escena pinta entonces su silueta: el mismo dibujo en `ghostLayers`, dos capas encima de `entityLayer` (propia y
> ajena), cada una con un `ColorMatrixFilter` que lo deja en un solo color, limitado a la caja de las que se
> ven (`ghostArea`): sin ninguna, la capa no se pinta y no cuesta. Se vuelve a mirar cuando la unidad se mueve
> y cuando cambian los árboles (`ghostDirty`). Los adornos del prado (`meadowOf`) salen de las coordenadas, en corros, y
> sólo existen con imagen (`Placed.name` es `null`); las rocas, los cascotes y el peñasco tienen imagen y dibujo por
> código. La capa de sombras de las imágenes va al 45 %.
>
> **El suelo continuo (2026-12-29, [SPEC-GROUND](../specs/ground.md), [ADR-056](../decisions/ADR-056-ground-layers-and-textures.md), E51).**
> El suelo de un chunk ya no es una malla de rombos recortados del atlas: son capas de malla, una por textura
> (`art/ground.ts`, puro). `baseLayers` da la base, cada tile con la textura de su terreno (`TERRAIN_GROUND`; el camino
> usa la tierra); encima va `dryLayer`, el pasto seco sobre la hierba; y cada ciudad lleva su tierra pisada
> (`cityEarth`, el bloque y un tile más) en `earthLayer`, sobre el suelo de los chunks, que se crea y se va con ella.
> Cada vértice lleva su posición, dónde cae en la textura (por la posición en la escena, no por tile: 512 píxeles de
> lado, con un desplazamiento entero por chunk para que las coordenadas sean pequeñas), un peso y un tono
> (`toneAt`, la variación grande, que sale de las coordenadas del mundo con `art/noise.ts`). `GroundTextures`
> (`art/groundTextures.ts`) tiene una textura repetida por clase de suelo, la textura de ruido y el sombreador, el
> único escrito a mano del proyecto: la capa se ve donde su peso, movido por el ruido y por el brillo de su propia
> textura, pasa de un umbral (`LayerLook`). Las texturas nacen pintadas por código (`art/groundPaint.ts`: un tono por
> terreno y un grano que casa consigo mismo) y, con las imágenes encendidas, `ImageArtLoader` pide las de la lista
> `ground` del índice (WebP de 512 × 512) y cada una sustituye a la suya sin rehacer mallas. El sombreador pide WebGL 2
> (`groundSupported`); sin él, el suelo es la malla de rombos del atlas de antes, ya con un solo tono por terreno, y sin
> atlas, el `Graphics` de rombos lisos. Sobre la base van además los bordes de cada chunk (`buildEdges`):
> `borderLayers` da, por cada terreno, una malla sobre los tiles vecinos de menor prioridad (`LAND_PRIORITY`: camino,
> hierba, colina, bosque, montaña), y `shoreLayer`, una sobre la tierra que toca el agua, que se pinta cuatro veces
> (arena, agua, agua clara y espuma; las dos últimas son bandas, con `tint`, `band` y `broken` de `LayerLook`). Los
> pesos miran los ocho vecinos con `groundAt`, también los del chunk de al lado; cada `ChunkEntry` guarda en `known`
> qué vecinos habían llegado (`neighboursKnown`) y `refreshEdges` rehace sus bordes cuando cambia. Lo puro tiene tests (`ground.test.ts`); lo que decide el sombreador, no: se
> mira en el navegador.

> **Las imágenes (2026-12-23, [SPEC-WORLD-SPRITES](../specs/world-sprites.md), E47).** El catálogo tiene dos fuentes:
> el dibujo por código de siempre y los atlas de imagen de `public/art/` (un PNG y un JSON por atlas, listados en
> `index.json` con su procedencia). Se ven sin pedirlos desde el 2026-12-30 (`IMAGES_BY_DEFAULT`, `art/imageLoad.ts`):
> `?arte=codigo` en la dirección los apaga (`imagesEnabled`, que lee
> `GameCanvas` y pasa a `IsoScene` como `SceneOptions.images`). Encendidos, la escena pide el índice y, a la vez, los atlas de
> edificios y adornos (`ImageArtLoader`, `art/imageLoad.ts`; los de unidades, abajo, en E49); apagado no pide nada y la escena es la de E46. Lo puro va sin Pixi: los nombres
> y lo que necesita cada tipo (`art/imageNames.ts`), la validación del índice y de cada JSON y el catálogo de lo que
> llegó (`art/imageAtlas.ts`), y la dirección de ocho, la animación, el tinte y el cadáver (`art/imageFrames.ts`).
> `ImageTextures` (`art/textures.ts`) sube cada atlas que llega y valida; uno que falla se avisa una vez y sus nombres
> siguen por código. Un tipo pasa a imágenes sólo cuando tiene todos sus nombres (el árbol, el tocón, las unidades y,
> desde E48, la casa, el mercado y el centro urbano; desde E50, el castillo y el taller); al llegar, lo que ya se ve de ese tipo se repinta. Con imagen, el color del dueño es una máscara en gris
> teñida con `tint` encima del cuerpo, sin filtros por sprite; la peana de la unidad y una enseña sobre el edificio dicen
> el dueño sin el color. Las sombras de las imágenes van en `shadowLayer`, entre el territorio y los adornos: se pintan
> opacas y la capa entera lleva un único `AlphaFilter` (su `filterArea`, el viewport), para que dos sombras que se cruzan
> no oscurezcan el doble; los dibujos por código conservan su sombra horneada. Los adornos de un chunk son una malla
> por atlas (`decorMeshes`) en un contenedor de `decorLayer` (desde E52, por filas en `entityLayer`), y sus sombras, otra en `shadowLayer`; el suelo siguió en
> el atlas por código hasta E51 («El suelo continuo», más abajo). Una unidad con imágenes mira en ocho direcciones (cinco generadas y tres en espejo) y, al morir,
> cae y deja un cadáver que se desvanece en 10 s (`Corpses`): ya no está en `units`, así que no se selecciona, y se
> retira si sale de la vista o al destruir la escena. Lo puro tiene tests (`images.test.ts`, y `publicArt.test.ts`,
> que lee los ficheros reales de `public/art/`); la integración en `scene.ts`, no.

> **La ciudad a escala (2026-12-24, [SPEC-CITY-SCALE](../specs/city-scale.md), E48).** Cada edificio se apoya en el
> centro de su hueco y el centro urbano, en el del suyo. Lo calcula la proyección con `src/render/cityGeometry.ts`, sin
> Pixi: `SceneBuilding.x, y` son ese centro, en tiles continuos, y `depth`, su orden. El hueco depende del
> centro de la ciudad: sin ella a la vista, el edificio va en su tile.
> El dibujo por código se amplía al pintarlo (`CODE_SCALE`, `art/buildingArt.ts`): ×2 la casa, el taller y el mercado,
> ×1,45 el castillo, ×2,25 el centro urbano y ×7/3 la muralla. Las imágenes van a su tamaño, sin ampliar:
> la casa y el mercado con sus seis estados y el centro urbano (`paintCity`) con uno, porque ni se construye ni se daña.
> El nombre, la cuenta atrás y el contorno del asalto se colocan según lo alto del centro urbano pintado
> (`CityEntry.top`); el contorno (`assaultOutline`) rodea el bloque entero. La torre
> del centro urbano tapa en parte los huecos del fondo; el clic sale del tile y no del dibujo, así que siguen pulsándose.

> **Los edificios que faltan (2026-12-25, [SPEC-BUILDING-SPRITES](../specs/building-sprites.md), E50).** El castillo y
> el taller tienen imagen con los seis estados de siempre (`IMAGE_BUILDINGS`, `art/imageNames.ts`), y la
> muralla también. Cada edificio con imagen lleva una sola enseña, la del cliente, con su forma según el dueño. Un fotograma
> puede decir dónde va: `fx` y `fy`, en píxeles del recorte como el ancla (`ImageFrame.flag`), son la punta del mástil
> del modelo, y el paño cuelga de ahí sin otra asta; sin ellos, va con su asta centrada sobre lo más alto de la imagen.
> La geometría está en `src/render/buildingPlace.ts`, sin Pixi: la enseña (`pennantOf`), la barra de vida, por encima de
> la imagen y de la enseña (`buildingBarTop`), y la altura de la que sale el disparo de un castillo con imagen
> (`shotHeight`, la corona de la torre); el del dibujo por código sale de donde salía.
>
> **La muralla** son dos imágenes, `wallBack` y `wallFront`, de un solo tipo con doce nombres: sin las dos mitades
> enteras va por código. `buildingImage` da la del fondo y `buildingFrontImage`, la del frente, siempre en el mismo
> estado. Cada una es un contenedor de `entityLayer` con su máscara y su sombra, anclado en el centro del bloque: la del
> fondo, en `SceneBuilding.depth`, detrás de toda la ciudad, y la del frente (`BuildingEntry.front`), en `frontDepth`,
> delante. Todo cabe en la franja de profundidad de la ciudad, así que el orden de las unidades de fuera no cambia. La
> enseña y la barra de vida son únicas y van en la del frente, sobre la puerta (`wallBar`). El clic sigue saliendo de la
> huella (`buildingAt`).

> **Las unidades con imágenes (2026-12-25, [SPEC-UNIT-SPRITES](../specs/unit-sprites.md), E49).** Las ocho unidades
> tienen sus nombres y sus fotogramas por dirección en `IMAGE_UNIT_FRAMES` (`art/imageNames.ts`), la misma tabla que
> `UNIT_FRAMES` de `tools/art/render.py`; mientras un tipo no tenga todos los suyos en `public/art/`, va por código.
> - **La animación** (`imageAnimOf`, `art/imageFrames.ts`): andar manda sobre golpear, y golpear sobre trabajar; lo que
>   un tipo no tiene no se pide. El aldeano enseña lo que hace: con carga, el tronco o, si `carryingResource` es `STONE`,
>   el capazo; trabajando, el hacha o el pico según `SceneUnit.workResource`. Ese campo lo saca la proyección del terreno
>   del tile de la unidad, porque se trabaja sobre el propio recurso; `carryingResource` no sirve: el servidor no lo
>   manda mientras trabaja y el store guarda el del viaje anterior. El botín de un guerrero, que sus imágenes no llevan,
>   se pinta con el fardo por código.
> - **El ritmo:** andar es un ciclo por tile a la velocidad base de cada tipo (`imageFrameMs`). El golpe se pinta una vez
>   por intervalo de ataque del servidor (`attackCycleMs`: 1 500 ms, y 3 000 el ariete), a 85 ms por fotograma, y el resto
>   del ciclo la unidad está en guardia; con `prefers-reduced-motion` se queda en el impacto. El dibujo por código sigue
>   con 1 500 ms para todas (`ATTACK_CYCLE_MS`, `frames.ts`).
> - **Los restos:** deja cadáver el tipo que tiene caída (`leavesCorpse`), todos menos la caravana, que el servidor nunca
>   da por muerta: una capturada llega como `entity.despawn` con `REMOVED` y un `entity.spawn` con su dueño nuevo.
> - **Los atlas a demanda:** una fila de `index.json` con `unitType` es de una unidad y no se pide al encender. La escena
>   llama a `ImageArtLoader.needUnit(tipo)` con cada unidad que entra o cambia, y sólo la primera vez de cada tipo se
>   piden sus atlas (pueden ser varios). Se entregan cuando han llegado todos; si falla uno, se avisa una vez, no se
>   reintenta y el tipo sigue por código.
> - **Lo que no cabe en una casilla** (`src/render/unitPlace.ts`, sin Pixi): el orden de dibujo (`unitDepth`) y el clic
>   (`unitAtTile`) salen de la casilla y no saben el tipo. La peana y el anillo de selección sí (`unitFootprint`), y la
>   barra de vida y el estandarte se colocan según lo alto del reposo del tipo (`unitTop`), no del fotograma puesto, para
>   que no suban y bajen con cada golpe, y sin pasar del cuerpo (una tabla por tipo): no flotan sobre la punta de la lanza.
> - **El peso** lo mide `publicArt.test.ts` sobre los ficheros reales: 12 MB como mucho en `public/art/` y 5 MB lo que se
>   descarga con una ciudad propia a la vista (los atlas sin `unitType`, el aldeano, el guerrero y la unidad de
>   civilización que más pese).

> **Las casas distintas (2026-12-30, [SPEC-BUILDING-VARIANTS](../specs/building-variants.md), E53).** Una casa terminada
> se pinta con una de cuatro: la de siempre (`house`) o una de `IMAGE_HOUSES` (`art/imageNames.ts`). Cuál, lo dice
> `houseKindOf` (`art/houseVariant.ts`, sin Pixi) a partir de `SceneBuilding.slot`, su ciudad y el desplazamiento de su
> ancla, que pone la proyección: las cuatro se turnan alrededor del centro en un orden que sale de la ciudad, y dos huecos
> que se tocan no repiten. Cada una es un tipo de imagen: `buildingImage` recibe si ese tipo ha llegado entero y, si no,
> da el nombre de la de siempre, igual que en obras. `buildingImageKinds` dice qué tipos obligan a repintar un edificio
> cuando llega un atlas. La de siempre tiene además su vista girada (`TURNED_HOUSE`), que le toca a los huecos de la mitad
> derecha de la pantalla; sin ella, va sin girar. Con el dibujo por código no hay variantes.

> **El tamaño del lienzo (2026-12-01).** La escena mide el hueco que le deja la página (`watchSize`,
> `src/render/stageSize.ts`, con `ResizeObserver`), no el lienzo ni la ventana: `autoDensity` le fija al lienzo su
> tamaño en píxeles, y la barra o un panel cambian el hueco sin que cambie la ventana. La maquetación (la barra que
> salta de línea, el hueco y el error) está en `src/ui/shell.ts`, con sus tests; los de disposición miran los estilos
> y que la página los use, no un navegador.

> **Estado: objetivo.** El grafo real (`IsoScene`, `src/render/scene.ts`) es `Application` (`antialias: true`,
> `resolution = devicePixelRatio`, `autoDensity`) → `root` (la cámara) → `terrainLayer`, `territoryLayer` (el
> overlay de territorios, entre el suelo y las entidades) y `entityLayer` (ciudades y unidades). No hay `fxLayer`
> ni overlay de safe zones, tile resaltado o ruta prevista. Desde E51 el terreno de un chunk son capas de malla con
> un sombreador propio (§7.1, «El suelo continuo»), y entre `terrainLayer` y las olas va `earthLayer`, la tierra de
> las ciudades; lo que sigue describe el respaldo sin atlas. El terreno es un `Graphics` **por chunk** a la
> vista —los rombos de sus `size × size` tiles en un solo objeto de escena, construido cuando el chunk entra en
> la caja de tiles visible y retirado cuando queda a más de un chunk de ella (§7.4)—, no una `RenderTexture`
> por chunk: Pixi lo tesela y lo pinta en pocos *draw calls*, pero sigue siendo geometría, no una textura
> cacheada.

```
Application (canvas WebGL, resolution = devicePixelRatio, antialias = false)
└── worldRoot          Container   ← cámara: position + scale
    ├── terrainLayer   Container   ← un Sprite por chunk, textura cacheada
    ├── overlayLayer   Container   ← territorios, safe zones, tile resaltado, path previsualizado
    ├── entityLayer    Container   ← sortableChildren = true (unidades, edificios)
    └── fxLayer        Container   ← selección, indicadores de destino
uiRoot (DOM, React)                ← HUD por encima del canvas, fuera de Pixi
```

El terreno se rasteriza **por chunk**: cuando llega un `ChunkTerrain` completo, se compone su rombo 32×32 en una `RenderTexture` y se añade como un único `Sprite` al `terrainLayer`. Redibujar 25 600 tiles individuales cada frame es inviable; con este esquema el terreno cuesta 25 draw calls, no 25 600.

### 7.2 Orden de dibujado (depth sorting)

> **Estado: objetivo; existe la versión simple.** `depthOf(x, y) = x + y` sobre la posición **dibujada**; la
> ciudad usa la suya y la unidad la suya más 0,5, y la escena ordena `entityLayer.children` por `zIndex` en cada
> frame. No hay `LAYER_BIAS`, ni sub-pasos, ni desempate por `id`.
>
> Desde E48 toda la ciudad ocupa una franja de menos de una unidad alrededor de `centro + 0,5` (`cityGeometry.ts`).
> Dentro, cada edificio se ordena por la esquina delantera de su hueco, con media muralla detrás de todo y media
> delante. Como las unidades no entran en el bloque, las que lo rodean quedan enteras por delante o por detrás.

En proyección isométrica el orden de pintado *es* la profundidad. Un objeto tapa a otro si está "más al frente", y en esta proyección eso se ordena por `x + y` ascendente: cuanto mayor es `x + y`, más abajo/adelante en pantalla y más tarde debe dibujarse.

```ts
const LAYER_BIAS = { DECOR: 0, BUILDING: 1, UNIT: 2, FX: 3 } as const;

/** rx, ry son renderPosition (continuos), no la posición autoritativa. */
function depthIndex(rx: number, ry: number, bias: number): number {
  // 64 sub-pasos por tile: suficiente para que el orden cambie de forma continua
  // durante la interpolación sin producir parpadeos por redondeo.
  return Math.round((rx + ry) * 64) * 4 + bias;
}
sprite.zIndex = depthIndex(rec.x, rec.y, LAYER_BIAS.UNIT);
```

Cota superior: `(511 + 511) * 64 * 4 + 3 = 261 635`, holgadamente dentro de `int32`.

Detalles que importan:

- El sorting usa `renderPosition`, no `authoritativePosition`. Con la posición discreta, una unidad que cruza por delante de un edificio "saltaría" de detrás a delante en el instante del cambio de tile.
- Empates (`x + y` idéntico): el `bias` de capa los resuelve de forma estable; entre unidades de la misma capa y misma profundidad se desempata por `id` para que el orden sea determinista entre frames y no titile.
- `sortableChildren = true` reordena el contenedor cada frame en O(n log n). Con las cantidades del MVP (unas pocas decenas de entidades por área de interés) es irrelevante; si crece, la mitigación es un *bucket sort* por `x + y` incremental, ya que entre frames casi ningún elemento cambia de posición relativa. Optimización: **Fuera de MVP**.

### 7.3 Bucle de frame

> **Estado: ajustada al código.**

Dos caminos, con costes distintos: **por cambio del store** y **por frame**.

Por cambio (`useWorldStore.subscribe` en `GameCanvas`, sólo cuando `changes` es otro, §4.2): la proyección
pura `projectChanges` (`src/render/projection.ts`) convierte **únicamente los ids señalados** en `SceneUnit`,
`SceneCity` y `SceneTerritory` —una unidad guarnecida o despawneada va en `removedUnits`— y
`IsoScene.apply(SceneUpdate)` crea, actualiza o retira esos sprites y nada más; con `changes.all` (snapshot,
reconexión, primera vez) la proyección es completa y la escena retira lo que no venga. La unidad tocada entra
en el conjunto de **activas**; una ciudad tocada actualiza posición, opacidad (`presenceState`), etiqueta
(`name`) y color (propia o no) comparando con lo último aplicado, como hace la firma de los territorios: antes
la etiqueta y el color se fijaban al crear el sprite y un `city.update` con `name` no se veía.

Por frame, lo que hace hoy `IsoScene.draw` (`src/render/scene.ts`), registrado en el `ticker` de Pixi:

```
ticker (hasta 60 fps; deltaMS acotado a 100 ms por Pixi)
  1. cámara: position + scale del contenedor raíz
  2. reconciler.frame(serverTimeMs(), ticker.deltaMS)           // un instante del servidor por frame
  3. culling (§7.4): rectángulo de tiles de la cámara; SÓLO si cambió o llegó terreno,
       chunks de terreno que entran y salen, y `visible` de unidades y ciudades
  4. por cada unidad ACTIVA (en movimiento, recién cambiada o con desfase por corregir):
       pos = reconciler.position(unit.id, { x, y, movement })    // interpolación + corrección (§5.3)
       sprite.position = worldToIso(pos.x, pos.y)
       sprite.zIndex   = depthOf(pos.x, pos.y) + 0.5
       quieta y ya en su sitio → deja de ser activa hasta su próximo delta
  5. disparos de los castillos
  6. por cada ciudad BAJO ASALTO: assaultCountdownText(endsAtMs, serverTimeMs()); sólo si cambió
       el texto («Cae en 1:45», «Cayendo…» a cero), se reescribe (SPEC-ASSAULT-MAP §4.5)
  7. las ciudades que cayeron a la vista bajan su alfa durante 1 s y se retiran; con imágenes, los
       cadáveres avanzan su caída y su desvanecido con el mismo deltaMS (SPEC-WORLD-SPRITES §4.7)
  8. ordenar entityLayer por zIndex, sólo si algún zIndex cambió o entró un sprite
```

Una unidad quieta no cuesta nada por frame; las ciudades y los territorios sólo se tocan en `apply`, salvo la
cuenta atrás de las que están bajo asalto. El reloj
sí se evalúa en cada frame, a través de la función `serverTimeMs` que la escena recibe al construirse. Medido
en `src/state/world.perf.test.ts` (informativo, 2 000 unidades): store + proyección + selector del HUD cuestan
16–17 µs por `entity.update` (el store, 4; la mayor parte del resto es el selector del HUD, que recorre las
unidades sin reservar memoria), y ninguno re-renderiza React. Si algún día esa cuenta importa, el selector
puede mantenerse incremental con los ids de `changes`.

Diseño objetivo que el bucle real **todavía no** hace: el terreno compuesto por chunk en una `RenderTexture`
(hoy es un `Graphics` por chunk, §7.1), el `depthIndex` con *bias* de capa de §7.2, el *bucket sort* cuando
cientos de unidades se muevan a la vez (hoy, si alguna activa cambia de profundidad, se reordena todo el
`entityLayer`) y el seguimiento de cámara con inercia. Lo que sí hace, desde `EO-122`, es avanzar la cámara
con el `deltaMS` del *ticker* al principio de cada frame (`CameraController.step`) y entregar su centro a la
página (`onCameraFrame`), que decide si envía `session.view` (§7.4.1). Tampoco evita asignar un `{ x, y }` por
unidad activa y frame; no se ha medido que importe.

### 7.4 Área de interés, culling y `session.view`

> **Estado:** la cámara desplazable y el envío de `session.view` están **implementados** tal como dice §7.4.1
> (`EO-122`). El culling existe desde 2026-10-27 (`src/render/culling.ts`, puro, con `culling.test.ts`): en
> cada frame la escena calcula el rectángulo de tiles que cubre el viewport a partir de sus cuatro esquinas
> (`visibleWorldRect`: la caja envolvente del rombo visible, que lo dobla) y **sólo si cambió** —la cámara
> cruzó un tile, cambió el zoom o el tamaño— o llegó terreno, crea los chunks de terreno que entran en esa caja,
> retira los que quedan a más de un chunk de ella y decide `visible` de unidades y ciudades por su anclaje
> contra el viewport en píxeles de escena con 288 px de holgura (`visibleIsoRect`, exacto; 128 hasta E48); una unidad activa
> lo reevalúa al moverse. Diferencias con lo que sigue: los chunks fuera se destruyen y se reconstruyen en
> lugar de marcarse `renderable = false` (son `Graphics`, no sprites con textura, y construir uno cuesta una
> vez por entrada en vista); el margen de entidades es en píxeles, no en tiles; y los territorios no se
> recortan, porque son pocos y grandes. Antes, cada frame recorría el cuadrado de tiles del viewport creando
> una clave por tile y un `Graphics` por tile, y ninguna entidad se descartaba por visibilidad.

El servidor ya limita lo que envía: suscripción **por chunk**, radio por defecto **2 chunks** (`EO_INTEREST_RADIUS_CHUNKS = 2`), es decir 5×5 chunks = 160×160 tiles alrededor del centro de vista. Eso no basta como culling de render: a zoom 1 en un viewport de 1920×1080 son visibles del orden de 30×34 tiles (unos 1000 tiles), frente a los 25 600 del área de interés. El cliente hace por tanto **su propio culling**:

- Terreno: se calcula el rectángulo de mundo visible a partir de las cuatro esquinas del viewport pasadas por `screenToIso` + `isoToWorld`, se expande un chunk de margen y se marcan `renderable = false` los sprites de chunk fuera de él.
- Entidades: mismo rectángulo con margen de 2 tiles (una unidad cuyo pie está fuera puede tener el sprite dentro).
- El culling se recalcula solo cuando la cámara se mueve o cambia el zoom, no cada frame.

`session.view` está sujeto a rate limit en el servidor. El cliente lo emite **solo cuando el centro de la cámara cruza a otro chunk**, y como máximo una vez por segundo (muy por debajo de los 20 msg/s permitidos). El centro se envía en tiles enteros. Al conectar no se envía nada: el servidor centra la vista en la ciudad del jugador.

#### 7.4.1 Cámara desplazable (`EO-122`)

Especificación de la cámara y del envío de `session.view`, decidida el 2026-10-21 antes de implementarla y
**ajustada al código** que la implementa (`src/render/camera.ts`, `src/state/viewSync.ts`, `GameCanvas.tsx`,
`app/page.tsx`). Las referencias de mecánica son las del RTS clásico: desplazar con el teclado o arrastrando, y
una tecla que vuelve al centro urbano.

**Estado de la cámara.** Un `CameraController` (`src/render/camera.ts`, sin Pixi ni DOM) guarda el **centro en
coordenadas de mundo continuas** (tiles fraccionarios), no en píxeles: así el recorte a los límites del mundo y
el cálculo del chunk son aritmética de tiles. Guarda también el zoom (§6.4). La cámara se construye a partir de ese
centro en cada frame (`worldToIso`), y el picking usa la misma cámara del frame.

| Regla | Valor |
|---|---|
| Posición inicial | La **primera vez** que el store conoce la ciudad propia, la cámara se centra en ella. Después nada la recentra sola: ni un snapshot, ni una reconexión, ni un `city.update` |
| Teclado | Flechas y `W`/`A`/`S`/`D` desplazan la cámara **en pantalla** (arriba es arriba en la pantalla, no `-y` del mundo) a `CAMERA_PAN_PX_PER_S` = 900 px/s a zoom 1, mientras la tecla esté pulsada. El desplazamiento usa el `deltaMS` del *ticker*, así que no depende de los FPS |
| Arrastre | Botón **derecho** o **central** sobre el lienzo: el mapa sigue al cursor (la cámara se mueve en sentido contrario al arrastre). El botón izquierdo conserva seleccionar y ordenar; el menú contextual del navegador se suprime sobre el lienzo |
| Recentrar | `H` vuelve a centrar la cámara en la ciudad propia (en la referencia, la tecla del centro urbano). La cámara **recuerda** la ciudad desde la primera vez que la ve: lejos de casa, el snapshot del área ya no la trae y el store no la tiene |
| Ir a un aviso | «Ir» en un aviso en vivo (§4.8) centra la cámara en su tile, por la prop `focus` de `GameCanvas`. Es la única otra forma de moverla sin teclado ni arrastre, y sólo con el clic del jugador |
| Límites | El centro se recorta a `[0, width − 1] × [0, height − 1]` en tiles, con las dimensiones del `session.welcome` |
| Foco | El teclado se ignora si el foco está en un `input`, `textarea` o `select`, o con `Ctrl`/`Meta`/`Alt` pulsados: no se roban los atajos del navegador |

**Envío de `session.view`.** Lo decide un `ViewSync` (`src/state/viewSync.ts`, puro), que la página consulta en
cada frame con el centro de la cámara y el reloj monótono local, y que devuelve el tile que hay que enviar o
nada. La página llama a `GameClient.setView` con ese tile; la escena nunca envía nada.

| Regla | Detalle |
|---|---|
| Qué se envía | El centro de la cámara redondeado hacia abajo a tile entero y recortado al mundo: `{ x, y }` enteros, nunca píxeles |
| Cuándo | Sólo cuando el **chunk** de ese tile (`floor(x / chunkSize)`, `floor(y / chunkSize)`) es distinto del chunk del último centro que conoce el servidor |
| Cadencia | Como mucho uno cada `VIEW_MIN_INTERVAL_MS` = 1000 ms. Si la cámara cruza de chunk antes de que pase el segundo, se envía al cumplirse, con el centro de ese momento (y nada si para entonces ha vuelto al chunk ya conocido) |
| Qué cuenta como «conocido por el servidor» | Al empezar una sesión, el centro en que el servidor sirvió el snapshot inicial: la ciudad propia, o el centro del mundo si el jugador no la tiene. Después, el último centro enviado |
| Sesión | Entre un `session.welcome` y su snapshot inicial no se envía nada; tras un cierre, nada hasta la siguiente sesión. Así una reconexión **restaura la vista**: si la cámara estaba lejos de la ciudad, el primer frame después del snapshot inicial envía su centro |
| Respuesta | El servidor responde con un `world.snapshot` del área nueva con el `requestId` del comando, que reemplaza unidades, ciudades y territorios del store y conserva el terreno ya recibido (§4.3). La unidad seleccionada que queda fuera del área se deselecciona |

Una cámara que el jugador arrastra deprisa cruza varios chunks por segundo; con la cadencia de 1 s se envía a
lo sumo un `session.view` por segundo, y cada uno lleva el centro más reciente. El coste en el servidor es un
`RequestSnapshot` por segundo y jugador en el peor caso, muy por debajo del *token bucket* de 20/s.

Lo que esta sección **no** hace, a propósito: desplazamiento por el borde de la pantalla, minimapa, y
`entity.spawn` / `entity.despawn` incrementales al cambiar de área (el servidor responde con un snapshot,
[../specs/websocket-protocol.md](../specs/websocket-protocol.md) §7.3). Consecuencia visible: lejos de casa, el
HUD cuenta sólo las unidades propias que hay en el área, porque el store sólo replica el área. Una unidad que
entra en el área ya observada sí aparece sin esperar al siguiente snapshot: desde 2026-10-26 el servidor emite
`entity.spawn` —con su polilínea— a quien gana el chunk y `entity.despawn OUT_OF_INTEREST` a quien lo pierde
([networking.md](./networking.md) §4.3), y el reducer ya los aplica (§12.4).

**Tests.** `src/render/camera.test.ts` (dirección en pantalla, independencia de los FPS, arrastre, recorte, ciudad
recordada, teclas) y `src/state/viewSync.test.ts` (sin envíos fuera de sesión ni antes del snapshot inicial,
cambio de chunk, cadencia de 1 s con el centro más reciente, recorte, restauración tras reconectar); quince
mutaciones de sus guardas, todas muertas. Verificado en el navegador contra un servidor vivo sobre
`empires_test`: el arrastre envía un `session.view` con el centro en tiles enteros y el servidor responde con el
snapshot del área nueva (con el `requestId` y terreno sólo de los chunks nuevos); el centro se recorta al borde
del mundo; y una reconexión forzada restaura la vista sin esperar.

### 7.5 Picking

> **Estado: objetivo; existe una versión por tile.** Un único `pointerdown` **del botón izquierdo** en el
> `stage` traduce el punto a tile (`screenToTile`) con la cámara del frame —el derecho y el central arrastran la
> cámara, §7.4.1—; si alguna unidad se **dibuja** en ese tile (su posición del reconciliador,
> redondeada), es un clic sobre ella —la página sólo selecciona unidades propias—; si no, es un clic sobre el
> tile. Con una unidad seleccionada, un clic sobre el bloque de una ciudad es `unit.garrison` (o `unit.pillage`, con un guerrero y una ciudad ajena; `unit.demolish` si el tile cae en el hueco de una casa de esa ciudad), uno sobre un bosque
> o una colina con un aldeano es `unit.gather` (§4.4) y cualquier otro tile es `unit.move`. No hay `hitArea` por sprite, ni orden con clic derecho (el derecho arrastra la cámara), ni
> tecla de cancelación, ni resaltado del tile bajo el cursor.

Dos niveles, resueltos en este orden:

1. **Entidad**: `eventMode = 'static'` en los sprites de `entityLayer`, con `hitArea` rectangular ajustada al cuerpo del sprite. Pixi resuelve el impacto respetando el orden de dibujado, de modo que la entidad "más al frente" (mayor `x + y`) gana, que es exactamente lo que espera el jugador.
2. **Tile**: si ningún sprite captura el evento, se aplica el pipeline de la sección 6.4 sobre el `overlayLayer`, que actúa como plano de suelo.

Interacción MVP: clic izquierdo sobre unidad propia = seleccionar; clic derecho (o clic izquierdo con unidad seleccionada) sobre tile = `unit.move { unitId, target: { x, y } }`; tecla de cancelación = `unit.cancel_move { unitId }`. El comando lleva un `requestId` UUIDv4 nuevo generado en la capa 1.

El tile bajo el cursor se resalta continuamente en `overlayLayer` usando la misma función de picking; ese resaltado es el mejor test manual de que la inversa de coordenadas es correcta.

### 7.6 Presupuesto de rendimiento

> **Estado: objetivo en el presupuesto; cumplido en React.** Desde E46 todo sale de un atlas (§7.1). El
> antialias está activo y nadie ha medido el presupuesto por fase en el navegador. Sí se cumplen: React no se
> re-renderiza por frame ni por delta ajeno —la página se suscribe con un **selector memorizado por valor**
> (`createHudSelector`, `src/state/selectors.ts`: unidades propias, guarnecidas y ciudad propia; misma vista ⇒
> misma referencia, test en `selectors.test.ts`), la escena recibe sólo los ids cambiados (§7.3) y la posición
> interpolada nunca llega a React—, y `resolution: devicePixelRatio` con `autoDensity`. La fila «lectura de
> store + diff de entidades» es hoy la proyección por ids de §7.3; la fila «sorting y culling» sigue sin medir.

Objetivo: **60 fps sostenidos**, es decir **16.67 ms por frame**. Presupuesto orientativo:

| Fase | Presupuesto |
|---|---|
| Lectura de store + diff de entidades | ≤ 1 ms |
| Interpolación + reconciliación + escritura de transformaciones | ≤ 3 ms |
| Sorting y culling | ≤ 2 ms |
| Render de Pixi (draw calls) | ≤ 8 ms |
| Margen para React/HUD y GC | ≥ 2 ms |

Con un tick de 100 ms hay **6 frames por tick**: el render tiene que inventar visualmente 5 de cada 6 frames. Esto no es opcional, es la razón de ser de la capa de interpolación.

Medidas concretas:

- **Sprite batching**: un único atlas de texturas para terreno y unidades. Cambiar de textura base rompe el lote; cambiar de `blendMode` o aplicar filtros también. Los filtros por sprite están prohibidos en el camino caliente; el resaltado de selección se hace con un sprite adicional, no con un filtro.
- **Sin re-render de React por frame.** El HUD se suscribe con selectores estrechos y comparación por igualdad; los valores que cambian a ritmo de frame (posición interpolada) no se exponen a React en absoluto. Un contador de FPS, si se muestra, se actualiza como máximo 2 veces por segundo.
- `antialias: false` y `roundPixels: true` en sprites de terreno: el arte isométrico con bordes duros se ve peor con AA y cuesta más.
- `resolution: devicePixelRatio` con `autoDensity: true`; `TILE_W`/`TILE_H` siguen siendo píxeles CSS.
- Pestaña en segundo plano: el `ticker` de Pixi se pausa, pero el WebSocket sigue vivo (la presencia depende de él). Al volver, la reconciliación detecta un error grande y hace *snap*, que es el comportamiento correcto.

---

## 8. React frente a PixiJS: reparto de responsabilidades

> **Estado: el reparto existe; buena parte de las piezas, no.** React tiene el formulario de alta y entrada, el
> HUD de una línea (conexión, ciudad, era, población, presencia, botones para sacar unidades guarnecidas) y el
> último error; Pixi, el terreno, los territorios, las ciudades y las unidades. No hay selección de
> civilización, paneles, minimapa, tratados ni indicador de destino. `GameCanvas.tsx` monta y destruye la
> `Application` dentro de un efecto, con el montaje y la destrucción encadenados para el doble montaje de
> *Strict Mode*; no usa `next/dynamic`, porque es un componente de cliente que sólo toca WebGL dentro del
> efecto. React → Pixi es `scene.apply(update)` con sólo lo que cambió, desde una suscripción al store (§7.3);
> Pixi → React, los *callbacks* `onTileClick` y `onUnitClick`.

| Va en **React** (DOM) | Va en **PixiJS** (canvas) |
|---|---|
| Landing, login, registro, selección de civilización | Terreno, chunks, rejilla |
| HUD: paneles de unidad y de ciudad, recursos, era, límite de población | Unidades, edificios, ciudad |
| Estado de conexión, avisos de reconexión, toasts de `system.error` | Overlays de territorio y safe zones |
| Menús, ajustes, formularios, diálogos de tratados | Resaltado de tile, indicador de destino, selección |
| Minimapa (SVG/canvas 2D separado, datos del store) | Cámara, paneo, zoom, picking |

Frontera técnica: un único componente `GameCanvas.tsx` monta la `Application` de Pixi en un `<div>` y la destruye al desmontar. Se carga con `next/dynamic({ ssr: false })` porque WebGL no existe en el servidor. React **no** renderiza nodos de Pixi: no se usa ningún reconciliador React↔Pixi. La comunicación es:

- React → Pixi: llamadas imperativas a una fachada (`camera.focusOn(tile)`, `selection.set(ids)`).
- Pixi → React: escritura en `uiStore` (selección, hover), a la que React sí se suscribe. Esas escrituras ocurren en respuesta a eventos de puntero, no cada frame.

---

## 9. React Query: dónde sí y dónde no

> **Estado: no existe.** `apps/web` no depende de React Query ni sirve catálogos: el alta y el login son un
> `fetch` directo (`src/net/auth.ts`) y no hay ruta `catalog`. La regla de esta sección sigue siendo la que
> aplica el día que haga falta HTTP de referencia.

React Query se usa **solo para datos HTTP que no pertenecen a la simulación en tiempo real**:

| Uso permitido | Naturaleza |
|---|---|
| Alta y login del jugador, que devuelven el game ticket | Mutación, `staleTime: 0`, sin caché (TTL de 60 s, un solo uso) |
| Catálogo de `civilizations` (`ROMAN`, `BYZANTINE`, `PERSIAN`, `NORSE`, con sus `traits`) | Datos de referencia, casi inmutables |
| Catálogo de `factions` (`ORDER` / `CHAOS` / `NEUTRAL`) | Datos de referencia |
| Catálogo de `eras` con su `population_cap` (`STONE_AGE` 20, `BRONZE_AGE` 50, `IRON_AGE` 100, `CASTLE_AGE` 150) | Datos de referencia (las eras se definen en tabla, no en código) |
| Perfil del jugador fuera de partida | Lectura puntual |

Uso **prohibido**: `units`, `unit_movements`, `cities`, `territories`, `territory_control`, `world_chunks`, presencia, y cualquier otro estado que el protocolo WebSocket ya replica. Motivos:

1. Duplicaría la fuente de verdad del cliente: una caché HTTP y un store de deltas divergirían de inmediato.
2. El *refetch* periódico es *polling*, exactamente lo que el diseño de snapshot + deltas existe para evitar.
3. Rompería la ventana de interés: un endpoint HTTP no conoce la suscripción por chunk del jugador.

Regla mnemotécnica: **si el dato cambia por un tick del Game Server, llega por WebSocket; si cambia por una migración o un `INSERT` administrativo, puede llegar por HTTP.**

---

## 10. Por qué la simulación autoritativa jamás vive dentro de Next.js

Es una consecuencia directa del reparto de capas de estado (PostgreSQL durable, Redis transitorio, **RAM del Game Server** para la simulación activa), pero conviene explicitar los motivos técnicos:

1. **La simulación necesita un proceso único, largo y con estado en RAM.** El game loop es un bucle a 10 Hz con fases ordenadas y estado vivo entre ticks. Next.js tiene un modelo de ejecución por petición y despliegues multiinstancia; no hay "el" proceso donde vivan las unidades.
2. **El determinismo es obligatorio.** El dominio Go tiene prohibido llamar a `time.Now()` y a `math/rand`: se inyectan `clock.Clock` y `clock.RandomSource`. Ese contrato ya está implementado y permite tests de simulación con `FakeClock`. Un route handler no puede sostenerlo.
3. **El mundo persiste sin jugadores conectados.** Ningún estado durable depende de un WebSocket vivo ni de que alguien tenga la web abierta. Un mundo que solo avanza cuando hay peticiones HTTP no es un mundo persistente.
4. **El cliente es hostil por definición.** Todo lo que se ejecuta en el navegador es modificable. Si la validación de un movimiento viviera en el cliente, el juego no tendría reglas.
5. **Frontera de secretos.** `EO_POSTGRES_URL`, `EO_REDIS_URL`, `EO_AUTH_JWT_SECRET` y `EO_IDENTITY_POSTGRES_URL` nunca cruzan hacia el navegador. Next.js no toca ni `EO_POSTGRES_URL` ni `EO_REDIS_URL`; en el servidor, y sólo allí, lee `EO_AUTH_JWT_SECRET` para firmar el ticket y el token de fundación, `EO_IDENTITY_POSTGRES_URL` para su propio almacén de identidad y `EO_GAME_SERVER_INTERNAL_URL` para fundar jugadores ([ADR-018](../decisions/ADR-018-identity-store-and-ticket-issuer.md)). Los módulos que las leen importan `server-only`, y la CI comprueba que ninguna llega al bundle (`INV-SEC-006`).

Lo que Next.js **sí** hace: servir la aplicación, autenticar al usuario contra su almacén de identidad, mantener la sesión web, emitir el game ticket y pedir al Game Server que funde a cada jugador nuevo. Exponer catálogos de referencia sería lo siguiente (§9); hoy no lo hace. Nada más.

> **Estado de §10: se cumple.** La simulación no tiene ni una línea en `apps/web`.

---

## 11. Estructura de carpetas prevista para `apps/web`

> **Estado: objetivo.** `apps/web` existe con la forma de la tabla del principio de este documento, que es
> más pequeña: de este árbol sólo existen tal cual `app/layout.tsx`, `app/page.tsx` y las cuatro rutas de
> `app/api/auth/`. El árbol se conserva como destino del reparto en capas de §2, para que quien parta los
> módulos actuales no tenga que reinventarlo.

```
apps/web/
├── app/                                  # Next.js 15 App Router
│   ├── layout.tsx
│   ├── page.tsx                          # landing
│   ├── login/page.tsx
│   ├── play/page.tsx                     # monta GameCanvas (dynamic, ssr:false)
│   └── api/
│       ├── auth/{register,login,ticket,logout}/route.ts   # EXISTEN (ADR-018); ver §3.2
│       └── catalog/route.ts              # civilizations / factions / eras
├── src/
│   ├── net/                              # CAPA 1 — sin tiles, sin píxeles
│   │   ├── GameSocket.ts                 # ciclo de vida, handshake, cierres
│   │   ├── backoff.ts                    # exponencial + full jitter
│   │   ├── pendingCommands.ts            # requestId, reintento idempotente, token bucket
│   │   ├── rateLimiter.ts                # 20 msg/s, burst 40
│   │   ├── clockSync.ts                  # offset cliente ↔ ts del servidor
│   │   ├── seqTracker.ts                 # seq uint64, detección de huecos
│   │   └── commands.ts                   # fachada: moveUnit(), cancelMove(), setView()
│   ├── world/                            # CAPA 2 — puro, sin DOM, sin Pixi
│   │   ├── worldStore.ts                 # Zustand, escritura solo vía applyServerMessage
│   │   ├── uiStore.ts                    # selección, hover, paneles (NO replicado)
│   │   ├── reducers/
│   │   │   ├── session.ts  entity.ts  city.ts  territory.ts  movement.ts  snapshot.ts
│   │   ├── movement/
│   │   │   ├── polyline.ts               # authoritativeTileAt, lastIndexWithTMsLTE
│   │   │   └── interpolate.ts            # interpolatedPositionAt
│   │   ├── chunks.ts                     # chunkId, índice de tile, TerrainType
│   │   └── selectors.ts
│   ├── render/                           # CAPA 3
│   │   ├── PixiApp.ts                    # Application, layers, ticker
│   │   ├── constants.ts                  # TILE_W, TILE_H, RECONCILE_*
│   │   ├── coords.ts                     # worldToIso, isoToWorld, isoToTile
│   │   ├── camera.ts                     # isoToScreen, screenToIso, paneo, zoom
│   │   ├── depth.ts                      # depthIndex, LAYER_BIAS
│   │   ├── reconcile.ts                  # renderPosition, suavizado y snap
│   │   ├── picking.ts                    # pointer → tile, pointer → entidad
│   │   ├── culling.ts                    # rectángulo visible + margen
│   │   ├── layers/
│   │   │   ├── TerrainLayer.ts           # RenderTexture por chunk
│   │   │   ├── EntityLayer.ts            # sprites de unidad, sorting
│   │   │   └── OverlayLayer.ts           # territorios, safe zones, resaltado
│   │   └── assets/atlas.ts
│   ├── ui/                               # React
│   │   ├── GameCanvas.tsx
│   │   ├── hud/{UnitPanel,CityPanel,EraPanel,ConnectionBadge,ErrorToasts}.tsx
│   │   ├── minimap/Minimap.tsx
│   │   └── query/{client.ts,hooks/}      # React Query, solo HTTP no realtime
│   └── lib/{uuid.ts,log.ts,assert.ts}
├── tests/                                # Vitest
│   ├── unit/{coords,interpolate,reconcile,reducers,backoff,clockSync,depth}.test.ts
│   └── integration/{socketLifecycle,commandQueue}.test.ts
├── public/assets/
├── next.config.ts
├── tsconfig.json
├── vitest.config.ts
└── package.json
```

El paquete es `@empires-online/web` y está en el workspace. Sus scripts (task runner = **pnpm scripts**, no Makefile):

```bash
pnpm run web:dev                                  # = pnpm --filter @empires-online/web run dev
pnpm run web:build
pnpm --filter @empires-online/web run test        # Vitest; la CI lo ejecuta
pnpm --filter @empires-online/web run typecheck
```

No hay tests de integración cliente↔servidor en Vitest: el recorrido de punta a punta contra el Game Server y
la web vivos es `pnpm run smoke` (`scripts/smoke.mjs`). Lo que sí corre contra PostgreSQL real es la suite del
almacén de identidad, `src/server/store.integration.test.ts`, en local contra el cluster propio y en la CI.

---

## 12. Tests previstos del cliente

Runner: **Vitest**, el mismo que usa `packages/protocol`. Esta sección es la batería **objetivo**; la real
está en `apps/web/src/**/*.test.ts` —coordenadas (`iso.test.ts`), interpolación (`interpolation.test.ts`),
reconciliación (`reconciler.test.ts`), store (`world.test.ts`), cliente WebSocket (`client.test.ts`), sesión web (`auth.test.ts`) y el
servidor de Next.js (`src/server/*.test.ts`, `identity/password.test.ts`)— y la ejecuta la CI. Sólo §12.3 está reconciliado con su fichero real y lo dice en el título; los demás
apartados son objetivo, aunque parte de lo que piden ya lo cubran esos ficheros. Todo lo que sigue es *unit* salvo indicación
contraria; nada de esto necesita navegador, canvas ni servidor, que es precisamente el objetivo de la
separación en capas.

### 12.1 Transformaciones de coordenadas (`coords.test.ts`)

> **Estado:** cubre parte `src/render/iso.test.ts` (valores conocidos, inversa exacta y fraccionaria, redondeo
> al tile, cámara y picking con zoom). Faltan el recorrido exhaustivo de 512×512, los vértices del rombo y el
> acotado del clic, que tampoco existe (§6).

- Valores conocidos: `worldToIso(0,0) = (0,0)`, `worldToIso(1,0) = (32,16)`, `worldToIso(0,1) = (-32,16)`, `worldToIso(1,1) = (0,32)`.
- **Round-trip exhaustivo**: para los 262 144 tiles del mundo 512×512, `isoToTile(worldToIso(x,y).x, worldToIso(x,y).y + TILE_H/2) === (x,y)`.
- Round-trip de propiedades con coordenadas continuas aleatorias: `isoToWorld(worldToIso(p))` ≈ `p` dentro de 1e-9.
- Puntos frontera del rombo: los cuatro vértices del tile `(x,y)` caen en el tile esperado tras el `floor`, sin ambigüedad de ±1.
- `camera`: `screenToIso(isoToScreen(p))` ≈ `p` para zoom en `{0.5, 1, 2}` y viewports asimétricos.
- Clamping: un clic fuera del mundo produce un tile acotado y **no** genera comando.

### 12.2 Interpolación y polilínea (`interpolate.test.ts`)

> **Estado:** cubre casi todo `src/state/interpolation.test.ts`: la autoritativa reproduce la del servidor y es
> entera, la interpolada coincide en los waypoints, es lineal y monótona, se queda en el destino, empieza en el
> origen, no se aleja más de un tile y no divide por cero. Falta la prueba del cursor, que no existe (§5.2).

- Polilínea de un solo waypoint (`tMs = 0`): la posición es constante para cualquier `t`.
- `t <= startTimeMs` → primer waypoint; `t >= arrivalTimeMs` → último waypoint; `t` muy posterior (simulando pestaña en segundo plano) → último waypoint, sin extrapolación.
- Punto medio exacto de un segmento ortogonal y de uno diagonal: posición continua esperada.
- **El ejemplo numérico canónico**, el mismo que verifica el test de `internal/domain/movement` en Go, escrito como fixture del cliente. Con `VILLAGER` (`baseMsPerTile = 600`): `(0,0)→(1,0)` GRASSLAND ortogonal 600 ms; `(1,0)→(2,1)` GRASSLAND diagonal 849 ms; `(2,1)→(3,1)` FOREST ortogonal 960 ms; `(3,1)→(4,1)` ROAD ortogonal 360 ms, con la polilínea acumulada `[{0,0,0}, {1,0,600}, {2,1,1449}, {3,1,2409}, {4,1,2769}]`. La posición en cada `tMs` clave debe coincidir exactamente. Compartir el mismo ejemplo entre cliente y servidor es lo que hace que una desviación de redondeo se detecte en un test, no en el juego.
- `authoritativeTileAt` coincide siempre con la definición del servidor (último waypoint con `tMs <= rel`) y **nunca** devuelve un tile fraccionario.
- Coherencia: `floor(interpolatedPositionAt)` está en el tile de `authoritativeTileAt` o en el siguiente del path, nunca en otro.
- Monotonía del cursor: llamadas con `t` creciente no reevalúan la búsqueda binaria (test de rendimiento con contador de comparaciones).

### 12.3 Reconciliación (`src/render/reconciler.test.ts`, existe)

- Sin discontinuidades, el dibujo es la interpolación **exacta** durante todo el trayecto: ni retraso ni saltos.
- Cancelación a mitad de segmento, orden que sustituye a otra y llegada anunciada antes de tiempo: el primer
  frame sigue cerca de lo dibujado, el error decrece sin oscilar ni pasarse de largo y llega a cero.
- Discontinuidad por encima de `RECONCILE_SNAP_TILES` en un eje → salto en ese frame; exactamente en el
  umbral, todavía se desliza.
- Desfase por debajo de `RECONCILE_EPS_TILES` → se anula sin suavizar.
- Cota dura: el desfase se anula al pasar `RECONCILE_MAX_MS` y no antes, también con un objetivo que salta en
  cada frame.
- **Independencia de la tasa de frames**: tras 100 ms simulados, la posición a 30, 60 y 144 fps coincide
  dentro de 0,03 tiles.
- Una corrección del reloj y la vuelta de una pestaña oculta cuentan como discontinuidad: la primera se
  suaviza, la segunda salta si la unidad avanzó más de 2 tiles.
- Una unidad que deja de dibujarse pierde su registro y reaparece sin deslizarse; el picking ve la posición
  dibujada.

### 12.4 Reducers de deltas (`reducers.test.ts`)

> **Estado:** cubre parte `src/state/world.test.ts`: el snapshot reemplaza y conserva el terreno, el delta
> sobre una entidad desconocida se ignora, `entity.spawn`/`update`/`despawn` (también la guarnición), el ciclo
> del movimiento, `city.update` de presencia y el rechazo expuesto con su código. Faltan el contador de
> anomalías, los objetos congelados y `resetWorld`, que no se usa al reconectar (§3.4).

- `world.snapshot` **reemplaza**: entidades presentes antes del snapshot y ausentes en él desaparecen.
- `entity.spawn` duplicado es idempotente.
- `entity.update` sobre entidad inexistente no crea la entidad y sí incrementa el contador de anomalías.
- `entity.despawn` de una entidad con movimiento activo limpia el movimiento.
- `unit.movement.started` → `status = MOVING` y polilínea instalada; `unit.movement.completed` → `status = IDLE`, `authoritativePosition` = último waypoint, `movement = null`; `unit.movement.cancelled` → `movement = null` y posición la del mensaje.
- Un `unit.movement.started` que llega para una unidad que ya tenía movimiento activo lo sustituye (invariante: **un solo movimiento `ACTIVE` por unidad**).
- `city.update` propaga `presence_state` en las tres transiciones (`ONLINE`, `OFFLINE_PENDING`, `PROTECTED`) sin que el cliente las derive por su cuenta.
- `resetWorld` deja el store vacío y no arrastra entidades entre sesiones.
- Los reducers no mutan el estado de entrada (comprobación con objetos congelados).

### 12.5 Conexión y cola de comandos (`socketLifecycle.test.ts`, `commandQueue.test.ts`)

> **Estado:** `src/net/client.test.ts` cubre el handshake (`session.hello` primero, `ready` con el `welcome`, un
> ticket nuevo por conexión), los comandos (sólo intención, sólo los campos del contrato, `requestId` distinto,
> nada sin conexión), la validación de lo que llega (contrato, versión, JSON malformado, `seq` fuera de orden),
> que `4401` no reintenta en bucle, que un cierre inesperado reconecta y que `disconnect` es definitivo. El
> resto describe la cola y el control de `seq` de §3.4–§3.5, que no existen.

Con `WebSocket` falso y temporizadores falsos de Vitest:

- Handshake feliz: `session.hello` sale como primer mensaje; `session.welcome` pasa `connection.status` a `READY`.
- `session.hello` no enviado a tiempo → cierre `4408` → reconexión.
- Secuencia de backoff: los retardos generados están en `[0, min(MAX, BASE·2^n)]` y el cap se alcanza donde toca; con `Math.random` fijado, la secuencia es exactamente la esperada.
- Cada intento de reconexión pide un **ticket nuevo** (el de 60 s no se reutiliza).
- Cierre `4403` → estado `FATAL`, cero reintentos. Cierre `4429` → primer retardo ya en el cap.
- Hueco de `seq` (`lastSeq + 2n`) → cierre limpio, `resetWorld` y reconexión inmediata.
- `seq` se maneja como `bigint` y soporta valores por encima de `Number.MAX_SAFE_INTEGER`.
- Comando en vuelo durante una caída → se reenvía con **el mismo `requestId`**.
- Comando creado con el socket caído y reconexión posterior a 30 s → se descarta y se notifica.
- El limitador nunca deja superar 20 msg/s con burst 40, aunque la UI encole 100 comandos de golpe.
- Un comando serializado que superara 16384 bytes se rechaza localmente y no se envía.
- Respuestas correlacionadas: `unit.move.accepted` y `unit.move.rejected` resuelven la entrada correcta por `requestId`; `system.error` sin `requestId` no toca la cola.

### 12.6 Reloj (`clockSync.test.ts`)

> **Estado:** objetivo. `src/net/client.test.ts` sólo comprueba que el desfase se estima contra el reloj del
> servidor (§3.7).

- Con RTT simétrico simulado de 120 ms y un desfase de reloj de +5 000 ms, el offset estimado converge dentro de ±10 ms.
- Una muestra con RTT anómalo (2 s) no desplaza la estimación (se elige la de RTT mínimo).
- `serverNowMs()` es monótona incluso si el reloj de pared del sistema retrocede.
- Antes de la primera muestra, `quality() === 'UNSYNCED'` y el render usa posiciones discretas.

### 12.7 Depth sorting (`depth.test.ts`)

> **Estado:** objetivo. `src/render/iso.test.ts` comprueba que `depthOf` ordena por `x + y`; no hay *bias*.

- Para dos entidades con `x + y` distinto, el `zIndex` respeta el orden isométrico.
- Con `x + y` igual, el `bias` de capa ordena edificio antes que unidad.
- El `zIndex` máximo del mundo 512×512 cabe en `int32`.
- Durante la interpolación de un cruce delante de un edificio, el `zIndex` cambia de forma monótona (sin oscilaciones que produzcan parpadeo).

### 12.8 Contract tests

> **Estado:** objetivo. Los tests del cliente construyen sus mensajes a mano: los de `client.test.ts` pasan,
> como cualquier mensaje entrante, por `v1.parseServerMessage` (Zod), y los de `world.test.ts` se aplican al
> store directamente. Ninguno se valida contra el JSON Schema exportado. Lo que sí está contra
> el JSON Schema es el lado servidor: todo mensaje que emite el Game Server en sus e2e (`EO-056`).

Los tipos y validadores vienen de `@empires-online/protocol`. Los reducers se ejercitan con *fixtures* de mensaje validadas contra el **JSON Schema exportado** por ese paquete, de modo que un cambio de protocolo rompa el test del cliente en compilación o en validación, nunca en producción. Ver [`../testing/strategy.md`](../testing/strategy.md).

---

## 13. Fuera de MVP (no documentar como existente)

- Predicción del lado cliente y rollback de movimiento.
- Mensaje de resincronización parcial sin reconectar.
- Sorting incremental por buckets, *instancing* y LOD de sprites.
- Minimapa con datos del mundo completo (el cliente solo conoce su área de interés).
- Render de combate, animaciones de ataque, efectos de asedio.
- Chat, ranking, marketplace, clanes, rutas comerciales, naval. **Precisión (2026-11-15):** los mensajes directos (E16)
  y los clanes con su canal (E18, §4.15) ya existen; siguen fuera los canales globales, de región o de bando.
  **Precisión (2026-11-18):** el mercado existe desde E26 (§4.22); siguen fuera las rutas comerciales permanentes.
- Modo espectador y repetición de partidas.
