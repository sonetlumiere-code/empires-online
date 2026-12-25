# Los edificios que faltan, con imágenes

Propuesta para que **la ciudad entera se vea con volumen**: el castillo, el taller y la muralla pasan a imagen con el
juego de modelos de la casa, el mercado y el centro urbano, y cada edificio lleva una sola enseña.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-BUILDING-SPRITES` |
| Estado | Draft (2026-12-25). Espera las decisiones de producto de §10; nada se implementa hasta entonces. |
| Milestone | E50 Los edificios que faltan (se abre al aceptarla) |
| Canon | §1.3 (el servidor es la única verdad), §19 (niveles de test) |
| Depende de | [city-scale.md](city-scale.md) (los huecos y los tres primeros edificios), [world-sprites.md](world-sprites.md), [unit-sprites.md](unit-sprites.md) (los topes de peso y la paleta) |
| Decisiones | [ADR-054](../decisions/ADR-054-art-asset-pipeline.md) y [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md) siguen valiendo. No pide ADR nuevo. No cambia el servidor, ni el protocolo, ni la base. |
| Reemplaza a | — (si se acepta, precisa [city-scale.md](city-scale.md): su Q6 y la enseña de su §9.1; y, según la Q5, la regla `RN-LOOK-014` de [world-sprites.md](world-sprites.md)) |
| Invariantes | No asigna invariantes. Reglas nuevas propuestas: `RN-LOOK-020` a `RN-LOOK-023` (§4.7), que continúan la familia de [world-look.md](world-look.md). Cita [INV-SEC-001](../invariants/security.md#inv-sec-001) (§8). |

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
- El suelo con imágenes y las transiciones entre terrenos.
- La flecha del castillo: sigue apuntando a su blanco como hoy, con el trazo por código
  ([SPEC-CASTLE-AGE](castle-age.md) §4.7).
- Edificios distintos por civilización; edificios nuevos; la colocación libre.
- Rehacer el daño de la casa y las ruinas del mercado, que [SPEC-CITY-SCALE](city-scale.md) §9.1 dejó como flojos (Q7).
- La medida de los fps de [SPEC-WORLD-SPRITES](world-sprites.md) §4.10: sigue pendiente allí y condiciona la Q5.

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
el hueco de detrás. Tiene que distinguirse de la muralla, que es de la misma familia. Su diseño se elige con muestras
(Q1).

Los estados son los de siempre: en obras por tres tramos, entero, con daño y en ruinas. El daño y la ruina cambian la
silueta, no sólo la textura.

### 4.2 El taller

Un edificio de 2 × 2 donde se elabora el bien de la civilización
([SPEC-CIVILIZATION-GOODS](civilization-goods.md)). Hay una sola serie de edificios para las cuatro civilizaciones, así
que sus enseres son de oficio y no de un bien concreto. Se distingue de un vistazo de la casa y del mercado: otra
silueta de tejado, una chimenea de horno, el trabajo a la vista. Su diseño se elige con muestras (Q2).

### 4.3 La muralla

La muralla pertenece al tile del centro y rodea el bloque de 7 × 7
([ADR-048](../decisions/ADR-048-siege-engines-and-wall.md), [SPEC-CITY-SCALE](city-scale.md) §4.1). Con imagen:

- **Dos mitades,** como en el dibujo por código: la del fondo se pinta detrás de todos los edificios y la del frente,
  delante. Las dos se anclan en el centro del bloque y casan en las esquinas de los lados.
- **Es de piedra,** con torres en las esquinas y una puerta en el frente. La puerta es adorno: las unidades siguen sin
  entrar en el bloque.
- **La mitad del frente tapa la ciudad.** Con casas de 2 × 2 y personas de 0,86 tiles, cuánto se levanta es lo que decide
  si la ciudad se ve o no (Q3).
- **Sus estados:** en obras, entera, con daño y en ruinas. En ruinas queda abierta, con un boquete: es lo que dice que
  ya no protege las casas ([SPEC-SIEGE-ENGINES](siege-engines.md)).
- **El clic no cambia:** mira la huella y no el dibujo (`RN-LOOK-005`). Un edificio medio tapado por la muralla se
  sigue eligiendo por su hueco.
- **La barra de vida** de la muralla va sobre la puerta, no sobre el centro urbano.

### 4.4 Una sola enseña

`RN-LOOK-004` pide que el dueño se sepa sin el color: en los edificios, por la forma de la enseña (cola de golondrina la
propia, triangular la ajena). Los modelos del centro urbano y del mercado traen además una bandera en su mástil, igual
para todos. Cómo se queda en una sola se elige con muestras (Q4). Los paños colgados y los toldos del color del dueño
no son enseñas y se quedan.

### 4.5 El peso

Los topes son los de la Q5 de [SPEC-UNIT-SPRITES](unit-sprites.md): 12 MB en el repo y 4 MB de descarga con una ciudad
propia en pantalla. Hoy hay 5,2 MB y 3,1 MB. Las dos mitades de la muralla son las imágenes más grandes del juego (el
bloque mide 896 píxeles de ancho al doble de densidad).

- Los atlas de edificios se piden al encender, como hoy: una ciudad a la vista los necesita todos.
- En color completo lo nuevo no cabe en el tope de descarga; con la paleta de 256 colores de las unidades, sí, si además
  la llevan los tres edificios que ya hay (Q6).

### 4.6 El interruptor

Con este slice todo lo que se levanta del suelo tiene imagen: unidades, edificios, árboles. El suelo sigue por código.
`RN-LOOK-014` deja las imágenes apagadas mientras nadie las encienda; la Q6 de
[SPEC-UNIT-SPRITES](unit-sprites.md) las ató a estos tres edificios (Q5).

### 4.7 Reglas

| ID | Regla |
|---|---|
| `RN-LOOK-020` | Los seis edificios y la muralla tienen imagen, con sus estados, y cada uno cabe en su huella. |
| `RN-LOOK-021` | La muralla se pinta en dos mitades, una detrás de los edificios de su ciudad y otra delante; ni tapa clics ni cambia el orden de las unidades de fuera. |
| `RN-LOOK-022` | Un edificio lleva una sola enseña, y su forma dice de quién es sin el color. |
| `RN-LOOK-023` | (Según la Q5.) Las imágenes se ven sin pedirlas; el dibujo por código queda como respaldo y tras su interruptor. |

`RN-LOOK-001` a `RN-LOOK-019` siguen valiendo, salvo lo que la Q5 cambie de `RN-LOOK-014`.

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

## 10. Preguntas de producto (pendientes)

La persona usuaria decide; cada fila lleva la recomendación del agente (en negrita) y las alternativas. Las muestras
están renderizadas en `tools/art/out/samples-e50/` (fuera del repo).

| # | Pregunta | Recomendación |
|---|---|---|
| Q1 | ¿Cómo es el castillo? | **El A: una torre del homenaje sobre un recinto bajo y almenado, con dos retoques: el chapitel de pizarra en vez de teja roja y una piedra algo más oscura que la de la muralla.** Dentro de la muralla nueva (`ciudad-completa`), la torre ancha es lo que lo separa de ella y se reconoce también a tamaño de pantalla; con la teja roja su remate se confunde con el tejado del centro urbano, y con la misma piedra su recinto se empasta con el pretil. Muestras: `castillo`, `ciudad-e50`, `ciudad-completa`. Alternativa: el B, un fuerte de cuatro torres con patio (es la silueta que el castillo tiene hoy por código y queda bien solo, pero junto a la muralla se lee como un racimo de torres más). |
| Q2 | ¿Cómo es el taller? | **El A: una nave de obrador con tejado de pizarra, una chimenea ancha de horno y un cobertizo abierto con la lumbre a la vista, y con la prensa y las tinajas del B en el cobertizo.** Su tejado gris y su chimenea lo separan de un vistazo de la casa y del mercado. Tal como sale en la muestra se lee «herrería» antes que vino o seda: los enseres del B lo corrigen. Muestra: `taller`. Alternativa: el B, un patio de artesanos con prensa, telar y horno de botella (mejores enseres y más color del dueño, pero su tejado de teja roja se acerca al de la casa). |
| Q3 | ¿Cuánto se levanta la muralla? | **La C: alta por detrás (1,18 tiles, con torres de hasta 1,66) y baja por delante (0,55).** Por delante tapa sólo los bajos de los edificios (un 24 % de la casa de la esquina, un 17 % del mercado), como la A, y es la que más se lee como ciudad amurallada. Lo que se paga: una unidad pegada por fuera a los dos lados del fondo queda oculta tras el muro, como ya pasa en parte con la muralla por código. Muestras: `muralla-variantes`, `muralla-estados`, `muralla-ajena`. Alternativas: la A, un pretil de 0,55 por los cuatro lados (esa unidad se ve a medias; la muralla impone menos); la B, 1,04 por los cuatro lados (deja la casa de la esquina casi en el tejado: tapa la mitad). |
| Q4 | ¿Cómo queda una sola enseña? | **La 2: el modelo trae el mástil desnudo y el cliente pinta en su punta la enseña, con su forma según el dueño** (cola de golondrina la propia, triangular la ajena), algo mayor que hoy (unos 14 píxeles de vuelo) para que no se pierda en ese mástil. Cumple `RN-LOOK-004` y vale igual para los edificios sin mástil, que la llevan sobre lo más alto. Obliga a regenerar el centro urbano y el mercado sin el paño. Muestra: `ensenas`. Alternativas: la 1, como hoy, con dos banderas; la 3, sólo la bandera del modelo (el dueño se sabría sólo por el color: incumple `RN-LOOK-004`). |
| Q5 | ¿Se encienden las imágenes para todos al terminar? | **Sí, en cuanto se midan los fps:** las imágenes pasan a verse sin pedirlas y el dibujo por código queda tras `?arte=codigo` y como respaldo de lo que no llegue. Es lo que la Q6 de [SPEC-UNIT-SPRITES](unit-sprites.md) dejó atado a estos tres edificios. La condición es la Q6 de [SPEC-WORLD-SPRITES](world-sprites.md): no ser peor que el dibujo por código y 60 fps con una ciudad a la vista, que sigue sin medirse porque pide el panel del navegador a la vista. Si la medida no llega o no da, el interruptor se queda como está y decide la persona. Alternativas: encenderlas sin medir; dejarlas apagadas hasta que el suelo tenga imagen. |
| Q6 | ¿Qué se hace con el peso? | **Todos los atlas de edificios pasan a la paleta de 256 colores, los tres nuevos y los tres que ya hay, y los topes no se tocan.** En color completo lo nuevo pesa unos 4,2 MB (la muralla sola, 3) y la descarga con una ciudad propia subiría de 3,1 a unos 7,3 MB, con el tope en 4. Con paleta lo nuevo son unos 1,5 MB y los tres edificios de E48 bajan de 1,2 a unos 0,4: la descarga queda hacia 3,8 MB y el repo en unos 6 de 12. La prueba sobre el castillo (`paleta-edificios`) no enseña bandas en la piedra, la teja ni la tela; el borde de tierra que se funde con la hierba queda algo más granulado. Alternativas: color completo y subir el tope de descarga a 8 MB; pedir cada estado de la muralla sólo cuando hace falta (más código en el cliente). |
| Q7 | ¿Entra rehacer el daño de la casa y las ruinas del mercado? | **No en este slice.** Son retoques de dos atlas que ya existen y no bloquean nada; se apuntan para un repaso del arte cuando todo se haya visto en movimiento. Alternativa: hacerlos aquí, ya que se tocan los estados de los otros tres edificios (un día más de arte). |
| Q8 | ¿En cuántas entregas? | **Dos:** primero el castillo, el taller y la enseña; después la muralla y el interruptor. Alternativa: una sola. |

## 11. Documentos relacionados

- [city-scale.md](city-scale.md) — el bloque, los huecos, los tres primeros edificios con imagen y la enseña doble.
- [unit-sprites.md](unit-sprites.md) — las unidades con imagen, los topes de peso y la paleta.
- [world-sprites.md](world-sprites.md) — el catálogo con dos fuentes, la máscara, la sombra y `RN-LOOK-014`.
- [siege-engines.md](siege-engines.md), [castle-age.md](castle-age.md), [civilization-goods.md](civilization-goods.md) —
  qué son la muralla, el castillo y el taller.
- [ADR-048](../decisions/ADR-048-siege-engines-and-wall.md), [ADR-054](../decisions/ADR-054-art-asset-pipeline.md),
  [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md).
