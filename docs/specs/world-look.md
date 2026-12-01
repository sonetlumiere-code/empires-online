# El aspecto del mundo

Propuesta para que **el mapa se lea y parezca vivo**: terreno, edificios y unidades con dibujo propio y animación, hechos
por código en el cliente, antes de las primeras partidas de prueba de la persona usuaria.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-WORLD-LOOK` |
| Estado | Draft (2026-12-01). Espera las decisiones de producto de §10; nada se implementa hasta entonces. |
| Milestone | E46 El aspecto del mundo (se abre al aceptarla) |
| Canon | §1.3 (el servidor es la única verdad), §19 (niveles de test) |
| Depende de | [economy-forest.md](economy-forest.md), [economy-stone.md](economy-stone.md), [civilization-units.md](civilization-units.md), [siege-engines.md](siege-engines.md), [assault-map.md](assault-map.md), [city-fall.md](city-fall.md) |
| Decisiones | [ADR-005](../decisions/ADR-005-pixijs-renderer.md) sigue valiendo. Sin ADR nuevo: no cambia el servidor, ni el protocolo, ni la base. |
| Reemplaza a | — |
| Invariantes | No asigna invariantes. Reglas nuevas propuestas: `RN-LOOK-001` a `RN-LOOK-006` (§4.7). Cita [INV-SEC-001](../invariants/security.md#inv-sec-001) (§8). |

## 1. Objetivo

La primera sesión como jugador nuevo (2026-12-01, [milestones.md](../roadmap/milestones.md), «Arreglo de la pantalla»)
encontró un mapa que no se lee. Todo es `Graphics` sin imágenes (`apps/web/src/render/scene.ts`):

- el terreno son rombos de color liso: un tile de bosque entero no tiene árboles;
- el aldeano es un círculo y el guerrero un rombo; las demás unidades, siluetas simples;
- trabajar y atacar sólo cambian el borde de la unidad, y las unidades se deslizan entre tiles.

La persona usuaria pidió texturas, gráficos y animaciones antes de jugar, con los RTS históricos isométricos como
referencia de género, y eligió el **dibujo por código** (2026-12-01).

## 2. Scope

**Entra** (en `apps/web`, sólo el cliente):

- un catálogo de dibujos por nombre, generados por código al arrancar (§4.1);
- el terreno, los recursos y los edificios (primera entrega, §4.3);
- las unidades, sus animaciones y los efectos (segunda entrega, §4.4, §4.5);
- la medida de los fps, antes y después (§4.6).

**No entra:**

- El servidor, el protocolo, la base y los bots; reglas, costes o tiempos.
- Archivos de imagen, paquetes o descargas. El catálogo deja sitio para sustituir un dibujo por una imagen más adelante.
- Sonido, interfaz nueva, zoom, clima, día y noche, retratos.
- Edificios distintos por civilización (Q3) y la orientación al empezar (objetivos, costes, leyenda): otra spec.

## 3. Actores

| Actor | Papel |
|---|---|
| Jugador | Ve el mundo. Lo que puede hacer no cambia. |
| Cliente web | Dibuja lo que el servidor dice; no decide nada. |
| Game Server | No cambia: manda las mismas vistas. |

## 4. Modelo

### 4.1 El catálogo

Un módulo (`apps/web/src/render/art/`) con un dibujo por nombre: `house`, `villager.chop.2`… Cada uno es una función pura
sobre un `CanvasRenderingContext2D`, con su tamaño, su ancla y sus colores de una paleta única. Al montar la escena se
pintan todos en **un solo lienzo** (atlas) y de ahí salen las texturas de Pixi. La escena pide dibujos por nombre y no
sabe cómo se hicieron: sustituir uno por una imagen es cambiar su entrada del catálogo.

Las variaciones (qué árbol, qué mata de hierba) salen de las coordenadas del tile, no de `Math.random`: el mismo tile se
ve igual siempre y para todos.

### 4.2 El original

El diseño es propio (Q6). La referencia es el género (vista isométrica, paleta natural, luz desde un lado, edificios con
volumen y color de equipo) y la historia: domus romana, ladrillo bizantino, adobe persa, casa larga nórdica. No se
redibujan ni se calcan sprites, edificios, unidades, iconos ni interfaz de ningún juego.

### 4.3 Terreno, recursos y edificios

- **Terreno:** hierba con variación, colina, montaña, agua con orilla y camino. Una malla por chunk con la textura del
  atlas, en vez de un `Graphics` con un rombo por tile.
- **Bosque y colina:** árboles y rocas según lo que queda en el tile (`remaining`), y tocones o cascotes al agotarse.
- **Edificios:** centro urbano, casa, taller, mercado, muralla y castillo, cada uno con su silueta, color de dueño, el
  andamio mientras está en obra y el daño según su vida.

### 4.4 Unidades

Cuerpo, herramienta o arma y color de dueño para los ocho tipos que existen: aldeano, guerrero, legionario, catafracto,
arquero a caballo, berserker, ariete y caravana. Miran hacia donde van (cuatro direcciones, Q4).

### 4.5 Animaciones

| Qué | Cuándo | Fotogramas |
|---|---|---|
| Andar | hay movimiento | 4 |
| Talar y picar | `WORKING` | 4 |
| Golpear | `ATTACKING` | 3 |
| Cargar | `carrying > 0` | el de andar, con el fardo |
| Recibir daño | baja la vida | destello de 150 ms |
| Morir | `entity.despawn` con `DEAD` | se desvanece en 600 ms |
| Obra | en construcción | por tramos de su plazo |
| Agua y estandarte | siempre | 3 |

El fotograma sale del reloj del servidor corregido, no de los fps. Con `prefers-reduced-motion` no se anima nada que sea
sólo adorno (agua, estandarte, balanceo); lo que informa se queda, con un fotograma fijo.

### 4.6 El rendimiento

Antes de tocar nada se miden los fps de la escena de hoy en el navegador, con el panel visible, en dos casos: una ciudad
y una pelea con 200 unidades a la vista. La medida de después no puede ser peor (Q5). El objetivo de 60 fps de
[frontend.md](../architecture/frontend.md) §7.6 nadie lo ha medido todavía.

### 4.7 Reglas

| ID | Regla |
|---|---|
| `RN-LOOK-001` | La escena pide cada dibujo por su nombre al catálogo; un nombre sin dibujo se pinta con la silueta de hoy y se registra, nunca se deja de pintar. |
| `RN-LOOK-002` | El mismo tile da siempre la misma variación: sale de sus coordenadas. |
| `RN-LOOK-003` | Lo que se dibuja sale sólo de lo que manda el servidor: un fotograma no adelanta un golpe, una carga ni una muerte. |
| `RN-LOOK-004` | El dueño se distingue por el color de equipo y por otra señal que no es el color. |
| `RN-LOOK-005` | El clic sigue mirando el tile y la unidad, no el dibujo: un árbol o un tejado alto no tapan lo de detrás. Con una unidad propia seleccionada, el tile bajo el cursor se marca. |
| `RN-LOOK-006` | Con `prefers-reduced-motion`, sólo se anima lo que informa. |

## 5. Errores

Ninguno nuevo. Si el navegador no puede crear el atlas, la escena usa las siluetas de hoy.

## 6. Eventos y contratos de red

Ninguno: los mensajes no cambian.

## 7. Persistencia

| Pregunta | Respuesta |
|---|---|
| ¿Qué es autoritativo en RAM del game server? | Nada nuevo. |
| ¿Qué se persiste inmediatamente? | Nada nuevo. |
| ¿Qué se persiste eventualmente? | Nada nuevo. |
| ¿Qué es reconstruible y no se persiste? | El atlas: se genera al montar la escena. |

## 8. Invariantes

No asigna invariantes: el cliente sólo dibuja ([INV-SEC-001](../invariants/security.md#inv-sec-001)).

## 9. Tests esperados

| Nivel | Qué |
|---|---|
| Unit (Vitest, `apps/web/src/render/art`) | Cada tipo de terreno, edificio, unidad y animación del juego tiene dibujo en el catálogo; el atlas no solapa dibujos; `RN-LOOK-001` y `RN-LOOK-002`. Las funciones de dibujo se prueban con un contexto falso que registra las órdenes. |
| Unit (Vitest, `apps/web/src/render`) | Qué fotograma toca para cada estado y hora (`RN-LOOK-003`, `RN-LOOK-006`); la dirección desde el movimiento; la obra y el daño por tramos. |
| En vivo | La medida de §4.6 y el repaso en el navegador de cada dibujo y animación. La CI no tiene navegador: el aspecto no se comprueba en ella. |

## 10. Preguntas de producto (pendientes)

Cada una con la recomendación del agente; **nada se acepta ni se implementa hasta que la persona usuaria decida**. Las
dos muestras de la Q1 (A, B y C; D, E y F) se enseñaron en el chat el 2026-12-01.

| # | Pregunta | Recomendación y alternativas |
|---|---|---|
| Q1 | ¿Qué estilo? | **D, pintado:** paleta natural, terrenos que se funden, volumen en muros y copas, y contorno fino. Es el que más se lee como un mundo y el más cercano al género. Cuesta que el borde de cada tile se ve menos: con un aldeano seleccionado, el tile bajo el cursor se marca (`RN-LOOK-005`). Alternativas: A, ilustrado (el más legible y sencillo); B, naturalista (D lo mejora); C, mosaico (el suelo compite con las unidades); E, acuarela y tinta (muy propio, pero con poco contraste entre hierba y bosque); F, píxel (muy legible y ligero, menos detalle al crecer). |
| Q2 | ¿En cuántas entregas? | **Dos: terreno, recursos y edificios; después, unidades y animaciones.** Se puede jugar desde la primera. Alternativa: una sola, más larga y sin nada que probar a medias. |
| Q3 | ¿Los edificios cambian con la civilización? | **No en este slice: una sola serie de edificios, con las unidades propias distintas.** Cuatro series multiplican por cuatro los dibujos antes de saber si gustan. Alternativa: sólo el centro urbano distinto por civilización. |
| Q4 | ¿En cuántas direcciones miran las unidades? | **Cuatro (dos dibujadas y dos en espejo).** Alternativas: ocho (el doble de dibujos, se nota poco a este tamaño); una (andan de lado). |
| Q5 | ¿Qué rendimiento se exige? | **No ser peor que hoy en los dos casos de §4.6, y 60 fps en el de una ciudad, en esta Mac.** Si hoy ya no llega a 60, se anota y decide la persona. Alternativa: sin medida. |
| Q6 | ¿Cuánto se parece a Age of Empires? | **En el género, no en el aspecto** (§4.2): mismas sensaciones de lectura y de mundo vivo, con diseño propio. Alternativas: un estilo alejado del género (C o E). Copiar su aspecto no es una opción. |

## 11. Documentos relacionados

- [frontend.md](../architecture/frontend.md) §7 — la escena, el orden de dibujo, el picking y el presupuesto.
- [assault-map.md](assault-map.md) — el estandarte y las marcas del asalto, que se conservan.
- [ADR-005](../decisions/ADR-005-pixijs-renderer.md) — PixiJS.
