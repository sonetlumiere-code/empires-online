# tools/art — la herramienta de arte (ADR-054)

Genera los atlas de imagen de `apps/web/public/art/` con Blender sin interfaz. Todo se construye por código
(`bpy`, `bmesh`, materiales procedurales, `numpy`): no hay `.blend`, ni descargas, ni texturas de fuera.

```sh
blender -b -P tools/art/render.py -- --calibrate            # comprueba el rombo de 128 × 64
blender -b -P tools/art/render.py -- --only decor           # los adornos: árboles, prado, rocas y peñascos
blender -b -P tools/art/render.py -- --building castle wall # los atlas de edificios; sin nombres, todos
blender -b -P tools/art/render.py -- --unit villager warrior   # los atlas de unidades (E49); sin nombres, los ocho
blender -b -P tools/art/render.py -- --unit warrior --dirs s --anims walk   # prueba rápida, no escribe el atlas
blender -b -P tools/art/render.py -- --ground grass water   # las texturas del suelo (E51); sin nombres, las ocho
blender -b -P tools/art/render.py -- --palette warrior      # pasa a paleta un atlas ya generado, sin regenerarlo
```

- `scene.py`: la escena fija (cámara ortográfica 30°/45°, 1 unidad = 1 tile, densidad 2; sol desde la izquierda,
  relleno suave) y los tres pases: color (sin suelo), sombra (suelo blanco, modelo invisible a la cámara, negro con
  alfa = cobertura) y máscara (luminancia del color, alfa = cobertura de las piezas `eo_mask`).
- `models/`: los modelos, por piezas. Los del piloto de E47 (`house.py`, `villager.py` y `tree.py`) ya no se generan.
- `models/kit.py` y `models/town.py`: los edificios de la ciudad a escala, por piezas y paramétricos en la huella. Sus atlas
  (`house`, `market`, `city`) salen con `--e48 [house market city]` en `tools/art/out/atlas-e48/`, o en `--out <carpeta>`;
  las hojas, siempre en `tools/art/out/atlas-e48/contact/`. El ancla es el centro de la huella.
  `samples.py` compone las maquetas de tamaño. Se generan con `--samples` (o `--samples detail D`, por ejemplo) en
  `tools/art/out/samples/`, sin tocar los atlas.
- Las unidades (SPEC-UNIT-SPRITES): `models/figure.py` (figuras humanas, paramétricas en la proporción),
  `models/mount.py` (caballo y mula, con su asiento) y `models/engine.py` (ariete y caravana) son las piezas;
  `models/unit_foot.py`, `unit_mounted.py` y `unit_engines.py` las animan y dan los fotogramas de cada tipo. `--unit`
  lee de `render.py` qué módulo hace cada tipo (`UNITS`) y qué fotogramas debe traer (`UNIT_FRAMES`, los mismos que
  `IMAGE_UNIT_FRAMES` del cliente), reparte el tipo en varios atlas si no cabe en 2048² y escribe su fila del índice
  con `unitType`: el cliente pide esos atlas cuando hacen falta. Los escribe con paleta de 256 colores
  (`pack.quantize`: corte por la mediana y k-medias, determinista), un tercio del peso. Sus hojas, que se componen antes
  de la paleta, van a `tools/art/out/contact-e49/`.
  `models/villager.py` es el aldeano del piloto de E47: ya no se genera, sólo lo usan las muestras.
- `sample_figures.py`, `sample_mounts.py` y `sample_units.py`: las muestras con las que se decidió la spec; cada uno se
  lanza con `blender -b -P tools/art/<script>.py` y escribe sus hojas en `tools/art/out/samples-e49/`.
- Los edificios (SPEC-CITY-SCALE, SPEC-BUILDING-SPRITES) salen con `--building`: la casa, el mercado y el centro urbano
  de `models/town.py`, el castillo y el taller de `models/castle.py` y `models/workshop.py` (con las piezas de
  `models/kit_extra.py`) y la muralla de `models/wall.py`, en dos mitades alrededor del bloque. `render.py` dice qué
  nombres debe traer cada uno (`BUILDING_NAMES`, los mismos que pide el cliente), reparte en varios atlas lo que no
  cabe en 2048² (la muralla va en cuatro) y los escribe con paleta de 256 colores. Un fotograma puede llevar el punto
  de la enseña del dueño (`flag` en `pack.Frame`, `fx` y `fy` en el JSON): la punta de un mástil desnudo, de la que el
  cliente cuelga su paño. Sus hojas van a `tools/art/out/contact-e50/`. `--e48` es la vía antigua, a color completo y
  fuera de `public/art`; `models/house.py` es la casa del piloto de E47 y ya no se genera.
- Las casas distintas (SPEC-BUILDING-VARIANTS) salen con `--building house-variants`, de `models/houses.py`: la de
  corredor, la de la parra y la del palomar, enteras, dañadas y en ruinas (en obras se ve la de `town.py`). Llevan un
  mástil desnudo con el punto de su enseña. `MEDIDA` dice lo que ocupa cada una a ras de suelo y avisa si se sale.
- El paso del tiempo (`models/patina.py`): los tonos de la teja, uno por edificio (`Kit.roof`), y el desgaste de la piedra,
  el enlucido y las cubiertas, que `Kit.flush` pone a todos (`Kit.weather`, de 0 a 1; `Kit.moss`, el verdín). No gasta el
  azar del modelo, así que no mueve piezas ni anclas. `Kit.swap` gira un modelo a la otra calle antes de iluminarlo: es como
  sale `img.building.houseTurned.*`, en el atlas `house`.
- `sample_buildings.py` y `sample_wall.py`: las muestras con las que se decidió SPEC-BUILDING-SPRITES y las maquetas de
  la ciudad completa; cada uno se lanza con `blender -b -P tools/art/<script>.py` y escribe en
  `tools/art/out/samples-e50/`.
- El suelo (SPEC-GROUND): `ground.py` hace una textura sin costuras por terreno con numpy, sin escena ni modelos, y
  `--ground` la escribe en `ground-<terreno>.webp`, de 512 × 512 (densidad 1: 8 tiles de ancho). Son los únicos ficheros
  WebP con pérdida y sin alfa (ADR-056); los atlas siguen en PNG. No van en `atlases`, sino en la lista `ground` del
  índice (`id`, `kind`, `image`, `size` y procedencia); regenerar un atlas la conserva, y al revés. Cada textura se
  vuelve a leer para comprobar su medida y su color. Sus hojas van a `tools/art/out/contact-e51/`:
  `ground-<terreno>.2x2.png` (repetida a tamaño real, para ver la costura), `.half.png` (6 × 4 a la mitad, para ver la
  repetición) y `ground-todas.png`, si se hacen las ocho.
- `sample_ground.py`: las muestras con las que se decidió SPEC-GROUND: texturas sin costuras, mezcla de fronteras,
  orilla y tierra de la ciudad, compuestas con numpy sobre los atlas publicados; se lanza con
  `blender -b -P tools/art/sample_ground.py` y escribe en `tools/art/out/samples-e51/`. Es una maqueta;
  las texturas del juego las hace `ground.py`.
- Los adornos (SPEC-FOREST-DECOR) salen con `--only decor`, en un solo atlas, `decor`, con paleta de 256 colores. Lo
  hacen tres módulos, y su procedencia en el índice nombra el primero:
  - `models/trees.py`: `img.decor.tree.0` a `.5` (roble, encina, haya, pino piñonero, abeto y ciprés) e
    `img.decor.stump.0` y `.1` (de frondosa y de conífera). Da también las piezas (`Pile`) y el render de los otros dos.
  - `models/meadow.py`: `img.decor.meadow.0` a `.10` (mata, matas bajas, hierba seca, amapolas, botón de oro,
    margaritas, lavanda, lentisco, jara gris, piedra y guijarros); falla si uno pasa de 0,43 tiles.
  - `models/rocks.py`: `img.decor.rock.0` y `.1` (las rocas de la colina), `img.decor.rubble.0` y `.1` (los cascotes de
    un tile agotado) e `img.decor.peak.0` y `.1` (el peñasco de un tile de montaña). La roca se funde de unos bloques y
    se labra por capas y fracturas (`massif`).

  El ancla es el centro del pie. `render.py` comprueba los nombres y su orden (`DECOR_NAMES`), y `trees.frames`, que el
  lienzo no corte ningún pase. Como la paleta es de todo el atlas, cambiar un adorno mueve un poco los colores de los demás.
- `pilot/`: el atlas `decor` del piloto de E47 (cuatro árboles y cuatro tocones), tal como se publicó. No va al juego: lo
  leen `samples.py`, `sample_ground.py` y `sample_decor.py`, cuyas maquetas se decidieron con él. Salió de
  `models/tree.py`, que se guarda como su procedencia.
- `sample_decor.py`: las muestras de SPEC-FOREST-DECOR: árboles a tres alturas, sus variantes, la densidad del bosque, los
  adornos del prado, rocas y peñascos, la sombra y la unidad tapada; se lanza con
  `blender -b -P tools/art/sample_decor.py -- [hojas]` y escribe en `tools/art/out/samples-e52/`. Todos los adornos son ya los del
  juego, así que las hojas no repiten las que se aceptaron, hechas con bocetos.
- `sample_variants.py`: las hojas de SPEC-BUILDING-VARIANTS con los atlas publicados: las cinco vistas de casa en sus tres
  estados y la ciudad con los ocho huecos llenos; se lanza con `blender -b -P tools/art/sample_variants.py -- [casas]
  [ciudad]` y escribe en `tools/art/out/samples-e53/`. Las muestras con las que se decidió la spec se hicieron con bocetos
  que ya no están.
- `pack.py`: recorte, reparto en estantes determinista (2 px entre recortes), PNG escrito a mano y hojas de contactos.
- Las hojas de contactos van a `tools/art/out/contact/` (sin versionar): `<tipo>.x1.png` (tamaño de imagen),
  `.x3.png` (ampliada, con el ancla en magenta), `.half.png` (lo que ve una pantalla de densidad 1) y
  `<tipo>-mask-blue|red` (la máscara teñida). Cada celda lleva el rombo del tile bajo el ancla y la sombra al 45 %;
  en el aldeano, una fila por dirección y animación, y al final las direcciones espejadas como las pinta el cliente.
- Cada regeneración reescribe la fila del atlas o de la textura en `apps/web/public/art/index.json` (procedencia, RN-LOOK-013).
- Antes de cada tanda, la regla de una sola carga pesada de `AGENTS.md` §2.
