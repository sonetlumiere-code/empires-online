"""Los adornos del piloto (E47): `img.decor.tree.<v>` y `img.decor.stump.<v>`, v = 0..3. Ya no se genera: los del juego
son los de `trees.py`, y el atlas que salió de aquí se guarda en `tools/art/pilot/` para las muestras.

Como en apps/web/src/render/art/catalog.ts: v0 y v1 son frondosos (v1, un poco menor) y v2 y v3
pinos (v3, el menor). Diseño propio: la copa es un racimo de masas deformadas por un ruido
determinista; el pino, faldas cónicas con el borde dentado. Sin máscara; con sombra.
"""
import math
import random

import scene as S
from models import common as C

VARIANTS = range(4)


def _mats():
    return {
        'bark': S.material('bark', '#4d3826', noise=('#3a2a1c', 0.6), noise_scale=80),
        'leaf': S.material('leaf', '#436436', noise=('#2d4a28', 0.7), noise_scale=14, rough=0.95),
        'leafL': S.material('leafL', '#557a42', noise=('#436436', 0.6), noise_scale=14, rough=0.95),
        'pine': S.material('pine', '#34553a', noise=('#26402a', 0.7), noise_scale=12, rough=0.95),
        'cut': S.material('cut', '#b59468', noise=('#9a7850', 0.5), noise_scale=30),
    }


def _trunk(M, h, r, rnd):
    C.cyl('trunk', r, r * 0.6, h, mat=M['bark'], segs=8, base=True)
    # El cuello de la raíz, ensanchado.
    C.cyl('flare', r * 1.7, r, 0.05, mat=M['bark'], segs=8, base=True)


def leafy(v):
    M = _mats()
    rnd = random.Random(70 + v)
    z = 1.0 if v == 0 else 0.86
    _trunk(M, 0.5 * z, 0.045 * z, rnd)
    for k, ang in enumerate((0.6, 2.4, 4.4)):
        a = (math.cos(ang) * 0.02, math.sin(ang) * 0.02, 0.33 * z)
        b = (math.cos(ang) * 0.18 * z, math.sin(ang) * 0.18 * z, 0.58 * z)
        C.segment(f'branch{k}', a, b, 0.022 * z, 0.012 * z, mat=M['bark'], segs=6)
    # Las masas de la copa: una central y otras alrededor, más altas en el centro.
    lobes = [(0, 0, 0.78, 0.26)]
    n = 6 if v == 0 else 5
    for k in range(n):
        ang = k * 2 * math.pi / n + rnd.uniform(-0.3, 0.3)
        rr = rnd.uniform(0.17, 0.22)
        lobes.append((math.cos(ang) * rr, math.sin(ang) * rr, rnd.uniform(0.6, 0.78), rnd.uniform(0.16, 0.2)))
    lobes.append((rnd.uniform(-0.05, 0.05), rnd.uniform(-0.05, 0.05), 0.98, 0.17))
    for k, (x, y, h, r) in enumerate(lobes):
        C.lumpy(f'lobe{k}', r * z, (x * z, y * z, h * z), (1, 1, 0.85), M['leaf' if k % 3 else 'leafL'], None,
                seed=v * 31 + k, amount=0.18, subdiv=3, freq=5.0)


def pine(v):
    M = _mats()
    z = 0.92 if v == 2 else 0.76
    _trunk(M, 0.4 * z, 0.04 * z, None)
    tiers = 4
    for i in range(tiers):
        base_z = (0.18 + i * 0.24) * z
        r = (0.36 - i * 0.07) * z
        h = 0.42 * z
        # Una falda: un cono cuyo borde alterna puntas y entrantes.
        n = 14
        verts = [(0, 0, base_z + h)]
        for k in range(2 * n):
            ang = k * math.pi / n + i * 0.4
            rr = r if k % 2 == 0 else r * 0.78
            dz = -0.03 * z if k % 2 == 0 else 0.02 * z
            verts.append((math.cos(ang) * rr, math.sin(ang) * rr, base_z + dz))
        verts.append((0, 0, base_z + 0.06 * z))
        m = len(verts) - 1
        faces = [(0, 1 + k, 1 + (k + 1) % (2 * n)) for k in range(2 * n)]
        faces += [(m, 1 + (k + 1) % (2 * n), 1 + k) for k in range(2 * n)]
        C.mesh_from(f'tier{i}', verts, faces, M['pine'], smooth=False)


def stump(v):
    M = _mats()
    h = 0.07 + v * 0.012
    r = 0.06 + (v % 2) * 0.008
    C.cyl('stump', r * 1.1, r, h, mat=M['bark'], segs=10, base=True)
    C.cyl('cut', r * 0.92, r * 0.92, 0.006, loc=(0, 0, h), mat=M['cut'], segs=10, base=True, rot=(0.12 * (v - 1.5), 0, 0))
    for k in range(3):
        ang = k * 2.1 + v
        C.segment(f'root{k}', (0, 0, 0.03), (math.cos(ang) * r * 1.9, math.sin(ang) * r * 1.9, 0.0), r * 0.35, r * 0.15, mat=M['bark'], segs=6)


def generate():
    import pack
    frames = []
    for kind in ('tree', 'stump'):
        W, H, OX, OY = (300, 240, 110, 200) if kind == 'tree' else (128, 96, 48, 64)
        for v in VARIANTS:
            S.reset()
            S.setup(W, H, OX, OY)
            if kind == 'stump':
                stump(v)
            elif v < 2:
                leafy(v)
            else:
                pine(v)
            color = S.render_color()
            shadow = S.render_shadow()
            frames.append(pack.Frame(f'img.decor.{kind}.{v}', (OX, OY), color, None, shadow))
    rows = [[(f.name, False) for f in frames[:4]], [(f.name, False) for f in frames[4:]]]
    return frames, rows
