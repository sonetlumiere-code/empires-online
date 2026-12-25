# Las unidades con imágenes

Propuesta para que **las ocho unidades estén a la altura de los edificios nuevos**: una figura humana con más detalle
que la del piloto, sus monturas y sus máquinas, hechas con la misma técnica, y lo poco que el cliente necesita para
pintarlas.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-UNIT-SPRITES` |
| Estado | Draft (2026-12-25). Espera las decisiones de producto de §10; nada se implementa hasta entonces. |
| Milestone | E49 Las unidades con imágenes (se abre al aceptarla) |
| Canon | §1.3 (el servidor es la única verdad), §19 (niveles de test) |
| Depende de | [world-sprites.md](world-sprites.md), [city-scale.md](city-scale.md) (la escala de los edificios), [world-look.md](world-look.md) |
| Decisiones | [ADR-054](../decisions/ADR-054-art-asset-pipeline.md) sigue valiendo: Blender por script, modelos por código, atlas versionados. No pide ADR nuevo. No cambia el servidor, ni el protocolo, ni la base. |
| Reemplaza a | — (si se acepta, precisa [world-sprites.md](world-sprites.md): el tope de peso de su Q6, que era del piloto, y la lista de animaciones de su §4.7) |
| Invariantes | No asigna invariantes. Reglas nuevas propuestas: `RN-LOOK-015` a `RN-LOOK-019` (§4.8), que continúan la familia de [world-look.md](world-look.md). Cita [INV-SEC-001](../invariants/security.md#inv-sec-001) (§8). |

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
a decidir, salvo que las muestras de §10 digan que las figuras hechas por código no dan la talla.

## 2. Scope

**Entra** (en `tools/art` y en `apps/web`; sólo el cliente):

- un juego de piezas para figuras humanas, con su proporción decidida con muestras (§4.1, Q1), una montura y dos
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
- El suelo con imágenes y las transiciones entre terrenos.
- **Mirar al objetivo al golpear** y **los proyectiles** (la flecha del arquero a caballo): el protocolo no dice a quién
  se golpea, y pediría un campo nuevo (Q4).
- Unidades distintas por civilización más allá de las cuatro propias que ya existen; aldeanos de más de un aspecto (Q7).
- La interfaz, el minimapa, la selección múltiple y las demás mecánicas de la auditoría del 2026-12-23.
- La medida de los fps de [SPEC-WORLD-SPRITES](world-sprites.md) §4.10, que sigue pendiente allí. Este slice la repite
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
- **La proporción** es un parámetro del juego de piezas y se decide con muestras (Q1): robusta, de cabeza grande, o
  esbelta, de proporción más real.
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
| `BERSERKER` | Berserker nórdico | Hacha (Q8), pieles sobre los hombros, sin casco ni escudo | Faldón |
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
imagen, pero el castillo, el taller, la muralla y el suelo no (Q6).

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

## 10. Preguntas de producto (pendientes)

La persona usuaria decide; cada fila lleva la recomendación del agente (en negrita) y las alternativas. Las muestras
están renderizadas en `tools/art/out/samples-e49/` (fuera del repo).

| # | Pregunta | Recomendación |
|---|---|---|
| Q1 | ¿Qué figura? | **La C, esbelta (unas 5,6 cabezas y 0,86 tiles de alto), con el torso algo más ancho de perfil.** Sus proporciones casan con unos edificios de detalle realista y las piernas largas hacen más legibles el paso y el golpe; a tamaño de pantalla el casco, el escudo y el arma se siguen distinguiendo. Muestras: `aldeano-variantes`, `infanteria`, `escala` y `familia-B` / `familia-C`. Alternativas: la B, robusta (4 cabezas: la cabeza y el tocado se leen mejor y tiene más masa de color; es más de muñeco); quedarse con el piloto (A). Cambiar de una a otra es un parámetro: no condiciona el resto. |
| Q2 | ¿Qué unidades entran, y en cuántas entregas? | **Las ocho, en tres entregas que se pueden mirar en el navegador:** (1) el aldeano y el guerrero, con lo que cambia en el cliente (el golpe, la herramienta y la carga, los atlas pedidos cuando hacen falta, los topes); (2) el legionario, el berserker y la caravana; (3) el catafracto, el arquero a caballo y el ariete. Las muestras de `monturas` y `maquinas` dicen que el caballo, el ariete y la caravana hechos por código se leen; lo más flojo es el caballo de frente y de espaldas, que es una figura estrecha, y el catafracto, muy gris: de frente enseña poco color del dueño. La figura definitiva ya se ha probado sentada en el caballo (`jinetes`). Alternativas: sólo las de a pie (la caballería y las máquinas seguirían por código, y se vería la mezcla); todo en una entrega (más tiempo sin nada que mirar). |
| Q3 | ¿Qué animaciones lleva cada tipo? | **Las de §4.3.** El aldeano gana el pico y el capazo de piedra; todos los que golpean, su golpe de 8 fotogramas, y todos, su caída y sus restos. Alternativas: andar con 6 fotogramas en vez de 8 (un cuarto menos de peso en lo que más pesa; el paso se ve algo más seco); el aldeano sólo con hacha y tronco, como el piloto (80 fotogramas menos). |
| Q4 | ¿Las unidades miran a quien golpean? | **No en este slice.** El protocolo no dice a quién se golpea: hace falta un campo nuevo, con su contrato, su e2e y su versión, y es mejor hacerlo junto con los proyectiles en un slice de «combate legible». Mientras, miran hacia donde venían, que casi siempre es hacia el enemigo; lo que peor queda es el arquero a caballo, que golpea a tres tiles. Alternativas: añadir ya el campo al protocolo (este slice dejaría de ser sólo del cliente); que el cliente lo adivine mirando al enemigo más cercano (a veces se equivocaría de objetivo). |
| Q5 | ¿Qué peso se admite? | **12 MB como mucho en el repo para todo el arte de imagen, y 4 MB como mucho de descarga con una ciudad propia en pantalla** (§4.6: los atlas de unidades se piden cuando hacen falta). Si no se llega, se anota y decide la persona. Alternativas: mantener los 3 MB (no caben ni tres tipos; habría que bajar a densidad 1 y se vería borroso al acercar); otro formato de imagen con pérdida (la mitad de peso o menos, pero cambia lo que fijó ADR-054 y pide otro ADR). |
| Q6 | ¿Se encienden las imágenes al terminar? | **No: siguen tras `?arte=imagen` hasta que el castillo, el taller y la muralla tengan imagen.** Es lo que hoy desentona, y un jugador no debería encontrarse la mezcla. Alternativa: encenderlas al cerrar este slice (el mundo ya se vería casi entero con volumen, con tres edificios y el suelo por código). |
| Q7 | ¿Un solo aspecto de aldeano? | **Sí, uno por ahora.** Un segundo aspecto (aldeana y aldeano, como es costumbre en el género) dobla el atlas que más pesa, unos 1,3 MB, y pide decidir cómo se reparte sin que el servidor lo diga (por el identificador de la unidad). Queda apuntado para después. Alternativa: dos aspectos ya, repartidos por el identificador. |
| Q8 | Dos detalles de las muestras que cambian lo que hay hoy | **El legionario, con una capa corta del color del dueño y sin la ropa roja de hoy; el berserker, con un hacha grande a dos manos.** De espaldas, sin la capa, el legionario apenas dice de quién es, y su rojo fijo se confunde con el color del enemigo. El hacha grande es la del dibujo por código de hoy y se lee bien en pequeño; la Q7 de [SPEC-CIVILIZATION-UNITS](civilization-units.md) hablaba de «dos hachas», y aceptarla así sería una precisión de aquella. Alternativas: el legionario sin capa (más fiel a la figura histórica; el dueño se sabría por el escudo, la cimera y la peana); el berserker con dos hachas de mano (no hay muestra todavía). |

## 11. Documentos relacionados

- [world-sprites.md](world-sprites.md) — el catálogo con dos fuentes, la máscara, la sombra, las ocho direcciones, el
  cadáver y las reglas `RN-LOOK-007` a `RN-LOOK-014`.
- [city-scale.md](city-scale.md) — la escala de los edificios, con la que se miden las figuras.
- [world-look.md](world-look.md) — el dibujo por código de las ocho unidades y las reglas `RN-LOOK-001` a `RN-LOOK-006`.
- [civilization-units.md](civilization-units.md), [siege-engines.md](siege-engines.md), [caravans.md](caravans.md) — qué
  es cada unidad.
- [ADR-054](../decisions/ADR-054-art-asset-pipeline.md) — cómo se generan y se versionan las imágenes.
