# El suelo continuo

Propuesta para que **el suelo deje de verse como un mosaico de rombos**: cada terreno lleva una textura continua mayor
que el tile, los terrenos se mezclan en su frontera con un borde irregular, el agua tiene orilla y la ciudad se asienta
sobre tierra pisada.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-GROUND` |
| Estado | Draft (2026-12-29). Espera las decisiones de producto de §10; nada se implementa hasta entonces. |
| Milestone | E51 El suelo continuo (se abre al aceptarla) |
| Canon | §1.3 (el servidor es la única verdad), §19 (niveles de test) |
| Depende de | [world-look.md](world-look.md) (el terreno por código y `RN-LOOK-002`), [world-sprites.md](world-sprites.md) (el catálogo con dos fuentes, la procedencia y el interruptor), [unit-sprites.md](unit-sprites.md) (los topes de peso), [city-scale.md](city-scale.md) (el bloque de 7 × 7) |
| Decisiones | [ADR-054](../decisions/ADR-054-art-asset-pipeline.md) sigue valiendo: las texturas salen de `tools/art`, por código. Si se acepta, pide un ADR nuevo (sería el 056) con cómo mezcla el cliente los terrenos y, según la Q5, el formato de las texturas. No cambia el servidor, ni el protocolo, ni la base. |
| Reemplaza a | — (si se acepta, precisa [world-look.md](world-look.md) §4.3, que prometía «agua con orilla», y cierra la exclusión «el suelo con imágenes y las transiciones entre terrenos» de [world-sprites.md](world-sprites.md) §2, [unit-sprites.md](unit-sprites.md) y [building-sprites.md](building-sprites.md)) |
| Invariantes | No asigna invariantes. Reglas nuevas propuestas: `RN-LOOK-024` a `RN-LOOK-028` (§4.8), que continúan la familia de [world-look.md](world-look.md). Cita [INV-SEC-001](../invariants/security.md#inv-sec-001) (§8). |

## 1. Objetivo

Con [SPEC-BUILDING-SPRITES](building-sprites.md) todo lo que se levanta del suelo tiene imagen. El suelo sigue como lo
dejó [SPEC-WORLD-LOOK](world-look.md): cada tile pinta su rombo de 64 × 32 con uno de cuatro tonos de su terreno, sin
mirar al vecino. Lo que se ve:

- un **mosaico de rombos** claros y oscuros: el salto de tono coincide con el borde del tile;
- fronteras **en diente de sierra** entre la hierba, el bosque, el camino y el agua, sin orilla;
- edificios con volumen y sombra posados sobre un plano que no los acompaña: dentro de la muralla hay hierba lisa.

El «suelo con imágenes y las transiciones entre terrenos, que van juntos» quedó fuera desde la auditoría del 2026-12-23
([SPEC-WORLD-SPRITES](world-sprites.md) §2). El 2026-12-29 la persona usuaria pidió comparar nuestros gráficos con los
de un juego de navegador del género y acercar los nuestros a ese nivel. El análisis, de técnica y con palabras y
medidas, dio que la diferencia que más se ve es el suelo: allí es una superficie continua, con texturas que se repiten
cada ocho casillas o más, manchas de tono de decenas de casillas y fronteras deformadas por ruido. Esa técnica es del
género (la mezcla de terrenos por máscara y prioridad es la de los clásicos) y se puede hacer con arte propio. Sus
texturas, que además derivan de otro juego con licencia de compartir igual, no se tocan (§4.7).

## 2. Scope

**Entra** (en `tools/art` y en `apps/web`; sólo el cliente):

- una textura continua por terreno, mayor que el tile y sin costuras, hecha por la herramienta (§4.1);
- la variación a escala mayor que la textura, para que no se vea la repetición (§4.2);
- la mezcla de los terrenos en su frontera, con borde irregular y prioridad (§4.3);
- la orilla del agua (§4.4);
- la tierra pisada bajo el bloque de la ciudad (§4.5, Q4);
- el peso de las texturas y su interruptor (§4.6);
- el respaldo por código, sin el mosaico (§4.6, Q8).

**No entra:**

- El servidor, el protocolo, la base y los bots. Los seis terrenos siguen siendo los que son y el terreno de cada tile
  es el que manda el servidor: no hay costa, arena ni subtipos nuevos en el mundo.
- **El relieve:** alturas, pendientes y acantilados. La colina y la montaña siguen planas, con su textura y sus adornos
  ([ADR-005](../decisions/ADR-005-pixijs-renderer.md) dice que la elevación obligaría a reevaluar el motor).
- **Los adornos:** árboles más altos y solapados, matas, piedras y flores en la hierba, y el orden de los árboles con
  las unidades. Es el slice siguiente; aquí los árboles, las rocas y los picos se quedan como están.
- Caminos curvos o con trazado propio: el camino sigue siendo un terreno, tile a tile; lo que cambia es su borde.
- La niebla de guerra y el borde del mundo; el minimapa.
- El agua animada más allá de las olas de hoy; clima, día y noche.
- Más variantes de casa y el repaso del daño ([SPEC-BUILDING-SPRITES](building-sprites.md) Q7).
- La medida de los fps de [SPEC-WORLD-SPRITES](world-sprites.md) §4.10: sigue pendiente allí; este slice añade el suelo
  a lo que hay que medir (§4.6).

## 3. Actores

| Actor | Papel |
|---|---|
| Jugador | Ve un mundo continuo en vez de un tablero. Lo que puede hacer no cambia, y sigue sabiendo de qué terreno es cada tile. |
| Cliente web | Pinta el suelo con las texturas y mezcla las fronteras; no decide nada. |
| Game Server | No cambia: manda los mismos chunks. |
| Herramienta de arte | Genera las texturas en la máquina de desarrollo. No corre en la CI ni en producción. |

## 4. Modelo

### 4.1 Una textura por terreno

Cada terreno tiene una textura propia que **casa consigo misma** por los cuatro lados y es mayor que el tile: cubre al
menos 8 tiles de ancho en pantalla. Se pinta en el espacio de la pantalla, ya aplastada como el suelo visto en
isométrico, y se coloca por la posición del mundo: no por tile. Dentro de un terreno no hay ni rejilla ni borde de
tile.

- **Las texturas:** hierba, pasto seco, suelo de bosque, tierra (el camino y la ciudad), colina, montaña, arena y agua.
- **Cómo son** (Q1): finas y apagadas, como pide el estilo aprobado ([SPEC-WORLD-LOOK](world-look.md) Q1): manchas
  suaves, un grano fino, briznas o piedras menudas, y un sombreado leve con la luz de la escena, desde la izquierda.
- **De dónde salen** (Q6): de `tools/art`, por código, como el resto del arte. Ninguna foto ni textura de fuera.

### 4.2 La variación grande

Una textura repetida se nota en un prado abierto. Se rompe con dos variaciones que salen de las coordenadas del mundo
(`RN-LOOK-002`), a escala mayor que la textura:

- un cambio lento de tono, de más de diez tiles;
- en la hierba, manchas de pasto seco de varios tiles.

El mismo sitio se ve siempre igual, en cada cliente y tras recargar.

### 4.3 La mezcla en la frontera

Entre dos tiles de terreno distinto, el borde deja de ser la arista del rombo:

- **La franja:** cada terreno entra en el vecino en una franja a los dos lados de la arista. Su anchura es la Q2.
- **El borde es irregular:** lo deforma un ruido que sale de las coordenadas del mundo, y cada textura asoma por sus
  partes claras entre las del vecino, en vez de fundirse en un color intermedio.
- **La prioridad:** un orden fijo dice quién invade a quién. La hierba se come el borde del camino; el bosque y la
  colina entran un poco en la hierba.
- **Las esquinas** se redondean: mira los ocho vecinos.
- **Entre chunks** la frontera es la misma que dentro de uno: el borde de un chunk se rehace cuando llega su vecino.
- **Lo jugable no se mueve:** la franja no pasa de medio tile, para que se siga viendo de qué terreno es cada tile, y
  el clic sigue mirando el tile (`RN-LOOK-005`).

### 4.4 La orilla

El agua es un terreno más en la mezcla, con su franja propia (Q3):

- **En tierra,** una banda de arena que se oscurece al llegar al agua.
- **En el agua,** una línea rota de espuma y un tramo claro y transparente junto a la orilla; hacia dentro, el agua se
  oscurece.
- La arena es dibujo: el tile sigue siendo hierba o agua para el servidor, y nadie camina sobre el agua por ella.
- Las olas de hoy se quedan, y con `prefers-reduced-motion` siguen quietas (`RN-LOOK-006`).

### 4.5 La ciudad sobre tierra pisada

Los edificios traen una mancha de tierra estrecha en su base, y el bloque de 7 × 7 es hoy hierba lisa. Con este slice el
bloque de una ciudad se pinta de tierra pisada, con el mismo borde irregular que cualquier frontera, que sale un poco
del bloque (Q4). Es dibujo del cliente a partir de la ciudad que manda el servidor: no es un terreno nuevo, y se va con
la ciudad.

### 4.6 El peso y el interruptor

- **Los topes** son los de la Q5 de [SPEC-UNIT-SPRITES](unit-sprites.md): 12 MB en el repo y 4 MB de descarga con una
  ciudad propia en pantalla. Hoy hay 5,5 MB y 3,5 MB. El suelo se pide al encender, porque siempre está a la vista, así
  que cuenta entero en el tope de descarga.
- **Lo que pesan** ocho texturas, medidas con las de la muestra: con la paleta de 256 colores, 1,74 MB a densidad 1
  (512 × 512) y 6,9 MB a densidad 2, porque un grano fino apenas se comprime sin pérdida; no caben en lo que queda. Con
  pérdida (el suelo no lleva transparencia), a densidad 1: 0,27 MB en JPEG y 0,21 MB en WebP, a calidad 85 (Q5).
- **El interruptor:** el suelo con texturas va con las demás imágenes, tras `?arte=imagen` hasta que se enciendan para
  todos (`RN-LOOK-014`, `RN-LOOK-023`). La medida de los fps pendiente incluye el suelo nuevo.
- **El respaldo:** si las texturas no llegan, o con las imágenes apagadas, el suelo se pinta por código, como hoy
  (`RN-LOOK-007`). Ese dibujo pierde el mosaico: un solo tono por terreno y la variación en manchas de varios tiles
  (Q8). La mezcla de fronteras vale también para el respaldo si el ADR lo permite sin coste.

### 4.7 El original

Sigue valiendo §4.3 de [SPEC-WORLD-SPRITES](world-sprites.md) tal como está (Q7): no se abren, extraen ni usan como
referencia ficheros, capturas ni recortes de ningún juego, tampoco para generar. El análisis que motiva este slice
describió técnica con palabras y medidas; de él salen los números de §4.1 a §4.3 (periodo de la textura, escala de las
manchas, anchura de la franja), que son rasgos del género, y ningún dibujo. Cada textura lleva su procedencia
(`RN-LOOK-013`).

### 4.8 Reglas

| ID | Regla |
|---|---|
| `RN-LOOK-024` | Dentro de un terreno el suelo es continuo: no se ve la rejilla ni el borde de un tile, y la textura cubre al menos 8 tiles antes de repetirse. |
| `RN-LOOK-025` | Entre dos terrenos el borde se mezcla en una franja de no más de medio tile, con una prioridad fija entre terrenos. Sale de las coordenadas del mundo: es igual en cada cliente y a los dos lados de la frontera de un chunk. |
| `RN-LOOK-026` | El agua tiene orilla. La orilla es dibujo: no cambia qué tile es agua ni por dónde se anda. |
| `RN-LOOK-027` | El suelo no cambia lo jugable: el terreno de un tile es el del servidor, se reconoce a la vista, y el clic mira el tile. |
| `RN-LOOK-028` | Sin las texturas, el suelo se pinta por código y el juego se usa igual. |

`RN-LOOK-001` a `RN-LOOK-023` siguen valiendo.

## 5. Errores

Ninguno nuevo. Una textura que no llega deja el suelo con el dibujo por código (`RN-LOOK-028`).

## 6. Eventos y contratos de red

Ninguno: los mensajes no cambian.

## 7. Persistencia

| Pregunta | Respuesta |
|---|---|
| ¿Qué es autoritativo en RAM del game server? | Nada nuevo. |
| ¿Qué se persiste inmediatamente? | Nada nuevo. |
| ¿Qué se persiste eventualmente? | Nada nuevo. |
| ¿Qué es reconstruible y no se persiste? | Las texturas del suelo, que se regeneran con el script, y las mallas de cada chunk en el cliente. |

## 8. Invariantes

No asigna invariantes: el cliente sólo dibuja ([INV-SEC-001](../invariants/security.md#inv-sec-001)).

## 9. Tests esperados

| Nivel | Qué |
|---|---|
| Unit (Vitest, `apps/web/src/render`) | La cobertura de cada terreno en un punto a partir de sus ocho vecinos; la prioridad; que la franja no pasa de medio tile y que el centro de un tile es siempre de su terreno (`RN-LOOK-025`, `RN-LOOK-027`). |
| Unit (Vitest, `apps/web/src/render`) | La misma frontera a los dos lados de un borde de chunk, con el vecino cargado antes o después, y el borde rehecho al llegar el vecino (`RN-LOOK-025`); la variación grande sale de las coordenadas (`RN-LOOK-002`). |
| Unit (Vitest, `apps/web/src/render`) | La orilla sólo donde hay agua vecina; la tierra pisada bajo una ciudad y su retirada con ella; el clic sobre la franja y sobre la orilla elige el tile (`RN-LOOK-026`, `RN-LOOK-005`). |
| Unit (Vitest, `apps/web/src/render/art`) | Cada terreno tiene su textura en el índice, con su procedencia; los dos topes de peso; el respaldo cuando una textura falta o falla y con las imágenes apagadas (`RN-LOOK-028`, `RN-LOOK-013`). |
| En vivo | El suelo en el navegador a los cinco pasos de zoom, con una ciudad propia y una ajena, una orilla y un borde de chunk; y los fps con el panel a la vista. |

## 10. Preguntas de producto (pendientes)

La persona usuaria decide; cada fila lleva la recomendación del agente (en negrita) y las alternativas. Las muestras
están en `tools/art/out/samples-e51/` (fuera del repo) y las genera `tools/art/sample_ground.py`. Son maquetas: la
ciudad, los árboles y las unidades son las imágenes publicadas, y el suelo sale de un generador de prueba, no del
definitivo.

| # | Pregunta | Recomendación |
|---|---|---|
| Q1 | ¿Cómo es la textura? | **La A: fina y apagada.** Es la que pide el estilo aprobado ([SPEC-WORLD-LOOK](world-look.md) Q1: «paleta apagada, textura fina en el suelo») y la que menos compite con los edificios y las unidades; la variación la ponen las manchas grandes (`suelo-campo`), no el grano. Muestras: `suelo-textura`, `suelo-campo`. Alternativa: la B, más marcada (el prado tiene más carácter de cerca, pero de lejos hace ruido bajo las unidades y delata antes la repetición). |
| Q2 | ¿Cuánto entra un terreno en el vecino? | **La 3: media**, una franja de en torno a un tercio de tile a cada lado, con el borde irregular. Borra el diente de sierra y redondea las esquinas, y el camino de un tile de ancho sigue siendo un camino. Muestras: `suelo-transicion`, `suelo-comparada`. Alternativas: la 2, estrecha (aún se adivina la escalera del tile); la 4, ancha (la más natural en la orilla, pero un camino o un río de un tile se deshacen y cuesta saber de qué terreno es un tile: roza `RN-LOOK-027`); la 1, borde duro, es la textura nueva sin mezcla. |
| Q3 | ¿Cómo es la orilla? | **La 3: una playa estrecha de arena, con una línea rota de espuma y el agua clara junto a ella.** Es la que mejor separa el verde del azul a tamaño de pantalla. La arena es dibujo: el tile sigue siendo hierba o agua. Muestra: `suelo-orilla`. Alternativas: la 2, orilla mojada y espuma, sin arena (más sobria; la tierra se oscurece al llegar al agua); la 1, sin orilla. |
| Q4 | ¿Se pinta tierra pisada bajo la ciudad? | **Sí, bajo el bloque de 7 × 7 y saliendo un poco de él**, con el mismo borde irregular. Es lo que más asienta los edificios y casi no cuesta una vez hecha la mezcla. Sin muralla, la ciudad deja de parecer posada en un prado. Muestra: `suelo-ciudad`. Alternativas: dejar la hierba; dejarlo para el slice de los adornos, con calles entre los huecos. |
| Q5 | ¿Qué se hace con el peso? | **Texturas a densidad 1 (512 × 512) y con pérdida (WebP, o JPEG si el ADR lo prefiere): unos 0,2 a 0,3 MB las ocho, y los topes no se tocan.** El suelo no lleva transparencia ni bordes nítidos, que es donde la pérdida se nota, y a densidad 1 queda algo más blando que las figuras, lo que ayuda a separarlas del fondo. En una pantalla de densidad 2 se verá más blando que en la hoja grande de la muestra y como en la `.half`. Pide un ADR nuevo, porque [SPEC-UNIT-SPRITES](unit-sprites.md) Q5 descartó «otro formato de imagen con pérdida» para los atlas con transparencia; aquí sería sólo para el suelo. Alternativas: PNG con paleta a densidad 1 y subir el tope de descarga de 4 a 6 MB (1,74 MB más); texturas de 256 × 256 con paleta (unos 0,45 MB: caben justas, pero se repiten cada 4 tiles); generar las texturas en el cliente al arrancar, sin descarga (el mismo algoritmo en dos lenguajes y fuera del registro de procedencia). |
| Q6 | ¿De dónde salen las texturas? | **De `tools/art`, por código, como todo el arte: ninguna foto ni textura de terceros, tampoco con licencia libre.** Las de la muestra ya salen así. Mantiene «en este slice no entra ninguno» de [SPEC-WORLD-SPRITES](world-sprites.md) §4.3 y evita obligaciones de compartir igual. Lo que se paga: una textura hecha con ruido es menos rica que una fotográfica. Alternativa: admitir texturas de dominio público (CC0) como base, con su procedencia registrada. |
| Q7 | ¿Se relaja la regla de no usar capturas de ningún juego como referencia? | **No.** Lo aprendido del análisis cabe en palabras y medidas y ya está en §4; además la fija [ADR-054](../decisions/ADR-054-art-asset-pipeline.md), que es inmutable: relajarla pediría un ADR que lo reemplace. Alternativa: permitir capturas como referencia de técnica, nunca para calcar ni generar. |
| Q8 | ¿Se le quita el mosaico al suelo por código? | **Sí: un solo tono por terreno y la variación en manchas de varios tiles.** Las imágenes siguen apagadas por defecto hasta medir los fps, así que es lo que ve hoy todo el mundo, y es el respaldo si una textura no llega. Cambia el aspecto por defecto del juego en cuanto se fusione. Muestra: `suelo-respaldo`. Alternativa: dejar el respaldo como está. |
| Q9 | ¿En cuántas entregas? | **Dos:** primero las texturas, la variación grande, la tierra de la ciudad y el respaldo sin mosaico (ya quita el tablero); después la mezcla de fronteras y la orilla, que es lo caro en el cliente. Alternativa: una sola. |

## 11. Documentos relacionados

- [world-look.md](world-look.md) — el terreno por código, el estilo aprobado y `RN-LOOK-001` a `RN-LOOK-006`.
- [world-sprites.md](world-sprites.md) — el catálogo con dos fuentes, la procedencia, el original (§4.3) y el
  interruptor.
- [unit-sprites.md](unit-sprites.md) — los topes de peso y la paleta.
- [city-scale.md](city-scale.md) y [building-sprites.md](building-sprites.md) — el bloque de la ciudad y sus edificios.
- [ADR-005](../decisions/ADR-005-pixijs-renderer.md), [ADR-054](../decisions/ADR-054-art-asset-pipeline.md).
