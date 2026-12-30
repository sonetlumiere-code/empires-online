"""La piedra del mapa (SPEC-FOREST-DECOR §4.4): las rocas de la colina (`img.decor.rock.<v>`), los cascotes de un tile
agotado (`img.decor.rubble.<v>`) y el peñasco de un tile de montaña (`img.decor.peak.<v>`).

La roca se hace en tres pasos: unos bloques convexos dan el bulto; se funden en una sola piel (remallado por vóxeles), y
esa piel se labra como se rompe la roca de verdad: capas de distinta dureza que se hunden o sobresalen (cornisas), dos
familias de fracturas que la parten en bloques, y desgaste. Las piezas, la luz y el render son los de `trees.py`.

Medidas en tiles.
"""
import bisect
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

from models import trees
from models.trees import UP, VIEW

SOURCE = 'tools/art/models/rocks.py'

# Material → (oscuro, claro, si es de hojas, opciones de kit.rich). La colina es parda y cálida; la montaña, gris fría,
# del tono de su suelo (#6a6a6b).
TONES = {
    **trees.TONES,
    'rock': ('#6f664f', '#c9be9f', False, dict(grain=12, grain_amt=0.26, ao=0.12)),
    'cut': ('#958a6b', '#d3c8a8', False, dict(grain=20, grain_amt=0.18, ao=0.12)),
    'soil': ('#574a36', '#8a7859', False, dict(grain=16, grain_amt=0.4, ao=0.15)),
    'crag': ('#3f4247', '#a9abac', False, dict(grain=11, grain_amt=0.26, ao=0.10)),
    'scree': ('#4d4f52', '#9a9b9a', False, dict(grain=14, grain_amt=0.3, ao=0.12)),
    'lichen': ('#4f5640', '#8d9168', False, dict(grain=18, grain_amt=0.35, ao=0.12)),
    'scrub': ('#3a4c2c', '#76875a', True, dict(ao=0.2)),
}


def _block(rnd, x, y, rx, ry, h, turn=0.0, taper=0.7, slope=(0, 0), sides=6):
    """Un bloque: la envolvente de tres anillos irregulares. `slope`: cuánto sube su techo por tile en x y en y."""
    bm = bmesh.new()
    spin = [2 * math.pi * k / sides + rnd.uniform(-0.28, 0.28) for k in range(sides)]
    for z, s in ((-0.08, 1.1), (0.55, 0.5 + 0.5 * taper + 0.12), (1.0, taper)):
        for a in spin:
            q = Matrix.Rotation(turn, 3, 'Z') @ Vector((math.cos(a) * rx * s * rnd.uniform(0.88, 1.1), math.sin(a) * ry * s * rnd.uniform(0.88, 1.1), 0))
            top = q.x * slope[0] + q.y * slope[1] + rnd.uniform(-0.04, 0.04) * h
            bm.verts.new((x + q.x, y + q.y, z * h + top * max(0, z)))
    bmesh.ops.convex_hull(bm, input=bm.verts)
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def _skin(blocks, voxel):
    """Los bloques fundidos en una sola piel: (vértices, normales, caras)."""
    vs, fs = [], []
    for bm in blocks:
        bm.verts.index_update()
        base = len(vs)
        vs += [v.co.copy() for v in bm.verts]
        fs += [[base + v.index for v in f.verts] for f in bm.faces]
        bm.free()
    me = bpy.data.meshes.new('bulk')
    me.from_pydata(vs, [], fs)
    ob = bpy.data.objects.new('bulk', me)
    bpy.context.scene.collection.objects.link(ob)
    mod = ob.modifiers.new('piel', 'REMESH')
    mod.mode, mod.voxel_size, mod.adaptivity = 'VOXEL', voxel, 0
    got = ob.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh()
    out = [v.co.copy() for v in got.vertices], [v.normal.copy() for v in got.vertices], [list(p.vertices) for p in got.polygons]
    bpy.data.objects.remove(ob)
    return out


def _hash(*k):
    return random.Random(hash(tuple(int(n) for n in k))).random()


def massif(P, mat, blocks, voxel=0.016, dip=(0.0, 0.0), beds=(0.07, 0.17), joints=(0.24, 0.3), strike=0.3, ledge=0.06, chip=0.06,
           crack=0.035, wear=0.02, moss=0.0, tone=0.46, slant=0.12, fade=0.0):
    """La piel de unos bloques, labrada. `dip`: cuánto se inclinan las capas en x y en y; `beds`: grueso de una capa;
    `joints`: separación de las dos familias de fracturas, la primera girada `strike` y las dos vencidas
    `slant` (a plomo parecen sillares); `fade`: cuánto aclara hacia arriba, para que los de delante se
    despeguen de los de detrás; `ledge`, `chip`, `crack` y `wear`: cuánto se
    hunden una capa blanda, un bloque suelto, una fractura y el desgaste. Devuelve las repisas: [(punto, normal)]."""
    rnd = P.rnd
    vs, ns, fs = _skin(blocks, voxel)
    bed = Vector((-dip[0], -dip[1], 1)).normalized()
    cuts, soft, shade = [-1.5], [0.0], [0.0]
    while cuts[-1] < 3.5:
        cuts.append(cuts[-1] + rnd.uniform(*beds))
        # Alternan capas duras, que sobresalen, y blandas, que se hunden.
        soft.append((0.0 if len(cuts) % 2 else ledge) * rnd.uniform(0.6, 1.3))
        shade.append((0.07 if len(cuts) % 2 else -0.09) + rnd.uniform(-0.07, 0.07))
    a = Vector((math.cos(strike), math.sin(strike), slant)).normalized()
    b = Vector((-math.sin(strike), math.cos(strike), -0.8 * slant)).normalized()
    off = Vector((rnd.uniform(0, 40), rnd.uniform(0, 40), 0))
    salt = rnd.randrange(10 ** 6)
    out, tint = [], []
    for p, n in zip(vs, ns):
        warp = noise.noise(p * 2.2 + off)
        s = p.dot(bed) + 0.05 * warp
        i = bisect.bisect(cuts, s) - 1
        thick = cuts[i + 1] - cuts[i]
        low = (s - cuts[i]) / thick
        u, v = p.dot(a) / joints[0] + 0.55 * warp, p.dot(b) / joints[1] + 0.55 * noise.noise(p * 2.2 - off)
        # Las fracturas verticales atraviesan dos o tres capas y luego se desplazan.
        bench = i // 3
        u, v = u + _hash(salt, bench, 1), v + _hash(salt, bench, 2)
        cu, cv = math.floor(u), math.floor(v)
        edge = min(min(u - cu, cu + 1 - u) * joints[0], min(v - cv, cv + 1 - v) * joints[1])
        loose = _hash(salt, cu, cv, bench)
        fissure = max(0.0, 1 - edge / 0.02)
        seam = max(0.0, 1 - low * thick / 0.022)
        d = soft[i] + chip * loose + crack * max(fissure, 0.8 * seam) + wear * (noise.noise(p * 9 + off) + 0.6 * noise.noise(p * 21 - off))
        way = Vector((n.x, n.y, n.z * 0.45))
        out.append(p - way * d)
        tint.append(tone + shade[i] + 0.16 * (loose - 0.5) - 0.34 * max(fissure, 0.7 * seam) + 0.12 * noise.noise(p * 5 + off) + fade * (p.z - 0.5))
    parts = {mat: ([], []), 'lichen': ([], [])}
    shelves = []
    for f in fs:
        q = [out[k] for k in f]
        if max(v.z for v in q) < 0:
            continue
        n = (q[2] - q[0]).cross(q[3 % len(q)] - q[1])
        n = n.normalized() if n.length > 0 else UP
        c = sum(q, Vector()) / len(q)
        t = sum(tint[k] for k in f) / len(f) + 0.2 * (n.z - 0.4)
        flat = n.z > 0.72
        if flat and c.z > 0.12:
            shelves.append((c, n))
        green = moss > 0 and n.z > 0.45 and noise.noise(c * 4.5 + off * 2) > 0.5 - moss
        faces, tones = parts['lichen' if green else mat]
        faces.append(f)
        tones.append(t + 0.05)
    for name, (faces, tones) in parts.items():
        if faces:
            used = sorted({k for f in faces for k in f})
            at = {k: j for j, k in enumerate(used)}
            P.add(name, [out[k] for k in used], [[at[k] for k in f] for f in faces], tones)
    return shelves


def _mound(P, mat, rx, ry, h, cell=0.03, turn=0.0, tone=0.5):
    """Un montón bajo de borde roto. Devuelve la altura que tiene en un punto."""
    rnd = P.rnd
    off = Vector((rnd.uniform(0, 40), rnd.uniform(0, 40), 0))
    cos, sin = math.cos(turn), math.sin(turn)

    def height(x, y):
        u, v = (x * cos + y * sin) / rx, (-x * sin + y * cos) / ry
        r = math.hypot(u, v) + 0.3 * noise.noise(Vector((x * 5, y * 5, 0)) + off)
        return h * (max(0.0, 1 - r) ** 0.8 * (1 + 0.45 * noise.noise(Vector((x * 9, y * 9, 4)) + off))) - 0.012
    n = int(1.35 * max(rx, ry) / cell)
    grid = {(i, j): Vector((i * cell, j * cell, height(i * cell, j * cell))) for i in range(-n, n + 1) for j in range(-n, n + 1)}
    vs, fs, ts = [], [], []
    for i in range(-n, n):
        for j in range(-n, n):
            q = [grid[(i, j)], grid[(i + 1, j)], grid[(i + 1, j + 1)], grid[(i, j + 1)]]
            if max(p.z for p in q) <= 0:
                continue
            fs.append([len(vs) + k for k in range(4)])
            vs += q
            ts.append(tone + rnd.uniform(-0.15, 0.15))
    P.add(mat, vs, fs, ts)
    return height


def _spill(P, mat, height, reach, n, size, tone=0.5, squash=1.0):
    """Piedras sueltas sobre un montón, las mayores abajo."""
    rnd = P.rnd
    for _ in range(n):
        a, k = rnd.uniform(0, 2 * math.pi), math.sqrt(rnd.uniform(0.02, 1.0))
        x, y = math.cos(a) * reach[0] * k, math.sin(a) * reach[1] * k
        s = rnd.uniform(*size) * (0.65 + 0.5 * k)
        P.rock(mat, (x, y, max(0, height(x, y))), (s, s * rnd.uniform(0.65, 0.95), s * rnd.uniform(0.6, 0.9) * squash), 11, tone=tone + rnd.uniform(-0.2, 0.2))


# ── La colina ──

def _outcrop(blocks, dip, grass):
    """Un afloramiento: peñas pardas medio enterradas, con cantos y hierba al pie."""
    def make(P):
        rnd = P.rnd
        massif(P, 'rock', [_block(rnd, *b) for b in blocks], dip=dip, voxel=0.014, beds=(0.09, 0.17), joints=(0.27, 0.33), ledge=0.018, chip=0.032,
               crack=0.014, wear=0.012, moss=0.08, tone=0.52, slant=0.4, fade=0.35)
        reach = 0.42
        for _ in range(9):
            a, s = rnd.uniform(2.2, 6.6), rnd.uniform(0.025, 0.055)
            d = reach * rnd.uniform(0.85, 1.15)
            P.rock('rock', (math.cos(a) * d, math.sin(a) * d, 0), (s, s * 0.85, s * 0.8), 14)
        for a, d in grass:
            P.tuft('grass', (math.cos(a) * d, math.sin(a) * d, 0), 0.13, 14, 0.04)
    return make


def _rubble(spec):
    """Lo que queda de una cantera agotada: tierra removida y piedra partida de corte fresco; ni una peña en pie."""
    rx, ry, h, turn, slabs = spec

    def make(P):
        rnd = P.rnd
        height = _mound(P, 'soil', rx, ry, h, turn=turn)
        _spill(P, 'rock', height, (rx * 0.95, ry * 0.95), 30, (0.026, 0.058), 0.4)
        _spill(P, 'cut', height, (rx * 0.8, ry * 0.8), 9, (0.024, 0.045), 0.45)
        for x, y, s, a in slabs:
            # Lajas partidas, tumbadas.
            P.rock('cut', (x, y, max(0, height(x, y))), (s, s * 0.6, s * 0.38), 12, tone=0.5, turn=a)
    return make


# ── La montaña ──

def _peak(blocks, dip, strike, apron, scrub, **how):
    """Un peñasco: el macizo labrado, con su canchal al pie y alguna mata en las repisas."""
    def make(P):
        rnd = P.rnd
        height = _mound(P, 'scree', apron[0], apron[1], apron[2], cell=0.035, turn=apron[3], tone=0.42)
        shelves = massif(P, 'crag', [_block(rnd, *b) for b in blocks], dip=dip, strike=strike, moss=0.14, slant=0.4, fade=0.2,
                         **{**dict(beds=(0.12, 0.3), joints=(0.4, 0.46), ledge=0.035, chip=0.065, crack=0.02, wear=0.013), **how})
        _spill(P, 'scree', height, (apron[0], apron[1]), 80, (0.025, 0.065), 0.5)
        seen = [(c, n) for c, n in shelves if c.dot(VIEW) < 0.3 and 0.25 < c.z < 0.7 * P.top]
        for _ in range(scrub):
            c, _n = rnd.choice(seen)
            P.tuft('scrub', c - UP * 0.01, rnd.uniform(0.07, 0.11), 16, 0.035, lean=0.8)
    return make


def _ridge(right, back, wide, deep, h, taper, lean, turn=0.0):
    """Un bloque puesto en ejes de pantalla: a la derecha y hacia el fondo; `lean`: cuánto sube su techo a la derecha."""
    k = math.sqrt(0.5)
    return ((right + back) * k, (back - right) * k, wide, deep, h, turn - math.pi / 4, taper, (lean * k, -lean * k), 7)


# Bloque: (x, y, radio x, radio y, alto, giro, remate, pendiente del techo, lados). La cámara mira hacia +x+y: a la izquierda de la
# pantalla queda -x+y, y delante, -x-y.
ROCKS = {
    'roca1': (_outcrop([_ridge(-0.04, 0.12, 0.33, 0.26, 0.46, 0.6, 0.35, 0.2), _ridge(0.24, 0.0, 0.25, 0.22, 0.31, 0.62, -0.3, -0.2),
                        _ridge(-0.2, -0.12, 0.23, 0.17, 0.22, 0.62, 0.3, 0.3), _ridge(0.1, -0.2, 0.15, 0.12, 0.13, 0.65, 0)],
                       (0.2, -0.1), ((3.5, 0.34), (4.4, 0.33), (5.4, 0.42))), 43, 0.8, 'Roca 1'),
    'roca2': (_outcrop([_ridge(0.16, 0.08, 0.27, 0.25, 0.43, 0.58, -0.4, 0.3), _ridge(-0.16, 0.04, 0.29, 0.22, 0.29, 0.66, 0.35, -0.2),
                        _ridge(0.02, -0.18, 0.2, 0.14, 0.17, 0.65, 0.2, 0.2), _ridge(0.4, -0.1, 0.12, 0.1, 0.12, 0.7, 0)],
                       (-0.1, 0.18), ((3.3, 0.36), (4.1, 0.34), (5.0, 0.36))), 44, 0.8, 'Roca 2'),
    'cascote1': (_rubble((0.42, 0.36, 0.13, 0.3, ((-0.16, -0.08, 0.075, 0.4), (0.12, -0.17, 0.07, 1.9), (0.02, 0.1, 0.07, 2.6)))), 61, 0.6, 'Cascotes 1'),
    'cascote2': (_rubble((0.46, 0.3, 0.11, 1.9, ((0.1, 0.12, 0.08, 1.2), (-0.2, 0.02, 0.065, 0.1), (0.05, -0.2, 0.06, 2.2)))), 62, 0.6, 'Cascotes 2'),
    # Los dos son más anchos que un tile a lo ancho de la pantalla: en fila, sus hombros se funden en una cresta.
    # Una cuesta: capas muy inclinadas que suben a la derecha y se cortan en un farallón, con la cresta mellada.
    'pico1': (_peak([_ridge(0.08, 0.14, 0.42, 0.32, 1.5, 0.52, 0.55, 0.1), _ridge(-0.17, 0.16, 0.34, 0.28, 1.34, 0.5, -0.3, 0.4), _ridge(-0.38, 0.1, 0.36, 0.32, 0.94, 0.52, 0.7, -0.2),
                     _ridge(0.42, 0.04, 0.34, 0.3, 0.82, 0.5, -0.5, 0.3), _ridge(-0.04, -0.2, 0.44, 0.28, 0.78, 0.5, 0.8, -0.1),
                     _ridge(-0.54, -0.06, 0.28, 0.26, 0.44, 0.5, 0.7, 0.2), _ridge(0.36, -0.26, 0.3, 0.2, 0.42, 0.5, -0.4)],
                    (0.4, -0.4), 0.35, (0.8, 0.6, 0.16, -0.785), 3), 45, 1.95, 'Peñasco 1'),
    # Un lomo ancho y más bajo, de bancos gruesos casi llanos, con la cima roma y partida.
    'pico2': (_peak([_ridge(0.12, 0.16, 0.5, 0.34, 1.3, 0.62, -0.7, 0.15), _ridge(-0.34, 0.1, 0.42, 0.34, 0.92, 0.56, 0.3, -0.15),
                     _ridge(-0.02, -0.2, 0.46, 0.3, 0.64, 0.55, -0.4, 0.2), _ridge(0.54, -0.04, 0.3, 0.3, 0.64, 0.52, -0.7),
                     _ridge(-0.52, -0.16, 0.28, 0.24, 0.42, 0.5, 0.5, 0.3), _ridge(0.32, -0.3, 0.26, 0.2, 0.34, 0.55, -0.3)],
                    (-0.14, 0.1), 1.0, (0.82, 0.6, 0.15, -0.785), 4, beds=(0.16, 0.36)), 46, 1.95, 'Peñasco 2'),
}
GROUPS = {'rock': ('roca1', 'roca2'), 'rubble': ('cascote1', 'cascote2'), 'peak': ('pico1', 'pico2')}


def sprite(name):
    """Los pases de una pieza: (color, sombra, origen, alto del modelo en tiles)."""
    fn, seed, h, _ = ROCKS[name]
    return trees.render(fn, seed, h, TONES)


def generate():
    """Sus fotogramas del atlas `decor` y las filas de la hoja de contactos."""
    out = [f for group, names in GROUPS.items() for f in trees.frames(group, [lambda n=n: sprite(n) for n in names])]
    names = [(f.name, False) for f in out]
    return out, [names[:4], names[4:]]
