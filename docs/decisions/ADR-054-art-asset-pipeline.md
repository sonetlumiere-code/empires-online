# ADR-054: Las imágenes del cliente se generan con Blender por script y se versionan

Propósito: cerrar el pipeline de assets que [ADR-005](ADR-005-pixijs-renderer.md) dejó como «TBD (fuera de MVP)», para
los sprites de imagen de [SPEC-WORLD-SPRITES](../specs/world-sprites.md).

| Campo | Valor |
|---|---|
| **Estado** | **Aceptado** |
| **Fecha** | **2026-12-23** |
| Ámbito | `tools/art` (la herramienta), `apps/web/public/art` (lo que genera), `apps/web/src/render/art` (quien lo carga) |
| Índice | [README.md](README.md) |
| Relacionados | [ADR-005](ADR-005-pixijs-renderer.md) (PixiJS, el tile de 64 × 32 y los atlas de texturas) |

---

## Contexto

Todo el arte del cliente se dibuja por código sobre un lienzo al montar la escena
([SPEC-WORLD-LOOK](../specs/world-look.md)). Se lee, pero no da volumen ni luz. La persona usuaria pidió el 2026-12-23
el aspecto de los RTS históricos isométricos clásicos, y ese aspecto sale de una técnica: modelos 3D convertidos en
imágenes 2D con una cámara y una luz fijas, con la sombra y el color del jugador en capas aparte.

Las restricciones son las del proyecto: una persona con agentes y sin artista; el arte tiene que ser propio; la CI no se
toca sin visto bueno; el cliente tiene que seguir funcionando sin ninguna imagen. Producto decidió ese día (Q1 y Q2 de la
spec) hacer las imágenes con Blender por script, con modelos hechos por código.

## Decisión

### 1. Las imágenes salen de modelos 3D, con Blender sin interfaz

Un script de Python de Blender, versionado en `tools/art/`, construye los modelos, los anima y genera cada dirección y
cada fotograma. No hay ficheros `.blend` hechos a mano: la fuente de una imagen es texto.

### 2. Una escena fija para todo

Cámara ortográfica a 30° de elevación y 45° de giro, calibrada para que un tile del mundo salga como el rombo de 64 × 32
de ADR-005, y generada al doble de densidad. Luz desde la izquierda. Cada imagen se genera en tres pases: el color, la
sombra y la máscara de la zona que lleva el color del jugador.

### 3. Lo generado se versiona

Los atlas (la imagen y su JSON de recortes y anclas) viven en `apps/web/public/art/` y entran en el repo. La CI y el
despliegue sólo los sirven: la herramienta corre en la máquina de desarrollo y en ningún otro sitio.

### 4. Cada atlas lleva su procedencia

Un registro en el repo dice, de cada atlas, de qué fuente sale, con qué herramienta y versión, cuándo y bajo qué
licencia. Los tests del cliente rechazan un atlas sin registro. Ninguna imagen sale de ficheros, capturas ni referencias
de otro juego.

### 5. El dibujo por código se queda como respaldo

El catálogo conserva el dibujo por código de cada nombre. Una imagen que falta o no carga no rompe la escena.

## Consecuencias

- **La herramienta es un requisito de quien genera arte, no de quien desarrolla.** Sin Blender se puede compilar, probar y
  desplegar; no se pueden regenerar las imágenes.
- **El repo gana ficheros binarios.** Cada regeneración de un atlas es un binario nuevo en el historial; el tope de tamaño
  por atlas lo fija la spec.
- **Lo generado no se comprueba en la CI.** Los tests validan los ficheros que hay (recortes, anclas, nombres,
  procedencia), no que el script los reproduzca; eso se repasa a mano con la hoja de contactos.
- **Dos versiones de Blender pueden dar píxeles distintos.** El registro de procedencia guarda la versión con la que se
  generó cada atlas.
- **La calidad de las figuras hechas por código es incierta.** Si el piloto de la spec no convence, cambia de dónde salen
  los modelos (Q2 de la spec), no este pipeline: un modelo de otro origen entra por la misma escena y los mismos pases.

## Alternativas consideradas

- **Generar las imágenes 2D con un modelo de imagen.** Barato y rápido, pero las direcciones y los fotogramas de una
  misma figura no casan entre sí, y no salen limpias la máscara del color del jugador ni la sombra.
- **Seguir sólo con el dibujo por código.** Sin dependencias ni binarios. Es lo que hay, y su techo es el motivo de esta
  decisión.
- **3D en tiempo real con cámara ortográfica.** Da zoom libre y no necesita atlas, pero es rehacer el render y revisar
  ADR-005, y animar cientos de figuras con esqueleto en un portátil es un riesgo que los sprites no tienen.
- **Modelos o sprites de terceros con licencia libre.** Rápido, pero con el estilo de otro, y las licencias con
  «compartir igual» obligan a publicar lo derivado. Queda como origen posible de modelos (Q2), no como pipeline.
- **Generar los atlas en la CI o al compilar.** Evita los binarios en el repo, pero mete Blender en la CI, que no se toca
  sin visto bueno, y alarga cada build.
