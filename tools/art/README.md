# tools/art — la herramienta de arte (ADR-054)

Genera los atlas de imagen de `apps/web/public/art/` con Blender sin interfaz. Todo se construye por código
(`bpy`, `bmesh`, materiales procedurales, `numpy`): no hay `.blend`, ni descargas, ni texturas de fuera.

```sh
blender -b -P tools/art/render.py -- --calibrate            # comprueba el rombo de 128 × 64
blender -b -P tools/art/render.py -- --only house           # o decor, o villager; sin --only, los tres
blender -b -P tools/art/render.py -- --only villager --dirs s --anims walk   # prueba rápida, no escribe el atlas
```

- `scene.py`: la escena fija (cámara ortográfica 30°/45°, 1 unidad = 1 tile, densidad 2; sol desde la izquierda,
  relleno suave) y los tres pases: color (sin suelo), sombra (suelo blanco, modelo invisible a la cámara, negro con
  alfa = cobertura) y máscara (luminancia del color, alfa = cobertura de las piezas `eo_mask`).
- `models/`: la casa, el árbol y el tocón, y el aldeano (esqueleto de articulaciones y poses por fotograma).
- `models/kit.py` y `models/town.py`: los edificios de la ciudad a escala, por piezas y paramétricos en la huella. Sus atlas
  (`house`, `market`, `city`) salen con `--e48 [house market city]` en `tools/art/out/atlas-e48/`, o en `--out <carpeta>`;
  las hojas, siempre en `tools/art/out/atlas-e48/contact/`. El ancla es el centro de la huella.
  `samples.py` compone las maquetas de tamaño. Se generan con `--samples` (o `--samples detail D`, por ejemplo) en
  `tools/art/out/samples/`, sin tocar los atlas.
- `models/figure.py` (figuras humanas, paramétricas en la proporción), `models/mount.py` (caballo y mula, con su
  asiento) y `models/engine.py` (ariete y caravana): las muestras de las unidades de SPEC-UNIT-SPRITES, aún en `Draft`.
  No generan atlas: `sample_figures.py`, `sample_mounts.py` y `sample_units.py` se lanzan cada uno con
  `blender -b -P tools/art/<script>.py` y escriben sus hojas en `tools/art/out/samples-e49/`.
- `pack.py`: recorte, reparto en estantes determinista (2 px entre recortes), PNG escrito a mano y hojas de contactos.
- Las hojas de contactos van a `tools/art/out/contact/` (sin versionar): `<tipo>.x1.png` (tamaño de imagen),
  `.x3.png` (ampliada, con el ancla en magenta), `.half.png` (lo que ve una pantalla de densidad 1) y
  `<tipo>-mask-blue|red` (la máscara teñida). Cada celda lleva el rombo del tile bajo el ancla y la sombra al 35 %;
  en el aldeano, una fila por dirección y animación, y al final las direcciones espejadas como las pinta el cliente.
- Cada regeneración reescribe la fila del atlas en `apps/web/public/art/index.json` (procedencia, RN-LOOK-013).
- Antes de cada tanda, la regla de una sola carga pesada de `AGENTS.md` §2.
