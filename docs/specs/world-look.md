# El aspecto del mundo

Propuesta para que **el mapa se lea y parezca vivo**: terreno, edificios y unidades con dibujo propio y animación, hechos
por código en el cliente, antes de las primeras partidas de prueba de la persona usuaria.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-WORLD-LOOK` |
| Estado | Implemented (2026-12-30). Aceptada el 2026-12-01. Propuesta en `Draft` el mismo día; la persona usuaria eligió el estilo B entre seis y aceptó las otras cinco recomendaciones de §10. En `main` desde la fusión `4738e64`, con la CI en verde; los fps (Q5) se midieron y el repaso en el navegador se completó el 2026-12-30 (milestones §E46). |
| Milestone | E46 El aspecto del mundo |
| Canon | §1.3 (el servidor es la única verdad), §19 (niveles de test) |
| Depende de | [economy-forest.md](economy-forest.md), [economy-stone.md](economy-stone.md), [civilization-units.md](civilization-units.md), [siege-engines.md](siege-engines.md), [assault-map.md](assault-map.md), [city-fall.md](city-fall.md) |
| Decisiones | [ADR-005](../decisions/ADR-005-pixijs-renderer.md) sigue valiendo. Sin ADR nuevo: no cambia el servidor, ni el protocolo, ni la base. |
| Reemplaza a | — |
| Invariantes | No asigna invariantes. Reglas nuevas: `RN-LOOK-001` a `RN-LOOK-006` (§4.7). Cita [INV-SEC-001](../invariants/security.md#inv-sec-001) (§8). |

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

**Precisión (2026-12-23).** [SPEC-WORLD-SPRITES](world-sprites.md) trae los archivos de imagen y el zoom que aquí
quedaban fuera, y pasa a ocho las direcciones de las unidades que tengan imágenes (Q4). El dibujo por código de esta spec
sigue igual, con sus cuatro direcciones, y queda como respaldo de cada imagen.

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
  atlas, en vez de un `Graphics` con un rombo por tile. **Precisión (2026-12-29).** La orilla no llegó a hacerse aquí:
  la hace [SPEC-GROUND](ground.md), que cambia además el rombo por tile por una textura continua por terreno.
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

**Medida (2026-12-30).** En los dos casos, 120 fps antes (`bd811f6`) y después, el tope de la pantalla de esta Mac: la Q5
se cumple. Los números y el método, en [SPEC-WORLD-SPRITES](world-sprites.md) §4.10.

### 4.7 Reglas

| ID | Regla |
|---|---|
| `RN-LOOK-001` | La escena pide cada dibujo por su nombre al catálogo; un nombre sin dibujo se pinta con la silueta de hoy y se registra, nunca se deja de pintar. |
| `RN-LOOK-002` | El mismo tile da siempre la misma variación: sale de sus coordenadas. |
| `RN-LOOK-003` | Lo que se dibuja sale sólo de lo que manda el servidor: un fotograma no adelanta un golpe, una carga ni una muerte. |
| `RN-LOOK-004` | El dueño se distingue por el color de equipo y por otra señal que no es el color. |
| `RN-LOOK-005` | El clic sigue mirando el tile y la unidad, no el dibujo: un árbol o un tejado alto no tapan lo de detrás. |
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

### 9.1 Precisiones de la implementación (2026-12-01)

**Primera entrega: terreno, recursos y edificios.**

- **El catálogo** (`apps/web/src/render/art/catalog.ts`) tiene 100 dibujos: seis terrenos y cinco adornos con cuatro
  variantes, y siete edificios (la muralla son dos, detrás y delante) para cada dueño en cuatro estados: en obras, entero,
  con daño (vida de dos tercios o menos) y en ruinas (un tercio o menos). Cabe en una textura de 4096 a densidad 2.
- **El contorno** (Q1) lo llevan los edificios; el terreno, los árboles y las rocas, no.
- **La enseña** del dueño es azul y con cola de golondrina la propia, roja y triangular la ajena (`RN-LOOK-004`).
- **Los árboles** van dos por tile, por rodales frondosos o de pinos, con un orden suelto: la primera prueba en el juego
  dio un bosque que parecía camuflaje y, la segunda, pinos a rayas. Al talar no se mueven los que quedan.
- **Las unidades van siempre por delante de los árboles**, aunque estén detrás: si no, se pierden en el bosque.
- **La zona urbana** de cada ciudad (3 × 3) va sin árboles ni rocas: el mundo funda ciudades dentro del bosque y los
  edificios no se veían.

**Segunda entrega: unidades y animaciones.**

- **El catálogo** llega a 389 dibujos: los ocho tipos del protocolo, para cada dueño, de frente y de espaldas (las otras
  dos direcciones, en espejo), y sus fotogramas. El atlas pasa a 2048 de ancho; a densidad 2 cabe en 4096.
- **El dueño** (`RN-LOOK-004`) se ve por el color en la ropa o las armas y por la peana: redonda la propia, en rombo la ajena.
- **El fotograma** (`frames.ts`) sale de la hora del servidor y del id de la unidad, para que un grupo no marche al
  unísono. Andar manda sobre golpear y trabajar. El golpe es un ciclo de 1,5 s con descanso, como el intervalo del
  servidor, pero no marca el instante exacto de cada golpe, que el cliente no recibe (`RN-LOOK-003`).
- **La obra por tramos** mira lo que falta del plazo frente al de su tipo en el servidor. El rasgo de civilización lo
  alarga o lo acorta un 10 %, y no se tiene en cuenta: sólo mueve un poco el cambio de dibujo.
- **La muerte** se desvanece en 600 ms si el despawn es por `DEAD`; salir de la vista o guarnecerse, no.
- **La selección** es un anillo; con la silueta de antes, la unidad crecía.
- **Menos movimiento** (`RN-LOOK-006`): se quedan fijos el agua, el estandarte y la pose, en un fotograma que sigue
  diciendo qué hace la unidad. El desplazamiento, el destello y el desvanecido no se tocan: informan.

## 10. Decisiones de producto (2026-12-01)

La persona usuaria eligió el 2026-12-01 el estilo B tras ver dos muestras animadas (A, B y C; D, E y F; la recomendación
del agente era D) y aceptó la recomendación de las otras cinco. Cada fila deja la decisión (en negrita) y las alternativas
que se descartaron. Son decisiones de producto, no de ingeniería: cambiarlas es cambiar la spec.

| # | Pregunta | Decisión |
|---|---|---|
| Q1 | ¿Qué estilo? | **B, naturalista: paleta apagada, textura fina en el suelo, sombras marcadas y luz desde la izquierda, con un contorno fino en unidades y edificios** (la muestra de B no lo llevaba; sin él lo pequeño se pierde en la hierba). Descartadas: A, ilustrado (el más legible); C, mosaico (el suelo compite con las unidades); D, pintado (el recomendado; los bordes de los tiles se ven menos); E, acuarela y tinta (poco contraste); F, píxel (menos detalle al crecer). |
| Q2 | ¿En cuántas entregas? | **Dos: terreno, recursos y edificios; después, unidades y animaciones.** Se puede jugar desde la primera. Descartada: una sola. |
| Q3 | ¿Los edificios cambian con la civilización? | **No en este slice: una sola serie de edificios, con las unidades propias distintas.** Descartada: sólo el centro urbano distinto. |
| Q4 | ¿En cuántas direcciones miran las unidades? | **Cuatro (dos dibujadas y dos en espejo).** Descartadas: ocho; una. |
| Q5 | ¿Qué rendimiento se exige? | **No ser peor que hoy en los dos casos de §4.6, y 60 fps en el de una ciudad, en esta Mac.** Si hoy ya no llega a 60, se anota y decide la persona. Descartada: sin medida. |
| Q6 | ¿Cuánto se parece a Age of Empires? | **En el género, no en el aspecto** (§4.2): mismas sensaciones de lectura y de mundo vivo, con diseño propio. Descartada: un estilo alejado del género (C o E). Copiar su aspecto no es una opción. |

## 11. Documentos relacionados

- [frontend.md](../architecture/frontend.md) §7 — la escena, el orden de dibujo, el picking y el presupuesto.
- [assault-map.md](assault-map.md) — el estandarte y las marcas del asalto, que se conservan.
- [ADR-005](../decisions/ADR-005-pixijs-renderer.md) — PixiJS.
