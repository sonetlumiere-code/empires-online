# Los edificios que faltan, con imágenes

Propuesta para que **la ciudad entera se vea con volumen**: el castillo, el taller y la muralla pasan a imagen con el
juego de modelos de la casa, el mercado y el centro urbano, y cada edificio lleva una sola enseña.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-BUILDING-SPRITES` |
| Estado | Implemented (2026-12-29). Propuesta en `Draft` el 2026-12-25; la persona usuaria vio las muestras y aceptó las ocho recomendaciones de §10 ese día; en `main` desde la fusión `694c428`, con la CI en verde. Los fps de [SPEC-WORLD-SPRITES](world-sprites.md) §4.10 se midieron el 2026-12-30; las imágenes se ven sin pedirlas desde ese día, por decisión de la persona usuaria. Falta lo anotado como sin comprobar en el navegador (milestones §E50). |
| Milestone | E50 Los edificios que faltan |
| Canon | §1.3 (el servidor es la única verdad), §19 (niveles de test) |
| Depende de | [city-scale.md](city-scale.md) (los huecos y los tres primeros edificios), [world-sprites.md](world-sprites.md), [unit-sprites.md](unit-sprites.md) (los topes de peso y la paleta) |
| Decisiones | [ADR-054](../decisions/ADR-054-art-asset-pipeline.md) y [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md) siguen valiendo. No pide ADR nuevo. No cambia el servidor, ni el protocolo, ni la base. |
| Reemplaza a | — (precisa [city-scale.md](city-scale.md): su Q6 y la enseña de su §9.1; [unit-sprites.md](unit-sprites.md): su Q6; y, cuando se cumpla la condición de la Q5, la regla `RN-LOOK-014` de [world-sprites.md](world-sprites.md)) |
| Invariantes | No asigna invariantes. Reglas nuevas: `RN-LOOK-020` a `RN-LOOK-023` (§4.7), que continúan la familia de [world-look.md](world-look.md). Cita [INV-SEC-001](../invariants/security.md#inv-sec-001) (§8). |

## 1. Objetivo

[SPEC-CITY-SCALE](city-scale.md) dio imagen a la casa, el mercado y el centro urbano y dejó los otros tres edificios
«hasta el slice siguiente» (su Q6). [SPEC-UNIT-SPRITES](unit-sprites.md) dio imagen a las ocho unidades y dejó el
interruptor apagado «hasta que el castillo, el taller y la muralla tengan imagen» (su Q6). Hoy, con las imágenes
encendidas:

- el castillo, el taller y la muralla se pintan por código, planos y grises, entre edificios y unidades con volumen;
- sobre el centro urbano y el mercado se ven dos banderas: la de su modelo y la enseña que el cliente pinta encima de
  cada edificio con imagen ([SPEC-CITY-SCALE](city-scale.md) §9.1).

El 2026-12-25 la persona usuaria pidió seguir con los edificios. Este slice hace los tres que faltan, resuelve las dos
banderas y deja decidido si las imágenes pasan a verse sin interruptor.

## 2. Scope

**Entra** (en `tools/art` y en `apps/web`; sólo el cliente):

- el castillo y el taller, a la huella de su hueco y con sus estados (§4.1, §4.2);
- la muralla, alrededor del bloque y en dos mitades (§4.3);
- una sola enseña por edificio (§4.4);
- el peso de lo nuevo dentro de los topes que ya hay (§4.5);
- el interruptor de las imágenes (§4.6).

**No entra:**

- El servidor, el protocolo, la base y los bots; reglas, costes, tiempos o vida de ningún edificio.
- El suelo con imágenes y las transiciones entre terrenos. **Precisión (2026-12-29).** Los hace [SPEC-GROUND](ground.md).
- La flecha del castillo: sigue apuntando a su blanco como hoy, con el trazo por código
  ([SPEC-CASTLE-AGE](castle-age.md) §4.7).
- Edificios distintos por civilización; edificios nuevos; la colocación libre.
- Rehacer el daño de la casa y las ruinas del mercado, que [SPEC-CITY-SCALE](city-scale.md) §9.1 dejó como flojos (Q7).
  **Precisión (2026-12-30).** Los rehace [SPEC-BUILDING-VARIANTS](building-variants.md).
- La medida de los fps de [SPEC-WORLD-SPRITES](world-sprites.md) §4.10: se hizo allí el 2026-12-30 y condiciona la Q5.

## 3. Actores

| Actor | Papel |
|---|---|
| Jugador | Ve su ciudad y las ajenas completas, con volumen. Lo que puede hacer no cambia. |
| Cliente web | Dibuja lo que el servidor dice, con imágenes donde las hay; no decide nada. |
| Game Server | No cambia: manda las mismas vistas. |
| Herramienta de arte | Genera las imágenes en la máquina de desarrollo. No corre en la CI ni en producción. |

## 4. Modelo

### 4.1 El castillo

Un edificio de 2 × 2, como la casa: lo que toca el suelo cabe en su hueco y el ancla es el centro. Es la defensa de la
ciudad y tiene que leerse así: sillería, almenas, saeteras. No pasa de lo alto del centro urbano, y se mira cuánto tapa
el hueco de detrás. Tiene que distinguirse de la muralla, que es de la misma familia: es una torre del homenaje sobre un
recinto bajo, con el chapitel de pizarra y una piedra algo más oscura (Q1).

Los estados son los de siempre: en obras por tres tramos, entero, con daño y en ruinas. El daño y la ruina cambian la
silueta, no sólo la textura.

### 4.2 El taller

Un edificio de 2 × 2 donde se elabora el bien de la civilización
([SPEC-CIVILIZATION-GOODS](civilization-goods.md)). Hay una sola serie de edificios para las cuatro civilizaciones, así
que sus enseres son de oficio y no de un bien concreto. Se distingue de un vistazo de la casa y del mercado: otra
silueta de tejado, una chimenea de horno, el trabajo a la vista: una nave con tejado de pizarra y un cobertizo abierto
con la lumbre, una prensa y tinajas (Q2).

### 4.3 La muralla

La muralla pertenece al tile del centro y rodea el bloque de 7 × 7
([ADR-048](../decisions/ADR-048-siege-engines-and-wall.md), [SPEC-CITY-SCALE](city-scale.md) §4.1). Con imagen:

- **Dos mitades,** como en el dibujo por código: la del fondo se pinta detrás de todos los edificios y la del frente,
  delante. Las dos se anclan en el centro del bloque y casan en las esquinas de los lados.
- **Es de piedra,** con torres en las esquinas y una puerta en el frente. La puerta es adorno: las unidades siguen sin
  entrar en el bloque.
- **La mitad del frente tapa la ciudad,** así que es baja: un pretil de 0,55 tiles, que deja ver los edificios salvo sus
  bajos. La del fondo no tapa nada y es alta, 1,18 tiles, con torres de hasta 1,66 (Q3).
- **Sus estados:** en obras, entera, con daño y en ruinas. En ruinas queda abierta, con un boquete: es lo que dice que
  ya no protege las casas ([SPEC-SIEGE-ENGINES](siege-engines.md)).
- **El clic no cambia:** mira la huella y no el dibujo (`RN-LOOK-005`). Un edificio medio tapado por la muralla se
  sigue eligiendo por su hueco.
- **La barra de vida** de la muralla va sobre la puerta, no sobre el centro urbano.

### 4.4 Una sola enseña

`RN-LOOK-004` pide que el dueño se sepa sin el color: en los edificios, por la forma de la enseña (cola de golondrina la
propia, triangular la ajena). Los modelos del centro urbano y del mercado traen además una bandera en su mástil, igual
para todos. Se queda la del cliente: el modelo trae el mástil desnudo y dice dónde está su punta, y el cliente pinta
ahí la enseña, algo mayor que hoy (Q4). Un edificio sin mástil la lleva donde su modelo diga o, si no dice nada, sobre
lo más alto. Los paños colgados y los toldos del color del dueño no son enseñas y se quedan.

### 4.5 El peso

Los topes son los de la Q5 de [SPEC-UNIT-SPRITES](unit-sprites.md): 12 MB en el repo y 4 MB de descarga con una ciudad
propia en pantalla. Hoy hay 5,2 MB y 3,1 MB. Las dos mitades de la muralla son las imágenes más grandes del juego (el
bloque mide 896 píxeles de ancho al doble de densidad). **Precisión (2026-12-30).** El tope de descarga pasa a 5 MB
([SPEC-BUILDING-VARIANTS](building-variants.md) Q7).

- Los atlas de edificios se piden al encender, como hoy: una ciudad a la vista los necesita todos.
- En color completo lo nuevo no cabe en el tope de descarga. Todos los atlas de edificios, los nuevos y los que ya hay,
  van con la paleta de 256 colores de las unidades (Q6).

### 4.6 El interruptor

Con este slice todo lo que se levanta del suelo tiene imagen: unidades, edificios, árboles. El suelo sigue por código (**Precisión (2026-12-29).** hasta [SPEC-GROUND](ground.md)).
`RN-LOOK-014` deja las imágenes apagadas mientras nadie las encienda; la Q6 de
[SPEC-UNIT-SPRITES](unit-sprites.md) las ató a estos tres edificios. Se encienden para todos cuando la medida de los
fps lo permita; el slice deja hecho el interruptor de vuelta, `?arte=codigo` (Q5).

### 4.7 Reglas

| ID | Regla |
|---|---|
| `RN-LOOK-020` | Los seis edificios y la muralla tienen imagen, con sus estados, y cada uno cabe en su huella. |
| `RN-LOOK-021` | La muralla se pinta en dos mitades, una detrás de los edificios de su ciudad y otra delante; ni tapa clics ni cambia el orden de las unidades de fuera. |
| `RN-LOOK-022` | Un edificio lleva una sola enseña, y su forma dice de quién es sin el color. |
| `RN-LOOK-023` | Las imágenes se ven sin pedirlas desde que la medida de los fps lo permite (Q5); el dibujo por código queda como respaldo y tras su interruptor. Hasta entonces vale `RN-LOOK-014`. |

`RN-LOOK-001` a `RN-LOOK-019` siguen valiendo; `RN-LOOK-014`, hasta que se cumpla la condición de la Q5.

**Precisión (2026-12-30).** La condición de la Q5 se cumplió en la medida de [SPEC-WORLD-SPRITES](world-sprites.md)
§4.10 y la persona usuaria decidió encenderlas: `IMAGES_BY_DEFAULT` es `true`, rige `RN-LOOK-023` y `RN-LOOK-014` queda
sólo para `?arte=codigo`, que no pide ninguna imagen.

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
| ¿Qué es reconstruible y no se persiste? | Los atlas de imagen, que se regeneran con el script. |

## 8. Invariantes

No asigna invariantes: el cliente sólo dibuja ([INV-SEC-001](../invariants/security.md#inv-sec-001)).

## 9. Tests esperados

| Nivel | Qué |
|---|---|
| Unit (Vitest, `apps/web/src/render/art`) | Los nombres que necesita cada edificio y cada mitad de la muralla para estar completo (`RN-LOOK-008`, `RN-LOOK-020`); el estado que toca a cada vida y a cada tramo de obra; una muralla con una sola mitad no usa imágenes. |
| Unit (Vitest, `apps/web/src/render`) | El orden de las dos mitades respecto a los edificios de su ciudad y a las unidades de fuera, y el clic a través de la mitad del frente (`RN-LOOK-021`, `RN-LOOK-005`); dónde va la enseña de cada edificio y su forma por dueño (`RN-LOOK-022`); el interruptor, según la Q5 (`RN-LOOK-023`). |
| Unit (Vitest, `apps/web/src/render/art`) | Cada JSON de atlas del repo, como hoy, y los dos topes de peso. |
| En vivo | La ciudad propia y una ajena con los seis edificios y la muralla, encendido y apagado; levantar cada uno por sus tramos; la muralla golpeada por un ariete hasta abrirse; el edificio del hueco del fondo y su clic con la muralla delante; la enseña propia y la ajena; y la medida de los fps de una ciudad, que la Q5 necesita. La generación no corre en la CI: se repasa con las hojas de contactos. |

### 9.1 Precisiones de la implementación (2026-12-25)

**El arte.**

- **Los atlas** salen con `blender -b -P tools/art/render.py -- --building`: uno por edificio, con paleta de 256 colores, y
  la muralla repartida en cuatro (`wall` a `wall-4`), porque sus doce fotogramas no caben en 2048 × 2048. Qué nombres
  trae cada uno vive en dos tablas que deben decir lo mismo: `BUILDING_NAMES` en la herramienta e `imageNames.ts` en el
  cliente.
- **El peso:** el castillo, 173 KB; el taller, 138 KB; la muralla, 1,02 MB; el centro urbano, el mercado y la casa bajan
  de 1,19 MB a 0,37 MB. Todo el arte de imagen, 5,4 MB (tope 12), y la descarga con una ciudad propia, 3,5 MB (tope 4).
  **Precisión (2026-12-30).** Con [SPEC-BUILDING-VARIANTS](building-variants.md), 6,3 MB y 4,28 MB (tope 5).
  Con la paleta no se ven bandas en la piedra, la teja ni el enlucido; el borde de tierra queda algo granulado al
  ampliarlo a × 3 y algún dorado vira a cobrizo.
- **El castillo se separa de la muralla** con una piedra parda y más oscura, el chapitel de pizarra, un recinto más bajo
  (0,5 tiles) y machones cuadrados en vez de torrecillas almenadas en sus esquinas.
- **El taller** lleva la prensa de viga en la boca del cobertizo, tinajas y una cuba de tinte, y una lona del color del
  dueño sobre el cobertizo; la lumbre queda sólo en la fragua. Su asta para la enseña es corta, en el hastial.
- **La muralla no lleva cubos en el frente:** el que había en medio del lado derecho se empastaba con el castillo cuando
  caía en ese hueco. Quedan las cuatro torres de las esquinas, la puerta y los dos cubos del fondo. Una mitad sola acaba
  en un corte que sólo tapa la otra: por eso nunca se pinta una sin la otra.
- **El punto de la enseña** va en todos los estados del centro urbano, el mercado, el castillo, el taller y la mitad del
  frente de la muralla, también en obras y en ruinas, donde cuelga de un palo clavado en la obra o entre los escombros.
  La casa no lo lleva: es simétrica y su enseña va sobre la cumbrera, con el asta del cliente. **Precisión (2026-12-30).** Las tres casas
  nuevas de [SPEC-BUILDING-VARIANTS](building-variants.md) sí lo llevan.
- **Lo flojo:** las ruinas del taller son lo más confuso a tamaño de pantalla; las enseñas colgadas del castillo quedan
  en su cara de sombra, oscuras en rojo; en obras ningún edificio lleva más color del dueño que su enseña; la enseña de
  la muralla queda baja, sobre la fachada de la casa de detrás; y el centro urbano tapa media figura de lo que haya en
  el hueco del fondo, sea el castillo o una casa.

**El cliente.**

- **La enseña** mide 14 píxeles de vuelo. Un fotograma de edificio puede llevar en su JSON `fx` y `fy`, la punta de su
  mástil en píxeles del recorte (el mismo sistema que el ancla): el paño cuelga de ahí y el cliente no pinta asta. Sin
  ellos lleva un asta propia, centrada sobre lo más alto de la imagen. La geometría está en `buildingPlace.ts`.
- **La barra de vida, el nombre de la ciudad y la cuenta atrás** van por encima de la imagen y de la enseña.
- **La enseña del centro urbano** se pintaba detrás de su imagen; ahora cuelga sobre ella y va delante.
- **El disparo del castillo** sale a dos tercios de lo alto de su imagen, la corona de la torre, y baja con ella cuando
  el castillo está dañado.
- **La muralla** es un solo tipo de imagen con doce nombres, seis por mitad (`img.building.wallBack.<estado>` e
  `img.building.wallFront.<estado>`), y puede venir en varios atlas. Sin las dos mitades enteras se pinta por código.
- **La enseña y la barra de vida de la muralla** son únicas y van en la mitad del frente: la enseña en el punto que da
  el modelo, sobre la puerta, y la barra justo encima.
- **El nombre y la cuenta atrás** se colocan según lo alto del centro urbano, que supera a las torres de la muralla.
- **Una unidad justo en las dos esquinas laterales** del bloque tiene un orden ambiguo respecto a la torre de esa
  esquina, que va entera en la mitad del frente: se solapan unos 9 píxeles.
- **El interruptor:** `?arte=imagen` enciende, `?arte=codigo` apaga y, sin parámetro, manda una constante,
  `IMAGES_BY_DEFAULT`, `false` hasta el 2026-12-30 y desde entonces `true`. Encender las imágenes para todos (Q5) es cambiar esa constante y el test que fija su
  valor.
- **Dos fallos que encontró la implementación,** cada uno con su arreglo: el contorno del asalto seguía midiendo 3 × 3
  tiles desde [SPEC-CITY-SCALE](city-scale.md) y ahora rodea el bloque de 7 × 7 con medio tile de más, por fuera de la
  muralla, también con el dibujo por código (con su test); y la sombra de una imagen que llegaba con su dueño quieto se
  quedaba en el origen del mundo hasta mover la cámara (los atlas pedidos a demanda de
  [SPEC-UNIT-SPRITES](unit-sprites.md)).

## 10. Decisiones de producto (2026-12-25)

La persona usuaria vio las muestras (`tools/art/out/samples-e50/`, fuera del repo) y aceptó el 2026-12-25 las ocho
recomendaciones del agente. Cada fila deja la decisión (en negrita) y las alternativas que se descartaron. Son
decisiones de producto, no de ingeniería: cambiarlas es cambiar la spec.

| # | Pregunta | Decisión |
|---|---|---|
| Q1 | ¿Cómo es el castillo? | **El A: una torre del homenaje sobre un recinto bajo y almenado, con el chapitel de pizarra en vez de teja roja y una piedra algo más oscura que la de la muralla.** Descartada: el B, un fuerte de cuatro torres con patio (junto a la muralla se lee como un racimo de torres más). |
| Q2 | ¿Cómo es el taller? | **El A: una nave de obrador con tejado de pizarra, una chimenea ancha de horno y un cobertizo abierto con la lumbre a la vista, y con la prensa y las tinajas del B en el cobertizo.** Descartada: el B, un patio de artesanos con horno de botella (su tejado de teja roja se acerca al de la casa). |
| Q3 | ¿Cuánto se levanta la muralla? | **La C: alta por detrás (1,18 tiles, con torres de hasta 1,66) y baja por delante (0,55).** Una unidad pegada por fuera a los dos lados del fondo queda oculta tras el muro; se acepta. Descartadas: la A, un pretil de 0,55 por los cuatro lados; la B, 1,04 por los cuatro lados (tapa la mitad de la casa de la esquina). |
| Q4 | ¿Cómo queda una sola enseña? | **La 2: el modelo trae el mástil desnudo y el cliente pinta en su punta la enseña, con su forma según el dueño, algo mayor que hoy (unos 14 píxeles de vuelo).** Obliga a regenerar el centro urbano y el mercado sin el paño. Descartadas: la 1, como hoy, con dos banderas; la 3, sólo la bandera del modelo (incumple `RN-LOOK-004`). |
| Q5 | ¿Se encienden las imágenes para todos al terminar? | **Sí, en cuanto se midan los fps:** las imágenes pasan a verse sin pedirlas y el dibujo por código queda tras `?arte=codigo` y como respaldo. La condición es la Q6 de [SPEC-WORLD-SPRITES](world-sprites.md) (no ser peor que el dibujo por código y 60 fps con una ciudad a la vista), que pide el panel del navegador a la vista. Si la medida no llega o no da, el interruptor se queda como está y decide la persona. Descartadas: encenderlas sin medir; dejarlas apagadas hasta que el suelo tenga imagen. |
| Q6 | ¿Qué se hace con el peso? | **Todos los atlas de edificios pasan a la paleta de 256 colores, los tres nuevos y los tres que ya hay, y los topes no se tocan** (12 MB en el repo y 4 MB de descarga con una ciudad propia). Descartadas: color completo y subir el tope de descarga a 8 MB; pedir cada estado de la muralla sólo cuando hace falta. **Precisión (2026-12-30).** [SPEC-BUILDING-VARIANTS](building-variants.md) (su Q7) sube el de descarga a 5 MB. |
| Q7 | ¿Entra rehacer el daño de la casa y las ruinas del mercado? | **No en este slice:** se apuntan para un repaso del arte cuando todo se haya visto en movimiento. Descartada: hacerlos aquí. **Precisión (2026-12-30).** Ese repaso es [SPEC-BUILDING-VARIANTS](building-variants.md): el daño de la casa y las ruinas del mercado, la teja y la piedra de todos los edificios, y tres casas más. |
| Q8 | ¿En cuántas entregas? | **Dos:** primero el castillo, el taller y la enseña; después la muralla y el interruptor. Descartada: una sola. |

## 11. Documentos relacionados

- [city-scale.md](city-scale.md) — el bloque, los huecos, los tres primeros edificios con imagen y la enseña doble.
- [unit-sprites.md](unit-sprites.md) — las unidades con imagen, los topes de peso y la paleta.
- [world-sprites.md](world-sprites.md) — el catálogo con dos fuentes, la máscara, la sombra y `RN-LOOK-014`.
- [siege-engines.md](siege-engines.md), [castle-age.md](castle-age.md), [civilization-goods.md](civilization-goods.md) —
  qué son la muralla, el castillo y el taller.
- [ADR-048](../decisions/ADR-048-siege-engines-and-wall.md), [ADR-054](../decisions/ADR-054-art-asset-pipeline.md),
  [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md).
