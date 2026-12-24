# ADR-055: La ciudad ocupa un bloque de 7 × 7 con nueve huecos, y un edificio se guarda por el ancla de su hueco

Propósito: fijar la huella de la ciudad y de sus edificios para [SPEC-CITY-SCALE](../specs/city-scale.md), que les da el
tamaño de los RTS históricos sin cambiar las reglas de la ciudad.

| Campo | Valor |
|---|---|
| **Estado** | **Aceptado** |
| **Fecha** | **2026-12-24** |
| Ámbito | `internal/domain/city`, `internal/domain/building`, `internal/game/simulation`, `internal/game/founding`, una migración de `buildings`; `apps/web` y `apps/bots` (la misma tabla de huecos) |
| Índice | [README.md](README.md) |
| Relacionados | [ADR-048](ADR-048-siege-engines-and-wall.md) (la muralla, en el tile del centro), [ADR-044](ADR-044-castle-shooting.md) (el castillo y su alcance), [ADR-054](ADR-054-art-asset-pipeline.md) (las imágenes) |

---

## Contexto

La ciudad es un bloque de 3 × 3 tiles: el centro urbano en el tile central y hasta ocho edificios, cada uno en un tile de
los de alrededor. Las unidades están en proporción con el género (un aldeano mide medio tile de alto), pero un edificio
de un tile queda pequeño a su lado, y dibujarlo más grande no lo arregla: ocho edificios de 2 × 2 no caben en 3 × 3
tiles. La persona usuaria pidió el 2026-12-24 edificios más grandes y eligió, entre cinco maquetas, el bloque de 7 × 7
(Q1 de la spec).

Todo el modelo parte de **un tile central**: la muralla es una fila en ese tile (ADR-048), el saqueo y la defensa miden
al centro, el anillo de nacimiento se define por desplazamientos desde él y la fundación mide distancias Chebyshev a él.
La fundación exige ya despejado un cuadrado de 7 × 7 alrededor de cada centro (`RN-CITY-003`).

## Decisión

### 1. El bloque es de 7 × 7, centrado en el tile del centro

El radio urbano pasa de 1 a 3 y el bloque se bloquea entero, como hoy. El anillo de nacimiento y de depósito pasa de 2 a
4 tiles del centro, con el mismo orden de desplazamientos.

### 2. Nueve huecos, cada uno con su ancla

Respecto al centro: el hueco central ocupa de −1 a +1 en los dos ejes (3 × 3); las cuatro esquinas, ±2 y ±3 en los dos
ejes (2 × 2); los cuatro lados, ±2 y ±3 en un eje y de −1 a +1 en el otro (3 × 2). El **ancla** de un hueco de alrededor
es su tile más cercano al centro: el desplazamiento vale 0 o ±2 en cada eje.

### 3. Un edificio es su ancla

`buildings.x, y`, `BuildingView.x, y` y `city.build { x, y }` llevan el ancla. No hay campo de huella: sale del centro de
la ciudad y del ancla, con una sola tabla que el servidor y el cliente comparten y un test contrasta. Encargar en un
tile que no es un ancla se rechaza como un sitio inválido. La muralla sigue siendo una fila en el tile del centro.

### 4. Las distancias se miden a las huellas

Golpear un edificio pide estar al alcance de **su hueco**; golpear la muralla, al alcance del **bloque**. El castillo
mide desde su hueco y su alcance pasa de 5 a 6, lo justo para cubrir el anillo de su ciudad desde cualquier hueco. El
radio de respuesta de los guardias, que se mide al centro, pasa de 4 a 6 por defecto: los mismos tres tiles de margen
desde el borde del bloque.

### 5. Fundar pide el bloque y su anillo

El cuadrado que tiene que estar despejado pasa de 7 × 7 a 9 × 9. La separación de 24 tiles entre centros no cambia.

### 6. Las ciudades que existen se migran en su sitio

Ningún centro se mueve. Una migración lleva cada ancla al doble de distancia de su centro, en su dirección; su vuelta la
deshace. Las anclas nuevas no chocan con las viejas ni entre ciudades, que están a 24 tiles o más.

## Consecuencias

- **El protocolo no cambia de forma, sí de significado.** `x, y` de un edificio pasa de «su tile» a «su ancla». Servidor y
  cliente se estrenan juntos; un cliente viejo encargaría en tiles que ya no son anclas y recibiría el rechazo.
- **Los huecos no son iguales.** Los lados miden 3 × 2 y las esquinas 2 × 2; un edificio de 2 × 2 va centrado en un lado.
- **Recolectar cuesta unos tiles más por viaje:** el bloque es mayor y el depósito está en un solo lado. Se mide.
- **Hay algo menos de sitios para fundar,** por el cuadrado despejado mayor.
- **Cambian los tests con distancias exactas a una ciudad** (recolección, saqueo, asedio, caravanas, asalto) y los bots,
  que colocan guardias y escoltas a distancias del centro que ahora caerían dentro del bloque.
- **El bloque de una ciudad vieja cae sobre terreno que estaba despejado al fundarla;** su anillo nuevo, no
  necesariamente. Se informa antes de migrar.

## Alternativas consideradas

- **Sólo dibujar los edificios más grandes.** No toca el servidor, pero a un tile de distancia se tapan entre sí y apenas
  ganan la mitad; el clic deja de coincidir con lo que se ve.
- **Huecos de 2 × 2 en un bloque de 6 × 6.** Todos los huecos iguales, pero el bloque no tiene tile central: la muralla,
  las distancias al centro y el anillo quedan desiguales entre un lado y el contrario.
- **Huecos de 3 × 3 en un bloque de 9 × 9.** Simétrico y más vistoso, pero el bloque se sale del terreno despejado de las
  ciudades que existen, los guardias dejarían de alcanzar el borde y el castillo y el depósito quedarían lejos.
- **Colocación libre, con edificios levantados por aldeanos.** Lo más cercano al género y lo más caro: rehace la ciudad,
  el asedio, la caída y los bots. Queda para otra decisión.
- **Un campo de huella en el protocolo.** Evita la tabla duplicada en el cliente, pero es un campo obligatorio nuevo para
  un dato que sale de dos que ya se mandan.
