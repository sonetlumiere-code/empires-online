# La piedra de los arietes

Propuesta para que **el saqueador bot guarde la piedra de sus arietes**: que ni la elaboración de su bien ni los tratos
se la coman, para que vuelva a tener arietes en cuanto los pierde; y que la partida que sostiene un asalto deje de
mandar a los arietes y a la escolta a derribar la muralla en obra, que desde E43 ya no rompe el asalto.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-BOTS-RAM-STONE` |
| Estado | Implemented (2026-11-28). Propuesta en `Draft` el mismo día; la persona usuaria aceptó las cinco recomendaciones de §10; en `main` desde la fusión `cdbb706`, con la CI en verde. La ejecución larga de Q5, hecha el 2026-11-30 (§9.1). |
| Milestone | E44 La piedra de los arietes |
| Canon | §1.3 (el servidor es la única verdad), §19 (niveles de test) |
| Depende de | [bots.md](bots.md), [bots-trade.md](bots-trade.md), [bots-assault.md](bots-assault.md), [assault-balance.md](assault-balance.md), [civilization-goods.md](civilization-goods.md), [siege-engines.md](siege-engines.md), [castle-age.md](castle-age.md) |
| Decisiones | [ADR-049](../decisions/ADR-049-bots-as-protocol-clients.md) sigue valiendo. Sin ADR nuevo: no cambia el servidor, ni el protocolo, ni la base. |
| Precisa | `RN-BOT-010` de [bots-trade.md](bots-trade.md) (el suelo de lo que da un trato), `RN-BOT-016` de [bots-assault.md](bots-assault.md) (la muralla en obra se derriba mientras se sostiene), la precisión «El saqueador elabora su bien» de [bots-trade.md](bots-trade.md) §9.1 y, en [milestones.md](../roadmap/milestones.md) §E43, «no recolecta piedra» y la lectura de los dos `too_few`. |
| Invariantes | No asigna invariantes. Reglas nuevas: `RN-BOT-027` y `RN-BOT-028` (§4.4). Cita [INV-SEC-001](../invariants/security.md#inv-sec-001) (§8). |

## 1. Objetivo

La ejecución larga de E43 (2026-11-28, de 04:03 a 07:03, `--sufijo e35 --semilla 42 --duracion 3h`, registro
`bots/runs/2026-11-28T07-03-03-314Z-42.jsonl`, [milestones.md](../roadmap/milestones.md) §E43) dio 2 caídas en 3 h,
0,67 por hora como antes de E43, aunque ningún asalto se rompió por la muralla. El saqueador (`bot_saqueador_1_e35`,
nórdico, en Castillos desde el arranque) pasó **78,7 minutos sin arietes**: perdió el segundo en el minuto 34,3 y no
entrenó otro hasta el 113,0. Mientras, 16 partidas de saqueo contra la refundada de `_2_e35`, inmune al asalto.

### 1.1 Adónde fue la piedra (el registro)

Lo que entra y sale de su piedra, sumado de los eventos `stock` (lo que sube el almacén de un minuto al siguiente),
`crafted`, `trade` y `trained` del saqueador:

| Tramo (minutos) | Entra | Elaboración (15 cada una) | Tratos aceptados (20 cada uno) | Arietes (75) | Piedra en el almacén |
|---|---|---|---|---|---|
| 0 – 34,3 (dos asaltos) | 426 | 26 → **390** | 2 → 40 | 0 | 1 – 29 |
| **34,3 – 113,0 (sin arietes)** | **970** | **54 → 810** | **7 → 140** | 0 | **2 – 70** |
| 113,0 – 180 (dos asaltos) | 814 | 6 → 90 | 0 | 6 → 450 | 5 – 436 |

1. **Sí recolecta piedra.** Lo que dice milestones («no recolecta piedra») no es cierto: tres de sus ocho aldeanos
   (`stoneShare` 1/3) están en la colina porque su piedra no llega a la meta de 350 (`stoneTargetByEra`), y le entran
   unos 12 por minuto, 740 por hora. Ni el saqueo (sólo roba madera) ni los tratos le dan piedra.
2. **Lo que se la come es la elaboración, no los tratos.** En el tramo sin arietes elabora 54 veces su bien (5 pieles
   por 30 de madera y 15 de piedra), el 85 % de la piedra que sale; los tratos de 20 de piedra por 40 de madera, el
   15 % (7 aceptados; otros 8 los rechaza porque no tiene 20). La madera que recibe no le sirve: tiene más de 10 000.
3. **Elabora porque regala las pieles.** En el mismo tramo acepta 27 tratos de pieles por especias o seda que le
   proponen los constructores en Bronce y Hierro (que necesitan bienes ajenos para avanzar); en Castillos él ya no
   necesita ninguno. Cada trato le baja las pieles a 30 (`ownGoodReserve`), por debajo de 40 (`craftCap`), y vuelve a
   elaborar: un bucle de 15 de piedra por cada 5 pieles que regala.
4. **Lo corta otro, no él.** El bucle termina cuando sus dos socios llegan a Castillos (`_2_e35` en el minuto 66,7,
   `_3_e35` en el 109,3) y dejan de proponerle tratos (el último, en el 108,7): la elaboración se para en el 109,9, la
   piedra sube a 70 y entrena el ariete en el 113,0 y el siguiente en el 119,4. Desde entonces vuelve a tener arietes
   en menos de un minuto cada vez que pierde uno.

Espera de cada ariete perdido hasta el siguiente entrenado: 87,6 y 85,1 min los dos primeros; 0,7 a 0,8 min los cuatro
siguientes.

### 1.2 Por qué, en el código

Rutas desde `apps/bots/src/`:

- **El suelo de un trato es la meta de la era** (`acceptsTrade` en `commerce.ts`, `RN-BOT-010`): da madera o piedra
  sólo si le queda al menos `goalOf(era)`, lo que pide el avance siguiente. En Castillos no hay avance: `goalOf`
  devuelve 0 de piedra y 0 de bienes ajenos, así que da toda su piedra a 2 de madera cada una (`woodPerStone`, el
  precio de la tabla), y acepta cualquier bien por bien, porque «no quedarse con menos bienes ajenos de los que pide
  la meta» se cumple con meta 0. En Hierro el suelo es 800 y no da piedra: el problema es de Castillos.
- **La elaboración no mira la piedra** (`bronzeRule` en `decide.ts`): elabora mientras su bien esté por debajo de
  `craftCap` y `craftBlockReason` lo permita, con `CRAFT_COST` (30 de madera y 15 de piedra).
- **La meta de piedra del saqueador sólo manda aldeanos a la colina** (`gatherRule`): los 350 de Hierro y Castillos
  ([bots-assault.md](bots-assault.md) §4.8, «dos arietes y un margen») no frenan ni la elaboración ni el comercio.
- **El ariete se entrena primero, pero sólo si llega** (`militaryRule`): con los militares completos, entrena un ariete
  si `ramBlockReason` es `null`; con 14 de piedra no llega, y lo que sobra en ese despertar lo gastan las reglas
  siguientes (`bronzeRule`, `commerceRule`).

### 1.3 La muralla en obra mientras se sostiene

`RN-BOT-016` manda derribar la muralla **en obra** de la ciudad asaltada mientras la partida sostiene su asalto, con
los arietes y, si no quedan, con la escolta. Antes de E43 servía: la muralla completa rompía el asalto. Desde
[ADR-053](../decisions/ADR-053-wall-does-not-break-assault.md) (`RN-SIEGE-015`) ya no lo rompe, y en la ejecución:

- La partida derriba **17 murallas en obra** con el estandarte plantado (4, 2, 5 y 6 en los cuatro asaltos).
- **Los seis arietes perdidos murieron derribando**: uno abriendo la brecha (minuto 25,4) y cinco con una muralla en
  obra mientras se sostenía (34,3; 135,1; 140,6 —0,1 s después de tumbarla—; 165,6; 170,7). Un ariete que derriba es
  blanco del castillo ([castle-age.md](castle-age.md) §4.3); parado, el castillo no le dispara, aunque los guerreros
  que responden a un golpe sí pueden tomarlo por objetivo ([siege-engines.md](siege-engines.md) §4.2).
- **Los dos `too_few` llegan justo después de mandar a la escolta a derribar**: contra `_3_e35`, la escolta recibe el
  derribo en el minuto 34,4 y otra vez en el 40,4, y la partida vuelve en el 40,6 con tres bajas; contra `_1_e35`, en
  el 170,9 y vuelve en el 172,0 con tres bajas. Lo que milestones lee como «el defensor mata a la escolta» es, al
  menos en parte, la escolta que deja al portaestandarte para ir a la muralla.

La pregunta de producto es doble: si el saqueador bot debe proteger la piedra de sus arietes frente a sus otros gastos,
y si la partida debe seguir yendo a por la muralla en obra cuando ya no le sirve.

## 2. Scope

**Entra.**

- **Bots, el saqueador:** desde Hierro aparta en cada despertar la piedra (y la madera) de `assaultRams` arietes antes
  de elaborar y de comerciar (Q1, Q2, `RN-BOT-027`); la recolección de piedra, como hoy (Q3).
- **Bots, la partida de asalto:** mientras sostiene su asalto no derriba nada: ni los arietes ni la escolta (Q4,
  `RN-BOT-028`, que precisa `RN-BOT-016`).
- **El resumen de la ejecución** (`summary.ts`): por cada bot que asalta, la espera de cada ariete perdido hasta el
  siguiente entrenado (media y máxima) y la piedra que gasta por uso (arietes, elaboración, tratos), para medir Q5.
- **La medida** (Q5): una pasada corta y una ejecución larga comparable con la de E43.

**No entra.**

- El constructor: su comercio, su elaboración, su meta y su defensa no cambian (la Q6 de
  [assault-balance.md](assault-balance.md)).
- La tabla de precios, la clase de los tratos (bien por bien, madera por piedra) y `goalOf` (Q2).
- El coste del ariete o de la elaboración, la muralla, el plazo del asalto o la inmunidad: son del servidor y los
  decidió [assault-balance.md](assault-balance.md) §10.
- Mensajes, campos, tablas o migraciones; nada del cliente web.

## 3. Actores

| Actor | Papel |
|---|---|
| Saqueador bot | Entrena arietes, elabora su bien, acepta tratos y asalta; es quien cambia. |
| Constructor bot | Le propone tratos (bien por bien, madera por piedra) y defiende su ciudad; no cambia. |
| Game Server | Cobra el ariete, la elaboración y los tratos, y resuelve el asalto ([INV-SEC-001](../invariants/security.md#inv-sec-001)). |
| Persona que lo lanza | Lee la medida de Q5. |

## 4. Modelo

### 4.1 La reserva de los arietes

Desde Hierro, y sólo con `assaults` en el perfil (el saqueador; sus colonias no, `colonyProfile`), el despertar de la
capital aparta lo que cuestan `assaultRams` arietes (hoy 2 × (150 de madera y 75 de piedra) = 300 de madera y 150 de
piedra), con el coste leído del catálogo (`unitInfoOf('RAM')`), como mucho lo que tiene, con `Plan.reserve` (el mismo
mecanismo que la piedra de la fundación, `RN-BOT-019`). La reserva:

- va **después** de `militaryRule` (el ariete la gasta: es para eso) y de `advanceRule` (Q1: el avance a Castillos no
  espera por ella), y **antes** de `bronzeRule` (taller, elaboración) y de `commerceRule` (tratos);
- es la reserva **entera**, no la de los arietes que faltan (Q1): con los dos arietes vivos sigue apartada, para
  rehacerlos en cuanto mueran;
- no es memoria: se calcula en cada despertar con el almacén que ve, y no se guarda.

Como `acceptsTrade` y `craftBlockReason` miran el almacén del plan, un trato que le dejaría por debajo de la reserva se
rechaza y la elaboración no se pide, sin tocar la regla de los tratos (`RN-BOT-010`) ni la tabla de precios. La madera
no le aprieta (tiene miles); se aparta para que la regla diga «lo que cuestan los arietes» y no sólo su piedra.

### 4.2 Elaborar y comerciar, por encima de la reserva

Con la reserva, el saqueador sigue elaborando y cambiando su bien (Q2): los constructores que lo necesitan para pasar
de Bronce y de Hierro no pierden a su socio. Sólo cambia que la piedra de los arietes no entra en esos gastos. Con la
entrada de la ejecución (12 por minuto), de 0 a 150 tarda unos 13 minutos aunque nada más gaste; con la reserva no
debería volver a estar en 0 más que al rehacer los dos arietes a la vez.

### 4.3 Sostener sin derribar

Mientras la ciudad lleva el asalto propio (`CityView.assault` del bot), la partida no da órdenes de derribo: los
arietes se quedan parados en el anillo, sin orden, y la escolta junto al portaestandarte como hoy (Q4). Una muralla en
obra puede completarse: no rompe el asalto (`RN-SIEGE-015`). Si el asalto se rompe por otra causa (el portaestandarte
muere) y la muralla está ya completa, la partida vuelve a la etapa de brecha con los arietes que le queden, o vuelve a
casa con `no_rams`, como hoy (`RN-BOT-014`); si no está completa, vuelve a plantar (`RN-BOT-016`). Sin asalto propio
en pie, la brecha y el derribo de la muralla completa no cambian.

### 4.4 Reglas

Continúan las de [bots-found-site.md](bots-found-site.md).

| ID | Regla |
|---|---|
| `RN-BOT-027` | Desde Hierro, un bot que asalta aparta en cada despertar de su capital lo que cuestan `assaultRams` arietes (como mucho lo que tiene) después de entrenar y de avanzar de era y antes de elaborar y de comerciar: ni la elaboración ni un trato le dejan por debajo. |
| `RN-BOT-028` | Mientras su asalto sigue en pie, la partida no manda derribar nada: los arietes esperan parados y la escolta sigue junto al portaestandarte. Precisa `RN-BOT-016`, que conserva el estandarte replantado. **Precisión (2026-11-30, [bots-defense.md](bots-defense.md), E45):** tampoco la orden dada justo antes de plantar sigue viva, porque no se da (`RN-BOT-032`). |

Sin campos nuevos en el perfil: la reserva sale de `assaultRams` y del catálogo. `stoneTargetByEra` (350 en Hierro y
Castillos) sigue mandando aldeanos a la colina como hoy.

### 4.5 Lo que se mide

Además de lo que ya da el resumen (partidas, estandartes, caídas, bajas, arietes perdidos):

| Medida | De dónde | E43 (`_e35`) |
|---|---|---|
| Espera de un ariete perdido al siguiente entrenado (media / máxima) | `lost` y `trained` de `RAM`, emparejados en orden | 29,3 / 87,6 min |
| Tiempo sin ningún ariete en Hierro o después | lo mismo, con los `rams` de la primera partida | 78,7 min |
| Piedra en arietes / elaboración / tratos | `trained RAM` × 75, `crafted` × 15, `trade` aceptado con `STONE` en `give` | 450 / 1 290 / 180 |
| Murallas en obra derribadas con el asalto en pie | `demolished WALL` entre `planted` y el fin del asalto | 17 |
| Partidas de asalto / de saqueo; caídas por hora | `raid` (`kind`), `assault fell` | 4 / 16; 0,67 |

## 5. Errores

Ningún código nuevo. Lo que el servidor ya rechaza sigue igual ([bots-assault.md](bots-assault.md) §5); con la
reserva, el saqueador pide menos elaboraciones y acepta menos tratos, nada que el HUD no permita (`RN-BOT-002`).

## 6. Eventos y contratos de red

Ningún mensaje ni evento del protocolo nuevo. En el registro JSONL no hay eventos nuevos: el resumen calcula lo de §4.5
con los que ya existen (`lost`, `trained`, `crafted`, `trade`, `demolished`, `assault`, `raid`). Dejan de salir
comandos `assault:demolish` con el asalto propio en pie.

## 7. Persistencia

| Pregunta | Respuesta |
|---|---|
| ¿Qué es autoritativo en RAM del game server? | Nada nuevo: el almacén, el asalto y la muralla, como hoy. |
| ¿Qué se persiste inmediatamente? | Nada nuevo. |
| ¿Qué se persiste eventualmente? | Nada nuevo. |
| ¿Qué es reconstruible y no se persiste? | La reserva de los arietes: se calcula en cada despertar del bot con lo que ve, y no está ni en su memoria. |

## 8. Invariantes

No asigna invariantes: el cambio es del cliente bot, que no puede romper ninguno del servidor
([INV-SEC-001](../invariants/security.md#inv-sec-001): todo lo que pide lo valida el servidor). Las reglas nuevas son
`RN-BOT-027` y `RN-BOT-028` (§4.4).

## 9. Tests esperados

| Nivel | Qué |
|---|---|
| Unit (Vitest, `apps/bots`, `decide.test.ts`) | `RN-BOT-027`: el saqueador en Castillos con 160 de piedra y sus pieles bajo `craftCap` no elabora (le quedarían 145 < 150); con 170, sí. Con el almacén justo para un ariete, lo entrena. El avance de era no espera por la reserva. El constructor y la colonia del saqueador elaboran como hoy. Visto caer sin el arreglo. |
| Unit (Vitest, `commerce.test.ts`) | Con la reserva apartada, rechaza 20 de piedra por 40 de madera si le quedarían menos de 150, y lo acepta por encima; un bien por bien se acepta como hoy. |
| Unit (Vitest, `assault.test.ts`) | `RN-BOT-028`: con el asalto propio en pie y una muralla en obra, ni los arietes ni la escolta reciben `unit.demolish`; roto el asalto con la muralla completa, la partida vuelve a la brecha con sus arietes; roto con la muralla en obra, replanta. Visto caer sin el arreglo. |
| Unit (Vitest, `log.test.ts` o el del resumen) | Las medidas de §4.5 desde un registro pequeño: la espera de los arietes emparejada en orden, la piedra por uso, las murallas en obra derribadas con el asalto en pie. |
| Prueba en vivo | La de Q5. |

### 9.1 Precisiones de la implementación (2026-11-28)

- **La reserva** es `ramReserve` en `apps/bots/src/decide.ts`, que lee el coste del ariete del catálogo
  (`costOfUnit('RAM')`); `decide` la aparta con `Plan.reserve` justo después de `advanceRule`. Sin campos nuevos en el
  perfil. También frena el taller (`WORKSHOP_COST` lleva 50 de piedra), que va en la misma regla que la elaboración.
- **La partida** sólo busca la muralla en obra sin asalto propio en pie (`assaultStrike`); el resto de la etapa no
  cambia. El caso que replanta tras la muerte del portaestandarte con una muralla en obra sigue derribándola antes.
- **El resumen** (`summary.ts`) empareja en orden cada `lost` de `RAM` con el siguiente `trained` de `RAM`; los que no
  se rehacen antes del final no cuentan en la espera. El tiempo sin ninguno empieza cuando un `lost` deja la cuenta en
  cero y acaba con el siguiente `trained` (o el final); como el registro no dice cuántos arietes había al arrancar, la
  cuenta sube con los `rams` de cada `raid`. Las murallas se cuentan entre `planted` y el `broken`, `fell`,
  `abandoned` o `raid_end` siguiente. Con el registro de la larga de E43 da lo de §4.5: 29m18s y 1h27m (6), 1h18m,
  450 / 1 290 / 180 y 17.
- **Visto caer sin el arreglo:** quitar la reserva tumba el test de la elaboración y el de los tratos; ponerla antes
  del avance, el del avance; volver a derribar con el asalto en pie, el de `RN-BOT-028`.
- **La pasada corta** (Q5), en [milestones.md](../roadmap/milestones.md) §E44: la reserva aguanta y no hay derribos con
  el estandarte plantado. Encontrado en ella, sin cambiarlo (Q3): un saqueador que arranca con la piedra por encima de
  su meta (610 de 350) no manda a nadie a la colina, y cuando baja ya no vuelve ninguno (la recolección sólo reparte a
  los aldeanos parados), así que no recolectó piedra en toda la hora. Si la larga lo repite, es otra spec.
- **Precisión (2026-11-29), encontrado al repasar los tests:** la línea `arietes:` del resumen no salía si el bot
  perdía sus arietes y no rehacía ninguno (sin espera emparejada, ni piedra en arietes): el caso de la larga de E43 si
  hubiera acabado antes del minuto 113. Ahora sale también con tiempo sin ninguno; lo cubre `log.test.ts` (visto caer
  sin el arreglo).
- **Precisión (2026-11-30), la ejecución larga de Q5**, en [milestones.md](../roadmap/milestones.md) §E44: 3 asaltos,
  3 caídas, ninguno roto, 1 ariete perdido rehecho en 46 s y 0 min sin ninguno. Se lanzó un día antes con la inmunidad
  a 58 h en vez de 72, por decisión de la persona usuaria; el motivo y el alcance están en milestones.
  - **La reserva no se puso a prueba:** el saqueador arrancó con 284 de piedra y dos arietes, tenía las pieles en su
    tope (40) y no elaboró ni una vez; tampoco tuvo tratos. `RN-BOT-027` sigue cubierta sólo por sus tests y por la
    pasada corta.
  - **El hueco de `RN-BOT-028`:** la regla no da órdenes de derribo con el asalto en pie, pero no detiene las que ya
    estaban dadas. Si la muralla cae y el defensor empieza otra, la partida puede mandar derribarla y, 2 s después (el despertar siguiente),
    plantar (milestones, minuto 75,34); los arietes siguen en ello con el estandarte plantado. En la larga es la causa
    probable del único ariete perdido. Sin cambiar: queda para la siguiente corrección de los bots.
  - **La piedra por encima de la meta no vuelve a la madera:** el saqueador llegó a 2 469 con la meta en 350, y los
    aldeanos de la colina no se reparten (`gatherRule` sólo mueve a los parados). Es el reflejo del hallazgo de la
    pasada corta, y también queda para otra spec.

## 10. Decisiones de producto (2026-11-28)

La persona usuaria aceptó el 2026-11-28 la recomendación de cada pregunta. Cada fila deja la decisión (en negrita) y las
alternativas que se descartaron. Son decisiones de producto, no de ingeniería: cambiarlas es cambiar la spec.

| # | Pregunta | Decisión |
|---|---|---|
| Q1 | ¿El saqueador guarda la piedra de sus arietes antes de gastarla en otra cosa? | **Sí: desde Hierro aparta lo que cuestan `assaultRams` arietes enteros (150 de piedra, 300 de madera) antes de elaborar y de comerciar; el ariete y el avance de era sí la gastan** (§4.1). Es lo que habría acortado los 78,7 min: con 12 de piedra por minuto, los 150 están en unos 13 min aunque parta de cero. Descartadas: **sólo la de los arietes que faltan** (con los dos vivos lo gasta todo y se queda en cero al perderlos, que es lo que pasó); **sólo en los tratos** (el 15 % de la piedra que salió: no lo arregla); **subir `stoneTargetByEra`** (sólo manda más aldeanos a la colina; los 350 de hoy ya no frenan el gasto); **que la reserva frene también el avance a Castillos** (lo retrasa 150 de piedra en Hierro, donde el saqueador ya asalta; no ayuda en esta ejecución, que arranca en Castillos). |
| Q2 | ¿Sigue elaborando su bien y cambiándolo por bienes ajenos que en Castillos no necesita? | **Sí, por encima de la reserva y sin cambiar la regla de los tratos ni la tabla de precios** (§4.2): los constructores en Bronce y Hierro siguen teniendo a quién pedir bienes para avanzar (`_3_e35` llegó a Castillos con ellos). Descartadas: **en Castillos, rechazar el bien por bien que no necesita** (corta el bucle de raíz, pero quita un socio a los constructores y cambia su economía: otra spec); **dejar de elaborar por encima de `ownGoodReserve`** (lo mismo con otro nombre: sin pieles no hay tratos); **subir `craftCap` o `ownGoodReserve`** (más pieles guardadas, la misma piedra gastada). |
| Q3 | ¿Recolecta más piedra? | **No, como hoy**: tres de ocho aldeanos mientras no llegue a 350, unos 740 por hora, y la reserva hace que esa piedra le quede. Descartadas: **todos a la colina mientras esté por debajo de la reserva** (rehace los arietes antes, a costa de madera que le sobra; un número más que equilibrar sin saber aún si hace falta); **bajar la meta a 150** (menos aldeanos en la piedra; la elaboración y los tratos volverían a dejarle sin margen). Si la medida de Q5 da esperas largas con la reserva, se mira en otra spec. |
| Q4 | ¿La partida sigue derribando la muralla en obra mientras sostiene su asalto (`RN-BOT-016`)? | **No: ni los arietes ni la escolta derriban nada con el asalto propio en pie** (§4.3, `RN-BOT-028`). Desde E43 la muralla completa no rompe el asalto; en la ejecución los cinco arietes perdidos con el estandarte plantado murieron derribando, y los dos `too_few` llegaron tras mandar a la escolta a la muralla. Si el asalto se rompe y la muralla ya está completa, la brecha se vuelve a abrir con los arietes que queden, como hoy. Descartadas: **dejarlo como está** (cada muralla derribada le cuesta al defensor 200 de piedra y 100 de madera, pero al atacante, sus arietes y su escolta); **sólo los arietes, no la escolta** (la escolta es la que más bajas da; los arietes seguirían muriendo); **retirar los arietes al punto de reunión mientras sostiene** (más lejos de los guardias, pero 16 tiles a 1,8 s por tile, unos 29 s, para volver a abrir la brecha). |
| Q5 | ¿Cómo se mide? | **Una pasada corta y una ejecución larga.** La corta (`--sufijo e30`, asalto de 120 s, `EO_CITY_FALL_IMMUNITY_HOURS=0`, `--duracion 60m`) para ver la reserva en pie tras elaborar y comerciar, el ariete rehecho en el minuto siguiente a perderlo y ningún derribo con el estandarte plantado. La larga, de 3 h a velocidad real con las `_e35` como en E43, **desde el 2026-12-01 a las 06:28**, cuando sale de su inmunidad de 72 h la última ciudad refundada (la de `_3_e35`, caída a las 06:27:46 del 2026-11-28; la de `_2_e35`, a las 04:19:16), comparada con la de E43 con las medidas de §4.5. Descartadas: **la larga ya, con la inmunidad a 0** (no es comparable: el vencido vuelve a ser blanco en el acto y el saqueador repite contra él); **sólo la corta** (rápida, sin medida de equilibrio); **cuentas nuevas** (inmunes 72 h desde su alta). |

## 11. Documentos relacionados

- [bots-assault.md](bots-assault.md) — la partida de asalto, `RN-BOT-014` a `RN-BOT-017` y la piedra objetivo de §4.8.
- [bots-trade.md](bots-trade.md) — los tratos, la tabla de precios y `RN-BOT-010`.
- [assault-balance.md](assault-balance.md) — la muralla que no rompe el asalto (E43) y su ejecución larga.
- [civilization-goods.md](civilization-goods.md) — la elaboración y su coste.
- [siege-engines.md](siege-engines.md), [castle-age.md](castle-age.md) — el ariete, la muralla y el castillo que
  dispara a quien derriba.
