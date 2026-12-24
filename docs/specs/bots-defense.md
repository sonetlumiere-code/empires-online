# La defensa del constructor

Propuesta para que **el constructor bot defienda de verdad su ciudad**: que tenga guardias suficientes, que estén en su
puesto cuando llegue el asalto y que los reponga a tiempo. Antes perdió los tres asaltos de la ejecución larga de E44
sin matar a un solo guerrero del saqueador.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-BOTS-DEFENSE` |
| Estado | Implemented (2026-12-01). Propuesta en `Draft` el 2026-11-30; la persona usuaria aceptó ese día las seis recomendaciones de §10, con la Q4 corregida y la Q2 ampliada; en `main` desde la fusión `de29006`, con la CI en verde. Falta la ejecución larga de Q6 (§9.1). |
| Milestone | E45 La defensa del constructor |
| Canon | §1.3 (el servidor es la única verdad), §9 (presencia y protección), §19 (niveles de test) |
| Depende de | [bots.md](bots.md), [bots-assault.md](bots-assault.md), [bots-ram-stone.md](bots-ram-stone.md), [assault-balance.md](assault-balance.md), [combat-response.md](combat-response.md), [city-fall.md](city-fall.md), [garrison.md](garrison.md) |
| Decisiones | [ADR-049](../decisions/ADR-049-bots-as-protocol-clients.md) sigue valiendo. Sin ADR nuevo: no cambia el servidor, ni el protocolo, ni la base. |
| Precisa | La Q4 de [bots-assault.md](bots-assault.md) y la Q6 de [assault-balance.md](assault-balance.md) («la defensa del constructor, sin cambios»), y `RN-BOT-016` y `RN-BOT-028` (§4.5). |
| Invariantes | No asigna invariantes. Reglas nuevas: `RN-BOT-029` a `RN-BOT-033` (§4.6). Cita [INV-SEC-001](../invariants/security.md#inv-sec-001) (§8). |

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

### 1.1 Por qué los guardias vivos no atacan

El servidor alerta a los guardias del dueño **una vez**, cuando el asalto empieza (`AssaultResolved` en `assault.go`), y
después sólo con un golpe: a una unidad, de saqueo o de asedio (`RN-COMBAT-014`, `RN-COMBAT-037`). Un guardia que llega
o se entrena después no responde si nadie golpea. Hasta E43 los golpes a la muralla en obra los seguían alertando:
contra `_1_e35` hubo 205 golpes de asedio en 9,6 min, el constructor entrenó 26 guerreros y el saqueador perdió cinco
unidades y se fue por `too_few`. Con `RN-BOT-028` (E44) la partida que sostiene ya no golpea, y el defensor se quedó sin
su aviso: en la larga de E44, los guardias 2157 y 2159 de `_1_e35` se entrenan en los minutos 76,7 y 77,0, después del
último golpe (76,49), y siguen con 60 de 60 de vida en (462, 237), a 4 tiles del estandarte (458, 237), al acabar la
pasada; la ciudad cayó en el 90,4. Las 3 caídas de 3 de E44 se deben en parte a eso.

## 2. Scope

**Entra** (en `apps/bots`, cliente del servidor, sin nada nuevo en él):

- **Guardias por era** en el perfil `constructor` (Q1).
- **El puesto** de los guardias dentro del radio de respuesta del centro, y la vuelta de guardias y aldeanos al refundar
  (Q2).
- **El ataque al portaestandarte** mientras la ciudad propia lleva un asalto (Q4).
- **La reposición:** con un asalto en pie sobre la ciudad propia o un golpe de asedio, los guardias se entrenan antes que
  la muralla, el taller y la elaboración (Q3).
- **El saqueador, el hueco de `RN-BOT-028`** encontrado en la larga (Q5): que la orden de derribar una muralla en obra
  dada en el instante de plantar no siga viva con el estandarte en pie.
- **La medida** (Q6).

**No entra:**

- Que el servidor vuelva a alertar a los guardias mientras dura el asalto (Q4); posturas; guarnición de los guardias.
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

`guards` pasa de un número a un número por era (Q1): 2 en Piedra, 3 en Bronce, 4 en Hierro y 6 en
Castillos, frente a los seis de la partida. Los guardias se cuentan con la misma regla que hoy (`militaryRule`).

### 4.2 El puesto

Los guardias se mandan a tiles distintos a no más de 4 tiles del centro de su ciudad (el radio de respuesta) cuando están
parados y fuera de él (Q2). Al caer la capital, sus unidades pasan a la refundada sin moverse (`RN-CITY-028`): las que
el bot veía, guardias y aldeanos, se apuntan como varados ([bots-all-cities.md](bots-all-cities.md) §4.6) y vuelven por
tramos. La regla del puesto no toca a los que pelean, se mueven o son varados.

### 4.3 La reposición

Con un asalto en pie sobre la ciudad propia, o dentro de los 60 s de un golpe de asedio, el bot entrena guardias antes de
su muralla, taller, elaboración y mercado (Q3), hasta su número. Una ciudad entrena una unidad a la vez: en un asalto
de 900 s caben unas 36, y lo que aporta es reponer bajas, no llegar a un número mayor.

### 4.4 El ataque al portaestandarte

Mientras `CityView.assault` de la ciudad propia es de otro jugador, cada guardia parado a `STRAY_HOME_RADIUS` o menos
del centro recibe `unit.attack` contra la unidad que lleva el estandarte (Q4). Va antes que el puesto. Un rechazo enfría
la orden, como cualquier otra (`RN-BOT-002`).

### 4.5 El saqueador y la orden de derribo ya dada

Cuando la muralla completa cae, si hay un guerrero parado que pueda plantar en ese mismo despertar, la partida no manda
derribar la muralla en obra en él (Q5): la completa ya no rompe el asalto (`RN-SIEGE-015`) y esa orden sigue viva con el
estandarte plantado. Sin guerrero disponible, `RN-BOT-016` no cambia.

### 4.6 Reglas

Continúan las de [bots-ram-stone.md](bots-ram-stone.md).

| ID | Regla |
|---|---|
| `RN-BOT-029` | El constructor tiene `guards` guerreros según su era. |
| `RN-BOT-030` | Los guardias parados fuera del radio de respuesta del centro de su ciudad se mandan a un tile dentro de él; al caer la capital, los guardias y los aldeanos que el bot veía se apuntan como varados y vuelven. **Precisión (2026-12-24, [city-scale.md](city-scale.md), [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md); vale desde su implementación):** el radio de respuesta pasa a 6 y los puestos de guardia quedan fuera del bloque de 7 × 7. |
| `RN-BOT-031` | Con un asalto o un golpe de asedio reciente sobre la ciudad propia, el constructor entrena guardias antes que cualquier otro gasto. |
| `RN-BOT-032` | La partida no manda derribar la muralla en obra en el despertar en que puede plantar el estandarte, ni con el portaestandarte de camino. Precisa `RN-BOT-016`. |
| `RN-BOT-033` | Mientras su ciudad lleva un asalto ajeno, el constructor manda a sus guardias parados a atacar al portaestandarte. |

### 4.7 Lo que se mide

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
| Unit (Vitest, `apps/bots`, `decide.test.ts`) | `RN-BOT-029`: los guardias por era. `RN-BOT-030`: un guardia parado a más de 4 tiles recibe `unit.move` a un tile a 4 o menos; uno parado dentro, no; uno peleando, no. `RN-BOT-031`: con su ciudad asaltada entrena antes que la muralla y el taller. `RN-BOT-033`: los guardias parados atacan al portaestandarte; sin asalto, o peleando, no. Vistos caer sin cada arreglo. |
| Unit (Vitest, `assault.test.ts`) | `RN-BOT-032`: con la muralla caída y una en obra, la partida con un guerrero que puede plantar planta y no manda derribar; sin él, sí. |
| Unit (Vitest, `log.test.ts`) | `guards` en la línea `suffered`. |
| Prueba en vivo | La de Q6. |

### 9.1 Precisiones de la implementación (2026-12-01)

- **Los guardias por era** son `guardsByEra` en el perfil (como `villagersByEra`); la colonia y el saqueador no tienen.
- **El orden** (`decide` en `apps/bots/src/decide.ts`): en la capital del constructor, `alarmRule` y `guardRule` van
  antes que todo lo demás, también que fundar. La alarma pide el guardia que falta y aparta la madera de los que faltan;
  con la población al tope no aparta nada, porque lo que falta entonces es una casa.
- **El puesto** es un tile del anillo a 3 tiles del centro o, si no hay libre, a 4: transitable, sin edificio ni unidad
  propia. Un rechazo enfría ese tile para ese guardia y va al siguiente. Sólo mira a los parados a `STRAY_HOME_RADIUS`
  (32) o menos: más lejos son varados.
- **El ataque** no necesita ver al portaestandarte: `CityView.assault` trae su unidad, y el servidor valida la orden. Los
  guardias que no caben en el tope de dos órdenes van en los despertares siguientes.
- **La vuelta al caer** (`strayAtFall` en `bot.ts`) usa las unidades del último despertar, los guardias primero, hasta
  los 32 varados que se recuerdan. Un aldeano que al verse está recolectando se olvida, como cualquier varado ocupado.
- **`RN-BOT-032`:** en `assaultStrike` el derribo de la muralla en obra pasa a ser lo último, cuando nadie puede plantar.
  El test de `RN-BOT-016` que esperaba el derribo con guerreros libres pasa a ser el de la regla nueva.
- **Visto caer sin el arreglo:** 32 mutaciones de `decide.ts`, `bot.ts`, `profiles.ts` y `summary.ts`, al menos una por
  regla y por cada condición de la del puesto; las 32 tumban el test de su regla.

- **La pasada corta** (Q6), en [milestones.md](../roadmap/milestones.md) §E45: 6 estandartes y 0 caídas; las reglas
  hacen lo que dicen, salvo la vuelta al caer, que no se vio porque no cayó ninguna ciudad.
- **Lo que `RN-BOT-032` no cierra:** si todos los guerreros pelean, nadie puede plantar y los arietes reciben la orden
  (`RN-BOT-016`, sin cambiar por la Q5); si en el despertar siguiente alguno queda libre y planta, la orden sigue viva. En
  la pasada corta pasó dos veces sin derribar nada. Cerrarlo pide parar a los arietes al plantar: otra decisión.

## 10. Decisiones de producto (2026-11-30)

La persona usuaria aceptó el 2026-11-30 la recomendación de las seis preguntas. Antes de escribir la aceptación el
agente vio que su recomendación de la Q4 («no») partía de un dato falso (que la respuesta automática ya manda a los
guardias a por el portaestandarte, §1.1) y se lo volvió a preguntar, junto con los aldeanos de la Q2: la persona
cambió la Q4 a «sí» y amplió la Q2. Cada fila deja la decisión (en negrita) y las alternativas que se descartaron.
Son decisiones de producto, no de ingeniería: cambiarlas es cambiar la spec.

| # | Pregunta | Decisión |
|---|---|---|
| Q1 | ¿Cuántos guardias tiene el constructor? | **Por era: 2, 3, 4 y 6** (en Castillos, los mismos que los militares de la partida). Descartadas: 4 fijos (deja corto Castillos); dejar 2 (no cambia nada); igualar la partida siempre (caro en Bronce). |
| Q2 | ¿Los guardias están en su puesto y vuelven tras refundar? | **Sí, a 4 tiles o menos del centro, que es hasta donde los alerta la respuesta automática; y al caer la capital vuelven los guardias y también los aldeanos** (§4.2). Descartadas: no mandarlos (más guardias seguirían sin servir); guarnecerlos (saca del alcance a quien sale a combatir); que vuelvan sólo los guardias (18 de los 19 aldeanos de `_1_e35` acabaron a más de 32 tiles de su ciudad nueva). |
| Q3 | ¿El asalto hace que el constructor deje de construir y entrene? | **Sí: guardias antes que la muralla, el taller, la elaboración y el mercado** mientras dure el asalto y 60 s tras un golpe de asedio. Descartadas: muralla primero (lo de hoy; ya no rompe el asalto); sólo aviso, sin cambiar el orden. |
| Q4 | ¿Los guardias van a por el portaestandarte? | **Sí, con `unit.attack`, mientras su ciudad lleve el asalto** (§4.4). Descartadas: no, en este slice (la recomendación inicial: los guardias entrenados durante el asalto se quedan parados a su lado); que lo haga el servidor, alertándolos mientras dure el asalto (cambia la regla de todos los jugadores: ADR, invariante y otra spec). |
| Q5 | ¿Se arregla aquí el hueco de `RN-BOT-028` del saqueador? | **Sí** (§4.5): es un cambio pequeño con su test, encontrado en la misma larga. Descartada: un repaso aparte. |
| Q6 | ¿Cómo se mide? | **Una pasada corta para ver las reglas, y la larga de 3 h con las `_e35`** a velocidad real (asalto de 900 s, inmunidad de 72 h), desde el 2026-12-03 a las 19:27, cuando sale de su inmunidad la última refundada. Descartadas: sólo la corta con la inmunidad a 0 (no es comparable, Q5 de E44); cuentas nuevas (nacen inmunes 72 h). |

## 11. Documentos relacionados

- [bots-assault.md](bots-assault.md) — la partida de asalto y la defensa de hoy (Q4).
- [assault-balance.md](assault-balance.md) — la muralla que no rompe el asalto (E43) y la Q6 que dejó la defensa fuera.
- [bots-ram-stone.md](bots-ram-stone.md) — E44, y `RN-BOT-028`.
- [combat-response.md](combat-response.md) — la respuesta automática y su radio.
