# Especificaciones funcionales

Índice, plantilla obligatoria y ciclo de vida de las specs de Empires Online: aquí se define cómo se escribe una spec antes de escribir una sola línea de código.

## 1. Por qué existe este directorio

El canon técnico fija el proceso en su principio no negociable número 6, *Spec-Driven Development*:

```
Requirement → Specification → Invariants → Design → Implementation
            → Unit → Integration → Contract → Docs → Review
```

La especificación es el segundo eslabón y el único que produce un artefacto revisable **antes** de que exista
código. Un cambio de gameplay que no pase por una spec no tiene invariantes, y sin invariantes no hay forma de
saber si la implementación es correcta o simplemente no ha fallado todavía.

**Regla dura del proyecto:** *ninguna feature importante se implementa sin spec previa en estado `Accepted`.*
Una feature es importante si cumple al menos una de estas condiciones:

- introduce o modifica una tabla de PostgreSQL o una migración;
- introduce o modifica un tipo de mensaje del protocolo WebSocket v1;
- introduce o modifica un código de error estable del canon §16;
- introduce o modifica un invariante de dominio;
- cambia el orden de fases del tick o el modelo de persistencia;
- afecta a la autoridad del servidor sobre el estado (ownership, presencia, protección, resultados).

Lo que **no** requiere spec: refactors internos sin cambio observable, mejoras de logging, ajustes de formato,
tests adicionales sobre comportamiento ya especificado y correcciones de bugs que restauran el comportamiento
que la spec ya describía. En estos casos basta con la referencia a la spec vigente en el PR.

La Definition of Done del canon §19 exige `spec + invariantes + ADR si aplica + implementación + unit +
integration + contract + errores testeados + docs + logs/métricas + CI verde + sin violaciones de invariantes`.
La spec es la primera casilla, no la última.

## 2. Índice de especificaciones

Éstas son las sesenta y dos specs que existen hoy en el directorio. No hay ninguna más: si un documento cita una
spec que no aparece en esta tabla, la cita está rota.

| Spec | Archivo | Milestone | Estado | Alcance |
|---|---|---|---|---|
| Player | [player.md](player.md) | M2 Player & City | Implemented | Identidad, autenticación por ticket, alta y bootstrap atómico, Civilization y Global Faction, rasgos data-driven |
| City | [city.md](city.md) | M2 Player & City | Implemented | Ciudad, emplazamiento, zona urbana amurallada, población y límite por era, ownership |
| Presence & Protection | [presence.md](presence.md) | M5 Offline protection & Safe Zones | Implemented | Presencia de jugador en Redis, `presence_state` durable de la ciudad, cooldown de protección |
| Unit | [unit.md](unit.md) | M2 / M4 | Implemented | `units`, estados `IDLE`/`MOVING`/`GARRISONED`/`HIDDEN`/`DEAD`, `VILLAGER` |
| Movement | [movement.md](movement.md) | M4 Movement | Implemented | `unit.move`, A\*, polilínea temporizada, recuperación tras crash |
| Safe Zones | [safe-zones.md](safe-zones.md) | M5 Offline protection & Safe Zones | Implemented | Geometría de `safe_zones`, pertenencia de tiles y estado `HIDDEN` |
| Territory | [territory.md](territory.md) | M6 Territories | Implemented | `territories` y `territory_control`, resolución tile → territorio |
| Garrison | [garrison.md](garrison.md) | M7 Diplomacy foundation | Implemented | `garrisons`, entrada y salida, tratados con `allows_garrison` |
| WebSocket protocol v1 | [websocket-protocol.md](websocket-protocol.md) | M3 Realtime | Implemented | Envelopes, los 54 mensajes cliente→servidor y los 34 servidor→cliente, límites e idempotencia |
| Economía: madera | [economy-wood.md](economy-wood.md) | E1 Madera | Implemented | `city_stocks`, tarea de recolección `GATHER_WOOD` y estado `WORKING`, casa en la zona urbana, entrenamiento de aldeanos; primer slice después de M7 |
| Combate: incursión | [combat-raid.md](combat-raid.md) | E2 Incursión | Implemented | Unidad `WARRIOR`, orden `unit.attack`, resolución en la fase 4, HP, `DEAD` y botín; primera acción hostil; tope de la protección offline |
| Combate: respuesta automática | [combat-response.md](combat-response.md) | E3 Defensa | Implemented | Un `WARRIOR` parado responde a los golpes sobre él o sobre sus unidades cercanas, con correa y vuelta al puesto; protección simétrica del atacante |
| Economía: agotamiento del bosque | [economy-forest.md](economy-forest.md) | E4 Bosque | Implemented | Madera finita por tile de bosque en una capa aparte del terreno, regeneración, búsqueda del tile siguiente, fundación con bosque suficiente |
| Combate: saqueo | [combat-pillage.md](combat-pillage.md) | E5 Saqueo | Implemented | Un `WARRIOR` junto a la muralla enemiga roba madera del almacén golpe a golpe hasta un suelo y la lleva a casa; los guerreros de la ciudad defienden |
| Diplomacia en caliente | [diplomacy.md](diplomacy.md) | E6 Diplomacia | Implemented | Proponer, aceptar, rechazar, retirar y romper pactos de no agresión y alianzas desde el cliente; ruptura con preaviso y expulsión de las guarniciones al terminar una alianza |
| Registro de sucesos | [event-log.md](event-log.md) | E7 Registro | Implemented | Lo que otros te hicieron y lo que tus unidades hicieron solas, leído de `world_events`, agrupado y con un cursor de lo visto; la ventana «Mientras no estabas» |
| Combate: asedio | [combat-siege.md](combat-siege.md) | E8 Asedio | Implemented | Un `WARRIOR` junto a la muralla enemiga derriba una casa golpe a golpe; la ciudad pierde plazas y, por encima de su límite, conserva sus unidades pero no entrena |
| Economía: piedra | [economy-stone.md](economy-stone.md) | E9 Piedra | Implemented | Piedra en los tiles de colina con la misma orden que la madera, su agotamiento y regeneración, y el avance de una ciudad a la Edad de Bronce pagando madera y piedra |
| Comercio | [trade.md](trade.md) | E10 Comercio | Implemented | Tratos «doy esto, pido aquello» entre dos ciudades con un tratado vigente, entregados en el acto en una transacción que mueve los dos almacenes; el tratado `TRADE` como primer escalón de la diplomacia |
| Avisos en vivo | [live-notices.md](live-notices.md) | E11 Avisos | Implemented | `event_log.notice`: lo que les pasa a tus unidades fuera de la vista (muertes, y lo que matan, saquean o derriban solas), avisado en el HUD en el tick en que pasa, sin `id` y sin tocar el registro |
| Conquista de territorio | [territory-conquest.md](territory-conquest.md) | E12 Conquista | Implemented | `unit.claim`: un guerrero planta el estandarte y, si aguanta, el territorio cambia de manos; +5 de población por territorio conquistado, la capital intocable, reclamar lo ajeno es hostil y avisa al dueño |
| Civilizaciones | [civilizations.md](civilizations.md) | E13 Civilizaciones | Implemented | La civilización se elige al registrarse y no cambia; sus rasgos, en enteros por mil, cambian la velocidad de las unidades, la de obras y entrenamiento, la vida de las casas, el botín y el tiempo de recolección |
| Bienes de civilización | [civilization-goods.md](civilization-goods.md) | E14 Bienes | Implemented | Un bien por civilización (vino, seda, especias, pieles) que sólo elabora su taller con `city.craft`; la Edad de Hierro pide 60 bienes ajenos, así que para progresar hay que comerciar |
| Caravanas | [caravans.md](caravans.md) | E15 Caravanas | Implemented | Cada trato aceptado sale en dos caravanas, una por sentido, que recorren el mapa hasta la otra ciudad; un guerrero que mata una caravana la captura con su carga y se la lleva a su ciudad |
| Mensajes | [messages.md](messages.md) | E16 Mensajes | Implemented | Mensajes de texto entre dos jugadores, guardados y entregados en vivo o al volver, con bandeja, lo leído por conversación, bloqueo y límites contra el spam; fuera del tick |
| Facciones | [factions.md](factions.md) | E17 Facciones | Implemented | Unirse a la Orden o al Caos desde `NEUTRAL`, una vez y con preaviso; la paz de la Orden, sin pacto ni alianza entre Orden y Caos, y menos daño recibido en la tierra del propio bando |
| Clanes | [clans.md](clans.md) | E18 Clanes | Implemented | Grupos de hasta 20 jugadores con nombre, sigla y líder, por invitación; paz entre miembros con 15 minutos de paz residual al salir, sin mezclar la Orden y el Caos, y un canal de mensajes del clan |
| Territorios de clan | [clan-territories.md](clan-territories.md) | E19 Territorios de clan | Implemented | Un miembro reclama un territorio para su clan con un guerrero; la tierra del clan es afín para todos sus miembros, la defienden todos y se pierde contra quien no esté en paz con ninguno; al disolverse el clan queda libre |
| Gobierno del clan | [clan-governance.md](clan-governance.md) | E20 Gobierno del clan | Implemented | Oficiales que invitan y expulsan a los miembros rasos, el traspaso del liderazgo y la sucesión automática cuando el líder lleva 7 días sin jugar |
| Alianzas entre clanes | [clan-alliances.md](clan-alliances.md) | E21 Alianzas entre clanes | Implemented | Los líderes de dos clanes firman una alianza que pone en paz a todos sus miembros, la rompen con el preaviso de un tratado y cualquiera ve quién está aliado con quién |
| Unidades de civilización | [civilization-units.md](civilization-units.md) | E22 Unidades de civilización | Implemented | Una unidad propia por civilización (legionario, catafracto, arquero a caballo, berserker), que se suma al guerrero, se entrena desde la Edad de Bronce pagando parte con el bien propio y lucha con las reglas de combate que ya existen |
| Edad de los Castillos | [castle-age.md](castle-age.md) | E23 Edad de los Castillos | Implemented | El avance de Hierro a la Edad de los Castillos, pagando madera, piedra y 120 bienes ajenos, y el castillo, un edificio de la zona urbana que dispara a las unidades que atacan a su dueño |
| Guerras entre clanes | [clan-wars.md](clan-wars.md) | E24 Guerras entre clanes | Implemented | El líder de un clan declara la guerra a otro: los pactos entre sus miembros terminan, un marcador público suma bajas, derribos y conquistas, y la guerra acaba en paz, rendición o plazo con un resultado en el historial |
| Árbol tecnológico | [technologies.md](technologies.md) | E25 Árbol tecnológico | Implemented | La investigación en la ciudad: doce tecnologías (ocho comunes, dos por era, y una exclusiva por civilización) que se pagan en recursos y tiempo y mejoran para siempre al jugador con efectos de catálogo que se componen con los rasgos de civilización |
| Mercados | [markets.md](markets.md) | E26 Mercados | Implemented | El mercado, un edificio desde la Edad de Bronce: ofertas públicas en lotes de un recurso por otro, con lo ofrecido en custodia y una comisión, que cualquiera con mercado compra sin tratado; cada compra viaja en dos caravanas |
| Arietes y murallas | [siege-engines.md](siege-engines.md) | E27 Arietes y murallas | Implemented | La muralla de piedra, un edificio desde la Edad de Bronce que protege los edificios de la ciudad, y el ariete, desde la Edad de Hierro, la única unidad que la daña; derribada, la ciudad queda en brecha. La ciudad sigue sin caer |
| Bots | [bots.md](bots.md) | E28 Bots | Implemented | Jugadores sin interfaz que se dan de alta y juegan por el WebSocket v1 como un cliente (economía, eras, guerreros, saqueo y asedio entre bots), con dos perfiles y un registro JSONL por ejecución para medir el equilibrio; sin cambios en el servidor |
| Bots que comercian | [bots-trade.md](bots-trade.md) | E29 Bots que comercian | Implemented | Los bots firman tratados, cierran tratos y usan el mercado para llegar a Hierro y Castillos sin sembrar, la partida de saqueo se reúne antes de atacar, y un guerrero que saquea o asedia responde a los golpes (el ajuste de la defensa de E3), medido antes y después |
| Al alcance del comercio | [trade-reach.md](trade-reach.md) | E30 Al alcance del comercio | Implemented | Una ciudad nueva nace a ≤ 96 tiles de otra y con ruta de caravana hasta ella, para que ninguna se quede sin poder comerciar ni pasar de Bronce; los bots apartan para toda la ejecución a la pareja sin ruta |
| La caída de una ciudad | [city-fall.md](city-fall.md) | E31 La caída de una ciudad | Implemented | Una unidad asalta una ciudad en brecha y, si aguanta el plazo, la ciudad cae: se arrasa y su dueño refunda en el acto, lejos, con su era y sus tecnologías y sin lo que tenía; nadie se queda sin ciudad ni con dos. |
| Bots que asaltan | [bots-assault.md](bots-assault.md) | E32 Bots que asaltan | Implemented | El saqueador, desde Hierro, entrena arietes, abre la muralla y asalta ciudades de otros bots, y el bot cuya ciudad cae sigue jugando desde la refundada, para medir cuántas ciudades caen, cuánto cuesta tumbarlas y cuánto tarda el vencido en recuperarse |
| El asalto en el mapa | [assault-map.md](assault-map.md) | E33 El asalto en el mapa | Implemented | La escena dibuja el asalto de una ciudad para todo el que la ve: el estandarte sobre quien lo sostiene, la cuenta atrás sobre la ciudad con un tono según quién mira, y la ciudad que se desvanece al caer; sin cambios en el servidor ni en el protocolo |
| Multiciudad | [multi-city.md](multi-city.md) | E34 Multiciudad | Implemented | Una segunda ciudad fundada por un aldeano, con tope de dos en pie; la capital (la de id menor) responde por el jugador; presencia de todas a la vez, el bono de territorio sólo en la capital, y la caída de una de dos sin refundar. Precisión (2026-11-26): `ownCities` en `world.snapshot`, las ciudades propias de fuera del área, para «H» y el tope de «Fundar ciudad» |
| Bots que fundan | [bots-found.md](bots-found.md) | E35 Bots que fundan | Implemented | El constructor funda su segunda ciudad con un aldeano en cuanto puede pagarla y la juega (aldeanos, casas, madera) con su propia memoria y su conexión, para medir cuándo funda, cuánto tarda la segunda en crecer y qué pasa si cae una de las dos; sin cambios en el servidor |
| La ciudad tomada | [city-taken.md](city-taken.md) | E36 La ciudad tomada | Implemented | El asalto que tumba una ciudad se la queda si el vencedor tiene hueco: una ciudad nueva del vencedor en el mismo centro, con los edificios completos de la caída, tres aldeanos y el almacén a cero; el vencido cae como siempre |
| Más ciudades | [more-cities.md](more-cities.md) | E37 Más ciudades | Implemented | El tope de ciudades en pie depende de la era de la capital (1, 2, 3 y 4 de Piedra a Castillos); fundar y tomar con ese tope, el hueco de la base hasta 4, y quien cae por encima del tope conserva sus ciudades |
| El comercio desde cualquier ciudad | [trade-from-city.md](trade-from-city.md) | E38 El comercio desde cualquier ciudad | Implemented | `cityId` opcional en `trade.propose`, `market.post` y `market.buy`: la ciudad propia de la que sale el comercio pone su almacén, su mercado y su ruta; sin él, la capital |
| Los avisos de la ciudad tomada | [city-taken-notices.md](city-taken-notices.md) | E39 Los avisos de la ciudad tomada | Implemented | `taken` en la entrada del registro y en el aviso de `CITY_LOST` y `CITY_TAKEN`, leído de `takenCityId`, con un texto para la toma en cada lado |
| El nombre de las ciudades | [city-names.md](city-names.md) | E40 El nombre de las ciudades | Implemented | Cada ciudad fundada toma el primer nombre libre de la serie de su dueño (`<usuario>polis`, `II`, `III`, `IV`) en lugar del nombre de la capital con un numeral; la tomada conserva el suyo salvo que el vencedor ya tenga otra igual, y la refundada lleva el nombre base: sin «X II II» ni dos iguales en pie |
| Los bots juegan todas sus ciudades | [bots-all-cities.md](bots-all-cities.md) | E41 Los bots juegan todas sus ciudades | Implemented | Cada bot juega todas sus ciudades en pie (la capital con su perfil, las demás como colonias con su memoria y su conexión), el constructor funda hasta el tope de la era de su capital y los varados fuera de la exploración vuelven a su ciudad tras un barrido del mapa, para medir cuánto rinde cada ciudad de más; sin cambios en el servidor |
| El sitio de la siguiente ciudad | [bots-found-site.md](bots-found-site.md) | E42 El sitio de la siguiente ciudad | Implemented | El constructor busca el sitio de su siguiente ciudad en el anillo de 28 a 96 de cada ciudad propia en pie, no sólo de la capital, con el terreno de todas sus conexiones; el aldeano sigue saliendo de la capital, con un plazo de caminata que crece con la distancia; sin cambios en el servidor |
| El equilibrio del asalto | [assault-balance.md](assault-balance.md) | E43 El equilibrio del asalto | Implemented | La muralla que se completa durante un asalto no lo rompe (`RN-SIEGE-015`): protege del siguiente, y el asalto en pie lo deciden el portaestandarte y su plazo; los bots sostienen el suyo con la ciudad amurallada; la medida con una pasada corta y una ejecución larga |
| La piedra de los arietes | [bots-ram-stone.md](bots-ram-stone.md) | E44 La piedra de los arietes | Implemented | El saqueador bot aparta desde Hierro lo que cuestan sus arietes antes de elaborar y de comerciar, para rehacerlos en cuanto los pierde, y la partida deja de derribar la muralla en obra mientras sostiene su asalto; sin cambios en el servidor |
| La defensa del constructor | [bots-defense.md](bots-defense.md) | E45 La defensa del constructor | Implemented | El constructor bot tiene más guardias según su era, los mantiene a 4 tiles o menos del centro de su ciudad, los entrena antes que nada durante un asalto y los manda a por el portaestandarte; al refundar, sus guardias y aldeanos vuelven; el saqueador deja de mandar derribar la muralla en obra cuando ya puede plantar; sin cambios en el servidor |
| El aspecto del mundo | [world-look.md](world-look.md) | E46 El aspecto del mundo | Implemented | Terreno, edificios y unidades con dibujo propio y animación, hechos por código en el cliente, con un catálogo por nombre que deja sustituir cada dibujo; sin cambios en el servidor |
| Los sprites de imagen | [world-sprites.md](world-sprites.md) | E47 Los sprites de imagen | Implemented | El catálogo pinta imágenes además de dibujos por código, con color de jugador por máscara, sombra aparte, ocho direcciones, cadáver y zoom, y un piloto de arte (aldeano, casa y árbol) decide cómo se hace el resto; sin cambios en el servidor |
| La ciudad a escala | [city-scale.md](city-scale.md) | E48 La ciudad a escala | Implemented | El bloque de la ciudad crece con las mismas reglas (un centro y ocho huecos) para que los edificios tengan el tamaño del género, con las distancias que dependen de él, la migración de las ciudades que existen y los tres primeros edificios con imágenes |
| Las unidades con imágenes | [unit-sprites.md](unit-sprites.md) | E49 Las unidades con imágenes | Implemented | Las ocho unidades pasan a imagen con una figura humana más rica que la del piloto, sus monturas y sus máquinas: el golpe, la herramienta y la carga del aldeano, los restos de cada tipo, las unidades mayores que su casilla y un tope de peso nuevo con los atlas pedidos cuando hacen falta; sin cambios en el servidor |
| Los edificios que faltan, con imágenes | [building-sprites.md](building-sprites.md) | E50 Los edificios que faltan | Implemented | El castillo, el taller y la muralla pasan a imagen con el juego de modelos de E48, la muralla en dos mitades alrededor del bloque; una sola enseña por edificio; y se decide si las imágenes se ven ya sin interruptor; sin cambios en el servidor |
| El suelo continuo | [ground.md](ground.md) | E51 El suelo continuo | Implemented | Cada terreno lleva una textura continua mayor que el tile, los terrenos se mezclan en su frontera con un borde irregular y prioridad, el agua tiene orilla y la ciudad se asienta sobre tierra pisada; el suelo por código pierde el mosaico; sin cambios en el servidor |
| El bosque y los adornos | [forest-decor.md](forest-decor.md) | E52 El bosque y los adornos | Implemented | Árboles del tamaño del género, con la luz de los edificios y en masa; adornos en el prado; rocas y picos con imagen; y los adornos, las unidades y los edificios ordenados entre sí, con la silueta de la unidad tapada; sin cambios en el servidor |
| Las casas distintas y el repaso de la ciudad | [building-variants.md](building-variants.md) | E53 Las casas distintas y el repaso de la ciudad | Implemented | Tres casas nuevas para el mismo hueco y la regla que da a cada una la suya, la casa girada hacia su calle, la teja y la piedra con desgaste, y el daño de la casa y las ruinas del mercado rehechos; sube el tope de descarga a 5 MB; sin cambios en el servidor |

**No existe `world.md`.** El grid, los chunks y la generación determinista desde `EO_WORLD_SEED` están
documentados hoy en [../invariants/world.md](../invariants/world.md) y en
[../architecture/pathfinding.md](../architecture/pathfinding.md); escribir una spec funcional del mundo es
trabajo pendiente, no un documento existente, y ningún otro documento debe enlazarla como si estuviera.

Documentación relacionada que **no** es una spec funcional y por tanto no sigue esta plantilla:

- [../architecture/game-loop.md](../architecture/game-loop.md) — orden de fases del tick, `Clock`, determinismo.
- [../architecture/persistence.md](../architecture/persistence.md) — write-through, dirty-flag, reconstruible.
- [../database/schema.md](../database/schema.md) — DDL canónico de todas las tablas.
- [../decisions/](../decisions/) — decisiones de arquitectura (ADR) con alternativas descartadas.

## 3. Plantilla obligatoria de spec

La plantilla tiene tres partes: una **cabecera** fija, un **núcleo** fijo y un **cuerpo temático** libre.
Lo que sigue describe lo que las veintiséis specs del §2 hacen realmente; no es un ideal al que ninguna se ajuste.

### 3.1 Cabecera

Cada spec abre con `# Título`, una línea de propósito y una **tabla de metadatos**:

```markdown
# Nombre de la entidad

Una línea que dice para qué sirve este documento.

| Campo | Valor |
|---|---|
| Spec ID | `SPEC-CITY` |
| Estado | Draft |
| Milestone | M2 Player & City |
| Canon | §9, §10, §11, §12 |
| Depende de | [player.md](player.md), [unit.md](unit.md) |
| Reemplaza a | — |
| Invariantes | rango citado o asignado por esta spec |
```

`Depende de` solo puede enlazar documentos que existan (§2). `Estado` es uno de los cuatro del ciclo de
vida (§4).

### 3.2 Secciones fijas de apertura

| # | Sección | Qué contiene | Error típico a evitar |
|---|---|---|---|
| 1 | **Objetivo** | Una o dos frases: qué problema resuelve la entidad o el subsistema. | Repetir el título con más palabras. |
| 2 | **Scope (y no-scope)** | Lista de lo incluido y lista explícita de lo excluido, marcando `Fuera de MVP`. | Dejar el no-scope implícito. |
| 3 | **Actores** | Quién o qué participa: jugador, cliente web, game server, PostgreSQL, Redis, tick loop. | Confundir actor con módulo de código. |

### 3.3 Cuerpo temático

A partir de la sección 4 cada spec ordena su propio material. Hay dos formas admitidas, y ambas se usan:

- **Forma de contrato de entrada/salida** (`player.md`, `city.md`, `presence.md`): `4. Inputs`,
  `5. Outputs`, `6. Reglas de negocio`, `7. Estados y transiciones`. Es la forma preferida cuando la
  entidad se manipula mediante comandos del protocolo.
- **Forma de modelo de dominio** (`unit.md`, `movement.md`, `safe-zones.md`, `garrison.md`,
  `territory.md`): secciones temáticas propias —modelo de datos, catálogo, geometría, máquina de estados,
  construcción de la polilínea— porque el valor del documento está en el modelo, no en el formulario de
  entrada. Las reglas siguen siendo numeradas y verificables (§5.1).

Ninguna de las dos formas autoriza a omitir el núcleo de §3.4.

### 3.4 Núcleo obligatorio de cierre

Toda spec funcional termina con estas secciones, en este orden y con estos títulos, sea cual sea su cuerpo:

| Sección | Qué contiene | Error típico a evitar |
|---|---|---|
| **Errores** | Tabla de códigos del canon §16 con condición exacta de disparo. | Inventar códigos nuevos. |
| **Invariantes** | IDs `INV-<FAMILIA>-NNN` del registro de [../invariants/](../invariants/) y cómo se verifica cada uno. | Confundir regla de negocio con invariante; reasignar un ID ya tomado. |
| **Persistencia** | Respuesta a las cuatro preguntas del canon §12. | No decir qué es reconstruible. |
| **Eventos y contratos de red** | Eventos de dominio en pasado y los mensajes v1 implicados, con referencia al esquema Zod. Puede partirse en dos secciones (`Eventos` y `Contratos de red`) cuando ambas son largas. | Nombrar eventos en imperativo; definir el payload aquí como si fuera autoritativo. |
| **Tests esperados** | Tabla de tests por nivel: unit, integration, contract, simulation, recovery. | "Se testeará adecuadamente". |
| **Documentos relacionados** | Enlaces relativos a las specs y documentos vecinos. Opcional cuando el cuerpo ya los enlaza. | Enlazar archivos inexistentes. |

`websocket-protocol.md` es la única excepción declarada: es un **contrato de protocolo**, no la spec de una
entidad de dominio, y organiza su cuerpo por envelope, ciclo de vida y catálogo de mensajes. Sigue la
cabecera de §3.1 y las secciones de errores y tests, pero no las de invariantes, persistencia y eventos,
que en su caso viven en las specs de las entidades que transporta.

La sección de **Persistencia** responde literalmente a las cuatro preguntas del canon §12, en una tabla o
en cuatro párrafos rotulados:

1. ¿Qué es autoritativo en RAM del game server?
2. ¿Qué se persiste inmediatamente y de forma transaccional (write-through)?
3. ¿Qué se persiste eventualmente (dirty-flag + flush cada `EO_PERSISTENCE_FLUSH_INTERVAL_TICKS`)?
4. ¿Qué es reconstruible y por tanto **no** se persiste?

## 4. Ciclo de vida de una spec

```mermaid
stateDiagram-v2
    [*] --> Draft
    Draft --> Accepted: revisión aprobada (2 revisores)
    Draft --> Draft: iteración de revisión
    Accepted --> Implemented: código + tests en main con CI verde
    Accepted --> Superseded: cambio de rumbo antes de implementar
    Implemented --> Superseded: la reemplaza otra spec
    Superseded --> [*]
```

| Estado | Significado | Quién puede cambiarlo | Efecto práctico |
|---|---|---|---|
| `Draft` | En redacción o revisión. Su contenido no obliga a nadie. | Autor | Prohibido implementar contra ella. |
| `Accepted` | Revisada y aprobada. Es el contrato de la implementación. | Revisores del PR de la spec | Habilita abrir el PR de implementación. |
| `Implemented` | Existe código en `main` que la cumple, con unit + integration + contract en verde. | Autor del PR de implementación | La spec pasa a ser documentación de referencia del comportamiento real. |
| `Superseded` | Reemplazada. Se conserva el archivo con un aviso al principio y el enlace a la sucesora. | Autor de la sucesora | Nadie debe implementar contra ella. |

Reglas del ciclo:

- **Precisión (2026-11-03).** Seis specs anteriores a E1 (`player`, `city`, `presence`, `unit`, `territory` y el
  protocolo) seguían en `Draft` aunque su código estaba en `main` con la CI en verde, y `garrison` decía
  «Implementado». Ese día pasaron a `Implemented` sin el paso `Accepted`: el proyecto tiene un solo
  responsable de producto y un solo revisor, no los dos que pide el diagrama, y cada una se había reconciliado ya
  con el código, regla por regla, en `EO-118`. Desde entonces, con un solo revisor, `Accepted` lo da el
  responsable de producto al decidir las preguntas de la spec, como se hizo de E1 a E6.
- **No se borra una spec.** Se marca `Superseded` y se enlaza a la que la reemplaza, para que el historial de
  decisiones siga siendo legible.
- **Una spec `Implemented` que deja de describir el código es un bug**, no una discrepancia aceptable. O se
  arregla el código o se abre una nueva spec que la reemplace.
- Un cambio de comportamiento sobre una spec `Implemented` se hace con un PR que actualiza la spec **en el
  mismo commit** que el código. La spec no se actualiza "después".
- Si la decisión tiene alternativas descartadas que merecen memoria (por ejemplo: rechazar el destino
  intransitable en lugar de buscar un tile cercano, canon §8), va un **ADR** en
  [../decisions/](../decisions/) y la spec lo enlaza en lugar de argumentar dentro.

## 5. Convención de IDs

### 5.1 Reglas de negocio: `RN-<DOMINIO>-NNN`

- `RN` fijo, `<DOMINIO>` en mayúsculas ASCII (`PLAYER`, `CITY`, `PRESENCE`, `UNIT`, `MOVE`, `WORLD`),
  `NNN` con tres dígitos y ceros a la izquierda, empezando en `001`.
- Ejemplos: `RN-CITY-001`, `RN-PRESENCE-004`.
- Los números **no se reciclan**. Si una regla desaparece, su ID se marca como retirado en la propia tabla con
  una fila `RN-CITY-007 · Retirada · sustituida por RN-CITY-012`.
- Las familias de `RN` son libres por spec: cada documento declara su dominio en la sección 6.

### 5.2 Invariantes: `INV-<FAMILIA>-NNN`

Un invariante es una propiedad que **siempre** es cierta entre transacciones, no una acción a ejecutar. Si
una frase empieza por "el servidor debe", es una regla de negocio; si empieza por "nunca existe" o "para toda
fila", es un invariante.

**El único registro de invariantes es [../invariants/](../invariants/).** Una spec **cita** IDs; no los
define ni los reasigna. Un ID estable designa un solo invariante para siempre: si una spec usa
`INV-UNIT-001` con un significado distinto al de [../invariants/units.md](../invariants/units.md), la spec
está mal, no el registro.

Familias del canon §22, con el archivo que las registra:

| Familia | Archivo del registro | Ámbito |
|---|---|---|
| `INV-WORLD` | [../invariants/world.md](../invariants/world.md) | Grid, tiles, chunks, límites del mundo |
| `INV-PLAYER` | [../invariants/player.md](../invariants/player.md) | Identidad, sesión, presencia del jugador, civilización y facción |
| `INV-CITY` | [../invariants/city.md](../invariants/city.md) | Ciudad, ownership, población, `presence_state` y protección |
| `INV-UNIT` | [../invariants/units.md](../invariants/units.md) | Unidades, estados, población consumida |
| `INV-MOVE` | [../invariants/movement.md](../invariants/movement.md) | Movimientos, polilínea, unicidad del movimiento activo |
| `INV-PERSIST` | [../invariants/persistence.md](../invariants/persistence.md) | Coherencia entre RAM, PostgreSQL y Redis |
| `INV-SEC` | [../invariants/security.md](../invariants/security.md) | Autoridad del servidor, autenticación, autorización |

Las familias `INV-TERR`, `INV-SAFE` y `INV-GARR` que usan `territory.md`, `safe-zones.md` y `garrison.md`
se registran en dos archivos del catálogo: `docs/invariants/territory.md` (TERR y SAFE) y
`docs/invariants/diplomacy.md` (GARR). Mientras esos archivos no existan, esas familias están **sin
registrar** y ninguna spec debe darlas por definidas.

La familia `INV-ECON`, de [economy-wood.md](economy-wood.md), se registra en
[../invariants/economy.md](../invariants/economy.md): stock de recursos, tareas de recolección y el límite de
población que suben los edificios.

La familia `INV-TRADE`, de [trade.md](trade.md), se registra en [../invariants/trade.md](../invariants/trade.md): lo
que un trato mueve entre dos almacenes y quién puede cerrar una oferta.

**No existe `INV-PRESENCE`**: los invariantes de presencia se reparten entre `INV-PLAYER` (presencia del
jugador, volátil, Redis) e `INV-CITY` (`presence_state` durable, PostgreSQL). Ver
[presence.md](presence.md) §9.

Regla de asignación, en dos pasos:

1. Si el enunciado **coincide en significado** con un ID ya registrado, se usa ese ID tal cual.
2. Si es un invariante **nuevo**, toma el siguiente número libre de su familia por encima del máximo ya
   registrado, y **debe añadirse a `docs/invariants/` antes de citarse** desde una spec.

**No copies aquí la lista de máximos ocupados.** Una lista así se desactualiza en cuanto alguien registra
un invariante y se olvida de volver, y entonces induce exactamente la colisión que pretende evitar —le
pasó a este documento—. El dato vive en un único sitio, la tabla resumen de
[../invariants/README.md](../invariants/README.md), y se obtiene del repositorio:

```bash
grep -rho "INV-[A-Z]*-[0-9]\{3\}" docs/invariants/ | sort -u | tail -1   # por familia: ver el README del registro
```

Cada spec declara al principio de su sección de invariantes qué IDs cita y cuáles asigna, para que dos
documentos no colisionen. Que un ID citado no esté registrado lo detecta `pnpm run docs:check`, que corre
en CI; lo que **ningún verificador puede detectar** es reutilizar un ID existente con otro significado, así
que esa comprobación es responsabilidad de quien revisa la PR.

### 5.3 Referencias cruzadas

Dentro de la prosa, los IDs se citan tal cual (`INV-CITY-003`) y, cuando conviene, con enlace relativo a su
ficha del registro: `[INV-UNIT-005](../invariants/units.md#inv-unit-005)`. Los tests nombran el ID que
cubren en el nombre de la función (`Test_INV_UNIT_005_MovingIffActiveMovement`) o en un comentario, de modo
que `grep INV-UNIT-005` encuentre registro, spec e implementación.

## 6. Reglas de escritura comunes

- **Español en la prosa; inglés exacto del canon en identificadores**: nombres de tablas, columnas, tipos de
  mensaje, códigos de error, constantes y variables de entorno `EO_*`.
- **Nada se hardcodea dos veces.** Todo valor de gameplay pasa por `internal/config` (canon §17). Si una spec
  necesita un número que el canon no define, escribe `TBD (fuera de MVP)` en lugar de inventarlo.
- **Nunca describir features inexistentes como si existieran.** El proyecto es greenfield: estas specs
  describen el diseño objetivo. Lo excluido del primer vertical slice se marca `Fuera de MVP` de forma
  explícita, no por omisión.
- **El servidor es autoritativo.** Ninguna spec puede aceptar del cliente posición final, HP, recursos,
  resultados, ownership, cooldowns, ETA ni paths.
- **Determinismo.** Ninguna spec puede prescribir `time.Now()` ni `rand` dentro del dominio: se usan las
  interfaces `Clock` y `RandomSource` inyectadas, y `FakeClock` en tests.
