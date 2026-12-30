"""Los adornos de prueba de «el bosque y los adornos» (maquetas; el atlas del juego sigue saliendo de tree.py).

Seis árboles, dos tocones, los adornos del prado, las rocas de colina y los peñascos. Las copas son racimos de masas
cubiertas de hojas sueltas, cada una con su tono y con la normal de su masa (así la copa coge la luz como un volumen y
el borde queda roto); debajo, un núcleo oscuro que tapa los huecos. Luz y oclusión, las de los edificios (town.py).

Medidas en tiles. `H` es la altura nominal del bosque; cada especie mide la suya en proporción (`TREES`).
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

import scene as S
from models import kit

UP = Vector((0, 0, 1))
VIEW = Vector((math.cos(S.ELEVATION) * math.cos(S.YAW), math.cos(S.ELEVATION) * math.sin(S.YAW), -math.sin(S.ELEVATION)))

# Material → (oscuro, claro, opciones de kit.rich).
TONES = {
    'bark': ('#46382a', '#7a6549', dict(grain=26, grain_amt=0.45)),
    'barkR': ('#5a4030', '#967052', dict(grain=26, grain_amt=0.4)),
    'barkG': ('#5d594d', '#98917d', dict(grain=26, grain_amt=0.35)),
    'cut': ('#a07c4c', '#d3b27c', dict(grain=30, grain_amt=0.2)),
    'oak': ('#2c4720', '#71893f', dict()),
    'holm': ('#34472b', '#74875a', dict()),
    'beech': ('#36542a', '#82984f', dict()),
    'stone': ('#284826', '#6a883f', dict()),
    'fir': ('#25442f', '#64865a', dict()),
    'cypress': ('#2a4426', '#617d49', dict()),
    'core': ('#2a3d20', '#344a28', dict()),
    'grass': ('#56732f', '#a3b562', dict(ao=0.2)),
    'straw': ('#8c8145', '#cfc07a', dict(ao=0.2)),
    'shrub': ('#3b5527', '#879f4e', dict()),
    'shrubG': ('#54684a', '#a0ae86', dict()),
    'poppy': ('#c42a18', '#f0553a', dict(ao=0.3)),
    'yellow': ('#cf9e26', '#f0d060', dict(ao=0.3)),
    'white': ('#d8d2bd', '#fbf7e8', dict(ao=0.3)),
    'violet': ('#6a4f8f', '#a68cc4', dict(ao=0.3)),
    'rock': ('#7f765f', '#c6bb9c', dict(grain=12, grain_amt=0.3, ao=0.12)),
    'crag': ('#58595b', '#a6a49f', dict(grain=10, grain_amt=0.32, ao=0.12)),
}
LEAVES = {'oak', 'holm', 'beech', 'stone', 'fir', 'cypress', 'grass', 'straw', 'shrub', 'shrubG', 'poppy', 'yellow', 'white', 'violet'}


class Pile:
    """Las piezas de un modelo, por material; `flush` hace una malla con cada uno."""

    def __init__(self, seed):
        self.rnd = random.Random(seed)
        self.data = {}
        self.top = 0.0

    def add(self, mat, verts, faces, tint, normal=None):
        vs, fs, ts, ns = self.data.setdefault(mat, ([], [], [], []))
        base = len(vs)
        vs += [tuple(v) for v in verts]
        ns += [tuple(normal) if normal is not None else (0, 0, 1)] * len(verts)
        self.top = max(self.top, max(v[2] for v in verts))
        for i, f in enumerate(faces):
            fs.append([base + k for k in f])
            ts.append(min(1, max(0, tint[i] if isinstance(tint, list) else tint)))

    def flush(self):
        for name, (vs, fs, ts, ns) in self.data.items():
            dark, light, more = TONES[name]
            me = bpy.data.meshes.new(name)
            me.from_pydata(vs, [], fs)
            me.attributes.new('tint', 'FLOAT', 'FACE').data.foreach_set('value', ts)
            me.materials.append(kit.rich(name, dark, light, **{'grain_amt': 0.15, 'ao': 0.16, **more}))
            if name in LEAVES:
                me.shade_smooth()
                me.normals_split_custom_set_from_vertices(ns)
            bpy.context.scene.collection.objects.link(bpy.data.objects.new('decor_' + name, me))

    # ── Piezas ──

    def limb(self, mat, pts, r0, r1, segs=8, tint=0.5):
        """Un tronco o una rama: un tubo que sigue `pts`, de radio `r0` a `r1`."""
        pts = [Vector(p) for p in pts]
        n = len(pts)
        vs, fs, ts = [], [], []
        for i, p in enumerate(pts):
            d = (pts[min(i + 1, n - 1)] - pts[max(i - 1, 0)]).normalized()
            a = d.cross(Vector((0.3, 1, 0.1))).normalized()
            b = d.cross(a)
            r = r0 + (r1 - r0) * i / (n - 1)
            for k in range(segs):
                t = 2 * math.pi * k / segs
                rr = r * (1 + 0.13 * math.sin(3 * t + i))
                vs.append(p + a * math.cos(t) * rr + b * math.sin(t) * rr)
        for i in range(n - 1):
            for k in range(segs):
                j = (k + 1) % segs
                fs.append((i * segs + k, i * segs + j, (i + 1) * segs + j, (i + 1) * segs + k))
                ts.append(tint + self.rnd.uniform(-0.3, 0.3))
        fs.append(tuple(range((n - 1) * segs, n * segs)))
        ts.append(tint)
        self.add(mat, vs, fs, ts)

    def leaf(self, mat, p, n, along, ln, wd, tint):
        """Una hoja (o un manojo): un rombo alargado en `along`, de cara a la cámara, que se ilumina con la normal `n`."""
        g = n + Vector([self.rnd.uniform(-0.55, 0.55) for _ in range(3)])
        side = along.cross(g).normalized()
        g = side.cross(along)
        if g.dot(VIEW) > 0:
            side = -side
        q = [p - along * ln * 0.5, p + side * wd * 0.5 - along * ln * 0.05, p + along * ln * 0.5, p - side * wd * 0.5 - along * ln * 0.05]
        self.add(mat, q, [(0, 1, 2, 3)], tint, n)

    def core(self, c, r, sq=(1, 1, 1), mat='core'):
        """El núcleo de una masa: una bola oscura que no deja ver a través."""
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
        vs = [Vector((v.co.x * sq[0], v.co.y * sq[1], v.co.z * sq[2])) + Vector(c) for v in bm.verts]
        self.add(mat, vs, [[v.index for v in f.verts] for f in bm.faces], 0.3)
        bm.free()

    def crown(self, mat, lobes, size, cover=3.6, droop=0.35, tone=0.5):
        """Una copa: `lobes` es una lista de (centro, radio, aplastado). Las hojas van en la piel de cada masa, abolladas
        por un ruido, y las que caen dentro de otra masa se quitan."""
        rnd = self.rnd
        zs = [c[2] for c, _, _ in lobes]
        lo, hi = min(zs) - 0.1, max(z + r * s for (_, r, s), z in zip(lobes, zs))
        # La normal de cada hoja mezcla la de su masa y la de la copa entera: el árbol tiene un lado de luz y otro de sombra.
        heart = Vector((0, 0, lo + 0.3 * (hi - lo)))
        for i, (c, r, sq) in enumerate(lobes):
            c = Vector(c)
            self.core(c, r * 0.86, (1, 1, sq))
            lt = rnd.uniform(-0.13, 0.13)
            for _ in range(int(cover * 4 * math.pi * r * r * (0.5 + 0.5 * sq) / (size * size * 0.5))):
                z = rnd.uniform(-0.8, 1)
                a = rnd.uniform(0, 2 * math.pi)
                h = math.sqrt(1 - z * z)
                n = Vector((h * math.cos(a), h * math.sin(a), z))
                bump = noise.noise(n * 2.6 + Vector((i * 7.1, 0, 0)))
                q = n * r * (0.95 + 0.26 * bump + rnd.uniform(-0.06, 0.07))
                p = c + Vector((q.x, q.y, q.z * sq))
                if any(j != i and (Vector(((p.x - d[0]), (p.y - d[1]), (p.z - d[2]) / s2))).length < r2 * 0.84 for j, (d, r2, s2) in enumerate(lobes)):
                    continue
                n2 = (Vector((n.x, n.y, n.z / max(sq, 0.4))).normalized() + (p - heart).normalized() * 0.9).normalized()
                along = (n2.cross(UP) * rnd.uniform(-1, 1) - UP * droop + n2 * rnd.uniform(0.1, 0.7) + UP * rnd.uniform(-0.3, 0.3)).normalized()
                s = size * rnd.uniform(0.75, 1.3)
                t = tone + lt + 0.4 * ((p.z - lo) / (hi - lo) - 0.5) + 0.5 * bump + rnd.uniform(-0.13, 0.13)
                self.leaf(mat, p, n2, along, s * 1.25, s * 0.8, t)

    def rock(self, mat, c, size, n=16, tone=0.5, turn=None):
        """Una piedra de caras planas: la envolvente convexa de unos puntos al azar en un elipsoide, medio enterrada."""
        rnd = self.rnd
        turn = rnd.uniform(0, 6.28) if turn is None else turn
        R = Matrix.Rotation(turn, 3, 'Z')
        bm = bmesh.new()
        for _ in range(n):
            # Lo que pasaría de cierta altura se queda en ella: sale una meseta y no una punta.
            z, a = rnd.uniform(-0.3, 1.0), rnd.uniform(0, 2 * math.pi)
            q = math.sqrt(1 - min(z, 0.8) ** 2) * rnd.uniform(0.85, 1.0)
            v = Vector((math.cos(a) * q, math.sin(a) * q, min(z, 0.78) + rnd.uniform(-0.05, 0.05)))
            bm.verts.new(R @ Vector((v.x * size[0], v.y * size[1], v.z * size[2])) + Vector(c))
        bmesh.ops.convex_hull(bm, input=bm.verts)
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context='VERTS')
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(14), verts=bm.verts, edges=bm.edges)
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        bm.verts.index_update()
        self.add(mat, [v.co.copy() for v in bm.verts], [[v.index for v in f.verts] for f in bm.faces],
                 [tone + 0.16 * f.normal.z + rnd.uniform(-0.22, 0.22) for f in bm.faces])
        bm.free()

    def tuft(self, mat, c, h, n, spread, tone=0.5, lean=0.5):
        """Una mata: briznas que salen de un punto y se abren."""
        rnd = self.rnd
        c = Vector(c)
        for _ in range(n):
            a = rnd.uniform(0, 2 * math.pi)
            out = Vector((math.cos(a), math.sin(a), 0))
            k = rnd.random() ** 0.7
            along = (UP + out * lean * k * 1.6).normalized()
            ln = h * rnd.uniform(0.6, 1.05)
            foot = c + out * spread * k
            n2 = (out * 0.5 + UP * 0.8).normalized()
            self.leaf(mat, foot + along * ln * 0.45, n2, along, ln, 0.03, tone + rnd.uniform(-0.3, 0.3) - 0.2 * k)


def _on_disc(rnd, r):
    a, k = rnd.uniform(0, 2 * math.pi), math.sqrt(rnd.random()) * r
    return math.cos(a) * k, math.sin(a) * k


def _roots(P, mat, r, n=5):
    for k in range(n):
        a = k * 2 * math.pi / n + P.rnd.uniform(-0.3, 0.3)
        d = Vector((math.cos(a), math.sin(a), 0))
        P.limb(mat, [d * r * 0.3 + UP * r * 1.6, d * r * 1.1 + UP * r * 0.55, d * r * 2.0 - UP * r * 0.1], r * 0.5, r * 0.18, 5)


# ── Los árboles ──

def oak(P, h):
    """Roble: ancho, copa de masas sueltas a distintas alturas, tronco grueso con ramas a la vista."""
    r = 0.045 * h
    P.limb('bark', [(0, 0, -0.02), (0.01 * h, 0, 0.12 * h), (-0.01 * h, 0.01 * h, 0.26 * h), (0, 0, 0.45 * h)], r * 1.15, r * 0.6)
    _roots(P, 'bark', r)
    lobes = [((0, 0, 0.66 * h), 0.21 * h, 0.85), ((0.03 * h, 0.02 * h, 0.83 * h), 0.155 * h, 0.85)]
    for k, (a, d, z, rr) in enumerate(((0.3, 0.25, 0.52, 0.15), (1.5, 0.22, 0.6, 0.165), (2.6, 0.26, 0.5, 0.15), (3.7, 0.24, 0.62, 0.16), (4.75, 0.25, 0.54, 0.155), (5.6, 0.2, 0.7, 0.14))):
        c = Vector((math.cos(a) * d * h, math.sin(a) * d * h, z * h))
        lobes.append((tuple(c), rr * h, 0.8))
        P.limb('bark', [(0, 0, 0.24 * h), c * 0.45 + UP * 0.19 * h, c - UP * 0.04 * h], r * 0.5, r * 0.2, 6)
    P.crown('oak', lobes, 0.062)


def holm(P, h):
    """Encina: cúpula baja, ancha y densa, casi hasta el suelo, de verde grisáceo; dos pies."""
    r = 0.05 * h
    for s in (-1, 1):
        d = Vector((1, -1, 0)).normalized() * s
        P.limb('barkG', [d * 0.03 * h - UP * 0.02, d * 0.06 * h + UP * 0.16 * h, d * 0.14 * h + UP * 0.42 * h], r, r * 0.6)
    _roots(P, 'barkG', r * 0.9, 4)
    lobes = [((0, 0, 0.62 * h), 0.33 * h, 0.95)]
    for k in range(7):
        a = k * 2 * math.pi / 7 + 0.35
        z = (0.46, 0.55, 0.49)[k % 3]
        lobes.append(((math.cos(a) * 0.3 * h, math.sin(a) * 0.3 * h, z * h), 0.19 * h, 0.85))
    P.crown('holm', lobes, 0.05, tone=0.45)


def beech(P, h):
    """Haya: copa alta y ovalada, de verde claro, sobre un tronco liso y gris."""
    r = 0.034 * h
    P.limb('barkG', [(0, 0, -0.02), (0, 0.005 * h, 0.2 * h), (0.005 * h, 0, 0.5 * h)], r * 1.1, r * 0.6, tint=0.7)
    _roots(P, 'barkG', r)
    lobes = [((0, 0, 0.42 * h), 0.18 * h, 1.0), ((0, 0, 0.6 * h), 0.205 * h, 1.1), ((0.01 * h, -0.01 * h, 0.79 * h), 0.155 * h, 1.3)]
    for k in range(9):
        a = k * 2.4 + 0.5
        t = k / 8
        d = (0.14, 0.15, 0.105)[min(2, int(t * 3))]
        lobes.append(((math.cos(a) * d * h, math.sin(a) * d * h, (0.34 + 0.44 * t) * h), (0.12 - 0.02 * t) * h, 1.15))
    P.crown('beech', lobes, 0.055, droop=0.5)


def stone_pine(P, h):
    """Pino piñonero: tronco rojizo, alto y desnudo, que se abre en varillas bajo una copa de parasol."""
    r = 0.03 * h
    P.limb('barkR', [(0, 0, -0.02), (0.02 * h, -0.02 * h, 0.2 * h), (0.02 * h, -0.02 * h, 0.4 * h), (0, 0, 0.6 * h)], r * 1.15, r * 0.7)
    _roots(P, 'barkR', r, 4)
    lobes = [((0, 0, 0.85 * h), 0.2 * h, 0.55)]
    for k in range(8):
        a = k * 2 * math.pi / 8 + P.rnd.uniform(-0.2, 0.2)
        d = 0.235 * h * P.rnd.uniform(0.9, 1.08)
        c = Vector((math.cos(a) * d, math.sin(a) * d, (0.755 + 0.035 * (k % 2)) * h))
        lobes.append((tuple(c), 0.135 * h, 0.55))
        P.limb('barkR', [(0.015 * h, -0.015 * h, 0.5 * h), c * 0.5 + UP * 0.27 * h, c - UP * 0.02 * h], r * 0.42, r * 0.2, 5)
    P.crown('stone', lobes, 0.048, droop=0.0, tone=0.5)


def fir(P, h):
    """Abeto: pisos de ramas caídas, cada una con su forma, que se afinan hasta una guía."""
    rnd = P.rnd
    r = 0.028 * h
    P.limb('bark', [(0, 0, -0.02), (0, 0, 0.45 * h), (0, 0, 0.9 * h)], r, r * 0.15)
    _roots(P, 'bark', r, 4)
    floors = 11
    for i in range(floors):
        t = i / (floors - 1)
        z = (0.15 + 0.77 * t ** 0.92) * h
        reach = (0.245 * (1 - t) ** 0.9 + 0.025) * h
        n = round(11 - 6 * t)
        turn = rnd.uniform(0, 6.28)
        P.core((0, 0, z), reach * 0.5, (1, 1, 0.8))
        for k in range(n):
            a = turn + 2 * math.pi * k / n + rnd.uniform(-0.16, 0.16)
            out = Vector((math.cos(a), math.sin(a), 0))
            side = Vector((-out.y, out.x, 0))
            ln = reach * rnd.uniform(0.8, 1.12)
            lt = rnd.uniform(-0.12, 0.12)
            steps = max(3, int(ln / 0.028))
            for s in range(steps):
                u = (s + 0.6) / steps
                p = Vector((0, 0, z)) + out * ln * u + UP * (0.03 * h * (1 - t) * u - 0.10 * h * (0.4 + 0.6 * (1 - t)) * u * u)
                wide = ln * 0.30 * math.sin(math.pi * min(1, 0.25 + 0.75 * u)) + 0.008
                for _ in range(5):
                    w = rnd.uniform(-1, 1)
                    q = p + side * w * wide + UP * rnd.uniform(-0.012, 0.012) - UP * abs(w) * 0.02
                    along = (out + side * w * 0.8 - UP * rnd.uniform(0.25, 0.7)).normalized()
                    nn = (UP * 0.75 + out * 0.75 + side * w * 0.35).normalized()
                    P.leaf('fir', q, nn, along, 0.07, 0.032, 0.32 + 0.38 * u + lt + rnd.uniform(-0.15, 0.15))
    P.leaf('fir', Vector((0, 0, 0.975 * h)), Vector((-0.5, 0.2, 0.6)).normalized(), UP, 0.08, 0.02, 0.7)


def cypress(P, h):
    """Ciprés: una llama estrecha y oscura, con vetas que suben."""
    rnd = P.rnd
    r = 0.022 * h
    P.limb('bark', [(0, 0, -0.02), (0, 0, 0.3 * h)], r * 1.2, r)

    def radius(t, a):
        body = 0.105 * math.sin(math.pi * min(1, t * 0.93 + 0.07) ** 0.72) ** 0.8
        return h * body * (1 + 0.16 * math.sin(3 * a + 2 + 3 * t) + 0.10 * math.sin(7 * a + 1.3 * t * 7))
    for i in range(12):
        t = 0.05 + i * 0.075
        P.core((0, 0, (0.08 + 0.92 * t) * h), radius(t, 1) * 0.86, (1, 1, 1.3))
    for _ in range(int(2600 * h * h / 2.9)):
        t = rnd.random() ** 1.1
        a = rnd.uniform(0, 2 * math.pi)
        out = Vector((math.cos(a), math.sin(a), 0))
        rr = radius(t, a)
        vein = 0.5 * math.sin(3 * a + 2 + 3 * t) + 0.35 * math.sin(7 * a + 1.3 * t * 7)
        p = out * rr * rnd.uniform(0.93, 1.07) + UP * (0.08 + 0.91 * t) * h
        nn = (out + UP * (0.05 + 0.7 * t * t)).normalized()
        along = (UP + out * rnd.uniform(-0.05, 0.3) + out.cross(UP) * rnd.uniform(-0.2, 0.2)).normalized()
        P.leaf('cypress', p, nn, along, 0.085, 0.034, 0.42 + 0.3 * vein + 0.15 * t + rnd.uniform(-0.14, 0.14))


# Nombre → (modelo, semilla, cuánto mide respecto a la altura nominal, rótulo).
TREES = {
    'roble': (oak, 11, 1.0, 'Roble'),
    'encina': (holm, 12, 0.78, 'Encina'),
    'haya': (beech, 13, 1.12, 'Haya'),
    'pinonero': (stone_pine, 14, 1.05, 'Pino piñonero'),
    'abeto': (fir, 15, 1.15, 'Abeto'),
    'cipres': (cypress, 16, 1.12, 'Ciprés'),
}
LEAFY, PINES = ('roble', 'encina', 'haya'), ('pinonero', 'abeto', 'cipres')


def stump(P, kind):
    """El tocón: corteza, el corte con su cuña de tala y sus raíces. 0, de frondoso (con un rebrote); 1, de pino."""
    mat, r, h = (('bark', 0.085, 0.13), ('barkR', 0.07, 0.17))[kind]
    P.limb(mat, [(0, 0, -0.02), (0, 0, h * 0.5), (0, 0, h)], r * 1.15, r, 12)
    n = 14
    for q, t in ((0.93, 0.75), (0.6, 0.45), (0.5, 0.8), (0.2, 0.4)):
        z = h + 0.004 * (1.2 - q) * 4
        P.add('cut', [(math.cos(2 * math.pi * k / n) * r * q, math.sin(2 * math.pi * k / n) * r * q, z + (0.012 if k > n / 2 else 0)) for k in range(n)], [tuple(range(n))], t)
    _roots(P, mat, r, 5)
    if kind == 0:
        P.tuft('grass', (-0.08, -0.07, 0), 0.13, 12, 0.03)
    else:
        P.rock('cut', (0.13, -0.09, 0.0), (0.035, 0.02, 0.02))


# ── Los adornos del prado ──

def _shrub(mat, seed_lobes, h, size=0.04):
    def make(P):
        rnd = P.rnd
        lobes = [((0, 0, h * 0.5), h * 0.5, 0.95)]
        for k in range(seed_lobes):
            a = k * 2 * math.pi / seed_lobes + rnd.uniform(-0.3, 0.3)
            d = h * rnd.uniform(0.45, 0.62)
            lobes.append(((math.cos(a) * d, math.sin(a) * d, h * rnd.uniform(0.24, 0.36)), h * rnd.uniform(0.26, 0.36), 0.9))
        P.crown(mat, lobes, size, tone=0.5)
    return make


def _tufts(mat, h, n, spots, flower=None, heads=0):
    def make(P):
        rnd = P.rnd
        for k in range(spots):
            x, y = (0, 0) if k == 0 else _on_disc(rnd, 0.15)
            P.tuft(mat, (x, y, 0), h * (1 if k == 0 else rnd.uniform(0.6, 0.85)), n, 0.045)
        for _ in range(heads):
            x, y = _on_disc(rnd, 0.17)
            z = h * rnd.uniform(0.75, 1.15)
            P.limb('grass', [(x, y, 0), (x + 0.01, y, z)], 0.006, 0.005, 4)
            for j in range(3):
                a = j * 2.1 + x * 40
                d = Vector((math.cos(a), math.sin(a), 0.4)).normalized()
                P.leaf(flower, Vector((x, y, z)) + d * 0.012, UP, d, 0.052, 0.045, 0.6 + rnd.uniform(-0.3, 0.3))
    return make


def _spikes(P):
    """Una mata de lavanda: espigas violetas sobre hojas grises."""
    P.tuft('shrubG', (0, 0, 0), 0.17, 46, 0.09, lean=0.7)
    for _ in range(26):
        a, k = P.rnd.uniform(0, 6.28), P.rnd.random() ** 0.6
        out = Vector((math.cos(a), math.sin(a), 0))
        along = (UP + out * k * 0.75).normalized()
        P.leaf('violet', out * 0.07 * k + along * P.rnd.uniform(0.2, 0.27), (UP + out).normalized(), along, 0.085, 0.032, P.rnd.uniform(0.2, 0.9))


def _pebbles(big, some, grass=True):
    def make(P):
        rnd = P.rnd
        P.rock('rock', (0, 0, 0.02), (big, big * 0.8, big * 0.75), 18)
        for k in range(some):
            a = 2.2 + k * 1.7
            d = big * rnd.uniform(1.15, 1.6)
            s = big * rnd.uniform(0.28, 0.5)
            P.rock('rock', (math.cos(a) * d, math.sin(a) * d, 0), (s, s * 0.85, s * 0.8), 12)
        if grass:
            for a in (3.4, 4.9):
                P.tuft('grass', (math.cos(a) * big * 1.05, math.sin(a) * big * 1.05, 0), 0.11, 14, 0.03)
    return make


# Nombre → (modelo, semilla, rótulo).
MEADOW = {
    'mata': (_tufts('grass', 0.22, 44, 2), 21, 'Mata'),
    'matas': (_tufts('grass', 0.16, 28, 5), 22, 'Matas bajas'),
    'pajiza': (_tufts('straw', 0.28, 46, 2), 23, 'Hierba seca'),
    'amapolas': (_tufts('grass', 0.12, 20, 3, 'poppy', 9), 24, 'Amapolas'),
    'amarillas': (_tufts('grass', 0.11, 20, 3, 'yellow', 11), 25, 'Botón de oro'),
    'margaritas': (_tufts('grass', 0.10, 20, 3, 'white', 11), 26, 'Margaritas'),
    'lavanda': (_spikes, 27, 'Lavanda'),
    'arbusto': (_shrub('shrub', 5, 0.36), 28, 'Lentisco'),
    'arbustoGris': (_shrub('shrubG', 4, 0.27), 29, 'Jara gris'),
    'piedra': (_pebbles(0.15, 2), 30, 'Piedra'),
    'guijarros': (_pebbles(0.08, 4), 31, 'Guijarros'),
}


# ── Las rocas de colina y los peñascos ──

def _hill_rock(spots, low=1.0):
    """Un afloramiento bajo: peñas medio enterradas, más anchas que altas, con cantos y hierba al pie.
    `spots`: (x, y, radio, alto) de cada peña, en tiles."""
    def make(P):
        rnd = P.rnd
        for x, y, r, h in spots:
            P.rock('rock', (x, y, 0), (r * rnd.uniform(1.0, 1.2), r * rnd.uniform(0.75, 0.95), h * 1.2 * low), 30, tone=0.5)
        reach = max(math.hypot(x, y) + r for x, y, r, _ in spots)
        for _ in range(4 + int(4 * reach)):
            a, s = rnd.uniform(0, 6.28), rnd.uniform(0.025, 0.06)
            d = reach * rnd.uniform(0.85, 1.12)
            P.rock('rock', (math.cos(a) * d, math.sin(a) * d, 0), (s, s * 0.85, s * 0.8), 14)
        for _ in range(3 + int(3 * reach)):
            a = rnd.uniform(2.4, 5.5)
            P.tuft('grass', (math.cos(a) * reach * 0.8, math.sin(a) * reach * 0.8, 0), 0.13, 14, 0.04)
    return make


def _crag(wide, tall, summits):
    """Un peñasco: un macizo ancho con varias cimas, crestas y repisas, hecho como un relieve de caras planas.
    `summits`: (x, y, alto, radio) en proporción a `wide` y `tall`."""
    def make(P):
        rnd = P.rnd
        cell = 0.075 + 0.035 * wide
        n = int(wide * 1.25 / cell)
        off = Vector((rnd.uniform(0, 50), rnd.uniform(0, 50), 0))

        def height(x, y):
            u, v = x / wide, y / wide
            # El borde de cada cima no es un círculo: la roca avanza y retrocede.
            jag = 0.24 * noise.noise(Vector((u * 2.6, v * 2.6, 0)) + off) + 0.12 * noise.noise(Vector((u * 7, v * 7, 3)) + off)
            best = max(h * (1 - (math.hypot(u - a, v - b) / r + jag)) for a, b, h, r in summits)
            ridge = 1 - abs(noise.noise(Vector((x * 3.1, y * 3.1, 7)) + off)) * 2
            z = best + 0.13 * (ridge - 0.5) * min(1, max(0, best) * 3)
            if z > 0:
                # Repisas: la pendiente se rompe en escalones de pared y rellano.
                step = 0.24
                f = z / step
                q = f - math.floor(f)
                z = 0.5 * z + 0.5 * step * (math.floor(f) + (q * 0.4 if q < 0.55 else 0.22 + (q - 0.55) * 1.733))
            return z * tall
        grid = {}
        for i in range(-n, n + 1):
            for j in range(-n, n + 1):
                x, y = (i + rnd.uniform(-0.3, 0.3)) * cell, (j + rnd.uniform(-0.3, 0.3)) * cell
                grid[(i, j)] = Vector((x, y, max(-0.05, height(x, y))))
        vs, fs, ts = [], [], []
        for i in range(-n, n):
            for j in range(-n, n):
                a, b, c, d = grid[(i, j)], grid[(i + 1, j)], grid[(i + 1, j + 1)], grid[(i, j + 1)]
                for tri in (((a, b, c), (a, c, d)) if (i + j) % 2 else ((a, b, d), (b, c, d))):
                    if max(p.z for p in tri) <= 0.0:
                        continue
                    up = (tri[1] - tri[0]).cross(tri[2] - tri[0]).normalized().z
                    k = len(vs)
                    vs += tri
                    fs.append((k, k + 1, k + 2))
                    mid = sum(p.z for p in tri) / 3 / tall
                    ts.append(0.2 + 0.42 * up + 0.22 * mid + rnd.uniform(-0.1, 0.1))
        P.add('crag', vs, fs, ts)
        for _ in range(int(16 * wide)):
            a = rnd.uniform(0, 6.28)
            d = wide * rnd.uniform(0.78, 1.08)
            s = rnd.uniform(0.025, 0.07)
            P.rock('crag', (math.cos(a) * d, math.sin(a) * d, 0), (s, s, s * 0.8), 14)
    return make


# Nombre → (modelo, semilla, rótulo).
ROCKS = {
    'roca1': (_hill_rock([(0.03, 0.05, 0.19, 0.27), (-0.17, -0.07, 0.11, 0.14)]), 51, 'Roca, pequeña'),
    'roca2': (_hill_rock([(0, 0, 0.17, 0.2), (0.16, -0.13, 0.1, 0.15)]), 42, 'Roca, pequeña'),
    'rocaG1': (_hill_rock([(0.2, 0.18, 0.36, 0.52), (-0.18, 0.12, 0.26, 0.34), (0.2, -0.24, 0.24, 0.26), (-0.22, -0.28, 0.13, 0.13)]), 43, 'Roca, grande'),
    'rocaG2': (_hill_rock([(0.1, 0.05, 0.34, 0.38), (0.34, -0.2, 0.24, 0.42), (-0.28, 0.02, 0.18, 0.2)]), 44, 'Roca, grande'),
    'pico1': (_crag(0.5, 0.95, [(0.1, 0.1, 1.0, 0.85), (-0.35, 0.15, 0.6, 0.6)]), 45, 'Peñasco, pequeño'),
    'pico2': (_crag(0.5, 0.75, [(0.0, 0.05, 1.0, 0.9), (0.35, -0.3, 0.7, 0.6)]), 46, 'Peñasco, pequeño'),
    'picoG1': (_crag(1.15, 1.95, [(0.12, 0.12, 1.0, 0.8), (-0.35, 0.3, 0.66, 0.6), (0.35, -0.35, 0.6, 0.58), (-0.25, -0.3, 0.34, 0.6)]), 47, 'Peñasco, grande'),
    'picoG2': (_crag(1.05, 1.45, [(-0.1, 0.2, 1.0, 0.78), (0.32, -0.2, 0.8, 0.62), (-0.3, -0.32, 0.42, 0.55)]), 48, 'Peñasco, grande'),
}


# ── El render ──

def sprite(kind, name, height=1.7):
    """Los pases de un adorno: (color, sombra, origen, alto del modelo en tiles)."""
    if kind == 'tree':
        fn, seed, k, _ = TREES[name]
        h = height * k
    elif kind == 'stump':
        h, seed = 0.4, 60 + name
    else:
        fn, seed, _ = (MEADOW if kind == 'meadow' else ROCKS)[name]
        h = 0.5 if kind == 'meadow' else 2.7 if 'G' in name else 1.4
    left = int(70 + 45 * h)
    W, H = left + int(90 + 125 * h), int(110 + 125 * h)
    W, H = W + W % 2, H + H % 2
    OX, OY = left, H - int(50 + 25 * h)
    S.reset()
    S.setup(W, H, OX, OY, samples=48)
    sun = bpy.data.objects['sun'].data
    sun.energy, sun.color = 4.6, (1.0, 0.93, 0.8)
    bpy.data.objects['fill'].data.energy = 0.5
    bpy.data.objects['eo_ground'].scale = (3, 3, 1)
    kit.SOOT.clear()
    P = Pile(seed)
    if kind == 'tree':
        fn(P, h)
    elif kind == 'stump':
        stump(P, name)
    else:
        fn(P)
    P.flush()
    return S.render_color(), S.render_shadow(), (OX, OY), P.top
