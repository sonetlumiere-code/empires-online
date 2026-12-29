"""Los atlas del ariete y la caravana (SPEC-UNIT-SPRITES §4.2 a §4.5): sus animaciones sobre los modelos de `engine.py`.

El ancla es el centro del tile. Lo que cada fotograma enseña:
- `RAM`: `walk`, 4 (las ruedas avanzan un radio y el tronco se mece); `attack`, 6 (0 reposo, 1-2 el tronco atrás, 3 el
  impacto, 4-5 vuelve); `die`, 4 (se desarma).
- `CARAVAN`: `walk`, 8 (un ciclo del paso de la mula). No tiene caída: el servidor nunca la da por muerta.
"""
import math

import scene as S
from models import engine, figure

SOURCE = 'tools/art/models/unit_engines.py'
DIRS = ['s', 'sw', 'w', 'nw', 'n']
ANIMS = {'RAM': {'idle': 1, 'walk': 4, 'attack': 6, 'die': 4}, 'CARAVAN': {'idle': 1, 'walk': 8}}
W, H, OX, OY = 420, 330, 190, 200

GOLPE = [0.0, -0.45, -0.85, 1.0, 0.55, 0.15]
DESARME = [0.14, 0.45, 0.84, 1.0]


def _ariete():
    A = engine.Ariete()

    def poner(anim, i):
        if anim == 'idle':
            A.pose()
        elif anim == 'walk':
            # Seis radios: 15° por fotograma cierran el bucle en cuatro y se ven avanzar.
            A.pose(golpe=.10 * math.sin(math.pi / 2 * i), rueda=math.pi / 12 * i)
        elif anim == 'attack':
            A.pose(golpe=GOLPE[i])
        else:
            A.caer(DESARME[i])
    return A.root, poner


def _caravana():
    V = engine.Caravana()

    def poner(anim, i):
        V.pose(None if anim == 'idle' else i / 8)
    return V.root, poner


def tirada(nombre, montar, anims, tamano, dirs=None, solo=None):
    """Los fotogramas y las filas de la hoja de un tipo. `montar()` da (raíz, poner(anim, i)). La pose se pone una vez y se
    gira a cada dirección; las que tienen espejo llevan además la sombra del modelo reflejado."""
    import pack
    w, h, ox, oy = tamano
    figure.stage(w, h, ox, oy)
    root, poner = montar()
    dirs = dirs or DIRS
    hechos = {}
    for anim, n in anims.items():
        if solo and anim not in solo:
            continue
        for i in range(n):
            poner(anim, i)
            for d in dirs:
                S.face(root, d)
                color = S.render_color()
                sombra = S.render_shadow()
                mascara = S.render_mask(color)
                espejo = None
                if d in S.MIRROR:
                    # El cliente espeja el color: eso es el modelo reflejado mirando a la otra dirección, no sólo girado.
                    S.face(root, S.MIRROR[d])
                    root.scale.x = -1
                    espejo = S.render_shadow()
                    root.scale.x = 1
                for a in (color, sombra, espejo):
                    if a is not None and (a[0, :, 3].any() or a[-1, :, 3].any() or a[:, 0, 3].any() or a[:, -1, 3].any()):
                        print('AVISO: recorte cortado', nombre, d, anim, i)
                hechos[d, anim, i] = pack.Frame(f'img.unit.{nombre}.{d}.{anim}.{i}', (ox, oy), color, mascara, sombra, espejo)
                x0, y0, x1, y1 = pack.bbox(color[..., 3])
                print(f'MEDIDA {nombre} {d} {anim} {i}: {x1 - x0}x{y1 - y0}; izq {ox - x0} der {x1 - ox} arriba {oy - y0} abajo {y1 - oy}')
    frames, rows = [], []
    for d in dirs:
        for anim, n in anims.items():
            fila = [hechos[d, anim, i] for i in range(n) if (d, anim, i) in hechos]
            if fila:
                frames += fila
                rows.append([(f.name, False) for f in fila])
    rows += [[(n, True) for n, _ in r] for r in list(rows) if r[0][0].split('.')[3] in S.MIRROR]
    return frames, rows


def generate(unit_type, dirs=None, anims=None):
    montar = {'RAM': _ariete, 'CARAVAN': _caravana}[unit_type]
    return tirada(unit_type, montar, ANIMS[unit_type], (W, H, OX, OY), dirs, anims)
