# La ciudad a escala

Propuesta para que **los edificios tengan el tamaño del género**: la ciudad ocupa más suelo con las mismas reglas, y sus
primeros edificios se estrenan con imágenes de un juego de modelos nuevo.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-CITY-SCALE` |
| Estado | Draft (2026-12-24). Espera las decisiones de producto de §10; nada se implementa hasta entonces. |
| Milestone | E48 La ciudad a escala (se abre al aceptarla) |
| Canon | §1.3 (el servidor es la única verdad), §10 (geometría rectangular), §12 (persistencia), §13 (protocolo), §19 (niveles de test) |
| Depende de | [city.md](city.md), [economy-wood.md](economy-wood.md), [combat-pillage.md](combat-pillage.md), [combat-siege.md](combat-siege.md), [siege-engines.md](siege-engines.md), [castle-age.md](castle-age.md), [city-fall.md](city-fall.md), [bots-defense.md](bots-defense.md), [bots-assault.md](bots-assault.md), [world-sprites.md](world-sprites.md) |
| Decisiones | Pediría un ADR nuevo en la aceptación: la huella de la ciudad y de sus huecos. [ADR-048](../decisions/ADR-048-siege-engines-and-wall.md) (la muralla, en el tile del centro) y [ADR-054](../decisions/ADR-054-art-asset-pipeline.md) (cómo se hacen las imágenes) siguen valiendo. |
| Reemplaza a | — (si se acepta, precisa la geometría de [city.md](city.md) y las distancias de las specs de las que depende, §4.9) |
| Invariantes | Propone uno nuevo de la familia `INV-CITY` (§8). Precisa [INV-CITY-008](../invariants/city.md#inv-city-008) e [INV-SAFE-006](../invariants/territory.md#inv-safe-006). Reglas nuevas propuestas: `RN-SCALE-001` a `RN-SCALE-010` (§4.10). |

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
- La medida de los fps que [world-sprites.md](world-sprites.md) tiene pendiente.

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

Los números de esta sección son los de la opción recomendada en Q1, el bloque de 7 × 7. Con otra opción cambian los
números, no las reglas.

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
  ese margen, medido desde el borde del bloque nuevo.
- **El castillo** dispara hoy a 5 tiles de su tile, y desde cualquier hueco cubre toda su ciudad. Con el bloque de 7 × 7
  ya no llegaría al lado contrario. Se mide desde su hueco y su alcance sube lo justo para volver a cubrirla (Q4).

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
| `RN-SCALE-006` | Los guardias responden desde tres tiles o menos del borde del bloque, el margen de hoy. |
| `RN-SCALE-007` | El castillo mide desde su hueco y alcanza a quien ataca a su ciudad desde cualquier lado. |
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

- **Uno nuevo, de la familia `INV-CITY`:** dos edificios en pie no comparten ningún tile, y ninguno sale del bloque de su
  ciudad. Hoy lo garantiza el índice único por tile; con huecos lo garantiza que sólo se acepten anclas. Se registra, sin
  cobertura, al aceptar.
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

## 10. Preguntas de producto (pendientes)

Cada una con la recomendación del agente; **nada se acepta ni se implementa hasta que la persona usuaria decida**. Las
maquetas de la Q1 (las cinco opciones a la misma escala, con el juego de modelos nuevo) se enseñaron en el chat el
2026-12-24; se regeneran con `blender -b -P tools/art/render.py -- --samples`.

| # | Pregunta | Recomendación y alternativas |
|---|---|---|
| Q1 | ¿Cuánto crecen los edificios? | **El bloque de 7 × 7: el centro urbano de 3 × 3 y los demás edificios de 2 × 2.** Es el tamaño del género con el menor cambio: conserva el tile central y cabe en el terreno que cada ciudad ya tiene despejado. Alternativas: sólo dibujarlos más grandes (no toca el servidor, pero se tapan entre sí y apenas ganan un 50 %); huecos de 2 × 2 con el bloque de 6 × 6 (sin tile central: todas las distancias quedan desiguales entre lados); huecos de 3 × 3 con el bloque de 9 × 9 (los más grandes, pero el bloque se sale del terreno despejado y descoloca guardias, castillo y depósito); colocación libre por aldeanos (lo más cercano al género y lo más caro: rehace la ciudad, el asedio y los bots; otro slice). |
| Q2 | ¿Se puede andar por dentro de la ciudad? | **No: el bloque sigue cerrado, como hoy.** Abrir calles cambia el saqueo, el asalto y la guarnición, que cuentan con un borde. Alternativa: calles transitables entre los huecos. |
| Q3 | ¿Se acepta que recolectar sea algo más lento? | **Sí, y se mide.** El rodeo al depósito alarga cada viaje unos segundos sobre los 35 de hoy; si la medida dice que frena demasiado, se ajusta en el equilibrio. Alternativa: que el aldeano entregue en el lado más cercano, que es cambiar la regla del depósito. |
| Q4 | ¿El castillo cubre toda su ciudad? | **Sí: mide desde su hueco y su alcance sube de 5 a 6.** Cubre a quien ataque desde cualquier lado, como hoy. Alternativa: dejarlo en 5 y que sólo defienda su mitad. |
| Q5 | ¿Qué pasa con las ciudades que ya existen? | **Se migran en su sitio, con un informe previo.** No hay jugadores todavía, sólo el mundo de desarrollo y los bots. Las que el informe marque (sin anillo transitable o pegadas a una zona segura) se listan y decides tú: borrarlas o resembrarlas. Alternativa: borrar el mundo de desarrollo y sembrarlo de nuevo. |
| Q6 | ¿Qué edificios estrenan imagen? | **La casa, el centro urbano y el mercado.** Son los que más se ven. El taller, el castillo y la muralla siguen con su dibujo por código, ampliado, hasta el slice siguiente. Alternativas: los seis de una vez (el doble de arte antes de ver el primero en el juego); ninguno todavía (primero la escala, con todo por código). |
| Q7 | ¿En cuántas entregas? | **Dos: primero la escala, con el dibujo por código ampliado; después, las imágenes.** Se puede jugar desde la primera y el cambio del servidor se prueba solo. Alternativa: una sola. |

## 11. Documentos relacionados

- [city.md](city.md) — la zona urbana, el anillo y la fundación de hoy.
- [world-sprites.md](world-sprites.md) — el catálogo con imágenes, el piloto y su juicio.
- [ADR-048](../decisions/ADR-048-siege-engines-and-wall.md) — la muralla en el tile del centro.
- [frontend.md](../architecture/frontend.md) §7 — la escena y el orden de dibujo.
