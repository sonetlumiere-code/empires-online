# El bosque y los adornos

Para que **lo que crece y lo que hay sobre el suelo esté a la altura de los edificios**: árboles del tamaño
del género, con la luz de la ciudad y en masa; adornos en el prado; rocas y picos con imagen; y que un árbol tape a la
unidad que tiene detrás.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-FOREST-DECOR` |
| Estado | Implemented (2026-12-30). Propuesta en `Draft` el 2026-12-30; la persona usuaria vio las muestras y aceptó ese día las diez recomendaciones de §10; en `main` desde la fusión `c62c6a2`, con la CI en verde. Los fps de [SPEC-WORLD-SPRITES](world-sprites.md) §4.10 y el repaso en el juego se hicieron el 2026-12-30: el bosque pegado a una ciudad molestaba (Q9) y la persona usuaria decidió despejar los dos tiles del frente (`RN-LOOK-037`, milestones §E52). |
| Milestone | E52 El bosque y los adornos |
| Canon | §1.3 (el servidor es la única verdad), §19 (niveles de test) |
| Depende de | [world-sprites.md](world-sprites.md) (los adornos con imagen, la sombra aparte y el interruptor), [ground.md](ground.md) (el suelo sobre el que van), [unit-sprites.md](unit-sprites.md) (los topes de peso), [economy-forest.md](economy-forest.md) y [economy-stone.md](economy-stone.md) (lo que queda en un tile de bosque y de colina) |
| Decisiones | [ADR-054](../decisions/ADR-054-art-asset-pipeline.md) sigue valiendo. No pide ADR nuevo. No cambia el servidor, ni el protocolo, ni la base. |
| Reemplaza a | — (precisa [world-look.md](world-look.md) §4.3 y [world-sprites.md](world-sprites.md): los adornos de su piloto, la opacidad de la sombra y la exclusión «el orden de los árboles con las unidades; la silueta de una unidad tapada») |
| Invariantes | No asigna invariantes. Reglas nuevas: `RN-LOOK-029` a `RN-LOOK-033` (§4.7), que continúan la familia de [world-look.md](world-look.md). Cita [INV-SEC-001](../invariants/security.md#inv-sec-001) (§8). |

## 1. Objetivo

Con [SPEC-GROUND](ground.md) el suelo es continuo y con [SPEC-BUILDING-SPRITES](building-sprites.md) la ciudad tiene
volumen. Lo que queda por debajo de ese nivel es lo que hay entre una ciudad y otra:

- **Los árboles** son los del piloto de [SPEC-WORLD-SPRITES](world-sprites.md): miden 1,1 tiles, poco más que un
  aldeano (0,86), junto a casas de 2,2. Se hicieron con otra luz que los edificios y sin su oclusión, hay cuatro (dos
  frondosos y dos pinos) y van dos por tile sin formar masa.
- **El prado** no lleva nada encima: ni una mata ni una piedra.
- **Las rocas** de la colina y **los picos** de la montaña siguen dibujados por código, planos, sobre un suelo que ya
  no lo es.
- **Las unidades se pintan siempre delante de los árboles,** aunque estén detrás: un guerrero «dentro» del bosque flota
  sobre las copas.

El análisis del 2026-12-29 que motivó [SPEC-GROUND](ground.md) señaló lo mismo como segunda diferencia con el género:
el bosque como masa de copas altas que se solapan, y pocas piezas menudas, en grupos, sobre un suelo ya rico. Es
técnica del género, con dibujo propio (§4.6).

## 2. Scope

**Entra** (en `tools/art` y en `apps/web`; sólo el cliente):

- los árboles nuevos: su tamaño, sus variantes, su luz y su tocón (§4.1);
- cómo se reparten en un tile de bosque para que formen masa (§4.2);
- los adornos del prado (§4.3);
- las rocas de la colina y el pico de la montaña con imagen (§4.4);
- el orden de los árboles con las unidades, y qué se ve de una unidad tapada (§4.5);
- la opacidad de la capa de sombras (Q6);
- el peso de lo nuevo dentro de los topes (Q8).

**No entra:**

- El servidor, el protocolo, la base y los bots. Un tile de bosque, de colina o de montaña sigue siendo el mismo, con
  lo que le queda; los adornos del prado no son recursos ni estorban el paso.
- El relieve: la montaña sigue plana, con su pico encima.
- Los árboles que se mueven con el viento, las estaciones, el clima, día y noche.
- Animales, cercas, cultivos y cualquier adorno que sugiera una mecánica que no existe.
- Más variantes de casa y el repaso del daño ([SPEC-BUILDING-SPRITES](building-sprites.md) Q7).
- La medida de los fps de [SPEC-WORLD-SPRITES](world-sprites.md) §4.10: se hizo allí el 2026-12-30; este slice añade los
  adornos a lo que hay que medir.

## 3. Actores

| Actor | Papel |
|---|---|
| Jugador | Ve bosques, prados y montes con cuerpo. Lo que puede hacer no cambia: sigue viendo qué tiles son bosque o colina y cuánto les queda, y sigue pudiendo elegir sus unidades. |
| Cliente web | Dibuja lo que el servidor dice; los adornos del prado salen de las coordenadas, no del servidor. |
| Game Server | No cambia. |
| Herramienta de arte | Genera las imágenes en la máquina de desarrollo. No corre en la CI ni en producción. |

## 4. Modelo

### 4.1 Los árboles

Los árboles se rehacen con la escena de los edificios: el mismo sol y la misma oclusión, para que un bosque junto a una
ciudad parezca del mismo mundo.

- **El tamaño** es la Q1: lo alto de un árbol crecido respecto al tile, al aldeano y a la casa.
- **Las variantes** son la Q2: varios frondosos y varias coníferas, de siluetas que se distinguen entre sí. Siguen yendo
  por rodales (`RN-LOOK-002`): un bosque es de una clase, con alguno suelto de la otra.
- **El tocón** de cada clase se queda: un tile talado en parte enseña árboles y tocones según lo que le queda
  ([SPEC-ECON-FOREST](economy-forest.md)), como hoy.
- **Sin color de dueño ni máscara;** con su sombra aparte.

### 4.2 El bosque como masa

Hoy van dos árboles por tile lleno, separados. Con árboles mayores el reparto cambia (Q3): cuántos por tile y cuánto
se solapan, para que un bosque se lea como una masa de copas con el borde irregular, no como una plantación.

- Lo que queda en el tile sigue mandando: menos madera, menos árboles en pie. Con un árbol por tile (Q3) se pierde el
  paso intermedio de hoy (dos árboles, uno, ninguno); lo sustituye un tocón junto al árbol cuando el tile va por
  debajo de la mitad, y sólo tocones cuando se agota.
- El borde del bosque casa con el del suelo ([SPEC-GROUND](ground.md) §4.3): los árboles del borde no se salen de él
  más de lo que su copa pide.
- El bloque de una ciudad sigue sin árboles. **Precisión (2026-12-31).** Y el bosque de los dos tiles de delante
  (`RN-LOOK-037`).

### 4.3 Los adornos del prado

Piezas menudas sobre la hierba: matas, arbustos bajos, piedras, flores (Q4). Ninguna más alta que media unidad.

- **Salen de las coordenadas del mundo** (`RN-LOOK-002`): el mismo sitio lleva siempre lo mismo, en cada cliente.
- **Van en grupos, con claros:** no una por tile.
- **No son nada para el juego:** no se eligen, no tapan un clic (`RN-LOOK-005`), no estorban el paso y no sugieren un
  recurso. No van sobre un camino, ni en el bloque de una ciudad, ni en un tile de bosque, colina, montaña o agua.

### 4.4 La colina y la montaña

Las rocas de un tile de colina y el pico de un tile de montaña pasan a imagen (Q5), con la luz de todo lo demás.

- La colina sigue enseñando lo que le queda: rocas mientras hay piedra, cascotes cuando se agota
  ([SPEC-ECON-STONE](economy-stone.md)).
- La montaña no se pica ni se pisa: su pico es adorno, uno por tile, y varios juntos forman la sierra.

### 4.5 Una unidad detrás de un árbol

Con árboles de más de un tile, pintar las unidades siempre delante deja de valer (Q7). Un árbol tapa a la unidad que
tiene detrás, y lo que se ve de ella es la decisión. Hoy los adornos se pintan además debajo de todo, también de los
edificios: con árboles altos, uno plantado delante de una muralla saldría detrás de ella. Así que el orden es de todo
lo que se levanta del suelo: adornos, unidades y edificios, de atrás adelante.

- **El clic no cambia:** una unidad tapada se sigue eligiendo por su tile (`RN-LOOK-005`).
- **Una unidad no se pierde:** lo que la marca (su silueta, su barra de vida, su peana) tiene que dejar saber que está
  ahí y de quién es (`RN-LOOK-004`).

### 4.6 El original y el peso

- Sigue valiendo §4.3 de [SPEC-WORLD-SPRITES](world-sprites.md): diseño propio, hecho por código, sin modelos ni
  texturas de terceros y sin capturas de ningún juego como referencia. Los árboles salen de especies reales (encina,
  roble, pino, ciprés), no de otro juego. Cada atlas lleva su procedencia (`RN-LOOK-013`).
- **Los topes** son los de la Q5 de [SPEC-UNIT-SPRITES](unit-sprites.md): 12 MB en el repo y 4 MB de descarga con una
  ciudad propia en pantalla. Los adornos se piden al encender, porque siempre están a la vista, así que cuentan
  enteros en el de descarga, donde quedan unos 0,25 MB (Q8). Medido con las muestras y la paleta de 256 colores: el
  atlas de adornos pesa hoy 36 KB y con todo lo propuesto, a la altura de la Q1, unos 118 KB. **Precisión (2026-12-30).** El de descarga pasa a 5 MB
  ([SPEC-BUILDING-VARIANTS](building-variants.md) Q7).

### 4.7 Reglas

| ID | Regla |
|---|---|
| `RN-LOOK-029` | Un árbol crecido es más alto que una unidad y no más que el edificio más alto de una ciudad; todos los adornos llevan la luz de los edificios. |
| `RN-LOOK-030` | Un tile de bosque o de colina enseña lo que le queda: los árboles o las rocas en pie bajan con ello, y agotado no queda ninguno. |
| `RN-LOOK-031` | Los adornos del prado salen de las coordenadas del mundo, no son recursos, no se eligen, no tapan un clic y no van sobre caminos, ciudades ni otros terrenos. |
| `RN-LOOK-032` | Lo que está detrás de un árbol queda detrás: los adornos, las unidades y los edificios se ordenan entre sí por su posición en el mundo. |
| `RN-LOOK-033` | Una unidad tapada por un adorno se sigue sabiendo dónde está y de quién es, y se elige igual. |
| `RN-LOOK-037` | El bosque de los dos tiles de delante de una ciudad no se pinta, para que se vean su muralla y su puerta. Es sólo dibujo: el tile sigue siendo bosque. (2026-12-31, Q9) |

`RN-LOOK-001` a `RN-LOOK-028` siguen valiendo.

## 5. Errores

Ninguno nuevo. Un atlas que no llega deja sus nombres con el dibujo por código (`RN-LOOK-007`).

## 6. Eventos y contratos de red

Ninguno: los mensajes no cambian.

## 7. Persistencia

| Pregunta | Respuesta |
|---|---|
| ¿Qué es autoritativo en RAM del game server? | Nada nuevo. |
| ¿Qué se persiste inmediatamente? | Nada nuevo. |
| ¿Qué se persiste eventualmente? | Nada nuevo. |
| ¿Qué es reconstruible y no se persiste? | Los atlas de adornos, que se regeneran con el script, y dónde cae cada adorno, que sale de las coordenadas. |

## 8. Invariantes

No asigna invariantes: el cliente sólo dibuja ([INV-SEC-001](../invariants/security.md#inv-sec-001)).

## 9. Tests esperados

| Nivel | Qué |
|---|---|
| Unit (Vitest, `apps/web/src/render/art`) | Los nombres que necesita cada adorno para usar imágenes (`RN-LOOK-008`); cuántos árboles y rocas quedan en pie para cada resto, y ninguno agotado (`RN-LOOK-030`); el reparto dentro del tile sale de las coordenadas (`RN-LOOK-002`). |
| Unit (Vitest, `apps/web/src/render/art`) | Los adornos del prado: los mismos para las mismas coordenadas, en grupos, y ninguno en un camino, una ciudad, el agua u otro terreno (`RN-LOOK-031`). |
| Unit (Vitest, `apps/web/src/render`) | El orden de una unidad y de un edificio con los árboles de delante y de detrás, y al cruzar de un chunk a otro (`RN-LOOK-032`); lo que marca a una unidad tapada, y su clic (`RN-LOOK-033`, `RN-LOOK-005`). |
| Unit (Vitest, `apps/web/src/render/art`) | Cada JSON de atlas del repo, como hoy, con la altura de los árboles frente a la unidad y al centro urbano (`RN-LOOK-029`), y los dos topes de peso. |
| En vivo | Un bosque con una unidad dentro, su borde, un tile a medio talar, un prado, una colina y una sierra, a los cinco pasos de zoom. |

### 9.1 Precisiones de la implementación (2026-12-30)

De la primera entrega (los árboles, el orden y la silueta):

- **El atlas** `decor` lleva `img.decor.tree.0` a `.5` (roble, encina, haya, pino piñonero, abeto, ciprés) e
  `img.decor.stump.0` y `.1` (frondosa y conífera), con paleta: 52 KB. Miden de 1,32 tiles (la encina) a 1,95 (el haya
  y el abeto). Las segundas variantes de roble y de haya de la Q2 no se hicieron. Los árboles del piloto quedan en
  `tools/art/pilot/`, sólo para las muestras antiguas.
- **Sin imágenes,** cada especie se pinta con el árbol por código que más se le parece (frondoso o pino), que sigue
  midiendo 1,1 tiles: `RN-LOOK-029` vale para los árboles de imagen.
- **El rodal:** siete tiles de lado, con una especie dominante y uno de cada siete árboles de otra.
- **Lo que queda:** un árbol mientras queda madera; por debajo de la mitad, además un tocón; agotado, dos tocones.
- **El orden** (`RN-LOOK-032`): los adornos de cada chunk van en una fila por diagonal del mundo, entre las entidades,
  con el orden `x + y + 0,25`: detrás de la unidad de su mismo tile y delante de la del anterior. Las sombras de los
  adornos siguen en la capa del suelo.
- **La silueta** (`RN-LOOK-033`): una unidad se da por tapada cuando el centro de su cuerpo cae bajo la copa de un
  árbol en pie que se pinta delante de ella. Con los árboles de imagen eso es, en la práctica, el árbol del tile de
  justo delante; dos tiles más allá la copa sólo le llega a la cabeza y no se marca. Su silueta es su mismo dibujo en un
  solo color (azul claro la propia, rojo claro la ajena, al 62 %), encima de todo. La barra de vida y la peana de una
  unidad tapada quedan tapadas: lo que la marca es la silueta.
- **Lo que no se probó con tests:** el filtro de color de la silueta y el orden real en pantalla; se miraron en el
  navegador (milestones §E52).

De la segunda entrega (el prado, la colina, la montaña y la sombra):

- **El atlas** `decor` gana `img.decor.meadow.0` a `.10` (mata, matas bajas, hierba seca, amapolas, botón de oro,
  margaritas, lavanda, lentisco, jara, piedra y guijarros; el más alto, 0,39 tiles), `img.decor.rock.0` y `.1` (medio
  tile), `img.decor.rubble.0` y `.1` y `img.decor.peak.0` y `.1` (1,6 y 1,47 tiles): 99 KB en total. Los árboles no
  cambian de modelo, pero al compartir la paleta con lo nuevo cambian algunos de sus píxeles, sin que se note.
- **El prado:** los corros miden unos cinco tiles y ocupan en torno a una cuarta parte del prado; dentro, seis de cada
  diez tiles llevan una pieza o dos, y fuera, casi ninguno. Cada corro es de una clase: flores entre matas, matorral o
  pedregal. Sin su imagen un adorno del prado no se pinta: no tiene dibujo por código.
- **La colina:** una roca por tile, y dos en uno de cada cuatro: dos en todos hacían de la colina un pedregal que
  tapaba su suelo. Por debajo de lo que queda, cascotes, como antes.
- **La montaña:** un peñasco por tile, de los dos al azar. Son más anchos que su tile para fundirse en sierra, así que
  el de un tile tapa parte de la unidad del tile vecino de detrás: cuenta como un árbol para la silueta. Con dos
  variantes, una sierra grande repite.
- **La sombra** al 45 % vale para la capa de sombras de las imágenes; las sombras pintadas por código siguen al 34 %.
- **Visto en el navegador (2026-12-30):** la colina y la montaña con sus imágenes, junto a (417, 495) del mundo de
  desarrollo (milestones §E52).

**Precisión (2026-12-30), el coste de la silueta.** Las dos capas de siluetas llevaban su filtro sobre toda la vista, y Pixi
lo pasa entero aunque la capa esté vacía: dos pantallas por fotograma sin nadie tapado, unos 2 ms de los 5 a 7 que
costaba la escena a 2880 × 1400 en la Mac de desarrollo, con imágenes y sin ellas. Ahora cada capa se filtra sólo en la
caja de las siluetas que se ven (`ghostArea`) y no se pinta si no hay ninguna. Lo que se ve no cambia (`RN-LOOK-033`).

**Precisión (2026-12-31), el frente de una ciudad** (Q9, `RN-LOOK-037`). En una ciudad dentro del bosque, los árboles
tapaban entera la muralla del frente y su puerta. La persona usuaria vio muestras con ninguno, uno, dos y tres tiles
despejados y eligió dos: con uno seguía tapada y con tres no se ganaba nada. Vale para toda ciudad, propia o ajena, con
muralla o sin ella, y con el dibujo por código:

- **Qué se despeja:** los árboles y los tocones de los dos tiles que siguen al bloque por sus dos lados del frente, con
  la esquina entre ellos (`frontTiles`). Las flores, las rocas y los peñascos se quedan, y el fondo no cambia.
- **Qué no cambia:** para el servidor el tile sigue siendo bosque, con su madera y su coste de paso, y se tala igual; el
  suelo sigue siendo el del bosque. Un aldeano que tale ahí trabaja sin árbol a la vista. Una unidad en esa franja
  deja de llevar silueta si no la tapa un árbol de más adelante.
- La numeración salta a `RN-LOOK-037` porque `RN-LOOK-034` a `RN-LOOK-036` son de
  [SPEC-BUILDING-VARIANTS](building-variants.md).

## 10. Decisiones de producto (2026-12-30)

La persona usuaria vio las muestras (`tools/art/out/samples-e52/`, fuera del repo; las genera
`tools/art/sample_decor.py`) y aceptó el 2026-12-30 las diez recomendaciones del agente. Cada fila deja la decisión (en
negrita) y las alternativas que se descartaron. Son decisiones de producto, no de ingeniería: cambiarlas es cambiar la
spec.

| # | Pregunta | Decisión |
|---|---|---|
| Q1 | ¿Cuánto mide un árbol? | **La B: 1,7 tiles de media** (de 1,3 la encina a 2 el haya y el abeto): por encima de la unidad (0,86) y por debajo de la casa (2,2). Descartadas: la A, 1,1 como hoy; la C, 2,3 (supera a la casa, tapa más y pesa más). |
| Q2 | ¿Qué árboles? | **Seis: roble, encina y haya; pino piñonero, abeto y ciprés; con un tocón de frondosa y otro de conífera.** Cada rodal tiene una especie dominante y alguno suelto de las demás. Una segunda variante de roble y de haya entra si cabe en el peso. Descartada: cuatro, como hoy. |
| Q3 | ¿Cuántos árboles por tile? | **Uno por tile, alto, solapado con los vecinos.** Un tile por debajo de la mitad de su madera lleva además un tocón, y agotado, sólo tocones (§4.2). Descartadas: dos por tile, altos; dos por tile y bajos, como hoy. |
| Q4 | ¿Lleva adornos el prado? | **Sí, escasos y en corros con claros:** matas, lentisco, jara, lavanda, flores y piedras. Descartadas: ninguno, como hoy; densos. |
| Q5 | ¿Pasan a imagen las rocas y los picos? | **Sí, con menos piezas y mayores: una o dos rocas grandes por tile de colina y un peñasco por tile de montaña.** Los peñascos de la muestra son un boceto y se rehacen en la implementación. Descartadas: con imagen al tamaño de hoy; dejarlos por código. |
| Q6 | ¿Cuánto oscurece la sombra? | **El 45 %** (antes, el 34 %), para todas las sombras de imagen. Descartadas: dejarla en el 34 %; el 55 %. |
| Q7 | ¿Qué se ve de una unidad detrás de un árbol? | **Queda tapada, con su silueta a la vista en el color de su dueño.** Obliga a ordenar adornos, unidades y edificios entre sí (§4.5). Descartadas: tapada sin más; siempre delante, como hoy. |
| Q8 | ¿Qué se hace con el peso? | **Nada: cabe, y los topes no se tocan.** El siguiente slice de arte tendrá que plantear el tope de descarga. Descartada: subirlo ya. **Precisión (2026-12-30).** Lo hizo [SPEC-BUILDING-VARIANTS](building-variants.md) (su Q7): 5 MB. |
| Q9 | ¿Se despeja el bosque que tapa una ciudad? | **No en este slice:** se mira en el juego y, si molesta, se decide con muestras. Los tiles siguen siendo bosque para el servidor. Descartada: decidirlo ahora. |
| Q10 | ¿En cuántas entregas? | **Dos:** primero los árboles nuevos con el orden de adornos, unidades y edificios y la silueta; después el prado, la colina y la montaña, y la sombra. Descartada: una sola. |

## 11. Documentos relacionados

- [world-sprites.md](world-sprites.md) — los adornos con imagen de su piloto, la sombra aparte, el original (§4.3).
- [ground.md](ground.md) — el suelo continuo sobre el que van, y el borde del bosque.
- [unit-sprites.md](unit-sprites.md) — los topes de peso.
- [economy-forest.md](economy-forest.md) y [economy-stone.md](economy-stone.md) — lo que queda en un tile.
- [ADR-054](../decisions/ADR-054-art-asset-pipeline.md).
