# La ciudad a escala

Propuesta para que **los edificios tengan el tamaño del género**: la ciudad ocupa más suelo con las mismas reglas, y sus
primeros edificios se estrenan con imágenes de un juego de modelos nuevo.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-CITY-SCALE` |
| Estado | Implemented (2026-12-29). Propuesta en `Draft` el 2026-12-24; la persona usuaria vio las maquetas y aceptó las siete recomendaciones de §10 ese día; en `main` desde la fusión `3086ed2`, con la CI en verde. Los fps de [SPEC-WORLD-SPRITES](world-sprites.md) §4.10 se midieron el 2026-12-30; las imágenes se ven sin pedirlas desde ese día, por decisión de la persona usuaria. Falta lo anotado como sin comprobar en el navegador (milestones §E48). |
| Milestone | E48 La ciudad a escala |
| Canon | §1.3 (el servidor es la única verdad), §10 (geometría rectangular), §12 (persistencia), §13 (protocolo), §19 (niveles de test) |
| Depende de | [city.md](city.md), [economy-wood.md](economy-wood.md), [combat-pillage.md](combat-pillage.md), [combat-siege.md](combat-siege.md), [siege-engines.md](siege-engines.md), [castle-age.md](castle-age.md), [city-fall.md](city-fall.md), [bots-defense.md](bots-defense.md), [bots-assault.md](bots-assault.md), [world-sprites.md](world-sprites.md) |
| Decisiones | [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md): la huella de la ciudad y de sus huecos. [ADR-048](../decisions/ADR-048-siege-engines-and-wall.md) (la muralla, en el tile del centro) y [ADR-054](../decisions/ADR-054-art-asset-pipeline.md) (cómo se hacen las imágenes) siguen valiendo. |
| Reemplaza a | — (precisa la geometría de [city.md](city.md) y las distancias de las specs de las que depende, §4.9) |
| Invariantes | Registra [INV-CITY-027](../invariants/city.md#inv-city-027) (§8), cubierto y verificado por mutación. Precisa [INV-CITY-008](../invariants/city.md#inv-city-008) e [INV-SAFE-006](../invariants/territory.md#inv-safe-006). Reglas nuevas: `RN-SCALE-001` a `RN-SCALE-010` (§4.10). |

## 1. Objetivo

La persona usuaria vio el piloto de [world-sprites.md](world-sprites.md) el 2026-12-24 y lo juzgó así: los edificios aún
no se parecen a los de los RTS históricos clásicos, y deben ser más grandes.

Las unidades ya están en proporción: un aldeano mide medio tile de alto, como en el género. Lo pequeño es el edificio. Hoy
cada uno ocupa **un tile** y la ciudad entera, 3 × 3 tiles; en el género una casa ocupa 2 × 2 y el edificio principal,
3 × 3 o más. No se arregla dibujando: ocho edificios de 2 × 2 no caben en un bloque de 3 × 3 tiles.

Este slice da más suelo a la ciudad **sin cambiar sus reglas** (un centro y ocho huecos alrededor) y estrena los tres
primeros edificios de un juego de modelos más rico.

## 2. Scope

**Entra:**

- el bloque de la ciudad y sus huecos (§4.1), y todo lo que mide una distancia a la ciudad o a un edificio: el anillo de
  nacimiento y el depósito, el asedio, la respuesta de los guardias, el castillo y la fundación (§4.2 a §4.5);
- las ciudades que ya existen (§4.6);
- el protocolo, sin campos nuevos (§4.7);
- el cliente: cada edificio pintado sobre su hueco, el clic y el orden de dibujo (§4.8);
- el arte: la casa, el centro urbano y el mercado con imágenes (§4.8);
- los bots y el humo, que usan estas distancias.

**No entra:**

- **Colocar edificios libremente** ni que los levanten los aldeanos: los huecos siguen siendo fijos.
- Edificios nuevos (cuartel, establo…), más de ocho huecos, o huecos de tamaño distinto para un edificio concreto.
- El resto del arte de edificios (taller, castillo, muralla): siguen con el dibujo por código, ampliado a su hueco, hasta
  otro slice. Edificios distintos por civilización.
- La medida de los fps que [world-sprites.md](world-sprites.md) hizo el 2026-12-30.

## 3. Actores

| Actor | Papel |
|---|---|
| Jugador | Ve una ciudad más grande. Encarga los edificios igual que hoy. |
| Cliente web | Pinta cada edificio sobre su hueco; deduce la huella con la misma tabla que el servidor. |
| Game Server | Guarda el ancla de cada edificio, bloquea el bloque entero y mide las distancias a las huellas. |
| PostgreSQL | Una migración mueve las anclas de los edificios que ya existen. |
| Bots | Recalculan sus puestos de guardia, sus escoltas y sus sitios con las distancias nuevas. |
| Herramienta de arte | Genera los tres edificios nuevos ([ADR-054](../decisions/ADR-054-art-asset-pipeline.md)). |

## 4. Modelo

Los números de esta sección son los del bloque de 7 × 7 (Q1, [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md)).

### 4.1 El bloque y los huecos

El bloque urbano pasa de 3 × 3 a **7 × 7 tiles**, centrado en el tile del centro de la ciudad, y se bloquea entero como
hoy: no se anda por dentro (Q2). Tiene nueve huecos:

| Hueco | Tiles, respecto al centro | Tamaño | Qué va |
|---|---|---|---|
| Centro | de −1 a +1 en los dos ejes | 3 × 3 | El centro urbano. La muralla sigue perteneciendo al tile del centro. |
| Cuatro esquinas | ±2 y ±3 en los dos ejes | 2 × 2 | Un edificio. |
| Cuatro lados | ±2 y ±3 en un eje; de −1 a +1 en el otro | 3 × 2 | Un edificio. |

- **El ancla.** Un edificio se sigue guardando y mandando como un tile, `x, y`: es el **ancla** de su hueco, el tile del
  hueco más cercano al centro (a 2 tiles del centro en uno o en los dos ejes). Encargar un edificio en un tile que no es
  un ancla se rechaza como hoy un sitio inválido.
- **La huella.** Un edificio ocupa su hueco entero. Una sola función dice, dado el centro y un ancla, qué tiles son.
- **Por qué 7 × 7:** tiene tile central, que es de donde parte todo el modelo (la muralla, las distancias, el dibujo), y es
  justo el cuadrado que la fundación ya exige despejado (`RN-CITY-003`).

### 4.2 El anillo: nacer y entregar

El anillo donde nacen los aldeanos y donde está el depósito pasa de 2 a 4 tiles del centro, con el mismo orden de
siempre (este, oeste, sur, norte y las diagonales). El depósito sigue siendo el primero transitable (`RN-ECON-004`).

Cada viaje de recolección gana unos tiles de rodeo: el bloque es más grande y el depósito está en un solo lado (Q3).

### 4.3 Golpear un edificio

Hoy un edificio se alcanza midiendo hasta su tile. Pasa a medirse hasta **su hueco**: todos los huecos tocan el borde del
bloque, así que un guerrero pegado a la ciudad alcanza el que tiene delante.

La muralla rodea la ciudad: se alcanza midiendo hasta **el bloque**, desde cualquier lado. El saqueo, el asalto y la
guarnición ya miden hasta el borde del bloque y no cambian.

### 4.4 La respuesta y el castillo

- **Los guardias** responden hoy si están a 4 tiles o menos del centro: tres tiles más allá del borde del bloque. Conservan
  ese margen: `EO_COMBAT_GUARD_RADIUS_TILES`, que se sigue midiendo al centro, pasa de 4 a 6 por defecto.
- **El castillo** dispara hoy a 5 tiles de su tile, y desde cualquier hueco cubre toda su ciudad. Con el bloque de 7 × 7
  ya no llegaría al lado contrario. Se mide desde su hueco y su alcance sube lo justo para volver a cubrirla (Q4).
  **Precisión (2026-12-25, Q9):** el alcance es 8, no 6: cubre también a quien asedia desde tres tiles por el lado
  contrario, como el arquero a caballo.
- **La correa** (Q8, 2026-12-25): `EO_COMBAT_LEASH_TILES` pasa de 8 a 10 por defecto, para que un guardia dentro del radio
  de respuesta alcance cualquier tile del anillo de su ciudad, también el del lado contrario.

### 4.5 Fundar

Un sitio vale si están despejados el bloque **y su anillo**: un cuadrado de 9 × 9, frente al 7 × 7 de hoy. La separación de
24 tiles entre centros y el bosque a 8 tiles o menos no cambian. Habrá algo menos de sitios posibles.

### 4.6 Las ciudades que ya existen

Ninguna ciudad cambia de centro. Una migración mueve el ancla de cada edificio al doble de distancia del centro, en la
misma dirección: el que estaba en la esquina sigue en la esquina.

El bloque ampliado de una ciudad vieja cae sobre el 7 × 7 que ya estaba despejado cuando se fundó. Lo que puede fallar es
el anillo nuevo (agua o montaña en todos sus tiles) o una zona segura al lado. Antes de migrar, un informe de sólo lectura
lista las ciudades con problema; qué se hace con ellas lo decide la persona (Q5).

Al arrancar, las unidades que queden dentro de un bloque se apartan, como ya pasa al fundar (`RN-CITY-022`).

### 4.7 El protocolo

Ningún mensaje ni campo nuevo. Cambia lo que **significa** `x, y` en un edificio y en `city.build`: antes, su tile;
ahora, el ancla de su hueco. El cliente deduce la huella con la misma tabla que el servidor, y un test contrasta las dos.
Servidor y cliente se estrenan juntos: un cliente viejo encargaría en tiles que ya no son anclas.

### 4.8 El cliente y el arte

- **Cada edificio se pinta sobre su hueco,** con el ancla del dibujo en el centro del hueco y el orden de dibujo por su
  esquina delantera. El clic sobre una ciudad o un edificio mira la huella. La zona sin árboles es el bloque entero.
- **El hueco del fondo queda medio tapado** por el centro urbano, que es más alto. El clic sigue mirando la huella y no el
  dibujo (`RN-LOOK-005`), así que se puede pulsar; que además se vea bien es parte de la prueba en vivo.
- **Tres edificios con imágenes** (Q6): la casa, el centro urbano y el mercado, a la escala de su hueco y con sus estados
  (en obras, entero, con daño y en ruinas). Los demás se pintan con el dibujo por código, ampliado a su hueco.
- **Los rasgos del juego de modelos nuevo:** tejados protagonistas con sus hileras; materiales que se leen (sillería,
  enlucido, entramado de madera); puertas, ventanas y chimeneas; enseres alrededor; un suelo propio de tierra que se funde
  con la hierba; toldos y enseñas con el color del jugador.
- **El diseño es propio** ([world-look.md](world-look.md) §4.2, [world-sprites.md](world-sprites.md) §4.3): se toman los
  rasgos del género y la arquitectura histórica, no los edificios de ningún juego.

### 4.9 Lo que este slice precisa en otras specs

Al aceptarlo, cada una lleva su «Precisión»: [city.md](city.md) (`RN-CITY-003`, `RN-CITY-007`, `RN-CITY-009`,
`RN-CITY-022`), [economy-wood.md](economy-wood.md) (`RN-ECON-004`, `RN-ECON-007`), [combat-siege.md](combat-siege.md) y
[siege-engines.md](siege-engines.md) (desde dónde se golpea), [combat-pillage.md](combat-pillage.md) (`RN-COMBAT-027`, y
con ella `RN-COMBAT-037`), [castle-age.md](castle-age.md) (el alcance), [bots-defense.md](bots-defense.md) (`RN-BOT-030`) y
[bots-assault.md](bots-assault.md) (los puestos y la escolta).

### 4.10 Reglas

| ID | Regla |
|---|---|
| `RN-SCALE-001` | El bloque urbano es un cuadrado de 7 × 7 tiles centrado en el tile del centro, bloqueado entero. |
| `RN-SCALE-002` | El bloque tiene nueve huecos: el centro, de 3 × 3; cuatro esquinas, de 2 × 2; cuatro lados, de 3 × 2. Un edificio ocupa su hueco entero. |
| `RN-SCALE-003` | El `x, y` de un edificio es el ancla de su hueco. Encargar en un tile que no es un ancla libre se rechaza. |
| `RN-SCALE-004` | La distancia a un edificio se mide hasta su hueco; a la muralla, hasta el bloque. |
| `RN-SCALE-005` | El anillo de nacimiento y de depósito está a 4 tiles del centro, en el orden de siempre. |
| `RN-SCALE-006` | Los guardias responden desde tres tiles o menos del borde del bloque, el margen de hoy. **Precisión (2026-12-25, Q8):** y la correa pasa de 8 a 10, lo que separa un puesto a 6 del centro del tile más lejano del anillo. |
| `RN-SCALE-007` | El castillo mide desde su hueco y alcanza a quien ataca a su ciudad desde cualquier lado. **Precisión (2026-12-25, Q9):** con alcance 8, que cubre todo lo que queda a tres tiles o menos del bloque. |
| `RN-SCALE-008` | Fundar pide despejados el bloque y su anillo. |
| `RN-SCALE-009` | Migrar no mueve el centro de ninguna ciudad: cada ancla pasa al doble de distancia del centro, en su dirección. |
| `RN-SCALE-010` | La huella de un hueco sale de una sola tabla, la misma en el servidor y en el cliente. |

## 5. Errores

Ninguno nuevo. `city.build` en un tile que no es un ancla, o en un ancla ocupada, responde como hoy un sitio inválido.

## 6. Eventos y contratos de red

Ningún evento ni mensaje nuevo. La precisión de `x, y` (§4.7) se anota en
[websocket-protocol.md](websocket-protocol.md), en los mensajes de edificios.

## 7. Persistencia

| Pregunta | Respuesta |
|---|---|
| ¿Qué es autoritativo en RAM del game server? | El bloque bloqueado de cada ciudad y el índice de qué edificio hay en cada ancla, como hoy. |
| ¿Qué se persiste inmediatamente? | El edificio con su ancla, como hoy su tile. La migración mueve las anclas una vez. |
| ¿Qué se persiste eventualmente? | Nada nuevo. |
| ¿Qué es reconstruible y no se persiste? | El bloqueo del bloque y las huellas: salen del centro de la ciudad y de la tabla de huecos al arrancar. |

## 8. Invariantes

- **[INV-CITY-027](../invariants/city.md#inv-city-027), nuevo:** dos edificios en pie no comparten ningún tile, y ninguno
  sale del bloque de su ciudad. Hoy lo garantiza el índice único por tile; con huecos lo garantiza que sólo se acepten
  anclas. Registrado el 2026-12-24 y cubierto ese mismo día, con tres mutaciones (ficha).
- **[INV-CITY-008](../invariants/city.md#inv-city-008)** (las zonas urbanas de dos ciudades no se solapan) sigue valiendo
  con la separación de 24: entre dos bloques quedan 17 tiles.
- **[INV-SAFE-006](../invariants/territory.md#inv-safe-006)** (ninguna zona segura pisa una zona urbana) se comprueba contra
  el bloque nuevo, también en las ciudades migradas.

## 9. Tests esperados

| Nivel | Qué |
|---|---|
| Unit (`internal/domain/city`, `building`) | Los límites del bloque, los nueve huecos y sus anclas; la huella de cada ancla; `CanPlace` acepta sólo anclas libres; el anillo y su orden. |
| Simulación | Fundar con el bloque y el anillo despejados, y rechazarlo si no; encargar en cada ancla; golpear cada hueco y la muralla desde el borde; la respuesta de los guardias dentro y fuera del margen; el castillo desde cada hueco contra un atacante en el lado contrario. Los goldens con ticks exactos que cambian con las distancias nuevas (recolección, saqueo, asedio, caravanas, asalto). |
| Integración (PostgreSQL) | La migración, ida y vuelta, sobre ciudades con edificios en esquinas y lados; el índice único sigue protegiendo las anclas. |
| Recuperación | Arrancar con unidades dentro de un bloque ampliado: se apartan y sus rutas se detienen. |
| Contract | La tabla de huecos del servidor y la del cliente dan las mismas huellas. |
| E2E WebSocket | `city.build` en un ancla y en un tile que no lo es. |
| Cliente (Vitest) | La huella, el clic sobre cada hueco, el orden de dibujo y la zona sin árboles; los atlas nuevos en `publicArt.test.ts`. |
| Bots (Vitest) | Los puestos de guardia y la escolta quedan fuera del bloque; los sitios de fundación. |
| Humo | Sus coordenadas de ciudad salen de la misma función. |
| En vivo | La ciudad migrada y una recién fundada, en el navegador. |

### 9.1 Precisiones de la implementación (2026-12-24)

**El servidor.**

- **Los huecos** viven en `internal/domain/city/slots.go` y los rectángulos en `world.Rect`, con su distancia Chebyshev. Ya
  no queda ningún `±1` escrito a mano: la huella sale siempre de la ciudad.
- **Encargar fuera de un ancla libre** responde `INVALID_TARGET`: los tiles viejos a un paso del centro, el resto del
  hueco, el centro (salvo la muralla) y el anillo.
- **La migración es la `000034_city_scale`.** Mueve también las filas `DESTROYED`. Un asalto en curso guarda el tile donde
  se plantó, en el anillo viejo: al arrancar, su unidad se aparta del bloque y el asalto termina. No tiene test.
- **La siembra de desarrollo** (`devseed`) deja 5 tiles despejados alrededor de cada ciudad y zonas a 8 o más: el margen
  relativo de antes.
- **Un arreglo que no estaba pedido:** al buscar el siguiente bosque, un aldeano descarta los tiles que quedaron bajo una
  ciudad. Con el bloque de 7 × 7 caben ahí más tiles que intentos de ruta, y la tarea terminaba con bosque al lado.
- **El radio de respuesta de 6 vale también en campo abierto** (escoltas, golpes entre unidades, reclamaciones): es la
  misma variable.
- **Los tests con distancias exactas** se movieron al anillo nuevo. Donde se pudo, el bosque se desplazó dos tiles y los
  instantes no cambian; el ariete tarda 13 784 ms en llegar, antes 15 892. En `trafico_mixto` una orden pasa del tick 200
  al 230 para que la unidad siga llegando a la zona segura.

**Las ciudades que existían (Q5).**

- **El informe** es `go run ./cmd/scalereport`, desde `services/game-server`: sólo lee, y sale con 2 si alguna ciudad
  tiene problema. Vale antes y después de migrar.
- **El mundo de desarrollo, el 2026-12-24:** 58 ciudades en pie y ninguna con problema. Tres (`dev_nortepolis`,
  `dev_estepolis` y `dev_oestepolis`) tienen un aviso: uno de los ocho tiles de su anillo cae en una zona segura, sembrada
  con el margen viejo; desde ese tile no se ataca. 584 unidades estaban dentro de un bloque ampliado y el arranque las
  apartó. Se migró ese día.

**El paseo al depósito (Q3).**

- En el golden de la madera el viaje **se acorta**, de 22 360 a 19 960 ms: su bosque está al este, el lado del depósito,
  que ahora queda dos tiles más cerca.
- **De media se alarga:** medido con rutas sobre hierba hacia todo el perímetro, un 9 % con el bosque a 6 tiles del
  centro (de 19,5 a 21,3 s), un 5 % a 10 y un 3 % a 16. A 10 tiles, hacia el este son 2,4 s menos por viaje y hacia el
  oeste unos 5,8 s más.

**El cliente, los bots y el humo.**

- **El dibujo por código se amplía a su hueco:** la casa, el taller y el mercado, × 2; el castillo, × 1,45 (a × 2 se salía
  de su 2 × 2); el centro urbano, × 2,25; la muralla, × 7/3, con sus dos mitades en el borde del bloque. Las imágenes van a
  su tamaño.
- **La ciudad entera va en una franja de profundidad** alrededor de su centro. Ordenar cada edificio por su esquina
  delantera fallaba con las unidades: una al lado del bloque quedaba detrás del edificio del este. Dentro de la ciudad sí
  se ordena por la esquina delantera, con media muralla detrás de todo y media delante.
- **El nombre, la cuenta atrás y el contorno del asalto** se colocan según lo alto de lo que esté pintado.
  **Precisión (2026-12-25).** El contorno del asalto se quedó midiendo 3 × 3 tiles; lo corrige
  [SPEC-BUILDING-SPRITES](building-sprites.md) (su §9.1): rodea el bloque de 7 × 7 con medio tile de más.
- **Un edificio cuya ciudad no está a la vista** se pinta en el tile de su ancla: sin el centro no hay hueco.
- **Un clic en lo alto de la torre** va al suelo de detrás, no a la ciudad (`RN-LOOK-005`).
- **Los bots** sacan sus distancias de la tabla: el anillo pasa de 2 a 4, los puestos de guardia de 3 y 4 tiles a 5 y 6, la
  escolta del asalto de 3 a 5 y «junto al blanco» de 3 a 5. El radio de respuesta, 6, lo llevan fijo: no se enteran si
  `EO_COMBAT_GUARD_RADIUS_TILES` se configura distinto, como antes.
- **El humo** lee la tabla exportada; sus puntos junto a la ciudad pasan a 7 tiles al sur y su vuelta a casa a (+5, +5).

**El arte.**

- **Tres atlas** en `apps/web/public/art`: la casa (sustituye a la del piloto de [world-sprites.md](world-sprites.md)) y el
  mercado, con seis estados a huella de 2 × 2, y el centro urbano, a 3 × 3; 1,19 MB entre los tres y unos 2 MB con los
  demás. Se regeneran con `blender -b -P tools/art/render.py -- --e48 --out apps/web/public/art`; sin `--e48`, el script
  volvería a generar la casa del piloto. **Precisión (2026-12-25).** Desde
  [SPEC-BUILDING-SPRITES](building-sprites.md) se generan con `--building`, con paleta de 256 colores (0,37 MB entre los
  tres) y con el centro urbano y el mercado sin el paño de su mástil; la casa del piloto ya no se puede generar.
- **El centro urbano se encogió un 10 %** respecto a la maqueta: sus gradas se salían del 3 × 3. El script mide ahora lo que
  toca el suelo y avisa si se sale de la huella.
- **El mercado** lleva cubierta de tablilla y un pabellón de lona, para no confundirse con la casa.
- **Precisión (2026-12-30).** La casa deja de ser una sola: desde [SPEC-BUILDING-VARIANTS](building-variants.md) un hueco lleva una de
  cuatro, y la de siempre puede ir girada.
- **La enseña del dueño** (`RN-LOOK-004`) se pinta por código sobre lo más alto de cada imagen. El centro urbano y el
  mercado ya traen un mástil ahí: se ven dos banderas. **Precisión (2026-12-25).**
  [SPEC-BUILDING-SPRITES](building-sprites.md) (Q4) deja una sola: los modelos pierden el paño y la enseña va en la punta
  de su mástil. Y da imagen al taller, al castillo y a la muralla, que la Q6 dejaba para el slice siguiente.
- **Lo flojo:** la casa dañada conserva la silueta de la entera; el tejado caído del mercado en ruinas parece una pila de
  maderas; la casa de paja existe como modelo y no como atlas. **Precisión (2026-12-30).** Los dos primeros los rehace
  [SPEC-BUILDING-VARIANTS](building-variants.md).

**Dos decisiones de equilibrio que abrió la implementación** (Q8 y Q9, decididas el 2026-12-25).

- **La correa.** Un guardia sólo responde si el atacante está a `EO_COMBAT_LEASH_TILES` o menos de su puesto. Con 8 y el
  bloque de 7 × 7, un guardia a 6 del centro no respondía a un ataque en el anillo contrario, a 10 de él, y
  `RN-SCALE-006` dejaba de cumplirse por ese lado. Pasa a 10: el radio de respuesta más el del anillo.
- **El castillo y el arquero a caballo.** Con alcance 6 el castillo cubría todo el anillo, pero no al arquero a caballo que
  asedia desde tres tiles por el lado contrario, a 8 de su hueco. [castle-age.md](castle-age.md) §4.3 garantizaba que
  siempre estaba a tiro. Pasa a 8. [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md) §4 dice 6: esta precisión
  lo corrige sin tocarlo.

## 10. Decisiones de producto (2026-12-24)

La persona usuaria vio el 2026-12-24 las cinco maquetas de la Q1 (se regeneran con
`blender -b -P tools/art/render.py -- --samples`) y aceptó las siete recomendaciones del agente. Cada fila deja la
decisión (en negrita) y las alternativas que se descartaron. Son decisiones de producto, no de ingeniería: cambiarlas es
cambiar la spec. Las dos últimas las abrió la implementación y se decidieron el 2026-12-25.

| # | Pregunta | Decisión |
|---|---|---|
| Q1 | ¿Cuánto crecen los edificios? | **El bloque de 7 × 7: el centro urbano de 3 × 3 y los demás edificios de 2 × 2** ([ADR-055](../decisions/ADR-055-city-footprint-and-slots.md)). Descartadas: sólo dibujarlos más grandes (se tapan entre sí); huecos de 2 × 2 con el bloque de 6 × 6 (sin tile central); huecos de 3 × 3 con el bloque de 9 × 9 (se sale del terreno despejado y descoloca guardias, castillo y depósito); colocación libre por aldeanos (otro slice). |
| Q2 | ¿Se puede andar por dentro de la ciudad? | **No: el bloque sigue cerrado, como hoy.** Descartada: calles transitables entre los huecos. |
| Q3 | ¿Se acepta que recolectar sea algo más lento? | **Sí, y se mide.** Si la medida dice que frena demasiado, se ajusta en el equilibrio. Descartada: que el aldeano entregue en el lado más cercano. |
| Q4 | ¿El castillo cubre toda su ciudad? | **Sí: mide desde su hueco y su alcance sube de 5 a 6.** Descartada: dejarlo en 5 y que sólo defienda su mitad. |
| Q5 | ¿Qué pasa con las ciudades que ya existen? | **Se migran en su sitio, con un informe previo.** Las que el informe marque se listan y decide la persona: borrarlas o resembrarlas. Descartada: borrar el mundo de desarrollo y sembrarlo de nuevo. |
| Q6 | ¿Qué edificios estrenan imagen? | **La casa, el centro urbano y el mercado.** El taller, el castillo y la muralla siguen con su dibujo por código, ampliado, hasta el slice siguiente. Descartadas: los seis de una vez; ninguno todavía. |
| Q7 | ¿En cuántas entregas? | **Dos: primero la escala, con el dibujo por código ampliado; después, las imágenes.** Descartada: una sola. |
| Q8 | ¿Los guardias responden a un ataque por el lado contrario de la ciudad? (2026-12-25) | **Sí: la correa sube de 8 a 10.** La defensa queda como antes de agrandar la ciudad. Descartada: dejarla en 8 y que cada guardia sólo defienda su lado. |
| Q9 | ¿El castillo alcanza al arquero a caballo que asedia por el lado contrario? (2026-12-25) | **Sí: el alcance sube de 6 a 8.** Recupera la garantía de [castle-age.md](castle-age.md) §4.3; el castillo sólo dispara a quien ataca a su dueño. Cambia el número de la Q4. Descartada: dejarlo en 6 y aceptar ese hueco. |

## 11. Documentos relacionados

- [city.md](city.md) — la zona urbana, el anillo y la fundación de hoy.
- [world-sprites.md](world-sprites.md) — el catálogo con imágenes, el piloto y su juicio.
- [ADR-048](../decisions/ADR-048-siege-engines-and-wall.md) — la muralla en el tile del centro.
- [frontend.md](../architecture/frontend.md) §7 — la escena y el orden de dibujo.
