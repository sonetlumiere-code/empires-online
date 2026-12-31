# Las unidades con imágenes

Propuesta para que **las ocho unidades estén a la altura de los edificios nuevos**: una figura humana con más detalle
que la del piloto, sus monturas y sus máquinas, hechas con la misma técnica, y lo poco que el cliente necesita para
pintarlas.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-UNIT-SPRITES` |
| Estado | Implemented (2026-12-29). Propuesta en `Draft` el 2026-12-25; la persona usuaria vio las muestras y aceptó las ocho recomendaciones de §10 ese día; en `main` desde la fusión `0edb183`, con la CI en verde. Los fps de [SPEC-WORLD-SPRITES](world-sprites.md) §4.10 se midieron el 2026-12-30; las imágenes se ven sin pedirlas desde ese día, por decisión de la persona usuaria. Falta lo anotado como sin comprobar en el navegador (milestones §E49). |
| Milestone | E49 Las unidades con imágenes |
| Canon | §1.3 (el servidor es la única verdad), §19 (niveles de test) |
| Depende de | [world-sprites.md](world-sprites.md), [city-scale.md](city-scale.md) (la escala de los edificios), [world-look.md](world-look.md) |
| Decisiones | [ADR-054](../decisions/ADR-054-art-asset-pipeline.md) sigue valiendo: Blender por script, modelos por código, atlas versionados. No pide ADR nuevo. No cambia el servidor, ni el protocolo, ni la base. |
| Reemplaza a | — (precisa [world-sprites.md](world-sprites.md): el tope de peso de su Q6, que era del piloto, y la lista de animaciones de su §4.7; y la Q7 de [civilization-units.md](civilization-units.md): el hacha del berserker) |
| Invariantes | No asigna invariantes. Reglas nuevas: `RN-LOOK-015` a `RN-LOOK-019` (§4.8), que continúan la familia de [world-look.md](world-look.md). Cita [INV-SEC-001](../invariants/security.md#inv-sec-001) (§8). |

## 1. Objetivo

[SPEC-WORLD-SPRITES](world-sprites.md) dejó «las otras siete unidades» para otro slice, pendiente del juicio de su piloto.
Ese juicio llegó en dos partes:

- El 2026-12-24 la persona usuaria juzgó los edificios y abrió [SPEC-CITY-SCALE](city-scale.md): la casa, el mercado y
  el centro urbano tienen hoy el tamaño del género y un juego de modelos con mucho más detalle.
- El 2026-12-25, con esos edificios en pantalla, pidió «un aldeano y unas unidades a la altura de los edificios». El
  aldeano del piloto es liso a su lado (sin cara ni manos, ropa de una pieza) y las otras siete unidades siguen
  dibujadas por código, con cuatro direcciones y sin volumen.

Este slice rehace el aldeano y pasa a imagen las otras siete unidades. La manera de producirlas es la de
[ADR-054](../decisions/ADR-054-art-asset-pipeline.md) (Q1 y Q2 de [SPEC-WORLD-SPRITES](world-sprites.md)): no se vuelve
a decidir: las muestras de §10 dicen que las figuras, el caballo y las máquinas hechos por código dan la talla.

## 2. Scope

**Entra** (en `tools/art` y en `apps/web`; sólo el cliente):

- un juego de piezas para figuras humanas, con la proporción que se eligió con muestras (§4.1, Q1), una montura y dos
  máquinas;
- los ocho tipos de unidad con imágenes: ocho direcciones, color del jugador por máscara, sombra y cadáver (§4.2);
- las animaciones que faltaban en las imágenes: golpear, y lo que el aldeano hace y lleva según el recurso (§4.3);
- las unidades que no caben en su casilla: el caballo y el ariete (§4.4);
- los restos de cada tipo al morir (§4.5);
- el peso: un tope nuevo y los atlas de unidades pedidos cuando hacen falta (§4.6).

**No entra:**

- El servidor, el protocolo, la base y los bots; reglas, costes, tiempos o estadísticas de ninguna unidad.
- **El resto del arte de edificios** (el castillo, el taller y la muralla siguen por código) y las dos banderas que hoy
  se ven sobre el centro urbano y el mercado: son de los edificios y van en su slice.
- El suelo con imágenes y las transiciones entre terrenos. **Precisión (2026-12-29).** Los hace [SPEC-GROUND](ground.md).
- **Mirar al objetivo al golpear** y **los proyectiles** (la flecha del arquero a caballo): el protocolo no dice a quién
  se golpea, y pediría un campo nuevo (Q4).
- Unidades distintas por civilización más allá de las cuatro propias que ya existen; aldeanos de más de un aspecto (Q7).
- La interfaz, el minimapa, la selección múltiple y las demás mecánicas de la auditoría del 2026-12-23.
- La medida de los fps de [SPEC-WORLD-SPRITES](world-sprites.md) §4.10, que se hizo allí el 2026-12-30. Este slice la repite
  con sus unidades al terminar (§9).

## 3. Actores

| Actor | Papel |
|---|---|
| Jugador | Ve sus unidades y las ajenas con volumen. Lo que puede hacer en el juego no cambia. |
| Cliente web | Dibuja lo que el servidor dice, con imágenes donde las hay; no decide nada. |
| Game Server | No cambia: manda las mismas vistas. |
| Herramienta de arte | Genera las imágenes en la máquina de desarrollo. No corre en la CI ni en producción. |

## 4. Modelo

### 4.1 La figura

Todas las personas del juego salen de un mismo juego de piezas (`tools/art/models/figure.py`), como los edificios salen
del suyo:

- **Un cuerpo con forma:** cara que se lee en pequeño, manos, pies, hombros; un esqueleto de articulaciones y una pose por
  fotograma, como el del piloto.
- **La ropa por capas** (túnica con faldón, cinturón, capa, calzas) y **los tocados** (sombrero, capucha, cascos).
- **El equipo:** hacha, pico, espada, lanza, dos escudos, arco y aljaba, hacha de guerra.
- **La proporción** es un parámetro del juego de piezas. Se eligió con muestras la esbelta (Q1): unas 5,6 cabezas y
  0,86 tiles de alto, con el torso algo más ancho de perfil que en la muestra.
- **Una sola luz** para figuras, monturas y máquinas: la de los edificios de [SPEC-CITY-SCALE](city-scale.md), no la
  del piloto.
- **La zona del color del jugador** es grande en todas: la túnica o la sobreveste, el escudo, el penacho, la manta de la
  montura. La peana se queda (`RN-LOOK-004`).

Sigue valiendo §4.3 de [SPEC-WORLD-SPRITES](world-sprites.md): diseño propio, con la historia como referencia; ningún
fichero, captura ni recorte de ningún juego; ningún modelo ni textura de terceros.

### 4.2 Los ocho tipos

Cada tipo conserva los rasgos por los que hoy se le reconoce en el dibujo por código
([SPEC-CIVILIZATION-UNITS](civilization-units.md) Q7):

| Tipo | Qué es | Lo que lo distingue | Color del jugador |
|---|---|---|---|
| `VILLAGER` | Aldeano | Ropa de trabajo, sin armas; la herramienta y la carga de §4.3 | Túnica |
| `WARRIOR` | Guerrero, de todas las civilizaciones | Lanza y escudo redondo, casco cónico, cota de malla | Túnica y escudo |
| `LEGIONARY` | Legionario romano | Escudo rectangular curvo, casco con cimera, armadura de placas, espada corta | Escudo, cimera y una capa corta (Q8) |
| `BERSERKER` | Berserker nórdico | Hacha grande a dos manos (Q8), pieles sobre los hombros, sin casco ni escudo | Faldón |
| `CATAPHRACT` | Catafracto bizantino | Jinete y caballo acorazados, lanza larga | Manta y penacho |
| `HORSE_ARCHER` | Arquero a caballo persa | Caballo ligero, arco y aljaba, sin armadura | Túnica y manta |
| `RAM` | Ariete | Bastidor con ruedas y cubierta de pieles a dos aguas, el tronco con cabeza de hierro | Los paños de la cubierta y un banderín |
| `CARAVAN` | Caravana | Lo que es hoy: una mula y, detrás, un carro con toldo | Las franjas del toldo y la manta de la mula |

### 4.3 Animaciones

Fotogramas por dirección generada (cinco; las otras tres, en espejo):

| Tipo | Reposo | Andar | Con carga | Trabajar | Golpear | Morir |
|---|---|---|---|---|---|---|
| Aldeano | 1 | 8 | 8 con madera y 8 con piedra | 8 con hacha y 8 con pico | — | 6 |
| Guerrero, legionario, berserker | 1 | 8 | — | — | 8 | 6 |
| Catafracto, arquero a caballo | 1 | 8 | — | — | 8 | 6 |
| Ariete | 1 | 4 | — | — | 6 | 4 |
| Caravana | 1 | 8 | — | — | — | 6 |

- **Golpear** es nuevo en las imágenes: se pinta con `ATTACKING`, y el golpe cae al ritmo del ataque del servidor (un
  ciclo cada 1 500 ms, como en el dibujo por código), no en bucle continuo. El arquero a caballo tensa y suelta; el
  ariete adelanta el tronco.
- **El aldeano enseña lo que hace:** hacha en el bosque y pico en la colina; un tronco al hombro si lleva madera y un
  capazo si lleva piedra (`carryingResource`, que el cliente ya recibe).
- **La dirección** al golpear o trabajar sigue siendo la última del movimiento (`RN-LOOK-010`; Q4).
- Los plazos y `prefers-reduced-motion` no cambian: el fotograma sale del reloj del servidor (`RN-LOOK-003`), y lo que
  informa se queda con un fotograma fijo (`RN-LOOK-006`).

### 4.4 Lo que no cabe en una casilla

Una unidad ocupa una casilla en el servidor, y eso no cambia. A la escala de las personas (la cruz del caballo, hacia
el 87 % de la altura de un hombre), el caballo mide de 1,1 a 1,2 tiles de largo, el ariete algo más de uno con el tronco
adelantado y la caravana, con la mula y el carro, cerca de 1,6:

- **El ancla es el centro de la casilla,** bajo el centro del cuerpo. La imagen se sale del rombo por delante y por
  detrás, como ya se salen la copa de un árbol o el tejado de una casa.
- **El orden de dibujo** sigue saliendo de la casilla. Dos caravanas o dos arietes en fila, en casillas seguidas, se
  pisan un poco; se acepta.
- **El clic** sigue eligiendo por casilla: no se amplía a la silueta.
- **La peana y el anillo de selección** crecen con el tipo, para rodear al caballo o al ariete y no sólo sus patas.
- La barra de vida y el estandarte se colocan según lo alto de la imagen, como el nombre sobre los edificios.

### 4.5 Los restos

Lo de §4.7 de [SPEC-WORLD-SPRITES](world-sprites.md), para todos: la caída en unos 600 ms y un resto que se desvanece
en 10 s, que no es una entidad (`RN-LOOK-011`).

- **A pie:** el cuerpo tendido, con su arma al lado.
- **A caballo:** caen el caballo y el jinete.
- **El ariete:** se desarma; quedan el bastidor roto y el tronco.
- **La caravana:** la bestia tendida y los fardos. Capturada no muere: cambia de dueño y de color
  ([SPEC-CARAVANS](caravans.md)), sin caída.

### 4.6 El peso y la carga

El piloto pesa 842 KB sólo en el aldeano (155 fotogramas). Ocho tipos con las animaciones de §4.3 son unos 960
fotogramas, y los de a caballo y las máquinas ocupan cerca del doble: la estimación es de **7 a 9 MB** de unidades, sobre
los 1,2 MB de edificios que ya hay. Generar un fotograma con sus tres pases tarda entre 0,7 y 1,4 s en esta Mac: todas
las unidades, alrededor de media hora. El tope de 3 MB de la Q6 de [SPEC-WORLD-SPRITES](world-sprites.md) era del piloto y no llega.

- **Un atlas por tipo de unidad,** como hoy, de 2048 × 2048 como mucho; si un tipo no cabe, dos.
- **Los atlas de unidades se piden cuando hacen falta:** el de un tipo, la primera vez que una unidad de ese tipo entra
  en la vista. Hasta que llega, esa unidad se pinta por código (`RN-LOOK-007`, que ya lo prevé). Quien juega con una
  civilización descarga al entrar su aldeano, su guerrero y su unidad propia, no las de las otras tres.
- **Dos topes** (Q5): lo que pesa todo en el repo y lo que se descarga con una ciudad propia en pantalla.

### 4.7 El encendido

Las imágenes siguen apagadas mientras nadie las encienda (`RN-LOOK-014`). Con este slice todas las unidades tienen
imagen, pero el castillo, el taller, la muralla y el suelo no: el interruptor se queda hasta que los tres edificios
la tengan (Q6). **Precisión (2026-12-25).** [SPEC-BUILDING-SPRITES](building-sprites.md) se la da, y su Q5 añade una
condición antes de encender: medir los fps. **Precisión (2026-12-30).** Medidos, y encendidas para todos.

### 4.8 Reglas

| ID | Regla |
|---|---|
| `RN-LOOK-015` | Las ocho unidades tienen imagen, y cada una conserva el rasgo que la distingue de las demás sin mirar el color (§4.2). |
| `RN-LOOK-016` | El golpe de una unidad con imágenes se pinta sólo con `ATTACKING` y al ritmo del ataque del servidor. |
| `RN-LOOK-017` | La herramienta y la carga del aldeano salen de lo que el servidor manda (el terreno en que trabaja y `carryingResource`); si no lo dice, el hacha y el tronco. |
| `RN-LOOK-018` | Una imagen mayor que su casilla no cambia ni la casilla, ni el orden de dibujo, ni el clic. |
| `RN-LOOK-019` | El atlas de un tipo de unidad se pide la primera vez que hace falta; mientras no llega, ese tipo se pinta por código. |

`RN-LOOK-001` a `RN-LOOK-014` siguen valiendo.

## 5. Errores

Ninguno nuevo en el protocolo. Un atlas que no llega no es un error para el jugador (`RN-LOOK-007`).

## 6. Eventos y contratos de red

Ninguno: los mensajes no cambian. El golpe sale de `ATTACKING`; la herramienta y la carga, de `WORKING`, del terreno y
de `carryingResource`; los restos, del motivo del `entity.despawn`.

## 7. Persistencia

| Pregunta | Respuesta |
|---|---|
| ¿Qué es autoritativo en RAM del game server? | Nada nuevo. |
| ¿Qué se persiste inmediatamente? | Nada nuevo. |
| ¿Qué se persiste eventualmente? | Nada nuevo. |
| ¿Qué es reconstruible y no se persiste? | Los atlas de imagen son ficheros estáticos que se regeneran con el script. Qué atlas tiene ya una pestaña y los restos viven sólo en ella. |

## 8. Invariantes

No asigna invariantes: el cliente sólo dibuja ([INV-SEC-001](../invariants/security.md#inv-sec-001)).

## 9. Tests esperados

| Nivel | Qué |
|---|---|
| Unit (Vitest, `apps/web/src/render/art`) | Los nombres que necesita cada uno de los ocho tipos para estar completo (`RN-LOOK-008`, `RN-LOOK-015`); la animación de golpe y su fotograma con un reloj falso, dentro y fuera del ciclo del ataque (`RN-LOOK-016`); la herramienta y la carga del aldeano por recurso, y el respaldo cuando el servidor no lo dice (`RN-LOOK-017`). |
| Unit (Vitest, `apps/web/src/render/art`) | La petición de un atlas la primera vez que su tipo hace falta, una sola vez, y el dibujo por código mientras no llega o si falla (`RN-LOOK-019`, `RN-LOOK-007`). |
| Unit (Vitest, `apps/web/src/render/art`) | Cada JSON de atlas del repo, como hoy (recortes, anclas, nombres, procedencia), y los dos topes de peso de la Q5. |
| Unit (Vitest, `apps/web/src/render`) | El clic y el orden de dibujo de una unidad cuya imagen se sale de su casilla (`RN-LOOK-018`); el tamaño de la peana y del anillo por tipo. |
| En vivo | Cada tipo en el navegador, encendido y apagado: andar en las ocho direcciones, golpear, morir y sus restos; un aldeano en el bosque y en la colina; una pelea con las dos caballerías; la medida de los fps con una pelea de 200 unidades a la vista. La generación no corre en la CI: se repasa con las hojas de contactos. |

### 9.1 Precisiones de la implementación (2026-12-25)

**Los atlas.**

- **Los nombres** son `img.unit.<TIPO>.<dirección>.<animación>.<n>`, con las animaciones `idle`, `walk`, `carry` (madera),
  `carry_stone`, `work` (hacha), `work_pick`, `attack` y `die`. Lo que cada tipo necesita vive en dos tablas que deben
  decir lo mismo: `IMAGE_UNIT_FRAMES` en el cliente (`imageNames.ts`) y `UNIT_FRAMES` en la herramienta
  (`tools/art/render.py`), que rechaza un atlas con nombres de más o de menos.
- **La fila de un atlas de unidad** en `index.json` lleva `unitType`. Un tipo que no quepa en 2048 × 2048 se reparte en
  varios atlas (`<id>`, `<id>-2`…), partido por direcciones; hoy todos caben en uno.
- **Con paleta de 256 colores.** Los atlas de unidades pesaban el doble de lo estimado en §4.6 (el aldeano, 2,05 MB; el
  guerrero, 1,29 MB) y no cabían en los 4 MB de la Q5. Se escriben como PNG de paleta, con una paleta propia por atlas
  que sale de un corte por la mediana y unas vueltas de k-medias, deterministas: el aldeano baja a 0,65 MB y el guerrero
  a 0,41 MB, con un error medio de menos de dos niveles por canal que no se distingue compuesto sobre la hierba. Sigue
  siendo PNG y el cliente no cambia; [ADR-054](../decisions/ADR-054-art-asset-pipeline.md) no fijaba la profundidad de
  color. Los edificios y los adornos siguen en color completo. **Precisión (2026-12-25).** Los edificios pasan también a
  la paleta con [SPEC-BUILDING-SPRITES](building-sprites.md) (su Q6); sólo los árboles siguen en color completo.
- **La caravana no tiene caída** (§4.3 y §4.5 le daban seis fotogramas y unos restos): el servidor nunca manda `DEAD`
  para una caravana, que llega, se captura o se pierde, siempre con `REMOVED`
  ([SPEC-CARAVANS](caravans.md), `RN-CARAVAN-006`). Sus restos no se verían nunca y no se generan.
- **La sombra de las direcciones en espejo** se genera con el modelo reflejado, no sólo girado: girado, la lanza y su
  sombra caían en lados distintos.
- **Generar** un fotograma con sus tres pases y la segunda sombra tarda unos 2 s, no los 0,7 a 1,4 s de las muestras: el
  aldeano, siete minutos y medio.

**El cliente.**

- **La herramienta** (`RN-LOOK-017`) sale del terreno del tile en que trabaja la unidad (colina, pico; bosque u otro,
  hacha), no de `carryingResource`: el servidor no lo manda mientras trabaja y el cliente conserva el del viaje anterior.
  La carga sí sale de `carryingResource`.
- **El ciclo del golpe** (`RN-LOOK-016`) es el intervalo de ataque de cada tipo en el servidor: 3 000 ms el ariete
  (`SiegeIntervalMs`) y 1 500 ms los demás (`AttackIntervalMs`), que es el mismo contra unidades, contra edificios y
  saqueando. §4.3 hablaba de 1 500 ms para todos. Cada fotograma del golpe dura 85 ms y el resto del ciclo se queda en la
  guardia. El dibujo por código sigue con 1 500 ms para todos.
- **Andar** es un ciclo por tile de coste 1 a la velocidad base del tipo; el terreno, las diagonales y los rasgos de
  civilización no lo cambian.
- **La barra de vida y el estandarte** van según lo alto del reposo del tipo, no del fotograma puesto, para que no salten
  con cada golpe, y sin pasar de lo alto del cuerpo: la lanza, el arco y el mástil del ariete no cuentan.
- **El botín** de una unidad sin animación de carga se pinta con el fardo por código, encima de su imagen.
- **Los atlas de un tipo** se entregan juntos: si falla uno no se usa ninguno, se avisa una vez y no se reintenta hasta
  recargar la página.
- **La peana y el anillo** de cada tipo están en una tabla (`unitPlace.ts`). El clic elige por casilla: en una figura más
  alta que su casilla hay que pulsar a sus pies, como ya pasaba con el aldeano del piloto.

## 10. Decisiones de producto (2026-12-25)

La persona usuaria vio las muestras (`tools/art/out/samples-e49/`, fuera del repo) y aceptó el 2026-12-25 las ocho
recomendaciones del agente. Cada fila deja la decisión (en negrita) y las alternativas que se descartaron. Son
decisiones de producto, no de ingeniería: cambiarlas es cambiar la spec.

| # | Pregunta | Decisión |
|---|---|---|
| Q1 | ¿Qué figura? | **La C, esbelta (unas 5,6 cabezas y 0,86 tiles de alto), con el torso algo más ancho de perfil.** Descartadas: la B, robusta (4 cabezas: la cabeza y el tocado se leen mejor; es más de muñeco); quedarse con el piloto (A). |
| Q2 | ¿Qué unidades entran, y en cuántas entregas? | **Las ocho, en tres entregas que se pueden mirar en el navegador:** (1) el aldeano y el guerrero, con lo que cambia en el cliente; (2) el legionario, el berserker y la caravana; (3) el catafracto, el arquero a caballo y el ariete. Descartadas: sólo las de a pie; todo en una entrega. |
| Q3 | ¿Qué animaciones lleva cada tipo? | **Las de §4.3.** Descartadas: andar con 6 fotogramas en vez de 8; el aldeano sólo con hacha y tronco, como el piloto. |
| Q4 | ¿Las unidades miran a quien golpean? | **No en este slice:** miran hacia donde venían. Pide un campo nuevo en el protocolo y va mejor junto con los proyectiles, en otro slice. Descartadas: añadir ya el campo; que el cliente lo adivine mirando al enemigo más cercano. |
| Q5 | ¿Qué peso se admite? | **12 MB como mucho en el repo para todo el arte de imagen, y 4 MB como mucho de descarga con una ciudad propia en pantalla** (§4.6). Si no se llega, se anota y decide la persona. Descartadas: mantener los 3 MB del piloto; otro formato de imagen con pérdida (pediría otro ADR). **Precisión (2026-12-29).** [SPEC-GROUND](ground.md) (Q5) y [ADR-056](../decisions/ADR-056-ground-layers-and-textures.md) admiten WebP con pérdida sólo para las texturas del suelo, que no llevan transparencia; los atlas siguen en PNG y los topes no cambian. **Precisión (2026-12-30).** [SPEC-BUILDING-VARIANTS](building-variants.md) (su Q7) sube el de descarga a 5 MB; el del repo sigue en 12. |
| Q6 | ¿Se encienden las imágenes al terminar? | **No: siguen tras `?arte=imagen` hasta que el castillo, el taller y la muralla tengan imagen.** Descartada: encenderlas al cerrar este slice. |
| Q7 | ¿Un solo aspecto de aldeano? | **Sí, uno por ahora.** Un segundo aspecto queda apuntado para después. Descartada: dos aspectos ya, repartidos por el identificador. |
| Q8 | Dos detalles de las muestras que cambian lo que hay hoy | **El legionario, con una capa corta del color del dueño y sin la ropa roja de hoy; el berserker, con un hacha grande a dos manos.** Precisa la Q7 de [SPEC-CIVILIZATION-UNITS](civilization-units.md), que hablaba de «dos hachas». Descartadas: el legionario sin capa; el berserker con dos hachas de mano. |

## 11. Documentos relacionados

- [world-sprites.md](world-sprites.md) — el catálogo con dos fuentes, la máscara, la sombra, las ocho direcciones, el
  cadáver y las reglas `RN-LOOK-007` a `RN-LOOK-014`.
- [city-scale.md](city-scale.md) — la escala de los edificios, con la que se miden las figuras.
- [world-look.md](world-look.md) — el dibujo por código de las ocho unidades y las reglas `RN-LOOK-001` a `RN-LOOK-006`.
- [civilization-units.md](civilization-units.md), [siege-engines.md](siege-engines.md), [caravans.md](caravans.md) — qué
  es cada unidad.
- [ADR-054](../decisions/ADR-054-art-asset-pipeline.md) — cómo se generan y se versionan las imágenes.
