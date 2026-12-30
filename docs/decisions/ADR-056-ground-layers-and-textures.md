# ADR-056: El suelo se pinta por capas con una textura por terreno, y sus texturas van con pérdida

Propósito: decidir cómo mezcla el cliente los terrenos del suelo continuo de [SPEC-GROUND](../specs/ground.md) y en qué
formato llegan sus texturas, que [ADR-054](ADR-054-art-asset-pipeline.md) no cubre.

| Campo | Valor |
|---|---|
| **Estado** | **Aceptado** |
| **Fecha** | **2026-12-29** |
| Ámbito | `apps/web/src/render` (la malla del suelo y su sombreador), `apps/web/public/art` (las texturas), `tools/art` (quien las genera) |
| Índice | [README.md](README.md) |
| Relacionados | [ADR-005](ADR-005-pixijs-renderer.md) (PixiJS y el tile de 64 × 32), [ADR-054](ADR-054-art-asset-pipeline.md) (el arte sale de `tools/art` y lleva su procedencia) |

---

## Contexto

El suelo se pinta hoy con un rombo por tile, recortado de un atlas, sin mirar al vecino
([SPEC-WORLD-LOOK](../specs/world-look.md) §4.3). [SPEC-GROUND](../specs/ground.md) pide otra cosa: una textura por
terreno mayor que el tile y repetida, una variación de tono a escala de muchos tiles, y fronteras entre terrenos con el
borde irregular y una prioridad fija. Nada de eso cabe en un atlas de recortes:

- una textura que se repite necesita ser una imagen propia (la repetición no funciona dentro de un atlas);
- mezclar dos texturas con un borde irregular pide decidir, píxel a píxel, cuál de las dos se ve;
- la malla estándar de PixiJS sólo lleva posición y coordenada de textura por vértice.

Además el peso: ocho texturas de 512 × 512 pesan 1,74 MB como PNG de paleta, porque un grano fino apenas se comprime
sin pérdida, y el tope de descarga con una ciudad propia es de 4 MB con 3,5 ya ocupados
([SPEC-UNIT-SPRITES](../specs/unit-sprites.md) Q5). Producto decidió el 2026-12-29 (Q5 de la spec) texturas a densidad 1
y con pérdida, sin tocar los topes.

Las restricciones son las de siempre: el cliente sólo dibuja lo que manda el servidor, el mismo sitio se ve igual en
todos los clientes (`RN-LOOK-002`), y el juego tiene que seguir funcionando sin ninguna imagen.

## Decisión

### 1. El suelo son capas de malla, con una textura por capa

Cada chunk pinta su suelo en varias mallas, de abajo arriba:

1. **La base:** cada tile con la textura de su terreno, opaca.
2. **Las capas de encima:** el pasto seco sobre la hierba, cada terreno sobre los vecinos de menor prioridad, la arena y
   el agua clara de la orilla, y la tierra de una ciudad. Cada capa es una malla con una sola textura.

La textura de una capa se coloca por la posición en la escena, no por tile, y se repite: 512 píxeles de escena de lado.

### 2. Un sombreador propio y pequeño decide dónde se ve cada capa

Cada vértice de una capa lleva, además de su posición, **un peso** (cuánto de esa capa hay ahí, de 0 a 1) y **un tono**
(la variación grande). El sombreador calcula, en cada píxel, si la capa se ve: compara el peso, interpolado entre los
vértices, con un umbral, y lo desplaza con un ruido que sale de la posición en la escena y con el brillo de la propia
textura. El resultado es un borde irregular y nítido, no un fundido.

El ruido es una textura pequeña que se repite, generada por código al arrancar con una semilla fija.

### 3. Los pesos se calculan en el cliente, en código puro

Los pesos de cada vértice salen del terreno del tile y de sus ocho vecinos, con funciones puras que se prueban sin
navegador. La prioridad entre terrenos es una lista fija. Un terreno de más prioridad se pinta sobre el vecino de menos,
nunca al revés, y entra en él menos de medio tile: el centro de un tile es siempre de su terreno.

El borde de un chunk necesita los tiles del vecino. Mientras el vecino no ha llegado, ese borde se pinta sin mezcla, y
se rehace cuando llega.

### 4. Las texturas del suelo van con pérdida y a densidad 1

Las texturas del suelo son ficheros WebP con pérdida, de 512 × 512, uno por textura, que escribe Blender desde
`tools/art`. No llevan transparencia. Los atlas de recortes (unidades, edificios, adornos) siguen como PNG.

Van en el índice de `apps/web/public/art/` con su procedencia, como cualquier atlas, y cuentan en los dos topes de peso.

### 5. Sin texturas, las mismas capas con texturas pintadas por código

Si las imágenes están apagadas o una textura no llega, el cliente pinta esa textura por código en un lienzo y la usa en
las mismas capas. Si el navegador no puede con el sombreador, el suelo cae a los rombos lisos de siempre.

## Consecuencias

- **El cliente gana un sombreador propio,** escrito para WebGL, que es el motor que PixiJS elige por defecto. Con otro
  motor el suelo cae al respaldo de los rombos. Es el primer sombreador a mano del proyecto y lo que haya en él no lo
  prueban los tests: se repasa en el navegador.
- **Más mallas por chunk:** una por textura presente, en vez de una. El coste se mide con los fps pendientes de
  [SPEC-WORLD-SPRITES](../specs/world-sprites.md) §4.10.
- **Lo que decide el sombreador no está en el código puro.** Los tests cubren los pesos, la prioridad y los límites; la
  forma exacta del borde depende del ruido y sólo se ve.
- **La frontera invade siempre hacia el terreno de menor prioridad.** El borde no cae en la arista del tile: queda algo
  dentro del vecino. Es dibujo; el tile sigue siendo el del servidor.
- **Un segundo formato de imagen en el repo.** El WebP con pérdida no vale para lo que lleva transparencia o bordes
  nítidos, y no se usa ahí.
- **El borde de un chunk se pinta dos veces** cuando llega su vecino: una sin mezcla y otra con ella.

## Alternativas consideradas

- **Un sombreador que lo decide todo por píxel,** leyendo el terreno de una textura de índices por chunk y calculando los
  vecinos en la GPU. Una sola malla por chunk y fronteras más finas, pero toda la regla viviría en el sombreador, sin
  tests, y sería mucho más código a mano en un lenguaje que el proyecto no usa.
- **Hornear cada chunk a una imagen** en el cliente. No pide sombreador, pero un chunk de 32 × 32 tiles son 2048 × 1024
  píxeles: con 25 chunks cargados, más de 200 MB de memoria de vídeo, y un tirón al componer cada uno.
- **Tiles de transición pintados de antemano** (los juegos de 16 o de 47 piezas del género). No piden sombreador, pero
  la pieza depende de la pareja de terrenos y de dónde cae en la textura repetida: son miles de piezas, o una textura
  por tile, que es volver al mosaico.
- **PNG con paleta y subir el tope de descarga a 6 MB.** Sin formato nuevo, a cambio de 1,7 MB más en cada arranque.
- **Texturas de 256 × 256.** Caben justas como PNG, pero se repiten cada cuatro tiles.
- **Generar las texturas en el cliente y no descargarlas.** Sin peso, pero el mismo generador en dos lenguajes y fuera
  del registro de procedencia. Queda sólo como respaldo (§5), con un dibujo más simple.
