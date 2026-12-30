# Las casas distintas y el repaso de la ciudad

Propuesta para que **una ciudad deje de parecer una maqueta de piezas repetidas**: varias casas distintas que miran
a su calle, la teja y la piedra con el desgaste del uso, y el daño y las ruinas que quedaron flojos, rehechos.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-BUILDING-VARIANTS` |
| Estado | Draft (2026-12-30). Espera las decisiones de producto de §10; nada se implementa hasta entonces. |
| Milestone | E53 Las casas distintas (se abre al aceptarla) |
| Canon | §1.3 (el servidor es la única verdad), §19 (niveles de test) |
| Depende de | [city-scale.md](city-scale.md) (el bloque, los huecos y la casa), [building-sprites.md](building-sprites.md) (los edificios con imagen y su Q7), [unit-sprites.md](unit-sprites.md) (los topes de peso), [world-sprites.md](world-sprites.md) (el catálogo con dos fuentes) |
| Decisiones | [ADR-054](../decisions/ADR-054-art-asset-pipeline.md) y [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md) siguen valiendo. No pide ADR nuevo. No cambia el servidor, ni el protocolo, ni la base. |
| Reemplaza a | — (si se acepta, precisa [building-sprites.md](building-sprites.md): su Q7, el repaso del arte que dejó aplazado; y, según la Q7, el tope de descarga de la Q5 de [unit-sprites.md](unit-sprites.md)) |
| Invariantes | No asigna invariantes. Reglas nuevas propuestas: `RN-LOOK-034` a `RN-LOOK-036` (§4.6), que continúan la familia de [world-look.md](world-look.md). Cita [INV-SEC-001](../invariants/security.md#inv-sec-001) (§8). |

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
- **Los estados** son los de siempre (en obras por tres tramos, entera, con daño y en ruinas). Cuáles lleva cada casa
  nueva es la Q6: de ello depende el peso.
- **Hay una sola serie para las cuatro civilizaciones:** las casas nuevas valen para todas.

### 4.2 Hacia dónde mira

Hoy todos los edificios miran al mismo lado. Una casa puede mirar a la otra calle (Q2). Espejar la imagen no vale sin
más: la luz viene de la izquierda y su sombra cae a la derecha, y en espejo quedarían al revés.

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
- **Los topes** son los de la Q5 de [SPEC-UNIT-SPRITES](unit-sprites.md): 12 MB en el repo y 4 MB de descarga con una
  ciudad propia en pantalla. Hoy hay 6,0 MB en el repo y **3,98 MB de descarga: quedan 0,2 MB**. La casa de hoy pesa
  0,15 MB con sus seis estados, así que este slice no cabe sin decidir algo sobre el peso (Q7).

### 4.6 Reglas

| ID | Regla |
|---|---|
| `RN-LOOK-034` | Qué casa se pinta en un hueco sale de su ciudad y de su hueco: es la misma en cada cliente, y dos huecos vecinos tienden a llevar casas distintas. |
| `RN-LOOK-035` | Toda casa cabe en su hueco, lleva el color y la enseña de su dueño, y sus estados dicen lo mismo que los de cualquier otra: una variante no cambia lo que se sabe de un edificio. |
| `RN-LOOK-036` | Una casa cuya variante no ha llegado entera se pinta con la casa de siempre, no a medias (`RN-LOOK-008`). |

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
| Unit (Vitest, `apps/web/src/render/art`) | Cada JSON de atlas del repo: cada casa cabe en su huella, lleva máscara y punto de enseña y no supera al centro urbano (`RN-LOOK-035`); y los dos topes de peso, con el de descarga que decida la Q7. |
| Unit (Vitest, `apps/web/src/render`) | El estado que toca a cada vida y a cada tramo de obra, igual para todas las casas; el clic sigue eligiendo por el hueco (`RN-LOOK-005`). |
| En vivo | Una ciudad propia y una ajena con varias casas, en obras, dañadas y en ruinas, a los cinco pasos de zoom. |

## 10. Preguntas de producto (pendientes)

La persona usuaria decide; cada fila lleva la recomendación del agente (en negrita) y las alternativas. Las muestras
están en `tools/art/out/samples-e53/` (fuera del repo) y las genera `tools/art/sample_variants.py`, con los modelos de
prueba de `tools/art/models/town_draft.py`. Son maquetas: no pintan la enseña que añade el cliente, no se ha mirado una
ciudad ajena (en rojo) y nada de esto se ha visto en el cliente. Los pesos están medidos con la misma tubería que da,
para los modelos de hoy, los bytes exactos de los atlas publicados.

| # | Pregunta | Recomendación |
|---|---|---|
| Q1 | ¿Qué casas? | **Tres nuevas, además de la de hoy: la de corredor (dos plantas, con balcón de madera sobre un soportal), la de la parra (baja y larga, con emparrado, cobertizo y horno) y la del palomar (una torrecilla encalada, una nave baja y un corral).** Se distinguen a tamaño de pantalla, caben en su hueco y ninguna pasa del centro urbano. Con la teja parda, la de la parra se acerca al color del mercado: se vigila en la implementación. Muestras: `casa-variantes`, `ciudad-casas`. Alternativas: sólo dos nuevas; ninguna. |
| Q2 | ¿Mira cada casa a su calle? | **Sí, pero girándola de verdad, y sólo la casa de hoy.** Girada, la puerta da a la otra calle y la luz sigue viniendo de la izquierda; espejada, la sombra cae a la izquierda, contra las de sus vecinas. La de hoy es la que más se repite en una ciudad; girar las cuatro dobla el peso. Es lo que menos suma del slice: si hay que recortar, es lo primero. Muestras: `casa-giro`, `ciudad-casas`. Alternativas: no girar ninguna; girar las cuatro; espejar la imagen. |
| Q3 | ¿Qué se hace con la teja? | **Menos saturada, y con un tono algo distinto por edificio** (más parda en uno, más rosada en otro). Sólo bajar la saturación deja el mismo bloque rojizo. El tono va con cada modelo: no pide imágenes de más. Muestra: `teja`. Alternativas: sólo menos saturada; dejarla como está. |
| Q4 | ¿Gana desgaste la piedra? | **Sí, discreto:** juntas irregulares, humedad bajo las cornisas, verdín al pie y sillares de tono variado. A tamaño de pantalla se nota sobre todo en la muralla y casi nada en la casa. El verdín de la muralla en sombra es lo más cargado de la muestra y se rebaja. Muestra: `desgaste`. Alternativa: dejarla limpia. |
| Q5 | ¿Se rehacen el daño de la casa y las ruinas del mercado? | **Sí, los dos.** En la casa dañada se cae media agua del tejado, con los pares quemados y la chimenea partida a la vista; del mercado en ruinas quedan el rincón del fondo y su armadura. El pabellón caído de la muestra parece una sombrilla y se rehace. Muestra: `dano`. Alternativa: dejarlos como están. |
| Q6 | ¿Qué estados lleva cada casa nueva? | **Entera, dañada y en ruinas, los suyos; en obras, los de la casa de hoy.** Mientras se construye se ve el esqueleto de la casa de siempre y al terminar aparece la suya: se acepta, porque una obra dura poco y sus tres tramos son la mitad del peso de una casa. El daño provisional de las casas nuevas de la muestra (agujeros y tizne) no vale: se hace como el de la Q5. Alternativas: los seis estados propios (514 KB sólo en casas); sólo entera y dañada, con la ruina de la de hoy (63 KB menos). |
| Q7 | ¿Qué se hace con el peso? | **Subir el tope de descarga de 4 a 5 MB.** Hoy van 3,98 MB y quedan 0,21. Con las Q1, Q2 y Q6 el atlas de casas pasa de 147 KB a unos 400, y la descarga, a unos 4,25 MB. Sin subir el tope sólo cabe una versión recortada (las nuevas sin ruina propia y la de hoy girada), y deja 7 KB libres: cualquier retoque posterior lo rompe. El tope del repo (12 MB, van 6) no se toca. Alternativas: no subirlo y hacer la versión recortada; no subirlo y no girar ninguna (sobran 72 KB); subirlo a 6 MB. |
| Q8 | ¿En cuántas entregas? | **Dos:** primero las tres casas nuevas, la regla que da a cada hueco la suya y el tope; después el giro, la teja, el desgaste y el daño rehecho, que regeneran todos los atlas de edificios. Alternativa: una sola. |

## 11. Documentos relacionados

- [city-scale.md](city-scale.md) — el bloque, los huecos y la casa de hoy.
- [building-sprites.md](building-sprites.md) — los demás edificios con imagen y el repaso que aplazó (Q7).
- [unit-sprites.md](unit-sprites.md) — los topes de peso.
- [world-sprites.md](world-sprites.md) — el catálogo con dos fuentes y el original (§4.3).
- [ground.md](ground.md) y [forest-decor.md](forest-decor.md) — el mundo de fuera de la ciudad.
- [ADR-054](../decisions/ADR-054-art-asset-pipeline.md), [ADR-055](../decisions/ADR-055-city-footprint-and-slots.md).
