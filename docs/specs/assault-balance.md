# El equilibrio del asalto

Propuesta para que **la muralla que se completa durante un asalto no lo rompa**: el defensor la sigue pudiendo
levantar, y le protege del asalto siguiente, pero el que está en pie sólo lo rompen la muerte del portaestandarte, otra
orden, la paz o el asaltante ausente o protegido. Así lo que decide una caída es la pelea alrededor del estandarte
durante los 900 s del plazo, y no una obra de 104 a 120 s.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-ASSAULT-BALANCE` |
| Estado | Implemented (2026-11-28). Propuesta en `Draft` el 2026-11-27; la persona usuaria aceptó las siete recomendaciones de §10; en `main` desde la fusión `34ef49e`, con la CI en verde. |
| Milestone | E43 El equilibrio del asalto |
| Canon | §1.3 (el servidor es la única verdad), §9 (presencia y protección), §19 (niveles de test) |
| Depende de | [city-fall.md](city-fall.md), [siege-engines.md](siege-engines.md), [combat-siege.md](combat-siege.md), [combat-response.md](combat-response.md), [bots-assault.md](bots-assault.md) |
| Decisiones | [ADR-053](../decisions/ADR-053-wall-does-not-break-assault.md), que precisa [ADR-050](../decisions/ADR-050-city-fall.md) §2 (la ciudad que vuelve a estar amurallada rompía el asalto). Sin protocolo, base ni migración nuevos. |
| Precisa | `RN-SIEGE-011` de [city-fall.md](city-fall.md) («lo rompen … y la muralla completa»), la fila «La muralla se completa» de [bots-assault.md](bots-assault.md) §4.4 y el «Efectos» de `unit.assault` en [websocket-protocol.md](websocket-protocol.md) §7. |
| Invariantes | Registra [INV-CITY-026](../invariants/city.md#inv-city-026) (§8), sin cobertura hasta su implementación, y una regla nueva, `RN-SIEGE-015` (§4.2). Cita [INV-CITY-021](../invariants/city.md#inv-city-021) e [INV-SEC-001](../invariants/security.md#inv-sec-001). |

## 1. Objetivo

La Q10 de [bots-assault.md](bots-assault.md) dejó cualquier cambio de los números del asalto para una spec con datos.
Hay dos ejecuciones largas a velocidad real (asalto de 900 s, inmunidad de 72 h, muralla de 120 s × `production.speed`,
ariete desde Hierro), con 3 constructores y 1 saqueador cada una: la del 2026-11-25 con las cuentas `_e29`
([milestones.md](../roadmap/milestones.md) §E32) y la del 2026-11-27 con las `_e30`
([milestones.md](../roadmap/milestones.md#medida-larga-del-asalto-2026-11-27)).

| | 2026-11-25 | 2026-11-27 | Juntas |
|---|---|---|---|
| Partidas de asalto / estandartes | 5 / 5 | 6 / 9 | 11 / 14 |
| Caídas (por hora) | 2 (0,67) | 2 (0,67) | 4 (0,67) |
| De la salida a la caída | 28,5 y 31,9 min | 26,0 y 27,5 min | 26–32 min |
| Bajas del atacante en las caídas | 0 y 0 | 1 y 0 | 1 |
| Rotos por la muralla rehecha | 1 | 4 | 5 |
| Partidas que vuelven cortas (`too_few`, `no_rams`) | 2 | 3 | 5 |
| Rotos por la muerte del portaestandarte | 0 | 0 | 0 |

Lo que dicen:

1. **La caída sólo llega donde no se rehace la muralla.** Las cuatro caídas son a los 900 s exactos del estandarte, en
   ciudades sin piedra para rehacerla (`_1_e30`, 631 de piedra por hora) o cuya obra derribaron los dos arietes a
   tiempo (`_2_e30`), y le cuestan al atacante una unidad en total.
2. **La muralla rehecha gana siempre que muere un ariete.** `_3_e30` (Castillos, 1 715 de piedra por hora) aguantó 4
   partidas y 7 estandartes sin caer: encarga otra muralla a los 30–80 ms de perder la anterior, **antes** de que se
   plante el estandarte; sus guerreros matan a los arietes, y con uno solo la obra gana (sube 1 500 de vida en 104 s,
   ≈ 14 por segundo, y un ariete derriba 40 cada 3 s, ≈ 13). La muralla completa rompe el asalto (`RN-SIEGE-011`) a los
   1,8–4,2 min de plantar. A cada intento el atacante pierde 3–5 unidades y los dos arietes; el defensor, 14–19
   guerreros y 200 de piedra y 100 de madera por muralla.
3. **El plazo no decide nada.** Ningún asalto llegó a romperse por la muerte del portaestandarte (la misma unidad
   sostuvo los 7 estandartes contra `_3_e30`): el plazo de 900 s sólo se cumple o se corta por la muralla.
4. **La inmunidad de 72 h no se puede medir en 3 h**: saca al vencido de la lista de blancos, y por eso en las dos
   ejecuciones el saqueador acaba repitiendo contra el único que no cae.
5. **El ariete no escasea**: el saqueador entrena 4 en la ejecución (45 s cada uno) con 12 541 de madera por hora.

La pregunta es de producto: si un defensor con piedra debe ser inexpugnable mientras le dure la piedra, o si el asalto
plantado lo decide la pelea. Esta spec propone lo segundo y cambia una sola regla: la del punto 2.

## 2. Scope

**Entra.**

- **Servidor:** la muralla que se completa con un asalto en pie no lo rompe (Q1, `RN-SIEGE-015`). Plantar sigue
  pidiendo la ciudad en brecha (`RN-SIEGE-010`): la muralla completa impide el asalto siguiente.
- **Cliente:** nada que pintar de nuevo. El HUD ya muestra la cuenta atrás de `CityView.assault` aunque la ciudad esté
  amurallada; la muralla rehecha se ve como hoy.
- **Bots:** el saqueador sigue sosteniendo y escoltando un asalto suyo aunque la ciudad vuelva a estar amurallada (hoy,
  con la ciudad amurallada, manda a los arietes a derribar y vuelve a la etapa de brecha, §4.3). El constructor no
  cambia (Q6).
- **La medida** (Q7): una pasada corta y una ejecución larga como las de §1.

**No entra.**

- Cambiar el plazo de 900 s (Q2), la inmunidad de 72 h (Q3), el tiempo o el coste de la muralla (Q4) ni los del ariete
  (Q5). Si las medidas tras este cambio lo piden, otra spec.
- Una defensa nueva del constructor bot (Q6).
- Mensajes, campos o valores de enum nuevos; tablas o migraciones.

## 3. Actores

| Actor | Papel |
|---|---|
| Atacante | Abre la muralla con arietes, planta el estandarte y lo defiende hasta el plazo. |
| Defensor | Defiende el estandarte con sus guardias y su castillo; puede rehacer la muralla, que le protege del siguiente. |
| Game Server | Decide en cada tick si el asalto sigue ([INV-SEC-001](../invariants/security.md#inv-sec-001)). |
| Persona que lo lanza | Lee la medida de Q7 y decide si hace falta otra spec. |

## 4. Modelo

### 4.1 Qué rompe un asalto

| Causa | Hoy (`RN-SIEGE-011`) | Con esta spec |
|---|---|---|
| Muere la unidad, recibe otra orden o deja su tile | Lo rompe | Lo rompe |
| La paz, o el asaltante ausente o protegido (en cada tick) | Lo rompe | Lo rompe |
| La muralla de la ciudad se completa | Lo rompe | **No lo rompe** |

Plantar un estandarte nuevo pide como hoy la ciudad en brecha. Una muralla completa durante el asalto queda en pie: si
el asalto se rompe por otra causa, la ciudad ya está amurallada para el siguiente; si cae, se arrasa o se toma como
cualquier edificio ([city-taken.md](city-taken.md)).

### 4.2 Regla

| ID | Regla |
|---|---|
| `RN-SIEGE-015` | Un asalto en pie no se rompe porque la ciudad vuelva a estar amurallada; sólo lo rompen las otras causas de `RN-SIEGE-011`. Plantar uno nuevo sigue pidiendo la ciudad en brecha (`RN-SIEGE-010`). |

### 4.3 Los bots

En `apps/bots/src/decide.ts`, mientras la ciudad lleva el asalto propio (`CityView.assault` del bot), la partida se
queda en la etapa de sostener aunque la ciudad esté amurallada: no manda derribar la muralla completa ni cuenta otro
estandarte. Con la ciudad amurallada y sin asalto propio, vuelve a la brecha como hoy. La causa `wall_completed` del
registro deja de poder salir; se queda en el tipo para leer registros antiguos.

## 5. Errores

Ningún código nuevo. `unit.assault` sobre una ciudad amurallada sigue siendo `INVALID_TARGET` con el motivo de la
muralla ([city-fall.md](city-fall.md) §5).

## 6. Eventos y contratos de red

Ningún mensaje nuevo. Cambia cuándo llega `city.update { assault: null }`: ya no al completarse la muralla, sólo por
las otras causas. La razón de fin `WALLED` (`cityfall.EndWalled`) deja de escribirse.

## 7. Persistencia

| Pregunta | Respuesta |
|---|---|
| ¿Qué es autoritativo en RAM del game server? | El asalto y la muralla, como hoy. |
| ¿Qué se persiste inmediatamente? | Lo de siempre: el asalto (`city_assaults`) y la caída. |
| ¿Qué se persiste eventualmente? | Lo de siempre. |
| ¿Qué es reconstruible y no se persiste? | Nada nuevo. Un asalto en pie con la ciudad amurallada se carga al arrancar como cualquier otro y sigue. |

## 8. Invariantes

Registra [INV-CITY-026](../invariants/city.md#inv-city-026): **un asalto en pie no termina por completarse la muralla
de la ciudad asaltada**, comprobado en la simulación y en la recuperación (el asalto cargado con la ciudad amurallada
sigue hasta su plazo). Cita [INV-CITY-021](../invariants/city.md#inv-city-021) (un asalto activo por ciudad: no
cambia) e [INV-SEC-001](../invariants/security.md#inv-sec-001).

## 9. Tests esperados

| Nivel | Qué |
|---|---|
| Simulación | Golden: el ariete abre la muralla, se planta el estandarte, el defensor la rehace y la obra se completa a mitad del plazo; el asalto sigue y la ciudad cae en el tick exacto de los 900 s. El mismo con el portaestandarte muerto tras completarse la muralla: se rompe, y el asalto siguiente se rechaza (`INVALID_TARGET`, la muralla). |
| Recuperación | Un asalto en pie con la ciudad amurallada se carga al arrancar y cae a su plazo. |
| Unit (Vitest, `apps/bots`) | Con el asalto propio en pie y la ciudad amurallada, la partida sigue sosteniendo y no manda derribar la muralla; sin asalto propio y amurallada, vuelve a la brecha. |
| Mutación | Volver a romper el asalto con la muralla completa hace caer el golden y el test de recuperación. |

### 9.1 Precisiones de la implementación (2026-11-28)

- **El servidor** sólo quita la comprobación de `State.Walled` de `assaultBroken` (`internal/game/simulation/assault.go`).
  `cityfall.EndWalled` sigue en el dominio para leer los asaltos que ya terminaron así (`city_assaults.end_reason`,
  texto sin `CHECK`); no se escribe más.
- **Los tests** son de simulación (`TestLaMurallaQueSeCompletaNoRompeElAsalto`: la obra se completa a los 5 min y la
  ciudad cae en el tick de los 900 s; roto por la muerte del portaestandarte, la muralla rechaza el asalto siguiente)
  y de recuperación en la simulación (`TestUnAsaltoCargadoConLaCiudadAmuralladaCae`). La carga desde la base no
  cambia: no mira la muralla. El caso de `TestLoQueRompeUnAsalto` que esperaba `WALLED` sale de la tabla.
- **Encontrado en los tests de los bots y arreglado:** con el asalto propio en pie y la ciudad amurallada, la partida
  pedía el motivo «con la muralla abierta» (`reasonBeyondWall`, del arreglo del 2026-11-27) y recibía «Ya hay un asalto
  sobre esa ciudad», el suyo: habría abandonado su propio asalto con `blocked`. Ahora la brecha sólo se busca sin
  asalto propio (`isWalled && !ours`), y el test lo cubre (visto caer sin el arreglo).
- **`RN-BOT-016` se queda:** la partida sigue derribando la muralla **en obra** mientras sostiene. Ya no le sirve
  (completa, no rompe el asalto) y expone a los arietes; quitarlo es una decisión de los bots para otra spec si la
  medida lo pide. **Precisión (2026-11-28, [bots-ram-stone.md](bots-ram-stone.md), E44):** quitado con `RN-BOT-028`:
  con el asalto propio en pie, la partida no derriba nada.
- **La prueba en vivo** (Q7), en [milestones.md](../roadmap/milestones.md) §E43: en una pasada corta con el asalto a
  600 s la muralla de la colonia de `_2_e30` se completa 1,7 min después del estandarte y la ciudad cae a su plazo; en
  la ejecución larga con las `_e35`, 2 caídas en 2 h 59 min (0,67 por hora) de 4 estandartes, ninguno roto por la
  muralla (completada dos veces durante un asalto) y dos por la escolta muerta (`too_few`). Lo que frena al saqueador
  es la piedra de los arietes, que regala en sus tratos: un hallazgo de los bots, no del ariete (Q5).

## 10. Decisiones de producto (2026-11-28)

La persona usuaria aceptó el 2026-11-28 la recomendación de cada pregunta. Cada fila deja la decisión (en negrita) y las
alternativas que se descartaron. Son decisiones de producto, no de ingeniería: cambiarlas es cambiar la spec.

| # | Pregunta | Decisión |
|---|---|---|
| Q1 | ¿Qué hace la muralla rehecha durante un asalto? | **Nada al asalto en pie: no lo rompe; protege del siguiente.** Es lo que corta el «rehacer y ganar» de §1 punto 2 sin quitarle valor a la muralla, y el defensor gana si mata al portaestandarte, la contrajugada que el plazo de 900 s ya supone. Descartadas: **No dejar encargar la muralla con un asalto en pie**: no basta, porque el defensor la encarga a los 30–80 ms de la brecha, antes del estandarte; **que la obra en brecha tarde el plazo del asalto** (900 s): parecido, pero con un número más que equilibrar; **dejarlo como está**: un defensor con piedra no cae mientras le dure (0 de 7 estandartes contra `_3_e30`), y el ajuste iría en los bots (más arietes por partida). |
| Q2 | ¿El plazo del asalto? | **900 s, sin cambios.** Ninguna medida lo ha puesto a prueba: con Q1, por primera vez el defensor tendrá que matar al portaestandarte dentro del plazo, y eso es lo que mide la ejecución de Q7. Descartadas: **600 s** (más caídas y más rápidas; poco tiempo para que una persona responda); **1 200 s** (más margen al defensor, a costa de que el atacante sostenga 20 min). |
| Q3 | ¿La inmunidad de 72 h? | **Sin cambios.** En 3 h no se puede medir; sólo saca al vencido de la lista, que es su papel (no caer en bucle). Descartadas: **24 h** (el vencido vuelve a ser blanco al día siguiente; con la caída que toma la ciudad, castiga mucho); **72 h sólo para la refundada**, no para una ciudad fundada (otra regla, y las fundaciones serían blanco al instante). |
| Q4 | ¿El tiempo y el coste de la muralla (120 s × rasgo, 200 de piedra y 100 de madera)? | **Sin cambios.** Con Q1, el tiempo de la muralla sólo cuenta entre asaltos, que es donde debe proteger. Descartadas: **Más lenta en brecha** (p. ej. 600 s mientras haya un enemigo en el anillo): otra condición que el cliente tendría que explicar; **más cara** (no cambia que 200 de piedra frenen a un asalto entero). |
| Q5 | ¿El coste del ariete (150 de madera y 75 de piedra, 45 s)? | **Sin cambios.** Nunca fue lo que faltó: el saqueador entrena 4 en 3 h sin notarlo. Descartadas: **Más barato o con más vida**, que sólo tendría sentido si se mantiene la muralla que rompe el asalto (Q1 «dejarlo como está»). |
| Q6 | ¿La defensa del constructor bot? | **Sin cambios en este slice** (la Q4 de [bots-assault.md](bots-assault.md)): sus guardias responden solos, entrena guerreros y rehace la muralla. Así la medida de Q7 dice qué hace la regla con la defensa de hoy. Descartadas: **Que sus guerreros vayan a por el portaestandarte** al recibir `CITY_ASSAULTED`: más parecido a una persona, pero cambia dos cosas a la vez; queda para otra spec si la medida dice que cae siempre. **Precisión (2026-11-30):** la defensa la cambia E45 ([bots-defense.md](bots-defense.md)). |
| Q7 | ¿Cómo se mide? | **Una pasada corta** (asalto de 120 s, inmunidad 0, cuentas sembradas) para ver una muralla rehecha que no rompe el asalto, **y una ejecución larga de 3 h** a velocidad real con las cuentas `_e35`, todas fuera de su inmunidad desde las 04:02 del 2026-11-28, comparada con las dos de §1. Descartadas: **Con `_3_e30`** y otras dos cuentas fuera de inmunidad (el defensor de §1 es el caso que importa, pero las `_1_e30` y `_2_e30` refundadas son inmunes hasta el 2026-11-30); **sólo la corta** (rápida, sin medida de equilibrio). |

## 11. Documentos relacionados

- [city-fall.md](city-fall.md) — el asalto, la caída y `RN-SIEGE-009` a `RN-SIEGE-011`.
- [siege-engines.md](siege-engines.md), [combat-siege.md](combat-siege.md) — la muralla, el ariete y el derribo.
- [combat-response.md](combat-response.md) — los guardias que defienden el estandarte.
- [bots-assault.md](bots-assault.md) — los bots que asaltan y las dos ejecuciones largas.
