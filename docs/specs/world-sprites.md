# Los sprites de imagen

Propuesta para que **el mundo tenga volumen y luz**: el catálogo aprende a pintar imágenes hechas con la técnica del
género, y un piloto de arte decide si esa manera de producirlas vale para todo el juego.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-WORLD-SPRITES` |
| Estado | Implemented (2026-12-29). Propuesta en `Draft` el 2026-12-23; la persona usuaria aceptó las siete recomendaciones de §10 ese día; en `main` desde la fusión `44eeb28`, con la CI en verde. Los fps de §4.10 se midieron el 2026-12-30; las imágenes se ven sin pedirlas desde ese día, por decisión de la persona usuaria. Falta lo anotado como sin comprobar en el navegador (milestones §E47). |
| Milestone | E47 Los sprites de imagen |
| Canon | §1.3 (el servidor es la única verdad), §19 (niveles de test) |
| Depende de | [world-look.md](world-look.md) |
| Decisiones | [ADR-005](../decisions/ADR-005-pixijs-renderer.md) sigue valiendo: PixiJS y el tile de 64 × 32. Dejó el pipeline de assets como «TBD»: lo fija [ADR-054](../decisions/ADR-054-art-asset-pipeline.md) (§4.2). No cambia el servidor, ni el protocolo, ni la base. |
| Reemplaza a | — (precisa [world-look.md](world-look.md): su Q4, cuatro direcciones, y dos exclusiones de su §2, los archivos de imagen y el zoom) |
| Invariantes | No asigna invariantes. Reglas nuevas: `RN-LOOK-007` a `RN-LOOK-014` (§4.11), que continúan la familia de [world-look.md](world-look.md). Cita [INV-SEC-001](../invariants/security.md#inv-sec-001) (§8). |

## 1. Objetivo

La persona usuaria pidió (2026-12-23) que el juego luzca como los RTS históricos isométricos clásicos. Una auditoría de
ese día (el render del cliente, las mecánicas, la técnica del género y el servidor) dejó esto sobre el aspecto:

- La base ya es la del género: proyección 2:1 y tile de 64 × 32. No hay que cambiarla.
- El dibujo por código de [world-look.md](world-look.md) se lee, pero tiene techo: no da volumen ni luz.
- El aspecto del género sale de una **técnica**, no de un estilo: modelos 3D convertidos en imágenes 2D con una cámara y
  una luz fijas, con la sombra y el color del jugador en capas aparte.
- El cliente no puede usarla hoy: un solo atlas pintado al arrancar, dos direcciones dibujadas, una copia de cada dibujo
  por dueño, la sombra dentro del dibujo y el zoom fijo.

Este slice hace dos cosas: que el cliente **pueda** pintar imágenes sin dejar de funcionar con el dibujo por código, y un
**piloto** pequeño que mide lo que cuesta y enseña cómo queda, antes de hacer el resto del arte.

## 2. Scope

**Entra** (en `apps/web` y en una carpeta de herramientas de arte; sólo el cliente):

- el catálogo con dos fuentes, dibujo por código o imagen, y varios atlas que se cargan después de arrancar (§4.1);
- la manera de producir las imágenes y su registro de procedencia (§4.2, §4.3);
- el color del jugador por máscara (§4.4), la sombra en su capa (§4.5), ocho direcciones (§4.6), la muerte y el cadáver
  (§4.7) y el zoom (§4.8);
- el piloto: un aldeano, una casa y un árbol (§4.9);
- la medida de los fps y del peso, antes y después (§4.10).

**No entra:**

- El servidor, el protocolo, la base y los bots; reglas, costes o tiempos.
- **El resto del arte:** las otras siete unidades, los otros edificios y el suelo. Depende del juicio del piloto (§4.9) y
  va en otro slice.
- El suelo con imágenes y las transiciones entre terrenos, que van juntos; la elevación; el orden de los árboles con las
  unidades; la silueta de una unidad tapada; proyectiles y partículas. **Precisión (2026-12-29).** El suelo y sus
  transiciones los hace [SPEC-GROUND](ground.md); lo demás sigue fuera. **Precisión (2026-12-30).** El orden de los
  árboles con las unidades y la silueta de la unidad tapada los hace [SPEC-FOREST-DECOR](forest-decor.md), que además
  rehace el árbol y el tocón del piloto y sube la opacidad de la capa de sombras del 34 % al 45 % (su Q6).
- Mirar al objetivo al golpear o al trabajar: el protocolo no dice a quién, y pediría un campo nuevo.
- La interfaz, el minimapa, el desplazamiento por los bordes y la selección de varias unidades.
- Las mecánicas que encontró la auditoría (colas de entrenamiento, órdenes de grupo, edificios colocados en el mapa,
  más recursos, niebla): cada una, su spec.
- Sonido, clima, día y noche, edificios distintos por civilización.

## 3. Actores

| Actor | Papel |
|---|---|
| Jugador | Ve el mundo y acerca o aleja la vista. Lo que puede hacer en el juego no cambia. |
| Cliente web | Dibuja lo que el servidor dice, con imágenes donde las hay; no decide nada. |
| Game Server | No cambia: manda las mismas vistas. |
| Herramienta de arte | Genera las imágenes en la máquina de desarrollo. No corre en la CI ni en producción. |

## 4. Modelo

### 4.1 El catálogo con dos fuentes

Una entrada del catálogo es hoy una función de dibujo. Pasa a ser una de dos cosas: esa función, o un recorte de un
atlas de imagen. La escena sigue pidiendo por nombre y no sabe cuál le toca.

- **Los atlas de imagen** son ficheros estáticos de `apps/web/public/art/`: una imagen por familia (un tipo de unidad, los
  edificios, los adornos) y, a su lado, un JSON con el recorte y el ancla de cada nombre.
- **La escena arranca como hoy**, con el atlas pintado por código, y pide los atlas de imagen después. Cuando uno llega,
  sus nombres pasan a pintarse con la imagen. Si no llega o falla, esos nombres se quedan con el dibujo por código.
- **Un tipo cambia entero o no cambia:** un aldeano usa imágenes sólo si tiene todas sus direcciones y animaciones.
- **Las mallas de adornos** de cada chunk dan hoy por hecho una sola textura: pasan a una malla por atlas.
- **El suelo** se queda en el atlas pintado por código en este slice (§2).

### 4.2 Cómo se hacen las imágenes

La técnica del género, con herramientas libres y fuentes que caben en el repo (Q1, Q2;
[ADR-054](../decisions/ADR-054-art-asset-pipeline.md)):

- **Una escena fija** para todo: cámara ortográfica a 30° de elevación y 45° de giro, calibrada para que un tile salga
  como un rombo de 64 × 32; luz desde la izquierda, como en la Q1 de [world-look.md](world-look.md).
- **Densidad 2:** cada imagen se genera al doble (un tile, 128 × 64 píxeles), como el atlas de hoy. Así se ve nítida en
  pantallas de densidad 2 y al acercar la vista.
- **Tres pases por imagen:** el color, la sombra y la máscara del color del jugador.
- **Un script sin interfaz**, versionado en `tools/art/`, que construye los modelos, los anima, genera cada dirección y
  fotograma y los empaqueta en el atlas con su JSON. Los modelos se hacen por código: la fuente es texto y se revisa
  como el resto del repo.
- **Los atlas generados se versionan.** La CI no tiene la herramienta y no se toca: sólo sirve los ficheros.
- **Una hoja de contactos** por tipo, que genera el mismo script, para repasar todas las direcciones y fotogramas de un
  vistazo.

El riesgo está en las figuras: una casa o un árbol hechos por código salen bien; un cuerpo que anda y tala, no se sabe.
Es lo que el piloto tiene que contestar (§4.9).

### 4.3 El original y la procedencia

Sigue valiendo §4.2 de [world-look.md](world-look.md): diseño propio, con el género y la historia como referencia. Con
imágenes se añade:

- No se abren, extraen ni usan como referencia ficheros, capturas ni recortes de ningún juego, tampoco para generar.
- Ningún modelo ni textura de terceros entra sin una licencia que lo permita, y en este slice no entra ninguno (Q2).
- Cada atlas lleva su procedencia en un registro del repo: de qué fuente sale, con qué herramienta y versión, cuándo y
  bajo qué licencia.

### 4.4 El color del jugador

Una imagen lleva al lado su máscara en gris: la zona que cambia con el dueño (la ropa, el tejado, la enseña). La escena
pinta la imagen y, encima, la máscara teñida con el color del dueño. Se acaba la copia por dueño de cada dibujo.

Los colores siguen siendo los dos de hoy, el propio y el ajeno. Con máscara, pintar más (por jugador, por clan o por
pacto) pasa a ser una decisión de producto y no una cuenta de dibujos; no entra aquí. La peana, redonda la propia y en
rombo la ajena, se queda: es la señal que no es el color (`RN-LOOK-004`).

### 4.5 La sombra

Las sombras de las imágenes van en una capa propia, debajo de las unidades y los edificios, con la transparencia puesta
en la capa y no en cada sombra: dos sombras que se cruzan no oscurecen el doble. Los dibujos por código conservan la suya.

### 4.6 Ocho direcciones

El servidor mueve cada unidad por pasos de una casilla en ocho sentidos, y cada uno se ve en la pantalla como una
dirección distinta. La unidad mira en la del paso que está dando; parada, en la última. Se generan cinco y las otras tres
son su espejo.

Al golpear o trabajar mira hacia donde venía: el cliente no sabe a quién golpea (§2). Las unidades que siguen con dibujo
por código conservan sus cuatro direcciones.

### 4.7 Animaciones, muerte y cadáver

Para el aldeano del piloto:

| Qué | Cuándo | Fotogramas por dirección |
|---|---|---|
| Reposo | sin movimiento ni tarea | 1 |
| Andar | hay movimiento | 8 |
| Andar con carga | `carrying > 0` | 8 |
| Talar y picar | `WORKING` | 8 |
| Morir | `entity.despawn` con `DEAD` | 6, y el cadáver |

El fotograma sigue saliendo del reloj del servidor (`RN-LOOK-003`). Al morir, la unidad cae en unos 600 ms y deja un
cadáver que se desvanece en 10 s. El cadáver es adorno del cliente: no es una entidad, no se selecciona, no tapa clics y
desaparece si se sale de la vista. Con `prefers-reduced-motion` la caída se queda, porque informa (`RN-LOOK-006`).

**Precisión (2026-12-25).** [SPEC-UNIT-SPRITES](unit-sprites.md) rehace el aldeano y trae las otras siete unidades que §2
dejaba fuera: añade el golpe, el pico y la carga de piedra, y los restos de cada tipo (su §4.3 y §4.5).

### 4.8 El zoom

Con la rueda, o con `+` y `−`, en pasos fijos entre 0,5 y 2, el rango que ya prevé
[frontend.md](../architecture/frontend.md) §6.4. El punto bajo el cursor no se mueve al cambiar de paso.

- A 2 las imágenes siguen nítidas, por la densidad (§4.2). Por debajo de 1 los atlas llevan sus reducciones.
- **El zoom no enseña más mundo del que hay.** El servidor manda 5 × 5 chunks alrededor de la vista; en una ventana muy
  grande, el paso más lejano enseñaría el borde vacío. El mínimo se acota con el tamaño de la ventana.
- El clic y el culling ya cuentan con el zoom en sus fórmulas; hoy sólo se ejercen a 1.
- El zoom no se guarda: al recargar vuelve a 1.

### 4.9 El piloto y su juicio

Tres tipos, que cubren lo difícil (un cuerpo animado), lo que da el volumen (un edificio) y lo que más se ve (el bosque):

| Tipo | Qué lleva |
|---|---|
| Aldeano | Ocho direcciones y las animaciones de §4.7, con máscara y sombra. |
| Casa | En obras (tres tramos), entera, con daño y en ruinas, con máscara y sombra. |
| Árbol | Cuatro variantes, con sombra, y su tocón. |

Las imágenes nacen **apagadas**: el juego se ve como hoy hasta que se encienden con un interruptor de la dirección de la
página. Un aldeano con volumen entre guerreros dibujados por código no es algo que deba encontrarse un jugador.

Al terminar, la persona usuaria mira el piloto en el navegador y la hoja de contactos, con tres datos delante: las horas
que costó cada tipo, lo que pesa y los fps. Y decide: seguir así con el resto del arte, cambiar de dónde salen los modelos
(Q2) o quedarse con el dibujo por código. Esa decisión abre, o no, el slice del resto.

### 4.10 El rendimiento y el peso

- **Antes:** la medida que [world-look.md](world-look.md) §4.6 dejó pendiente, en sus dos casos (una ciudad y una pelea
  con 200 unidades a la vista), con el panel del navegador visible.
- **Después:** los mismos dos casos con las imágenes encendidas, a zoom 1 y a 0,5.
- **El peso:** cada atlas, 2048 × 2048 como mucho; lo que se descarga para el piloto, medido y con tope (Q6).

**Precisión (2026-12-25).** Los 3 MB de la Q6 eran del piloto. Con las ocho unidades,
[SPEC-UNIT-SPRITES](unit-sprites.md) (su Q5) los cambia por dos topes: 12 MB en el repo para todo el arte de imagen y
4 MB de descarga con una ciudad propia en pantalla, con los atlas de unidades pedidos cuando hacen falta. **Precisión (2026-12-30).** El de
descarga pasa a 5 MB ([SPEC-BUILDING-VARIANTS](building-variants.md) Q7).

**Medida (2026-12-30).** MacBook Pro con M1 Pro, pantalla de 120 Hz, con batería; panel del navegador a la vista, web en
modo desarrollo, lienzo de 2880 × 1800 píxeles (1440 × 900 a densidad 2) y el arreglo de las siluetas de
[SPEC-FOREST-DECOR](forest-decor.md) §9.1 puesto. Cada fila son 1,8 s quieta y 1,5 s arrastrando la cámara, y sólo vale
si, con el juego parado, el navegador da 100 fps o más antes y después (con el panel oculto baja a uno o dos). El coste es
dibujar un fotograma y esperar a la GPU, sin el tope de la pantalla. La pelea son 200 unidades de los ocho tipos,
inyectadas en la escena.

| Sitio | Zoom | Fps con imágenes | Fps por código | Fps antes de E46 (`bd811f6`) | Coste con imágenes | Coste por código | Coste antes de E46 |
|---|---|---|---|---|---|---|---|
| La ciudad propia | los cinco | 120 | 120 | 120 (a 1) | 4,0-4,9 ms | 2,2-4,1 ms | 2,0-3,2 ms |
| Una ciudad amurallada en un bosque | los cinco | 120 | 120 | 120 (a 1) | 4,7-6,9 ms | 2,9-3,9 ms | 2,3-2,8 ms |
| Bosque denso | los cinco | 120 | 120 | 120 (a 1) | 5,0-6,7 ms | 3,3-3,8 ms | 2,0-2,8 ms |
| 200 unidades | 0,5 y 1 | 120 | 120 | 120 (a 1) | 4,9-5,0 ms | 2,6-2,7 ms | 2,2-2,3 ms |

- **Arrastrando** se queda entre 118 y 120 fps en las tres; lo peor, a zoom 0,5 en la ciudad, un fotograma o dos lentos
  por pasada, de hasta 42 ms con imágenes y 24 ms por código, cuando entran chunks.
- **Qué pesa** con imágenes (a 2880 × 1400, antes del arreglo): las siluetas, 2,0 a 2,3 ms; la capa de sombras, 1,1 ms;
  las filas de adornos, de 0,2 ms en prado a 1,7 ms en bosque a zoom 0,5; todo el suelo por capas, de 0,1 a 0,3 ms.
- **La Q6 se cumple en esta Mac:** 60 fps con una ciudad a la vista, y los mismos fps que el dibujo por código y que
  antes de E46 en los dos casos. El tope de 120 Hz esconde que un fotograma con imágenes cuesta hasta el doble: en un
  equipo mucho más lento la diferencia se vería, y ahí no se ha medido.

### 4.11 Reglas

| ID | Regla |
|---|---|
| `RN-LOOK-007` | Una entrada del catálogo es un dibujo por código o una imagen, y la escena no los distingue. Si la imagen no llega o falla, se pinta el dibujo por código de ese nombre y se registra una vez. |
| `RN-LOOK-008` | Un tipo usa imágenes sólo si las tiene todas: sus direcciones, sus animaciones y sus estados. Dentro de un tipo no se mezclan. |
| `RN-LOOK-009` | El color del dueño de una imagen sale de su máscara teñida, no de una copia por dueño. |
| `RN-LOOK-010` | La dirección sale del paso en curso del movimiento que manda el servidor: una de ocho. Parada, la última. |
| `RN-LOOK-011` | El cadáver aparece sólo tras `entity.despawn` con `DEAD`; no se selecciona, no tapa clics y se va solo. |
| `RN-LOOK-012` | El zoom no enseña más mundo del que el servidor manda: el paso más lejano se acota con el tamaño de la ventana. |
| `RN-LOOK-013` | Todo atlas de imagen tiene su procedencia registrada (fuente, herramienta y versión, fecha, licencia). Un atlas sin registro no pasa los tests. |
| `RN-LOOK-014` | Las imágenes están apagadas mientras nadie las encienda: sin el interruptor, la escena es la de hoy. |

`RN-LOOK-001` a `RN-LOOK-006` siguen valiendo.

**Precisión (2026-12-25).** [SPEC-BUILDING-SPRITES](building-sprites.md) (Q5, `RN-LOOK-023`) decide que las imágenes se
vean sin pedirlas en cuanto se midan los fps de §4.10; hasta entonces `RN-LOOK-014` sigue como está.
**Precisión (2026-12-30).** Medidos y encendidas: se ven sin parámetro, y `?arte=codigo` las apaga.

## 5. Errores

Ninguno nuevo en el protocolo. En el cliente, un atlas que no llega o no se puede leer no es un error para el jugador: sus
nombres se pintan por código (`RN-LOOK-007`).

## 6. Eventos y contratos de red

Ninguno: los mensajes no cambian. La dirección, la animación y el cadáver salen de lo que el servidor ya manda (el
movimiento, el estado y el motivo del `entity.despawn`).

## 7. Persistencia

| Pregunta | Respuesta |
|---|---|
| ¿Qué es autoritativo en RAM del game server? | Nada nuevo. |
| ¿Qué se persiste inmediatamente? | Nada nuevo. |
| ¿Qué se persiste eventualmente? | Nada nuevo. |
| ¿Qué es reconstruible y no se persiste? | Los atlas de imagen son ficheros estáticos que se regeneran con el script; el atlas por código se pinta al montar la escena. El zoom y los cadáveres viven sólo en la pestaña. |

## 8. Invariantes

No asigna invariantes: el cliente sólo dibuja ([INV-SEC-001](../invariants/security.md#inv-sec-001)).

## 9. Tests esperados

| Nivel | Qué |
|---|---|
| Unit (Vitest, `apps/web/src/render/art`) | La fuente de cada nombre y el respaldo cuando el atlas falta o falla (`RN-LOOK-007`); un tipo incompleto no usa imágenes (`RN-LOOK-008`); la máscara y el tinte por dueño (`RN-LOOK-009`); el interruptor apagado deja el catálogo de hoy (`RN-LOOK-014`). |
| Unit (Vitest, `apps/web/src/render/art`) | Cada JSON de atlas que hay en el repo: recortes dentro de la imagen y sin solaparse, anclas, todos los nombres que su tipo necesita, y su fila en el registro de procedencia (`RN-LOOK-013`). |
| Unit (Vitest, `apps/web/src/render`) | La dirección de ocho desde el movimiento, y la última al parar (`RN-LOOK-010`); el ciclo del cadáver con un reloj falso (`RN-LOOK-011`); los pasos del zoom, su tope según la ventana (`RN-LOOK-012`), el punto fijo bajo el cursor y el clic a cada paso. |
| Scripts (`node --test`) | El empaquetado y la validación del JSON, si se hacen en Node. |
| En vivo | La medida de §4.10 y el repaso en el navegador del piloto encendido y apagado. La generación de las imágenes no corre en la CI: se repasa con la hoja de contactos. |

### 9.1 Precisiones de la implementación (2026-12-23)

**El catálogo y los atlas.**

- **El interruptor** (`RN-LOOK-014`) es `?arte=imagen` en la dirección de la página. Sin él no se crea la capa de sombras
  ni se pide ningún fichero. **Precisión (2026-12-30).** Eso vale ahora sólo con `?arte=codigo` (`RN-LOOK-023`).
- **Los ficheros** de `apps/web/public/art/`: `index.json` lista los atlas con su procedencia; cada atlas es un PNG y un
  JSON con sus recortes, todo en píxeles de la imagen y a densidad 2. Un recorte lleva su ancla y, si los tiene, la
  esquina de su máscara (del mismo tamaño) y el recorte de su sombra.
- **Los nombres** de imagen son `img.unit.<TIPO>.<dirección>.<animación>.<n>`, `img.building.house.<estado>`,
  `img.decor.tree.<v>` e `img.decor.stump.<v>`. Lo que cada tipo necesita para estar completo (`RN-LOOK-008`) vive en un
  solo sitio, `imageNames.ts`: el aldeano, 155 nombres; la casa, seis; el árbol y el tocón, cuatro cada uno.
- **El ancla puede caer fuera del recorte:** al caer, los pies del aldeano quedan un par de píxeles por debajo de su caja.
  La validación pide el ancla a menos de una caja de su recorte.
- **Los recortes no se solapan,** tampoco los de máscaras y sombras: un empaquetado que reutilizara recortes iguales no
  pasaría la validación.
- **Los tests de los ficheros reales** (`publicArt.test.ts`) piden además que la fuente de la procedencia exista en el repo
  y que el total no pase de 3 MB (Q6). El empaquetado se hace en el script de Blender, no en Node: no tiene tests
  propios, y lo que genera lo validan éstos.
- **Precisión (2026-12-25).** Con [SPEC-UNIT-SPRITES](unit-sprites.md) el aldeano necesita 235 nombres y hay siete
  tipos de unidad más; los atlas de unidades llevan `unitType` en el índice, se piden cuando hacen falta y van con
  paleta de 256 colores; y el tope ya no son 3 MB sino los dos de su Q5 (su §9.1).

**El color, la sombra y las direcciones.**

- **La máscara** llega con grises de 0,9 como mucho en lo iluminado: el azul y el rojo salen algo más oscuros que los de la
  paleta. Las obras de la casa no llevan máscara.
- **La casa** lleva encima de la imagen una enseña pequeña pintada por código, con la forma de siempre (cola de golondrina
  la propia, triangular la ajena): sin ella sólo el color diría de quién es (`RN-LOOK-004`). Queda para el juicio del
  piloto.
- **La capa de sombras** va sobre el territorio y bajo los adornos y las entidades. Cada sombra se pinta opaca y la capa
  entera se funde una vez, al 34 % (**Precisión (2026-12-30).** al 45 % desde [SPEC-FOREST-DECOR](forest-decor.md), Q6), con un único filtro del tamaño de la vista. Las sombras de los árboles van en la
  misma capa, no en su malla: con la opacidad en la malla, dos árboles juntos oscurecían el doble.
- **La sombra de las direcciones en espejo** no es el espejo de la otra: se genera con la figura girada y se pinta sin
  espejar, para que caiga siempre hacia la derecha.
- **Andar** son 75 ms por fotograma: un ciclo por tile a la velocidad del aldeano. Con `prefers-reduced-motion`, un
  fotograma fijo.
- **Un aldeano parado con carga** se pinta en reposo y no enseña el fardo: la animación de carga es la de andar.
- **En las direcciones en espejo** el hacha y el tronco cambian de mano.

**El zoom.**

- **Los pasos** son 0,5 · 0,75 · 1 · 1,5 · 2. Con la rueda no se mueve el punto bajo el cursor; con `+` y `−`, el centro.
- **La rueda va por gestos:** 50 px acumulados dan un paso y el resto del gesto se ignora hasta una pausa de 200 ms, para
  que la inercia de un trackpad no salte varios.
- **El tope** (`RN-LOOK-012`): un paso por debajo de 1 sólo se ofrece si las esquinas de la vista caben en los 5 × 5 chunks
  del servidor, esté donde esté el centro en su chunk. El radio, 2, está fijado en el cliente: el protocolo no lo manda.
  En una ventana de 1920 × 1080 no se ofrece el 0,5. De 1 en adelante se ofrecen siempre.
- **Los nombres de las ciudades y la cuenta atrás** conservan su tamaño en pantalla a cualquier paso; lo demás escala con
  el mundo, y el HUD no.
- **Las reducciones** (mipmaps) se generan para el atlas por código y para los de imagen. El filtro de las sombras va a la
  resolución de la pantalla para no emborronarse a 2.
- **Un fallo en la primera prueba en el navegador:** la escena escalaba su contenedor raíz sin multiplicar por el zoom la
  posición de la cámara, y un paso de rueda mandaba la vista fuera del mundo. A zoom 1, el único que había, daba lo
  mismo. Está en `rootTransform`, con su test contra `worldToScreen` a cada paso.

**La herramienta de arte.**

- **Blender 5.3.1.** El sol está a 48° de elevación y girado 15°: la sombra cae a la derecha y un poco hacia el fondo.
- **El PNG lo escribe el script a mano,** sin la gestión de color de Blender: regenerar un atlas da el mismo fichero byte a
  byte.
- **Las hojas de contactos** salen a `tools/art/out/contact/`, fuera del repo.

## 10. Decisiones de producto (2026-12-23)

La persona usuaria aceptó el 2026-12-23 las siete recomendaciones del agente. Cada fila deja la decisión (en negrita) y
las alternativas que se descartaron. Son decisiones de producto, no de ingeniería: cambiarlas es cambiar la spec.

| # | Pregunta | Decisión |
|---|---|---|
| Q1 | ¿Cómo se hacen las imágenes? | **Modelos 3D convertidos en imágenes con Blender, por script** (§4.2, [ADR-054](../decisions/ADR-054-art-asset-pipeline.md)). Blender es libre y gratuito; la decisión lleva el visto bueno para instalarlo en la máquina de desarrollo. Descartadas: generar las imágenes 2D con un modelo de imagen (las direcciones y los fotogramas no casan y no salen la máscara ni la sombra); seguir sólo con el dibujo por código (sin volumen); 3D en tiempo real (rehacer el render y revisar ADR-005). |
| Q2 | ¿De dónde salen los modelos? | **Hechos por código por el agente, sin descargar nada.** Es lo más incierto para las figuras: si el aldeano del piloto no convence, se vuelve a esta pregunta. Descartadas por ahora: modelos generados por un servicio de IA (hay que pagar y leer su licencia); packs con licencia libre (el estilo de otro). |
| Q3 | ¿En cuántas direcciones miran las unidades? | **Ocho (cinco generadas y tres en espejo), en las unidades con imágenes.** Cambia la Q4 de [world-look.md](world-look.md). Descartada: seguir con cuatro. |
| Q4 | ¿Qué entra en el piloto? | **Un aldeano, una casa y un árbol, apagados hasta que la persona los dé por buenos** (§4.9). Descartadas: sólo el aldeano y la casa; además el suelo (obliga a hacer ya las transiciones entre terrenos); encendido desde el primer día. |
| Q5 | ¿Entra el zoom? | **Sí, entre 0,5 y 2, por pasos** (§4.8). Descartadas: dejarlo para el slice de la interfaz y el minimapa; sólo acercar, de 1 a 2. |
| Q6 | ¿Qué rendimiento y qué peso se exigen? | **Lo de la Q5 de [world-look.md](world-look.md) (no ser peor que antes en los dos casos y 60 fps en el de una ciudad, en esta Mac) y 3 MB de descarga como mucho para el piloto.** Si no se llega, se anota y decide la persona. Descartada: sin tope de peso hasta ver el piloto. |
| Q7 | ¿Se mantiene el estilo B? | **Sí en la paleta apagada, la luz desde la izquierda y las sombras marcadas; el contorno fino se decide al ver el piloto.** Descartada: abrir otra vez la elección de estilo con muestras nuevas, antes del piloto. |

## 11. Documentos relacionados

- [world-look.md](world-look.md) — el catálogo, el atlas por código y las reglas `RN-LOOK-001` a `RN-LOOK-006`.
- [frontend.md](../architecture/frontend.md) §6.4 y §7 — la cámara y el zoom, la escena, el orden de dibujo y el presupuesto.
- [ADR-005](../decisions/ADR-005-pixijs-renderer.md) — PixiJS y el tile de 64 × 32.
- [ADR-054](../decisions/ADR-054-art-asset-pipeline.md) — cómo se generan y se versionan las imágenes.
