# La defensa del constructor

Propuesta para que **el constructor bot defienda de verdad su ciudad**: que tenga guardias suficientes, que estén en su
puesto cuando llegue el asalto y que los reponga a tiempo. Hoy pierde los tres asaltos de la ejecución larga de E44 sin
matar a un solo guerrero del saqueador.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-BOTS-DEFENSE` |
| Estado | Draft (2026-11-30). Espera las decisiones de producto de §10; nada se implementa hasta entonces. |
| Milestone | E45 La defensa del constructor (se abre al aceptarla) |
| Canon | §1.3 (el servidor es la única verdad), §9 (presencia y protección), §19 (niveles de test) |
| Depende de | [bots.md](bots.md), [bots-assault.md](bots-assault.md), [bots-ram-stone.md](bots-ram-stone.md), [assault-balance.md](assault-balance.md), [combat-response.md](combat-response.md), [city-fall.md](city-fall.md), [garrison.md](garrison.md) |
| Decisiones | [ADR-049](../decisions/ADR-049-bots-as-protocol-clients.md) sigue valiendo. Sin ADR nuevo: no cambia el servidor, ni el protocolo, ni la base. |
| Reemplaza a | — . Si se acepta, precisa la Q4 de [bots-assault.md](bots-assault.md) y la Q6 de [assault-balance.md](assault-balance.md) («la defensa del constructor, sin cambios»). |
| Invariantes | No asigna invariantes. Reglas nuevas propuestas: `RN-BOT-029` a `RN-BOT-032` (§4.5). Cita [INV-SEC-001](../invariants/security.md#inv-sec-001) (§8). |

## 1. Objetivo

La ejecución larga de E44 (2026-11-30, [milestones.md](../roadmap/milestones.md) §E44, registro
`bots/runs/2026-11-30T20-56-20-890Z-46.jsonl`) dio 3 caídas en 3 asaltos, ninguno roto, y el saqueador perdió un solo
ariete y ningún guerrero. La defensa del constructor es la misma desde [bots-assault.md](bots-assault.md) (Q4: «guardias
y muralla como hoy») y la Q6 de [assault-balance.md](assault-balance.md) la dejó así para medir la regla del asalto.
Medida ya la regla, quedan tres fallos del defensor, los tres en el registro:

1. **Demasiado pocos.** El perfil `constructor` lleva `guards: 2` en todas las eras; la partida lleva seis guerreros, con
   berserkers, y dos arietes.
2. **Se reponen tarde y de uno en uno.** `militaryRule` entrena hasta el número (2) y sólo al ver que faltan. Contra
   `_1_e35`, 7 guerreros nuevos entre los minutos 74,8 y 77,0, a unos 25 s cada uno (una ciudad sólo entrena una unidad a la
   vez, [economy-wood.md](economy-wood.md)), y siete de sus nueve guerreros muertos en 2 min. Reponer durante el
   asalto no puede ganar la pelea: los guardias tienen que estar antes.
3. **No estaban en su puesto.** Dos de los guardias de `_2_e35` estaban en (197, 388), a 18 tiles del centro de su ciudad
   (215, 390), y el bot los vio como varados al caer (minuto 22,8): ni los mataron ni mataron a nadie. La respuesta automática alerta a
   los guerreros a 4 tiles del golpe (`EO_COMBAT_GUARD_RADIUS_TILES`, [combat-response.md](combat-response.md) §4.1).
   Al acabar la pasada, los guardias de `_1_e35` siguen en (462, 237), junto a la ciudad caída y a 354 tiles de la
   refundada (108, 135); los de `_2_e35` y `_3_e35`, a 8 y 27 tiles de las suyas.

Recursos no les faltaban: al arrancar, `_1_e35` tenía 35 758 de madera y `_2_e35` 14 652 de madera y 9 423 de piedra.

## 2. Scope

**Entra** (en `apps/bots`, cliente del servidor, sin nada nuevo en él):

- **Guardias por era** en el perfil `constructor` (Q1).
- **El puesto** de los guardias dentro del radio de respuesta del centro, también tras refundar (Q2).
- **La reposición:** con un asalto en pie sobre la ciudad propia o un golpe de asedio, los guardias se entrenan antes que
  la muralla, el taller y la elaboración, y no sólo de uno en uno (Q3).
- **El saqueador, el hueco de `RN-BOT-028`** encontrado en la larga (Q5): que la orden de derribar una muralla en obra
  dada en el instante de plantar no siga viva con el estandarte en pie.
- **La medida** (Q6).

**No entra:**

- Defensa activa a distancia (salir a por el portaestandarte fuera del radio de respuesta) más allá de lo que el servidor
  ya hace con los guardias alertados; posturas; guarnición de los guardias.
- El servidor, el protocolo, la base, el cliente web, los costes y los tiempos de las unidades, la muralla o el asalto
  ([assault-balance.md](assault-balance.md) §10).
- El comercio y la economía del constructor, salvo el orden de gasto de la Q3.

## 3. Actores

| Actor | Papel |
|---|---|
| Constructor bot | Defiende su ciudad; es quien cambia. |
| Saqueador bot | Asalta; cambia sólo en el hueco de `RN-BOT-028` (Q5). |
| Game Server | Alerta y hace responder a los guardias, resuelve el combate y el asalto ([INV-SEC-001](../invariants/security.md#inv-sec-001)). |
| Persona que lo lanza | Lee la medida de Q6. |

## 4. Modelo

### 4.1 Cuántos guardias

`guards` pasa de un número a un número por era (Q1). La recomendación es 2 en Piedra, 3 en Bronce, 4 en Hierro y 6 en
Castillos, frente a los seis de la partida. Los guardias se cuentan con la misma regla que hoy (`militaryRule`).

### 4.2 El puesto

Los guardias se mandan a tiles distintos a no más de 4 tiles del centro de su ciudad (el radio de respuesta) cuando están
parados y fuera de él (Q2), con el mismo mecanismo con que la partida se reúne. Tras refundar, también los que quedaron
lejos: se tratan como los varados de [bots-found.md](bots-found.md), con los aldeanos. La regla no toca a los que pelean,
se mueven o trabajan.

### 4.3 La reposición

Con un asalto en pie sobre la ciudad propia, o dentro de los 60 s de un golpe de asedio, el bot entrena guardias antes de
su muralla, taller, elaboración y mercado (Q3), hasta su número. Una ciudad entrena una unidad a la vez: en un asalto
de 900 s caben unas 36, y lo que aporta es reponer bajas, no llegar a un número mayor.

### 4.4 El saqueador y la orden de derribo ya dada

Cuando la muralla completa cae, si hay un guerrero parado que pueda plantar en ese mismo despertar, la partida no manda
derribar la muralla en obra en él (Q5): la completa ya no rompe el asalto (`RN-SIEGE-015`) y esa orden sigue viva con el
estandarte plantado. Sin guerrero disponible, `RN-BOT-016` no cambia.

### 4.5 Reglas

Continúan las de [bots-ram-stone.md](bots-ram-stone.md).

| ID | Regla |
|---|---|
| `RN-BOT-029` | El constructor tiene `guards` guerreros según su era. |
| `RN-BOT-030` | Los guardias parados fuera del radio de respuesta del centro de su ciudad se mandan a un tile dentro de él; los de la ciudad que cayó, también. |
| `RN-BOT-031` | Con un asalto o un golpe de asedio reciente sobre la ciudad propia, el constructor entrena guardias antes que cualquier otro gasto. |
| `RN-BOT-032` | La partida no manda derribar la muralla en obra en el despertar en que puede plantar el estandarte. |

### 4.6 Lo que se mide

| Medida | De dónde | E44 (`_e35`) |
|---|---|---|
| Asaltos / caídas | `assault` | 3 / 3 |
| Bajas del saqueador por asalto (guerreros / arietes) | `lost` en `raid` | 0 / 1 |
| Guardias en su puesto al plantar, por asalto | posición al `suffered` | 0 contra `_2_e35` (a 18 tiles); sin medir en los otros dos |
| Guardias entrenados con el asalto en pie (`_2`, `_3`, `_1`) | `trained WARRIOR` entre `suffered` y `fell` | 0, 2 y 5 |
| Murallas derribadas con el asalto en pie | resumen | 1 |

El registro no guarda la posición de los guardias: medirla pide añadirla a la línea `suffered`.

## 5. Errores

Ningún código nuevo: lo que el servidor ya rechaza sigue igual ([bots-assault.md](bots-assault.md) §5).

## 6. Eventos y contratos de red

Ningún mensaje ni evento del protocolo nuevo. En el JSONL, la línea `assault suffered` gana `guards` (los que estaban en
su puesto).

## 7. Persistencia

| Pregunta | Respuesta |
|---|---|
| ¿Qué es autoritativo en RAM del game server? | Nada nuevo. |
| ¿Qué se persiste inmediatamente? | Nada nuevo. |
| ¿Qué se persiste eventualmente? | Nada nuevo. |
| ¿Qué es reconstruible y no se persiste? | El puesto: se calcula en cada despertar con lo que el bot ve. |

## 8. Invariantes

No asigna invariantes: el cambio es del cliente bot, que no puede romper ninguno del servidor
([INV-SEC-001](../invariants/security.md#inv-sec-001)).

## 9. Tests esperados

| Nivel | Qué |
|---|---|
| Unit (Vitest, `apps/bots`, `decide.test.ts`) | `RN-BOT-029`: los guardias por era. `RN-BOT-030`: un guardia parado a más de 4 tiles recibe `unit.move` a un tile a 4 o menos; uno parado dentro, no; uno peleando, no. `RN-BOT-031`: con un asalto propio en pie entrena antes que la muralla y el taller. Vistos caer sin cada arreglo. |
| Unit (Vitest, `assault.test.ts`) | `RN-BOT-032`: con la muralla caída y una en obra, la partida con un guerrero que puede plantar planta y no manda derribar; sin él, sí. |
| Unit (Vitest, `log.test.ts`) | `guards` en la línea `suffered`. |
| Prueba en vivo | La de Q6. |

## 10. Preguntas de producto (pendientes)

Cada una con la recomendación del agente; **nada se acepta ni se implementa hasta que la persona usuaria decida**.

| # | Pregunta | Recomendación y alternativas |
|---|---|---|
| Q1 | ¿Cuántos guardias tiene el constructor? | **Por era: 2, 3, 4 y 6** (en Castillos, los mismos que la partida). Alternativas: 4 fijos (cubre Hierro y deja corto Castillos); dejar 2 (no cambia nada); igualar la partida siempre (caro en Bronce). |
| Q2 | ¿Los guardias están en su puesto y vuelven tras refundar? | **Sí: a 4 tiles o menos del centro**, porque la respuesta automática sólo los alerta hasta ahí y en la larga estaban a 18. Alternativas: no mandarlos (más guardias siguen sin servir); guarnecerlos ([garrison.md](garrison.md), otra conversación de diseño y saca del alcance a quien sale a combatir). |
| Q3 | ¿El asalto hace que el constructor deje de construir y entrene? | **Sí: guardias antes que muralla, taller, elaboración y mercado mientras dure el asalto** y 60 s tras un golpe de asedio (la pelea la ganan sobre todo Q1 y Q2; esto repone bajas); la muralla ya no rompe el asalto, así que una muralla empezada durante él no defiende nada, y lo que falta son guerreros en el estandarte. Alternativas: muralla primero (lo de hoy); sólo aviso, sin cambiar el orden. |
| Q4 | ¿Salen a por el portaestandarte los guardias que no están en el radio? | **No en este slice**: se mide primero que estén en su puesto (Q2), que la respuesta ya los manda a por él. Alternativa: que vayan a él cuando un guardia libre no tenga a nadie a quien responder (más parecido a una persona, y dos cambios a la vez). |
| Q5 | ¿Se arregla aquí el hueco de `RN-BOT-028` del saqueador? | **Sí: es un cambio de dos líneas con su test, encontrado en la misma larga**, y las pruebas del saqueador y del constructor se miden juntas. Alternativa: repaso aparte, que deja la larga de esta spec con un ariete de menos en el primer asalto. |
| Q6 | ¿Cómo se mide? | **Con la misma larga: 3 h, `_e35` y asalto a 900 s.** La de E44 la gana el saqueador en los tres primeros asaltos y después no le queda a quién asaltar; si la defensa mejora, la pasada dura los 3 h. Con la inmunidad a 72 h las `_e35` están fuera de ella a partir del 2026-12-03 a las 19:27. Alternativas: una pasada corta con inmunidad a 0 (no es comparable, como dijo la Q5 de E44); cuentas nuevas (`_e31`), que nacen inmunes 72 h. |

## 11. Documentos relacionados

- [bots-assault.md](bots-assault.md) — la partida de asalto y la defensa de hoy (Q4).
- [assault-balance.md](assault-balance.md) — la muralla que no rompe el asalto (E43) y la Q6 que dejó la defensa fuera.
- [bots-ram-stone.md](bots-ram-stone.md) — E44, y `RN-BOT-028`.
- [combat-response.md](combat-response.md) — la respuesta automática y su radio.
