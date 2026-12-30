# Las casas distintas y el repaso de la ciudad

Para que **una ciudad deje de parecer una maqueta de piezas repetidas**: varias casas distintas que miran
a su calle, la teja y la piedra con el desgaste del uso, y el daño y las ruinas que quedaron flojos, rehechos.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-BUILDING-VARIANTS` |
| Estado | Implemented (2026-12-30). Propuesta en `Draft` el 2026-12-30; la persona usuaria vio las muestras y aceptó ese día las ocho recomendaciones de §10; en `main` desde la fusión `a9bd226`, con la CI en verde. Falta ver en el juego una casa que se termina o se daña en vivo y una ciudad ajena con los atlas finales, y la medida de los fps de [SPEC-WORLD-SPRITES](world-sprites.md) §4.10 (milestones §E53). |
| Milestone | E53 Las casas distintas y el repaso de la ciudad |
| Canon | §1.3 (el servidor es la única verdad), §19 (niveles de test) |
| Depende de | [city-scale.md](city-scale.md) (el bloque, los huecos y la casa), [building-sprites.md](building-sprites.md) (los edificios con imagen y su Q7), [unit-sprites.md](unit-sprites.md) (los topes de peso), [world-sprites.md](world-sprites.md) (el catálogo con dos fuentes) |
| Decisiones | [ADR-054](../decisions/ADR-054-art-asset-pipeline.md) y [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md) siguen valiendo. No pide ADR nuevo. No cambia el servidor, ni el protocolo, ni la base. |
| Reemplaza a | — (precisa [building-sprites.md](building-sprites.md): su Q7, el repaso del arte que dejó aplazado; y [unit-sprites.md](unit-sprites.md): el tope de descarga de su Q5, que pasa de 4 a 5 MB) |
| Invariantes | No asigna invariantes. Reglas nuevas: `RN-LOOK-034` a `RN-LOOK-036` (§4.6), que continúan la familia de [world-look.md](world-look.md). Cita [INV-SEC-001](../invariants/security.md#inv-sec-001) (§8). |

## 1. Objetivo

Con [SPEC-GROUND](ground.md) y [SPEC-FOREST-DECOR](forest-decor.md) el mundo de fuera de la ciudad ya no se repite: el
suelo es continuo y el bosque tiene seis árboles. Dentro de la muralla pasa lo contrario:

- **Todas las casas son la misma** y miran al mismo lado. Una ciudad con cinco casas enseña cinco copias.
- **La teja anaranjada y saturada** de todos los tejados domina la ciudad y la aplana.
- **La piedra es uniforme y limpia:** sillares iguales con la junta negra. De cerca parece una maqueta recién hecha.
- **El daño de la casa y las ruinas del mercado** quedaron apuntados como flojos al hacerlos
  ([SPEC-CITY-SCALE](city-scale.md) §9.1) y aplazados «para un repaso del arte»
  ([SPEC-BUILDING-SPRITES](building-sprites.md) Q7).

El análisis del 2026-12-29 lo señaló como la tercera diferencia con el género: varias variantes de cada vivienda y
vistas distintas del mismo edificio, para que una ciudad no repita ni forma ni orientación. Es técnica del género, con
dibujo propio (§4.5).

## 2. Scope

**Entra** (en `tools/art` y en `apps/web`; sólo el cliente):

- varias casas distintas para el mismo hueco, y cuál le toca a cada una (§4.1);
- la orientación de una casa según su hueco (§4.2);
- la teja y la piedra con desgaste (§4.3);
- el daño de la casa y las ruinas del mercado, rehechos (§4.4);
- el peso de lo nuevo y el tope de descarga (§4.5, Q7).

**No entra:**

- El servidor, el protocolo, la base y los bots: una casa sigue siendo `HOUSE` en su hueco, con su vida y su coste. Qué
  casa se ve es dibujo del cliente.
- Edificios distintos por civilización; edificios nuevos; la colocación libre.
- Variantes del mercado, del taller, del castillo, del centro urbano y de la muralla: hay uno de cada por ciudad.
- Calles, plazas y adornos dentro del bloque; humo, fuego animado y banderas que ondean.
- Despejar el bosque junto a una ciudad ([SPEC-FOREST-DECOR](forest-decor.md) Q9).
- La medida de los fps de [SPEC-WORLD-SPRITES](world-sprites.md) §4.10: sigue pendiente allí.

## 3. Actores

| Actor | Papel |
|---|---|
| Jugador | Ve ciudades que no se repiten. Lo que puede hacer no cambia, y sigue reconociendo una casa como casa. |
| Cliente web | Elige qué casa pinta en cada hueco a partir de lo que manda el servidor; no decide nada del juego. |
| Game Server | No cambia. |
| Herramienta de arte | Genera las imágenes en la máquina de desarrollo. No corre en la CI ni en producción. |

## 4. Modelo

### 4.1 Varias casas para el mismo hueco

Una casa ocupa un hueco de 2 × 2. Habrá varias (Q1), todas de la misma familia que el resto de la ciudad (teja,
entramado, sillar) y con siluetas que se distinguen de un vistazo.

- **Cuál le toca a cada casa** sale de su ciudad y de su hueco: la misma casa se ve igual en cada cliente y tras
  recargar (`RN-LOOK-002`), y dos casas vecinas tienden a ser distintas.
- **Todas siguen siendo una casa:** cada una cabe en su hueco, lleva el color del dueño por su máscara
  (`RN-LOOK-009`), su punto para la enseña, y se distingue del mercado y del taller.
- **Los estados** son los de siempre (en obras por tres tramos, entera, con daño y en ruinas). Cada casa nueva lleva los
  suyos entera, dañada y en ruinas; en obras se ve la de siempre, sea cual sea la suya (Q6).
- **Hay una sola serie para las cuatro civilizaciones:** las casas nuevas valen para todas.

### 4.2 Hacia dónde mira

Hoy todos los edificios miran al mismo lado. La casa de hoy puede mirar a la otra calle (Q2). Espejar la imagen no vale sin
más: la luz viene de la izquierda y su sombra cae a la derecha, y en espejo quedarían al revés. Se gira el modelo y se
vuelve a iluminar.

### 4.3 La teja y la piedra

- **La teja** baja de saturación y varía de tono de un edificio a otro (Q3): teja vieja, más parda o más rosada.
- **La piedra** gana desgaste (Q4): juntas irregulares, humedad bajo las cornisas, verdín al pie y en la cara de
  sombra, sillares de tono variado. Sin perder la lectura a tamaño de pantalla.

### 4.4 El daño y las ruinas

El daño de la casa y las ruinas del mercado se rehacen (Q5). El criterio es el de siempre: el daño y la ruina cambian
la silueta, no sólo la textura, y se distingue de un vistazo «entera», «dañada» y «en ruinas».

### 4.5 El original y el peso

- Sigue valiendo §4.3 de [SPEC-WORLD-SPRITES](world-sprites.md): diseño propio, por código, sin modelos ni texturas
  de terceros y sin capturas de ningún juego como referencia. Las casas salen de la arquitectura popular real.
- **Los topes** son los de la Q5 de [SPEC-UNIT-SPRITES](unit-sprites.md): 12 MB en el repo y, desde este slice, **5 MB de descarga**
  con una ciudad propia en pantalla (Q7; antes, 4). Antes de empezar hay 6,0 MB en el repo y 3,98 MB de descarga, y la
  casa de hoy pesa 0,15 MB con sus seis estados.

### 4.6 Reglas

| ID | Regla |
|---|---|
| `RN-LOOK-034` | Qué casa se pinta en un hueco sale de su ciudad y de su hueco: es la misma en cada cliente y tras recargar, no cambia con su vida, y dos huecos vecinos rara vez llevan la misma. |
| `RN-LOOK-035` | Toda casa cabe en su hueco, lleva el color y la enseña de su dueño, y sus estados dicen lo mismo que los de cualquier otra: una variante no cambia lo que se sabe de un edificio. |
| `RN-LOOK-036` | En obras, toda casa se pinta con las obras de la casa de siempre. Terminada, una casa cuya variante no ha llegado entera se pinta con la casa de siempre en todos sus estados, no a medias (`RN-LOOK-008`). |

`RN-LOOK-001` a `RN-LOOK-033` siguen valiendo.

## 5. Errores

Ninguno nuevo. Un atlas que no llega deja sus nombres con otra imagen completa o con el dibujo por código
(`RN-LOOK-007`, `RN-LOOK-036`).

## 6. Eventos y contratos de red

Ninguno: los mensajes no cambian.

## 7. Persistencia

| Pregunta | Respuesta |
|---|---|
| ¿Qué es autoritativo en RAM del game server? | Nada nuevo. |
| ¿Qué se persiste inmediatamente? | Nada nuevo. |
| ¿Qué se persiste eventualmente? | Nada nuevo. |
| ¿Qué es reconstruible y no se persiste? | Los atlas, que se regeneran con el script, y qué casa le toca a cada hueco, que sale de sus coordenadas. |

## 8. Invariantes

No asigna invariantes: el cliente sólo dibuja ([INV-SEC-001](../invariants/security.md#inv-sec-001)).

## 9. Tests esperados

| Nivel | Qué |
|---|---|
| Unit (Vitest, `apps/web/src/render/art`) | Qué casa toca a cada hueco: la misma para la misma ciudad y hueco, todas las variantes aparecen, y dos huecos vecinos rara vez repiten (`RN-LOOK-034`); los nombres que necesita cada variante para usarse, y la casa de siempre cuando falta alguno (`RN-LOOK-036`, `RN-LOOK-008`). |
| Unit (Vitest, `apps/web/src/render/art`) | Cada JSON de atlas del repo: cada casa cabe en su huella, lleva máscara y punto de enseña y no supera al centro urbano (`RN-LOOK-035`); y los dos topes de peso, con el de descarga en 5 MB (Q7). |
| Unit (Vitest, `apps/web/src/render`) | El estado que toca a cada vida y a cada tramo de obra, igual para todas las casas; el clic sigue eligiendo por el hueco (`RN-LOOK-005`). |
| En vivo | Una ciudad propia y una ajena con varias casas, en obras, dañadas y en ruinas, a los cinco pasos de zoom. |

### 9.1 Precisiones de la implementación (2026-12-30)

De la primera entrega (las casas nuevas, su regla y el tope):

- **Los nombres:** `img.building.houseGallery.<estado>` (la de corredor), `houseVine` (la de la parra) y
  `houseDovecote` (la del palomar), con `ok`, `worn` y `ruin`. Cada una es un tipo de imagen aparte, para que falte una
  sin arrastrar a las demás (`RN-LOOK-036`), y las tres van en un atlas propio, `house-variants` (210 KB, con paleta),
  que sale de `tools/art/models/houses.py`. La de siempre sigue en `house`.
- **La regla** (`RN-LOOK-034`): cada ciudad baraja las cuatro casas y las turna alrededor del centro. Dos huecos que se
  tocan, también en diagonal, nunca llevan la misma: sólo repite el hueco de enfrente. Vale el hueco, no el orden en que
  se construyó: derribar una casa y levantar otra en su sitio da la misma.
- **Sin su ciudad a la vista** no se sabe el hueco, y la casa se pinta con la de siempre hasta que llega.
- **La enseña:** las casas nuevas llevan un mástil desnudo que dice dónde cuelga (`fx`, `fy`), porque no son simétricas:
  en la de corredor y la de la parra, en la punta de la cumbrera; en la del palomar, sobre la torrecilla. La de siempre
  sigue con el asta del cliente.
- **El daño** de cada una quita un trozo del volumen: a la de corredor se le cae la mitad de delante de la planta alta
  con su balcón; a la de la parra, media cubierta y el cobertizo; a la del palomar, la torrecilla, desmochada. En
  ruinas, cada una conserva una seña: los pies derechos del corredor, el horno, el lienzo de nidos.
- **En su hueco:** todo lo que se apoya en el suelo queda dentro del 2 × 2; el alero vuela unos píxeles por encima.
- **Sin imágenes** todas las casas se pintan con el dibujo por código de siempre.

De la segunda entrega (el giro, la teja, el desgaste y el daño):

- **La casa girada** es otro render del mismo modelo con sus dos ejes cambiados: `img.building.houseTurned.<estado>`, con
  `ok`, `worn` y `ruin`, en el atlas `house` (226 KB con los nueve). Lleva también su ruina, que la Q2 no exigía: cabe, y
  sin ella la casa giraría al arruinarse. Las obras son las de siempre, sin girar, así que una casa girada cambia de lado
  al terminarse.
- **Cuándo gira:** la puerta da a la calle del lado de su hueco, a la derecha en los huecos de la mitad derecha de la
  pantalla y a la izquierda en los demás; de los dos del eje, gira el de delante. Las dos casas de siempre que puede
  haber en una ciudad caen siempre enfrentadas, y así nunca miran igual.
- **La teja** tiene cinco tonos (`TILES`, en `tools/art/models/patina.py`), todos menos saturados que el de antes: la casa
  de siempre, la de corredor (rosada), la de la parra (tostada), la del palomar (vieja) y el centro urbano (rojiza). La de
  la parra no lleva la parda de la muestra, que se acercaba a la tablilla del mercado.
- **El desgaste** (`patina.py`) va en la piedra, el enlucido y las cubiertas de los seis edificios y de las casas nuevas:
  tono por sillar, juntas irregulares, chorreras donde algo vuela encima y verdín al pie. No mueve ninguna pieza: las
  anclas y las enseñas son las de antes. En la muralla el verdín se queda en el arranque del muro. En obras, la piedra
  recién puesta lleva un tercio del desgaste.
- **El daño de la casa:** se cae la mitad de delante del tejado grande, con su hastial, los pares quemados y la chimenea
  partida. **La ruina del mercado:** el rincón del fondo con su armadura, un paño de tablilla apoyado y la lona a rayas
  caída como un trapo, con dos palos de su armazón.
- **El peso:** 6,3 MB en el repo (tope 12) y 4,28 MB de descarga con una ciudad propia (tope 5).
- **Los bocetos** de las muestras (`town_draft.py`) se retiran: `sample_variants.py` compone ahora sus hojas con los atlas
  publicados.
- **Lo flojo:** en la ruina, la casa girada y la de siempre se parecen mucho, porque la chimenea del centro manda; y a
  tamaño de pantalla el desgaste se nota en la muralla y casi nada en las casas, como ya decía la Q4.
- **Lo que no se probó con tests:** que la teja y la piedra se vean bien, que se miró en las hojas y en el navegador; y el
  repintado de la escena cuando llega un atlas o la ciudad de una casa.

## 10. Decisiones de producto (2026-12-30)

La persona usuaria vio las muestras (`tools/art/out/samples-e53/`, fuera del repo; las genera
`tools/art/sample_variants.py`) y aceptó el 2026-12-30 las ocho recomendaciones del agente. Cada fila deja la decisión
(en negrita) y las alternativas que se descartaron. Son decisiones de producto, no de ingeniería: cambiarlas es cambiar
la spec.

| # | Pregunta | Decisión |
|---|---|---|
| Q1 | ¿Qué casas? | **Tres nuevas, además de la de hoy: la de corredor (dos plantas, con balcón de madera sobre un soportal), la de la parra (baja y larga, con emparrado, cobertizo y horno) y la del palomar (una torrecilla encalada, una nave baja y un corral).** Se distinguen a tamaño de pantalla, caben en su hueco y ninguna pasa del centro urbano. Con la teja parda, la de la parra se acerca al color del mercado: se vigila en la implementación. Descartadas: sólo dos nuevas; ninguna. |
| Q2 | ¿Mira cada casa a su calle? | **Sí, girándola de verdad (vuelta a iluminar, no espejada), y sólo la casa de hoy.** Descartadas: no girar ninguna; girar las cuatro (dobla el peso); espejar la imagen (la sombra cae a la izquierda, contra las de sus vecinas). |
| Q3 | ¿Qué se hace con la teja? | **Menos saturada, y con un tono algo distinto por edificio** (más parda en uno, más rosada en otro). El tono va con cada modelo: no pide imágenes de más. Descartadas: sólo menos saturada; dejarla como está. |
| Q4 | ¿Gana desgaste la piedra? | **Sí, discreto:** juntas irregulares, humedad bajo las cornisas, verdín al pie y sillares de tono variado. El verdín de la muralla en sombra, lo más cargado de la muestra, se rebaja. Descartada: dejarla limpia. |
| Q5 | ¿Se rehacen el daño de la casa y las ruinas del mercado? | **Sí, los dos.** En la casa dañada se cae media agua del tejado, con los pares quemados y la chimenea partida a la vista; del mercado en ruinas quedan el rincón del fondo y su armadura. El pabellón caído de la muestra parece una sombrilla y se rehace. Descartada: dejarlos como están. |
| Q6 | ¿Qué estados lleva cada casa nueva? | **Entera, dañada y en ruinas, los suyos; en obras, los de la casa de hoy.** Mientras se construye se ve el esqueleto de la casa de siempre y al terminar aparece la suya. El daño provisional de la muestra (agujeros y tizne) no vale: se hace como el de la Q5. Descartadas: los seis estados propios; sólo entera y dañada, con la ruina de la de hoy. |
| Q7 | ¿Qué se hace con el peso? | **Subir el tope de descarga de 4 a 5 MB.** Con las Q1, Q2 y Q6 el atlas de casas pasa de 147 KB a unos 400, y la descarga, de 3,98 MB a unos 4,25. El tope del repo (12 MB) no se toca. Descartadas: no subirlo y hacer una versión recortada; no subirlo y no girar ninguna; subirlo a 6 MB. |
| Q8 | ¿En cuántas entregas? | **Dos:** primero las tres casas nuevas, la regla que da a cada hueco la suya y el tope; después el giro, la teja, el desgaste y el daño rehecho, que regeneran todos los atlas de edificios. Descartada: una sola. |

## 11. Documentos relacionados

- [city-scale.md](city-scale.md) — el bloque, los huecos y la casa de hoy.
- [building-sprites.md](building-sprites.md) — los demás edificios con imagen y el repaso que aplazó (Q7).
- [unit-sprites.md](unit-sprites.md) — los topes de peso.
- [world-sprites.md](world-sprites.md) — el catálogo con dos fuentes y el original (§4.3).
- [ground.md](ground.md) y [forest-decor.md](forest-decor.md) — el mundo de fuera de la ciudad.
- [ADR-054](../decisions/ADR-054-art-asset-pipeline.md), [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md).
