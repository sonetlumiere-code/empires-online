"""Las figuras humanas: cuerpo, ropa y equipo por piezas, con la proporción como parámetro (muestras de E49).

Diseño propio; referencia: la ropa, las armas y las armaduras antiguas y medievales. Todo por código.

La API mínima:

    fig = figure.Figure('B')                 # proporción: 'B' (robusta), 'C' (esbelta) o un dict como los de PROPORTIONS
    figure.dress(fig, 'WARRIOR')             # un traje entero (OUTFITS), o pieza a pieza: fig.tunic(), fig.spear()…
    fig.pose('attack', 1.0)                  # idle | walk | work | attack | ride | shoot; el 2.º número, de 0 a 1, el momento
    S.face(fig.root, 'sw')                   # como cualquier otro modelo

Montar una figura: `fig.mount(silla, (x, y, z), girth=0.13)` cuelga la figura de otro objeto y a partir de ahí toda
pose es a caballo. EL ANCLA DE MONTAR ES EL CENTRO DE LA CADERA: el origen de `fig.root` pasa a ser el punto donde se
sientan las caderas, que hay que poner sobre la silla (unos 0,05 por encima de su superficie). `girth` es el medio
ancho del cuerpo del animal a la altura de la pierna: las rodillas y los pies quedan por fuera. Los pies cuelgan hasta
`fig.foot_drop()` por debajo del ancla. Sin montar, el origen de `fig.root` es el suelo, entre los pies.
A caballo valen 'ride' (riendas en la izquierda), 'attack' (lanza o espada) y 'shoot' (arco).

Convenciones: la figura mira a -Y y su izquierda es +X. Los huesos son vacíos colgados directamente de `root`; las
manos y los pies van a su sitio por cinemática inversa, así una misma pose vale para cualquier proporción. En las
poses las manos se dan en largos de brazo desde su hombro, y los pies en largos de pierna desde el centro.
La falda y lo que cuelga de ella siguen a los muslos vértice a vértice (`_skin`).
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

import scene as S
from models import common as C

TAU = 2 * math.pi

# total: alto sin tocado, en tiles; heads: cuántas cabezas; leg: la cadera, en fracción del alto; bulk: el grosor;
# deep: cuánto más ancho es el tronco (y lo que lo viste) de perfil.
PROPORTIONS = {
    'B': dict(total=0.80, heads=4.1, leg=0.405, bulk=1.0, shoulder=0.118, arm=0.285, neck=0.0),
    'C': dict(total=0.86, heads=5.6, leg=0.475, bulk=0.86, shoulder=0.107, arm=0.31, neck=0.02, deep=1.16),
}


# ── La luz ──

def stage(width, height, ox, oy, samples=48):
    """La escena de las unidades, vacía y con la luz de los edificios (la de `town.py`): una sola para todas."""
    S.reset()
    scene = S.setup(width, height, ox, oy, samples=samples)
    sun = bpy.data.objects['sun'].data
    sun.energy, sun.color = 4.6, (1.0, 0.93, 0.8)
    bpy.data.objects['fill'].data.energy = 0.5
    return scene


# ── Materiales ──

def _mat(name, dark, light, grain=45.0, amount=0.25, rough=0.9, spec=0.1, mask=False, ao=0.35):
    """Tono por vértice (atributo `tint`, de `dark` a `light`), mancha fina pegada a la pieza y oclusión."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value = rough
    p.inputs['Specular IOR Level'].default_value = spec

    def ramp(src, stops):
        r = nt.nodes.new('ShaderNodeValToRGB')
        for e, (pos, col) in zip(r.color_ramp.elements, stops):
            e.position, e.color = pos, col
        nt.links.new(src, r.inputs[0])
        return r.outputs[0]

    def times(a, b):
        n = nt.nodes.new('ShaderNodeMixRGB')
        n.blend_type = 'MULTIPLY'
        n.inputs[0].default_value = 1
        nt.links.new(a, n.inputs[1])
        nt.links.new(b, n.inputs[2])
        return n.outputs[0]
    at = nt.nodes.new('ShaderNodeAttribute')
    at.attribute_name = 'tint'
    col = ramp(at.outputs['Fac'], [(0, S.hex_rgb(dark) + (1,)), (1, S.hex_rgb(light) + (1,))])
    co = nt.nodes.new('ShaderNodeTexCoord')
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = grain
    noise.inputs['Detail'].default_value = 2
    nt.links.new(co.outputs['Object'], noise.inputs['Vector'])
    k = 1 - amount
    col = times(col, ramp(noise.outputs[0], [(0.35, (k, k, k, 1)), (0.65, (1, 1, 1, 1))]))
    occ = nt.nodes.new('ShaderNodeAmbientOcclusion')
    occ.inputs['Distance'].default_value = 0.09
    col = times(col, ramp(occ.outputs['AO'], [(0.2, (ao, ao, ao, 1)), (0.85, (1, 1, 1, 1))]))
    nt.links.new(col, p.inputs['Base Color'])
    if mask:
        m['eo_mask'] = True
    return m


_SPECS = {
    'skin': ('#ad7650', '#e6b388', 30, 0.06, 0.7, 0.15),
    'hair': ('#33231a', '#5c4029', 60, 0.3),
    'ginger': ('#7e4316', '#c97a32', 60, 0.3),
    'eye': ('#20140d', '#20140d', 1, 0),
    'linen': ('#a8977a', '#ede1c6', 40, 0.12),
    'wool': ('#5d4732', '#8d6f4f', 60, 0.25),
    'wrap': ('#7b6547', '#b89c70', 70, 0.2),
    'leather': ('#3d2818', '#6f4b2d', 60, 0.25, 0.7, 0.25),
    'hide': ('#6b4526', '#a47345', 40, 0.3, 0.8, 0.15),
    'boot': ('#2f2015', '#553923', 60, 0.25, 0.7, 0.2),
    'bark': ('#3f2c1c', '#775638', 45, 0.4),
    'cut': ('#8f6a3c', '#e0bd84', 60, 0.1),
    'wicker': ('#6e4c24', '#c39550', 80, 0.2),
    'rock': ('#7f7d78', '#d2cec4', 35, 0.2),
    'trim': ('#7d5c2a', '#c79d52', 60, 0.15),
    'straw': ('#a97f35', '#ecc977', 70, 0.2),
    'iron': ('#565d64', '#b9c0c5', 40, 0.15, 0.38, 0.6),
    'steel': ('#8b949b', '#eef2f4', 40, 0.08, 0.3, 0.7),
    'mail': ('#4d5358', '#a3aab0', 90, 0.3, 0.5, 0.5),
    'brass': ('#8f6a24', '#e8c25d', 40, 0.12, 0.35, 0.6),
    'wood': ('#6b4a2b', '#a87c4c', 70, 0.25),
    'fur': ('#4a3a2a', '#a48c6c', 60, 0.25),
    'furD': ('#33281e', '#6b563f', 60, 0.25),
    'feather': ('#cfc7b4', '#f3eee0', 30, 0.1),
}


def _cloth():
    """La zona del color del jugador: el gris de `S.mask_material()`, con los pliegues en el tono."""
    return _mat('eo_mask', '#828282', '#d6d6d6', 45, 0.12, 0.9, 0.05, mask=True, ao=0.45)


# ── Geometría ──

def _mesh(name, verts, faces, tints, mat, parent, smooth=True, M=None):
    bm = bmesh.new()
    vs = [bm.verts.new(M @ Vector(v) if M is not None else v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    at = me.attributes.new('tint', 'FLOAT', 'POINT')
    at.data.foreach_set('value', [min(1.0, max(0.0, t)) for t in tints] if not isinstance(tints, float) else [tints] * len(verts))
    for p in me.polygons:
        p.use_smooth = smooth
    o = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(o)
    o.data.materials.append(mat)
    o.parent = parent
    return o


def _loft(rings, segs=18, folds=0, phase=0.0, power=2.0, arc=None, caps=True, tint=0.65, thick=None):
    """Secciones elípticas apiladas en Z. Cada anillo: (z, rx, ry[, y del centro[, pliegue[, tono]]]).
    `power` > 2 aplana la elipse hacia un rectángulo; `arc` = (desde, hasta) abre la superficie (0 = el frente).
    Devuelve (vértices, caras, tonos)."""
    vs, fs, ts = [], [], []
    open_ = arc is not None
    n = segs + 1 if open_ else segs
    for ring in rings:
        z, rx, ry = ring[:3]
        cy = ring[3] if len(ring) > 3 else 0.0
        fold = ring[4] if len(ring) > 4 else 0.0
        base = ring[5] if len(ring) > 5 else tint
        for k in range(n):
            a = arc[0] + (arc[1] - arc[0]) * k / segs if open_ else TAU * k / segs
            w = math.cos(folds * a + phase) if folds else 0.0
            s, c = math.sin(a), math.cos(a)
            if power != 2:
                s = math.copysign(abs(s) ** (2 / power), s)
                c = math.copysign(abs(c) ** (2 / power), c)
            r = 1 + fold * w
            vs.append((s * rx * r, cy - c * ry * r, z))
            ts.append(base + (0.36 * w * min(1.0, fold * 12) if folds else 0.0))
    for i in range(len(rings) - 1):
        for k in range(n - 1 if open_ else n):
            j = (k + 1) % n
            fs.append((i * n + k, i * n + j, (i + 1) * n + j, (i + 1) * n + k))
    if caps and not open_:
        fs.append(tuple(range(n)))
        fs.append(tuple(range((len(rings) - 1) * n, len(rings) * n)))
    return vs, fs, ts


def _join(parts):
    vs, fs, ts = [], [], []
    for v, f, t in parts:
        b = len(vs)
        vs += v
        fs += [tuple(b + i for i in q) for q in f]
        ts += t if not isinstance(t, float) else [t] * len(v)
    return vs, fs, ts


def _moved(part, M):
    return [tuple(M @ Vector(v)) for v in part[0]], part[1], part[2]


def _bar(a, b, r, r2=None, segs=8, tint=0.6):
    a, b = Vector(a), Vector(b)
    d = b - a
    M = Matrix.Translation(a) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
    return _moved(_loft([(0, r, r), (d.length, r2 or r, r2 or r)], segs, tint=tint), M)


def _orb(r, loc=(0, 0, 0), scale=(1, 1, 1), segs=12, rows=7, tint=0.65):
    x, y, z = loc
    rings = []
    for i in range(rows + 1):
        a = 0.12 + (math.pi - 0.24) * i / rows
        rings.append((-math.cos(a) * r * scale[2], math.sin(a) * r * scale[0], math.sin(a) * r * scale[1]))
    return _moved(_loft(rings, segs, tint=tint), Matrix.Translation((x, y, z)))


def _box(size, loc=(0, 0, 0), tint=0.6):
    x, y, z = (q / 2 for q in size)
    v = [(loc[0] + a * x, loc[1] + b * y, loc[2] + c * z) for a in (-1, 1) for b in (-1, 1) for c in (-1, 1)]
    return v, [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)], [tint] * 8


def _plate(outline, thick, edge=None, tint=0.7, edge_tint=1.0):
    """Una chapa en el plano YZ con el contorno dado; con `edge`, los índices que se afilan (sin grosor y claros)."""
    edge = edge or ()
    n = len(outline)
    vs, ts = [], []
    for s in (-1, 1):
        for i, (y, z) in enumerate(outline):
            vs.append((s * (0.0015 if i in edge else thick / 2), y, z))
            ts.append(edge_tint if i in edge else tint)
    fs = [tuple(range(n)), tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    return vs, fs, ts


def _basis(z, front):
    """Matriz de giro con Z = `z` y -Y lo más cerca posible de `front`."""
    z = Vector(z).normalized()
    y = -Vector(front)
    y = y - z * y.dot(z)
    if y.length < 1e-4:
        y = Vector((0.1, 1, 0.1)) - z * Vector((0.1, 1, 0.1)).dot(z)
    y.normalize()
    x = y.cross(z)
    return Matrix((x, y, z)).transposed()


def _smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


class Figure:
    def __init__(self, prop='B', skin='skin', hair='hair'):
        p = PROPORTIONS[prop] if isinstance(prop, str) else prop
        self.hh = p['total'] / p['heads']           # el alto de la cabeza
        self.total, self.b = p['total'], p['bulk']
        self.deep = p.get('deep', 1.0)
        self.hip_z = p['total'] * p['leg']
        self.top = p['total'] - self.hh * 0.97 - p['neck']  # la línea de los hombros
        self.neck_len = p['neck']
        self.sx = p['shoulder']
        self.ua, self.fa = p['arm'] * 0.52, p['arm'] * 0.48
        self.arm = p['arm']
        self.ankle = 0.036 * self.b
        self.leg = self.hip_z - self.ankle
        self.th, self.sh = self.leg * 0.51, self.leg * 0.51
        self.hx = 0.05 * self.b
        self.chest_z = 0.03                          # el talle, sobre la cadera
        self.trunk = self.top - self.hip_z - self.chest_z
        self.hair = hair
        self.M = {}
        self.skinned = []
        self.girth = None
        self.bow = None
        self.drawn = 0.0
        self.style = 'plain'
        self.cross = 0.3    # cuánto cruza el golpe a dos manos hacia la izquierda: de frente y de espaldas pide más
        self.rnd = random.Random(7)
        self.root = C.empty('root')
        # `frame` es lo que se vuelca al caer; `hat`, un tocado que puede soltarse de la cabeza.
        self.frame = C.empty('frame', parent=self.root)
        names = ['pelvis', 'chest', 'head', 'hat', 'cape', 'heldR', 'heldL']
        names += [n + k for n in ('upper', 'fore', 'hand', 'thigh', 'shin', 'foot') for k in 'LR']
        self.bone = {n: C.empty(n, parent=self.frame) for n in names}
        for o in self.bone.values():
            o.rotation_mode = 'QUATERNION'
        self._body(skin)

    def m(self, name):
        if name not in self.M:
            self.M[name] = _cloth() if name == 'team' else _mat(name, *_SPECS[name], ao=0.55 if name == 'skin' else 0.35)
        return self.M[name]

    def add(self, name, part, mat, bone, smooth=True, skin=False):
        o = _mesh(name, *part, self.m(mat), self.bone[bone], smooth)
        if self.deep != 1 and bone in ('chest', 'pelvis', 'cape'):
            for v in o.data.vertices:
                v.co.y *= self.deep
        if skin:
            self.skinned.append((o, [v.co.copy() for v in o.data.vertices]))
        return o

    # ── El cuerpo ──

    def _body(self, skin):
        b, h = self.b, self.hh
        for k, s in (('L', 1), ('R', -1)):
            a, f = self.ua, self.fa
            self.add('upper', _loft([(0.012, 0.022 * b, 0.022 * b), (-0.02, 0.036 * b, 0.036 * b), (-a * 0.5, 0.035 * b, 0.037 * b), (-a, 0.028 * b, 0.028 * b), (-a - 0.012, 0.018 * b, 0.018 * b)], 10), skin, 'upper' + k)
            self.add('fore', _loft([(0.014, 0.02 * b, 0.02 * b), (0, 0.028 * b, 0.028 * b), (-f * 0.35, 0.031 * b, 0.031 * b), (-f, 0.022 * b, 0.022 * b)], 10), skin, 'fore' + k)
            # La mano, cerrada, con su pulgar: algo grande para que se vea.
            self.add('hand', _join([_orb(0.029 * b, (0, 0, -0.012), (0.85, 1.05, 1.15)), _orb(0.014 * b, (-s * 0.008, -0.026 * b, -0.004), (1, 1, 1.5), 8, 5, 0.8)]), skin, 'hand' + k)
            t, q = self.th, self.sh
            self.add('thigh', _loft([(0.02, 0.045 * b, 0.045 * b), (-t * 0.3, 0.05 * b, 0.052 * b), (-t, 0.037 * b, 0.038 * b), (-t - 0.015, 0.025 * b, 0.025 * b)], 12), skin, 'thigh' + k)
            self.add('shin', _loft([(0.018, 0.025 * b, 0.025 * b), (0, 0.036 * b, 0.037 * b), (-q * 0.35, 0.037 * b, 0.041 * b, 0.006), (-q, 0.026 * b, 0.027 * b)], 12), skin, 'shin' + k)
        self.add('neck', _loft([(-0.03, 0.036 * b, 0.036 * b), (self.neck_len + h * 0.2, 0.032 * b, 0.034 * b)], 10, tint=0.35), skin, 'head')
        self._head(skin)

    def _hz(self, f):
        """Una altura de la cabeza: 0 el mentón, 1 la coronilla."""
        return self.neck_len + self.hh * (f - 0.03)

    def _skull(self, grow=1.0, dy=0.0, dz=0.0, lo=0.0, hi=1.0, tint=0.7, folds=0, amp=0.0):
        h = self.hh
        prof = [(0.0, 0.17, 0.20, -0.10), (0.08, 0.26, 0.31, -0.07), (0.22, 0.345, 0.38, -0.03), (0.42, 0.395, 0.42, 0.0), (0.6, 0.405, 0.435, 0.01),
                (0.76, 0.375, 0.41, 0.015), (0.88, 0.28, 0.315, 0.02), (0.96, 0.16, 0.18, 0.02), (1.0, 0.05, 0.05, 0.02)]
        rings = [(self._hz(0.5 + (z - 0.5) * grow + dz), rx * h * grow, ry * h * grow, (cy + dy) * h, amp) for z, rx, ry, cy in prof if lo <= z <= hi]
        return _loft(rings, 40 if folds else 20, folds, tint=tint)

    def _head(self, skin):
        h, z = self.hh, self._hz
        self.add('skull', self._skull(), skin, 'head')
        # La nariz, los pómulos y las orejas; las cejas y los ojos, como sombra marcada.
        nose = ([(0, -0.42 * h, z(0.53)), (-0.075 * h, -0.40 * h, z(0.29)), (0.075 * h, -0.40 * h, z(0.29)), (0, -0.565 * h, z(0.31)), (0, -0.40 * h, z(0.25))],
                [(0, 1, 3), (0, 3, 2), (1, 4, 3), (4, 2, 3), (0, 2, 4, 1)], [0.8, 0.5, 0.5, 1.0, 0.1])
        self.add('nose', nose, skin, 'head')
        self.add('ears', _join([_orb(0.075 * h, (s * 0.40 * h, 0.03 * h, z(0.42)), (0.5, 0.9, 1.4), 8, 5, 0.5) for s in (1, -1)]), skin, 'head')
        self.add('eyes', _join([_orb(0.052 * h, (s * 0.165 * h, -0.385 * h, z(0.465)), (1.25, 0.7, 1.0), 8, 5) for s in (1, -1)]), 'eye', 'head')
        self.add('brows', _join([_bar((s * 0.06 * h, -0.425 * h, z(0.55)), (s * 0.29 * h, -0.345 * h, z(0.58)), 0.028 * h, segs=6, tint=0.2) for s in (1, -1)]), self.hair, 'head')
        self.add('mouth', _bar((-0.09 * h, -0.36 * h, z(0.17)), (0.09 * h, -0.36 * h, z(0.17)), 0.02 * h, segs=6, tint=0.0), 'leather', 'head')

    def hair_cap(self, long=False):
        h = self.hh
        self.add('hair', self._skull(1.08, 0.075, 0.075, 0.2 if not long else 0.0, tint=0.5, folds=13, amp=0.035), self.hair, 'head')
        # Mechones: el flequillo y la nuca, para que la línea del pelo no sea un casquete.
        locks = []
        for i in range(9):
            a = (i - 4) * 0.27
            locks.append(_orb(0.10 * h, (math.sin(a) * 0.36 * h, 0.03 * h - math.cos(a) * 0.41 * h, self._hz(0.80 - 0.035 * abs(i - 4))), (0.8, 0.6, 1.1), 8, 5, 0.25 + 0.6 * (i % 2)))
        for i in range(9):
            a = math.pi + (i - 4) * 0.3
            z = self._hz((0.12 if long else 0.24) + 0.04 * (i % 2))
            locks.append(_orb(0.12 * h, (math.sin(a) * 0.38 * h, 0.08 * h - math.cos(a) * 0.38 * h, z), (0.8, 0.6, 1.9 if long else 1.3), 8, 5, 0.2 + 0.6 * (i % 2)))
        self.add('locks', _join(locks), self.hair, 'head')

    def beard(self, long=False, mat=None):
        h, z = self.hh, self._hz
        parts = []
        for i in range(11):
            a = (i - 5) * 0.27
            low = (0.40 if long else 0.18) * math.cos(a * 0.95)
            parts.append(_orb(0.095 * h, (math.sin(a) * 0.35 * h, -math.cos(a) * 0.36 * h - 0.02 * h, z(0.17 - low * 0.45)), (0.85, 0.75, 1.5 + low * 1.7), 8, 5, 0.3 + 0.6 * (i % 2)))
        for s in (1, -1):
            parts.append(_moved(_orb(0.07 * h, (0, 0, 0), (1.7, 0.75, 0.7), 8, 5, 0.9), Matrix.Translation((s * 0.095 * h, -0.42 * h, z(0.225))) @ Matrix.Rotation(s * 0.35, 4, 'Y')))
        self.add('beard', _join(parts), mat or self.hair, 'head')

    # ── La ropa ──

    def tunic(self, mat='team', length=0.52, sleeves=True, trim=None, folds=9, flare=1.0):
        """Cuerpo, falda con pliegues hasta `length` de la pierna y mangas cortas; `trim`, la cenefa."""
        b, T = self.b, self.trunk
        self.add('torso', self._torso(), mat, 'chest')
        self.skirt(mat, length, trim, folds, flare)
        if sleeves:
            for k in 'LR':
                self.sleeve(k, mat, 0.62, trim)

    def _torso(self, grow=1.0, lo=-0.03):
        b, T, x = self.b, self.trunk, self.sx
        g = lambda r: r + (grow - 1) * 0.1
        return _loft([(lo, g(0.090 * b), g(0.074 * b), 0, 0.02), (T * 0.12, g(0.090 * b), g(0.074 * b), 0, 0.03), (T * 0.4, g(0.103 * b), g(0.084 * b), 0, 0.02), (T * 0.68, g(x * 0.94), g(0.09 * b), 0.004),
                      (T * 0.88, g(x * 0.93), g(0.08 * b), 0.007), (T * 0.98, g(x * 0.7), g(0.062 * b), 0.006), (T * 1.05, g(0.042 * b), g(0.042 * b), 0.004)], 22, 7, 0.4, 2.3)

    def skirt(self, mat='team', length=0.52, trim=None, folds=9, flare=1.0, top=0.035, grow=1.0):
        b, L = self.b, self.leg * length
        def ring(t, extra=0.0, tone=0.66):
            r = (0.092 + 0.042 * t * flare) * b * grow + extra
            return (top - (L + top) * t, r, r * 0.88, 0, 0.05 * t, tone)
        self.add('skirt', _loft([ring(t) for t in (0, 0.2, 0.4, 0.6, 0.8, 1.0)] + [(ring(1)[0] + 0.012, 0.03, 0.03, 0, 0, 0.0)], 40, folds, 0.3), mat, 'pelvis', skin=True)
        if trim:
            self.add('hem', _loft([ring(0.885, 0.001), ring(0.89, 0.005), ring(1.0, 0.005), ring(1.01, 0.0)], 40, folds, 0.3, caps=False, tint=0.8), trim, 'pelvis', skin=True)

    def sleeve(self, k, mat, length=0.62, trim=None, loose=1.0):
        b, a = self.b, self.ua
        self.add('sleeve', _loft([(0.034 * b, 0.018 * b, 0.02 * b), (0.024 * b, 0.036 * b, 0.038 * b), (-0.004, 0.046 * b, 0.048 * b), (-a * 0.4, 0.044 * b * loose, 0.046 * b * loose, 0, 0.03), (-a * length, 0.046 * b * loose, 0.047 * b * loose, 0, 0.06), (-a * length + 0.01, 0.02, 0.02, 0, 0, 0.0)], 14, 5), mat, 'upper' + k)
        if trim:
            z = -a * length
            self.add('cuff', _loft([(z + 0.02, 0.046 * b, 0.048 * b), (z - 0.002, 0.050 * b, 0.051 * b), (z - 0.004, 0.03, 0.03)], 14, tint=0.8), trim, 'upper' + k)

    def long_sleeves(self, mat='linen'):
        b, a, f = self.b, self.ua, self.fa
        for k in 'LR':
            self.add('lsleeve', _loft([(0, 0.038 * b, 0.04 * b), (-a, 0.036 * b, 0.036 * b), (-a - 0.012, 0.02, 0.02)], 12, tint=0.6), mat, 'upper' + k)
            # Remangada: el rollo de tela junto al codo.
            self.add('roll', _loft([(0.012, 0.03 * b, 0.03 * b), (0, 0.038 * b, 0.038 * b), (-f * 0.2, 0.037 * b, 0.037 * b, 0, 0, 0.5), (-f * 0.24, 0.043 * b, 0.043 * b, 0, 0, 0.9), (-f * 0.42, 0.042 * b, 0.042 * b, 0, 0, 0.9), (-f * 0.44, 0.02, 0.02, 0, 0, 0)], 12), mat, 'fore' + k)

    def bracers(self, mat='leather'):
        b, f = self.b, self.fa
        for k in 'LR':
            rings = [(-f * 0.3, 0.02, 0.02)]
            for i in range(4):
                z = -f * (0.32 + 0.17 * i)
                rings += [(z, 0.036 * b - 0.002 * i, 0.036 * b - 0.002 * i, 0, 0, 0.9), (z - f * 0.13, 0.034 * b - 0.002 * i, 0.034 * b - 0.002 * i, 0, 0, 0.35)]
            self.add('bracer', _loft(rings, 12), mat, 'fore' + k)

    def belt(self, mat='leather', pouch=True, buckle='brass', knife=False):
        b = self.b
        g = 0.096 * b
        self.add('belt', _loft([(0.012, g, g * 0.84), (0.014, g + 0.007, g * 0.84 + 0.007), (0.042, g + 0.006, g * 0.84 + 0.006), (0.044, g, g * 0.84)], 24, tint=0.4), mat, 'pelvis')
        if buckle:
            self.add('buckle', _box((0.036 * b, 0.012, 0.034), (0, -g * 0.84 - 0.008, 0.028), 0.95), buckle, 'pelvis', smooth=False)
        if pouch:
            y = -0.045 * b
            self.add('pouch', _join([_orb(0.034 * b, (0.088 * b, y, -0.012), (0.75, 0.95, 1.1), 10, 6, 0.75), _box((0.05 * b, 0.05 * b, 0.012), (0.088 * b, y, 0.014), 0.25)]), 'hide', 'pelvis')
        if knife:
            self.add('knife', _bar((-0.1 * b, 0.02, 0.03), (-0.115 * b, 0.035, -0.09), 0.014, 0.008, tint=0.2), mat, 'pelvis')

    def leggings(self, mat='wool', wraps=None):
        b, t, q = self.b, self.th, self.sh
        for k in 'LR':
            self.add('breech', _loft([(0.02, 0.05 * b, 0.05 * b), (-t * 0.4, 0.053 * b, 0.054 * b, 0, 0.03), (-t * 0.95, 0.043 * b, 0.044 * b, 0, 0.04), (-t - 0.014, 0.03 * b, 0.03 * b)], 14, 5), mat, 'thigh' + k)
            rings = [(0.016, 0.03 * b, 0.03 * b), (0, 0.042 * b, 0.043 * b, 0, 0, 0.6)]
            if wraps:
                # Las vendas de la pantorrilla, vuelta a vuelta.
                for i in range(6):
                    z = -q * (0.12 + 0.14 * i)
                    r = (0.043 - 0.0021 * i) * b
                    rings += [(z, r, r * 1.05, 0.004, 0, 0.95), (z - q * 0.10, r, r * 1.05, 0.004, 0, 0.75), (z - q * 0.13, r - 0.005, r, 0.004, 0, 0.0)]
            else:
                rings += [(-q * 0.4, 0.042 * b, 0.045 * b, 0.005, 0.03), (-q, 0.03 * b, 0.032 * b)]
            self.add('legging', _loft(rings, 14, 0 if wraps else 5), wraps or mat, 'shin' + k)

    def boots(self, mat='boot', shaft=0.35, cuff=None):
        b, q = self.b, self.sh
        R = Matrix.Rotation(math.pi / 2, 4, 'X')  # el eje Z del torneado pasa a ser el largo del pie (-Y)
        for k in 'LR':
            f = b * 1.08
            # (largo, medio ancho, medio alto, altura del centro): del talón a la punta.
            prof = [(-0.036, 0.012, 0.012, 0.0), (-0.032, 0.026, 0.024, 0.0), (0.0, 0.031, 0.03, 0.004), (0.035, 0.034, 0.022, -0.006), (0.07, 0.033, 0.016, -0.012), (0.092, 0.022, 0.012, -0.015), (0.1, 0.008, 0.006, -0.016)]
            rings = [(z * f, rx * f, ry * f, cy * f, 0, 0.3 + 0.5 * i / 6) for i, (z, rx, ry, cy) in enumerate(prof)]
            part = _moved(_loft(rings, 14), R)
            self.add('shoe', part, mat, 'foot' + k)
            low = -self.ankle + 0.006
            self.add('sole', _join([_box((0.052 * f, 0.075 * f, 0.012), (0, -0.05 * f, low), 0.1), _box((0.046 * f, 0.04 * f, 0.014), (0, 0.012 * f, low), 0.1)]), 'eye', 'foot' + k)
            if shaft:
                top = -q * (1 - shaft)
                self.add('shaft', _loft([(top - 0.002, 0.03, 0.03, 0, 0, 0), (top, 0.044 * b, 0.046 * b, 0.003, 0, 0.9), (top - 0.016, 0.044 * b, 0.046 * b, 0.003, 0, 0.9), (top - 0.02, 0.040 * b, 0.042 * b, 0.003, 0, 0.3), (-q - 0.008, 0.031 * b, 0.033 * b, 0, 0, 0.5)], 14), mat, 'shin' + k)
                if cuff:
                    self.add('bootcuff', _loft([(top + 0.006, 0.03, 0.03, 0, 0, 0), (top + 0.006, 0.050 * b, 0.052 * b, 0.003, 0.05), (top - 0.026, 0.052 * b, 0.054 * b, 0.003, 0.09), (top - 0.028, 0.03, 0.03)], 20, 9), cuff, 'shin' + k)

    def sandals(self, mat='leather'):
        self.boots(mat, 0)
        b, q = self.b, self.sh
        for k in 'LR':
            for i in range(3):
                z = -q * (0.45 + 0.2 * i)
                r = (0.040 - 0.004 * i) * b
                self.add('strap', _loft([(z, r - 0.005, r), (z, r + 0.002, r + 0.006, 0.004), (z - 0.014, r + 0.001, r + 0.005, 0.004), (z - 0.014, r - 0.005, r)], 12, tint=0.5), mat, 'shin' + k)

    def cowl(self, mat='wool', hood=False):
        """La esclavina sobre los hombros; con `hood`, la capucha puesta."""
        b, T, x, h = self.b, self.trunk, self.sx, self.hh
        self.add('cowl', _loft([(T * 1.09, 0.052 * b, 0.05 * b, 0.0, 0, 0.8), (T * 1.03, 0.066 * b, 0.062 * b, 0.004, 0.02), (T * 0.93, x * 1.10, 0.09 * b, 0.006, 0.02), (T * 0.76, x * 1.27, 0.112 * b, 0.006, 0.05), (T * 0.73, x * 1.1, 0.09 * b, 0.006, 0, 0.0)], 36, 11), mat, 'chest')
        if hood:
            z = self._hz
            prof = [(-0.08, 0.40, 0.42, 0.06), (0.1, 0.46, 0.47, 0.08), (0.45, 0.50, 0.50, 0.08), (0.75, 0.47, 0.49, 0.08), (0.98, 0.42, 0.46, 0.10), (1.14, 0.27, 0.31, 0.15), (1.21, 0.06, 0.07, 0.21)]
            rings = [(z(a), rx * h, ry * h, cy * h) for a, rx, ry, cy in prof]
            # Abierta por delante hasta las sienes y cerrada en la frente.
            self.add('hood', _loft(rings[:4], 24, arc=(0.85, TAU - 0.85), tint=0.55), mat, 'head')
            self.add('hoodtop', _loft(rings[3:], 24, tint=0.62), mat, 'head')
            rim = [_bar((math.sin(s * 0.85) * rx * h, cy * h - math.cos(0.85) * ry * h, z(a)), (math.sin(s * 0.85) * rx2 * h, cy2 * h - math.cos(0.85) * ry2 * h, z(a2)), 0.045 * h, segs=6, tint=0.9)
                   for s in (1, -1) for (a, rx, ry, cy), (a2, rx2, ry2, cy2) in zip(prof[:3], prof[1:4])]
            self.add('hoodrim', _join(rim), mat, 'head')
        else:
            self.add('hoodback', _orb(0.075 * b, (0, 0.075 * b, T * 0.98), (1.1, 0.7, 0.85), 14, 7, 0.5), mat, 'chest')

    def collar(self, mat='linen'):
        """El cuello de la camisa, con su abertura en el pecho."""
        b, T = self.b, self.trunk
        self.add('collar', _join([_loft([(T * 1.0, 0.05 * b, 0.052 * b, 0.0, 0, 0.6), (T * 1.03, 0.060 * b, 0.060 * b, 0.002, 0, 0.8), (T * 1.12, 0.046 * b, 0.046 * b, 0.0, 0, 0.9)], 16),
                                  _box((0.024 * b, 0.012, 0.032), (0, -0.079 * b, T * 0.87), 0.7)]), mat, 'chest')

    def cape(self, mat='team', length=0.62, clasp='brass'):
        """La capa por la espalda, prendida en los hombros."""
        b, x, L = self.b, self.sx, self.top * length
        rings = [(0.012, x * 0.8, 0.07 * b, 0, 0, 0.7), (-0.03, x * 1.12, 0.095 * b, 0, 0.02, 0.7), (-L * 0.4, x * 1.2, 0.115 * b, 0.0, 0.05), (-L * 0.75, x * 1.28, 0.135 * b, 0.008, 0.08), (-L, x * 1.34, 0.15 * b, 0.014, 0.1)]
        self.add('cape', _loft(rings, 34, 11, arc=(TAU * 0.27, TAU * 0.73)), mat, 'cape')
        if clasp:
            self.add('clasp', _join([_orb(0.016, (s * x * 0.72, -0.055 * b, self.trunk * 0.93), tint=0.95) for s in (1, -1)]), clasp, 'chest')

    def _tufts(self, rows, seed=3, size=1.0):
        """Mechones de piel: conos caídos sobre anillos (z, rx, ry, cy, desde, hasta)."""
        rnd = random.Random(seed)
        out = []
        for z, rx, ry, cy, a0, a1 in rows:
            n = max(4, int((a1 - a0) * (rx + ry) / 2 / (0.024 * size)))
            for i in range(n + 1):
                a = a0 + (a1 - a0) * (i + rnd.uniform(-.3, .3)) / n
                s, c = math.sin(a), math.cos(a)
                p = Vector((s * rx, cy - c * ry, z + rnd.uniform(-.006, .006)))
                q = p + Vector((s * 0.022, -c * 0.022, -rnd.uniform(0.045, 0.062))) * size
                out.append(_bar(p, q, 0.019 * size, 0.004, 5, rnd.uniform(0.1, 1.0)))
        return _join(out)

    def pelt(self, mat='fur', length=0.27):
        """La piel sobre los hombros, que cae por la espalda."""
        b, T, x = self.b, self.trunk, self.sx
        rows = [(T * 0.74, x * 1.16, 0.098 * b, 0.006, 0, TAU), (T * 0.86, x * 1.14, 0.094 * b, 0.006, 0, TAU), (T * 0.97, x * 0.95, 0.08 * b, 0.006, 0, TAU), (T * 1.06, x * 0.66, 0.064 * b, 0.006, 0, TAU)]
        self.add('mantle', _loft([(T * 1.07, 0.05 * b, 0.05 * b), (T * 0.95, x * 1.0, 0.085 * b, 0.006), (T * 0.7, x * 1.14, 0.098 * b, 0.006), (T * 0.68, 0.05, 0.05)], 20, tint=0.3), mat, 'chest')
        self.add('tufts', self._tufts(rows), mat, 'chest')
        L = self.top * length
        back = [(-L * t, x * (1.02 - 0.12 * t), 0.098 * b, 0.006, TAU * 0.31, TAU * 0.69) for t in (0.25, 0.42, 0.59, 0.76, 0.92)]
        self.add('back', _loft([(0, x, 0.09 * b), (-L, x * 0.9, 0.094 * b)], 16, arc=(TAU * 0.3, TAU * 0.7), tint=0.3), mat, 'cape')
        self.add('backtufts', self._tufts(back, 5, 1.15), mat, 'cape')

    # ── Armaduras ──

    def lorica(self, mat='iron', trim='brass'):
        """La coraza de láminas: aros que se montan en el pecho y en los hombros."""
        b, T, x = self.b, self.trunk, self.sx
        rings = [(-0.02, 0.06, 0.06)]
        for i in range(5):
            t = i / 5
            r = (0.094 + 0.018 * _smooth(t * 1.5)) * b
            z = -0.02 + T * 0.72 * t
            dz = T * 0.72 / 5
            rings += [(z, r + 0.010, r * 0.84 + 0.010, 0.002, 0, 0.05), (z + dz * 0.35, r + 0.009, r * 0.84 + 0.009, 0.002, 0, 0.75), (z + dz * 0.95, r + 0.004, r * 0.84 + 0.004, 0.002, 0, 0.95)]
        rings += [(T * 0.74, x * 0.98, 0.092 * b, 0.006, 0, 0.6), (T * 0.9, x * 0.95, 0.086 * b, 0.006, 0, 0.9), (T * 1.02, x * 0.62, 0.06 * b, 0.006, 0, 0.8), (T * 1.06, 0.045 * b, 0.045 * b, 0.006, 0, 0.3)]
        self.add('lorica', _loft(rings, 24, power=2.2), mat, 'chest')
        self.add('studs', _join([_box((0.013, 0.012, 0.018), (0, -(0.096 + 0.016 * _smooth(i / 5 * 1.5)) * b * 0.84 - 0.012, -0.02 + T * 0.72 * (i + 0.6) / 5), 0.9) for i in range(5)]), trim, 'chest', False)
        for k, s in (('L', 1), ('R', -1)):
            rs = []
            for i in range(4):
                z = 0.036 * b - i * 0.026 * b
                r = (0.042 + 0.0045 * i) * b
                rs += [(z, r, r * 1.08, 0, 0, 0.95), (z - 0.022 * b, r + 0.006, r * 1.08 + 0.006, 0, 0, 0.7), (z - 0.024 * b, r - 0.002, r, 0, 0, 0.0)]
            self.add('pauldron', _loft([(0.05 * b, 0.02 * b, 0.02 * b, 0, 0, 0.9)] + rs, 16), mat, 'upper' + k)

    def pteruges(self, mat='hide', studs='brass', n=16, length=0.27):
        """Las tiras de cuero que cuelgan del cinturón, con su remate de metal."""
        b, L = self.b, self.leg * length
        strips, tips = [], []
        for i in range(n):
            a = TAU * (i + 0.5) / n
            r0, r1 = 0.104 * b, 0.135 * b
            s, c = math.sin(a), math.cos(a)
            w = 0.017 * b
            def pt(r, side, z):
                return (s * r + c * w * side, -c * r * 0.88 + s * w * side, z)
            q = [pt(r0, -1, 0.02), pt(r0, 1, 0.02), pt(r0 + (r1 - r0) * 0.85, 1, -L), pt(r0 + (r1 - r0) * 0.85, -1, -L)]
            q2 = [pt(r0 - 0.012, 1, 0.02), pt(r0 - 0.012, -1, 0.02), pt(r1 - 0.016, -1, -L), pt(r1 - 0.016, 1, -L)]
            t = 0.35 + 0.5 * (i % 2)
            strips.append((q + q2, [(0, 1, 2, 3), (4, 5, 6, 7), (3, 2, 7, 6), (0, 3, 6, 5), (1, 4, 7, 2), (0, 5, 4, 1)], [t] * 8))
            tips.append(_orb(0.012 * b, pt(r0 + (r1 - r0) * 0.85, 0, -L + 0.012), segs=6, rows=4, tint=0.9))
        self.add('pteruges', _join(strips), mat, 'pelvis', False, skin=True)
        self.add('tips', _join(tips), studs, 'pelvis', skin=True)

    def greaves(self, mat='brass'):
        b, q = self.b, self.sh
        for k in 'LR':
            self.add('greave', _loft([(0.026, 0.026 * b, 0.030 * b, 0, 0, 0.9), (0.0, 0.043 * b, 0.047 * b, 0, 0, 1.0), (-q * 0.12, 0.041 * b, 0.045 * b, 0, 0, 0.4), (-q * 0.4, 0.043 * b, 0.049 * b, 0.003, 0, 0.9), (-q * 0.85, 0.034 * b, 0.037 * b, 0, 0, 0.6), (-q * 0.87, 0.02, 0.02)], 14), mat, 'shin' + k)

    def mail(self, sleeves=True, skirt=0.2):
        """La cota de malla: hileras alternas de tono."""
        b, T, x = self.b, self.trunk, self.sx
        self.add('mail', self._mesh_tint(self._torso(1.04)), 'mail', 'chest')
        if sleeves:
            for k in 'LR':
                a = self.ua
                rings = [(0.036 * b, 0.02 * b, 0.02 * b)] + [(0.024 * b - (a * 0.62 + 0.024 * b) * i / 6, (0.040 + 0.01 * min(1, i)) * b, (0.042 + 0.01 * min(1, i)) * b) for i in range(7)] + [(-a * 0.6, 0.02, 0.02, 0, 0, 0)]
                self.add('msleeve', self._mesh_tint(_loft(rings, 18), 18), 'mail', 'upper' + k)
        if skirt:
            L = self.leg * skirt
            rings = [(0.03 - (L + 0.03) * i / 6, (0.098 + 0.02 * i / 6) * b, (0.087 + 0.018 * i / 6) * b) for i in range(7)] + [(-L + 0.01, 0.03, 0.03, 0, 0, 0)]
            self.add('mskirt', self._mesh_tint(_loft(rings, 32), 32), 'mail', 'pelvis', skin=True)

    def _mesh_tint(self, part, segs=22):
        v, f, t = part
        return v, f, [0.35 + 0.5 * ((i % segs + i // segs) % 2) for i in range(len(v))]

    def baldric(self, mat='leather'):
        """La correa en bandolera, del hombro derecho a la cadera izquierda."""
        b, T, x = self.b, self.trunk, self.sx
        n, vs, fs, ts = 24, [], [], []
        for i in range(n):
            a = TAU * i / n
            s, c = math.sin(a), math.cos(a)
            z = T * 0.50 - s * T * 0.46
            k = _smooth(z / T)
            rx, ry = (0.094 + 0.016 * k) * b + 0.008, (0.078 + 0.012 * k) * b + 0.008
            for d in (-0.015, 0.015):
                vs.append((s * rx * 0.98, -c * ry, z + d))
                ts.append(0.8)
        for i in range(n):
            j = (i + 1) % n
            fs.append((2 * i, 2 * j, 2 * j + 1, 2 * i + 1))
        self.add('baldric', (vs, fs, ts), mat, 'chest')

    # ── Los tocados ──

    def straw_hat(self):
        h = self.hh
        M = Matrix.Translation((0, 0.03 * h, self._hz(0.74))) @ Matrix.Rotation(-0.27, 4, 'X')
        tones = lambda i: 0.95 if i % 2 else 0.45
        brim = [(-0.045, 0.80, 0.80), (-0.055, 0.78, 0.78), (-0.02, 0.70, 0.70), (0.0, 0.61, 0.61), (0.015, 0.52, 0.52), (0.03, 0.45, 0.46)]
        crown = [(0.12, 0.435, 0.45), (0.21, 0.42, 0.435), (0.30, 0.38, 0.39), (0.38, 0.29, 0.30), (0.42, 0.16, 0.17), (0.43, 0.03, 0.03)]
        rings = [(-0.02 * h, 0.3 * h, 0.3 * h, 0, 0, 0.0)] + [(z * h, rx * h, ry * h, 0, 0.012, tones(i)) for i, (z, rx, ry) in enumerate(brim + crown)]
        self.add('hat', _moved(_loft(rings, 30, 9), M), 'straw', 'hat')
        self.add('hatband', _moved(_loft([(0.03 * h, 0.45 * h, 0.46 * h), (0.035 * h, 0.475 * h, 0.485 * h), (0.115 * h, 0.46 * h, 0.475 * h), (0.12 * h, 0.42 * h, 0.44 * h)], 24, tint=0.4), M), 'leather', 'hat')
        self.hat_mid = M

    def helm_conical(self, mat='iron', trim='brass'):
        """El casco cónico de gajos con nasal y cubrenuca de malla."""
        h, z = self.hh, self._hz
        rings = [(z(0.58), 0.40 * h, 0.42 * h, 0.01 * h, 0, 0.2), (z(0.58), 0.455 * h, 0.485 * h, 0.01 * h, 0, 0.6), (z(0.75), 0.445 * h, 0.475 * h, 0.01 * h), (z(0.93), 0.36 * h, 0.385 * h, 0.01 * h), (z(1.1), 0.22 * h, 0.235 * h, 0.01 * h, 0, 0.85), (z(1.25), 0.09 * h, 0.09 * h, 0.01 * h, 0, 0.95), (z(1.34), 0.025 * h, 0.025 * h, 0.01 * h, 0, 1.0)]
        self.add('helm', _loft(rings, 20), mat, 'head')
        self.add('helmband', _loft([(z(0.56), 0.44 * h, 0.47 * h, 0.01 * h), (z(0.57), 0.485 * h, 0.515 * h, 0.01 * h), (z(0.69), 0.48 * h, 0.51 * h, 0.01 * h), (z(0.70), 0.43 * h, 0.46 * h, 0.01 * h)], 20, tint=0.75), trim, 'head')
        ribs = []
        prof = [(0.69, 0.455, 0.485), (0.93, 0.37, 0.395), (1.1, 0.23, 0.245), (1.25, 0.10, 0.10)]
        for i in range(4):
            a = TAU * i / 4 + 0.0
            pts = [(math.sin(a) * rx * h, 0.01 * h - math.cos(a) * ry * h, z(q)) for q, rx, ry in prof]
            ribs += [_bar(p, q, 0.03 * h, segs=6, tint=0.7) for p, q in zip(pts, pts[1:])]
        self.add('ribs', _join(ribs), trim, 'head')
        self.add('nasal', _box((0.085 * h, 0.05 * h, 0.34 * h), (0, -0.50 * h, z(0.47)), 0.95), mat, 'head', False)
        curtain = [(z(0.60), 0.44 * h, 0.46 * h, 0.03 * h), (z(0.42), 0.46 * h, 0.48 * h, 0.04 * h), (z(0.22), 0.48 * h, 0.51 * h, 0.05 * h), (z(0.02), 0.52 * h, 0.56 * h, 0.06 * h)]
        self.add('aventail', self._mesh_tint(_loft(curtain, 26, arc=(1.05, TAU - 1.05)), 27), 'mail', 'head')

    def helm_crested(self, mat='brass', crest='team'):
        """El casco de infantería con carrilleras, guardanuca y penacho de cerda."""
        h, z = self.hh, self._hz
        rings = [(z(0.56), 0.40 * h, 0.42 * h, 0.02 * h, 0, 0.2), (z(0.56), 0.46 * h, 0.49 * h, 0.02 * h, 0, 0.55), (z(0.72), 0.455 * h, 0.485 * h, 0.02 * h, 0, 0.8), (z(0.90), 0.39 * h, 0.42 * h, 0.02 * h, 0, 0.8), (z(1.03), 0.25 * h, 0.27 * h, 0.02 * h, 0, 0.9), (z(1.09), 0.06 * h, 0.06 * h, 0.02 * h, 0, 1.0)]
        self.add('helm', _loft(rings, 22), mat, 'head')
        # La visera y el guardanuca.
        self.add('brow', _loft([(z(0.60), 0.45 * h, 0.48 * h, 0.02 * h), (z(0.585), 0.52 * h, 0.58 * h, 0.01 * h), (z(0.63), 0.50 * h, 0.55 * h, 0.01 * h), (z(0.66), 0.45 * h, 0.48 * h, 0.02 * h)], 14, arc=(-1.2, 1.2), tint=0.95), mat, 'head')
        self.add('nape', _loft([(z(0.56), 0.45 * h, 0.47 * h, 0.03 * h, 0, 0.6), (z(0.34), 0.46 * h, 0.50 * h, 0.05 * h, 0, 0.5), (z(0.24), 0.56 * h, 0.70 * h, 0.05 * h, 0, 1.0)], 16, arc=(math.pi - 1.25, math.pi + 1.25)), mat, 'head')
        for s in (1, -1):
            self.add('cheek', _loft([(z(0.58), 0.45 * h, 0.46 * h, 0.02 * h, 0, 0.7), (z(0.35), 0.44 * h, 0.46 * h, 0.0, 0, 0.9), (z(0.08), 0.33 * h, 0.40 * h, -0.04 * h, 0, 0.5)], 6, arc=(s * 0.72, s * 1.55), caps=False), mat, 'head')
        # El penacho: un abanico de cerdas de la frente a la nuca.
        fan, base = [], []
        n = 15
        for i in range(n):
            a = -1.05 + 2.55 * i / (n - 1)
            d = Vector((0, math.sin(a), math.cos(a)))
            o = Vector((0, 0.03 * h, z(0.62)))
            p, q = o + d * 0.50 * h, o + d * (0.86 + 0.05 * (i % 2)) * h
            fan.append(_moved(_loft([(0, 0.055 * h, 0.075 * h, 0, 0, 0.15), ((q - p).length, 0.075 * h, 0.095 * h, 0, 0, 0.5 + 0.5 * (i % 2))], 8), Matrix.Translation(p) @ _basis(d, (0, -d.z, d.y)).to_4x4()))
            base.append(_orb(0.07 * h, tuple(o + d * 0.49 * h), (0.8, 1, 1), 6, 4, 0.4))
        self.add('crest', _join(fan), crest, 'head')
        self.add('crestbase', _join(base), 'leather', 'head')

    # ── El equipo: el mango va por Z desde el puño y el filo mira a -Y ──

    def _haft(self, lo, hi, r=0.0125, mat='wood', bone='heldR', bands=()):
        self.add('haft', _bar((0, 0, lo), (0, 0, hi), r, r * 0.95, 8, 0.65), mat, bone)
        if bands:
            self.add('grip', _join([_bar((0, 0, q), (0, 0, q + 0.02), r * 1.22, segs=8, tint=0.3) for q in bands]), 'leather', bone)

    def axe(self, size=1.0):
        g = size
        self._haft(-0.11 * g, 0.25 * g, 0.0135)
        z = 0.205 * g
        self.add('blade', _plate([(0.022 * g, z + 0.022 * g), (-0.02 * g, z + 0.022 * g), (-0.092 * g, z + 0.055 * g), (-0.105 * g, z), (-0.092 * g, z - 0.06 * g), (-0.02 * g, z - 0.02 * g), (0.022 * g, z - 0.022 * g)], 0.036 * g, (2, 3, 4), 0.35), 'steel', 'heldR', False)

    def pick(self, size=1.0):
        g = size
        self._haft(-0.11 * g, 0.25 * g, 0.0135)
        z = 0.235 * g
        pts = [(0, 0.12, -0.05), (0, 0.06, -0.01), (0, 0, 0.006), (0, -0.06, -0.01), (0, -0.125, -0.05)]
        r = [0.005, 0.014, 0.018, 0.014, 0.004]
        pts = [Vector((0, y * g, z + q * g)) for _, y, q in pts]
        self.add('head', _join([_bar(pts[i], pts[i + 1], r[i], r[i + 1], 8, 0.7) for i in range(4)]), 'iron', 'heldR')

    def great_axe(self):
        """El hacha de dos manos, de hoja ancha en media luna."""
        self._haft(-0.30, 0.36, 0.0145, bands=(-0.2, -0.15, 0.0, 0.05))
        z = 0.30
        out = [(0.02, z + 0.022), (-0.03, z + 0.024), (-0.085, z + 0.105), (-0.125, z + 0.06), (-0.14, z), (-0.128, z - 0.065), (-0.09, z - 0.115), (-0.03, z - 0.024), (0.02, z - 0.022)]
        self.add('blade', _plate(out, 0.036, (2, 3, 4, 5, 6), 0.3), 'steel', 'heldR', False)
        self.add('socket', _bar((0, 0, z - 0.035), (0, 0, z + 0.035), 0.021, tint=0.4), 'iron', 'heldR')

    def sword(self, length=0.30, width=0.054):
        n = length
        def blade(w):
            return [(w, 0.03, 0), (w * 1.02, n * 0.78, 0), (0, n + 0.03, 0), (-w * 1.02, n * 0.78, 0), (-w, 0.03, 0)]
        w = width / 2
        vs = [(0, y, z) for y, z, _ in blade(w)] + [(s * 0.008, 0, z) for s in (1, -1) for z in (0.03, n * 0.8)]
        fs = [(0, 1, 6, 5), (1, 2, 6), (2, 3, 6), (3, 4, 5, 6), (0, 1, 8, 7), (1, 2, 8), (2, 3, 8), (3, 4, 7, 8), (4, 0, 5), (4, 0, 7)]
        self.add('blade', (vs, fs, [1.0] * 5 + [0.4] * 4), 'steel', 'heldR', False)
        self.add('guard', _join([_box((0.024, 0.078, 0.018), (0, 0, 0.028), 0.8), _orb(0.019, (0, 0, -0.045), tint=0.9)]), 'brass', 'heldR')
        self.add('hilt', _bar((0, 0, -0.04), (0, 0, 0.02), 0.012, tint=0.3), 'leather', 'heldR')

    def scabbard(self, length=0.24):
        b = self.b
        self.add('scabbard', _bar((0.112 * b, -0.02, 0.03), (0.135 * b, 0.10, 0.03 - length), 0.019, 0.013, tint=0.45), 'leather', 'pelvis')
        self.add('chape', _bar((0.133 * b, 0.092, 0.045 - length), (0.136 * b, 0.105, 0.02 - length), 0.021, 0.015, tint=0.8), 'brass', 'pelvis')

    def spear(self, down=None, up=0.56, r=0.0115):
        """La lanza; de pie, el regatón llega al suelo. `up`: lo que asta y punta suben desde el puño."""
        down = down if down is not None else self.top - self.arm * 0.5
        self._haft(-down, up, r, bands=(-0.03, 0.0, 0.03))
        w = 0.026
        vs = [(0, w, up + 0.045), (0, 0, up + 0.15), (0, -w, up + 0.045), (0, 0, up - 0.005), (0.011, 0, up + 0.05), (-0.011, 0, up + 0.05)]
        self.add('point', (vs, [(3, 0, 4), (0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 5), (0, 1, 5), (1, 2, 5), (2, 3, 5)], [0.7, 1.0, 0.7, 0.4, 0.75, 0.75]), 'steel', 'heldR', False)
        self.add('collar', _bar((0, 0, up - 0.03), (0, 0, up + 0.01), 0.018, 0.013, tint=0.6), 'iron', 'heldR')

    def round_shield(self, r=0.15, mat='team', rim='iron'):
        """El escudo redondo: tablas teñidas a cuartos, aro y umbo. El frente mira a -Y."""
        n, vs, fs, ts = 32, [], [], []
        rows = [0.0, 0.3, 0.6, 0.97]
        for i, q in enumerate(rows):
            for k in range(n):
                a = TAU * k / n
                vs.append((math.sin(a) * r * max(q, 0.02), -0.036 * (1 - q * q) - 0.022, math.cos(a) * r * max(q, 0.02)))
                ts.append(0.72)
        for i in range(3):
            for k in range(n):
                j = (k + 1) % n
                fs.append((i * n + k, i * n + j, (i + 1) * n + j, (i + 1) * n + k))
        # Los cuartos, con caras propias para que el corte sea limpio.
        light, dark = [], []
        for f in fs:
            (light if ((f[0] % n) // (n // 4)) % 2 == 0 else dark).append(f)
        self.add('shield', (vs, light, [0.95] * len(vs)), mat, 'heldL')
        self.add('shield2', (vs, dark, [0.30] * len(vs)), mat, 'heldL')
        self.add('back', (vs, [(0 * n + k, 3 * n + k, 3 * n + (k + 1) % n, (k + 1) % n) for k in range(n)] + [tuple(range(n))], 0.4), 'wood', 'heldL').location.y = 0.012
        # El aro, de una pieza: a trozos centelleaba.
        m, e = 40, 0.0115
        vs = [(math.sin(TAU * k / m) * (r + e * math.cos(TAU * q / 6)), -0.018 + e * math.sin(TAU * q / 6), math.cos(TAU * k / m) * (r + e * math.cos(TAU * q / 6))) for k in range(m) for q in range(6)]
        fs = [(k * 6 + q, k * 6 + (q + 1) % 6, (k + 1) % m * 6 + (q + 1) % 6, (k + 1) % m * 6 + q) for k in range(m) for q in range(6)]
        self.add('rim', (vs, fs, [0.6] * len(vs)), rim, 'heldL')
        self.add('boss', _orb(r * 0.27, (0, -0.052, 0), (1, 0.7, 1), 14, 8, 0.85), 'brass', 'heldL')
        self.add('rivets', _join([_orb(0.010, (math.sin(a) * r * 0.76, -0.040, math.cos(a) * r * 0.76), segs=6, rows=4, tint=1.0) for a in [TAU * k / 8 + TAU / 16 for k in range(8)]]), 'brass', 'heldL')

    def tower_shield(self, w=0.22, h=0.33, mat='team', trim='brass'):
        """El escudo rectangular curvo, con canto, espina y umbo de bronce. El frente mira a -Y."""
        span, R = 1.15, w / 1.15
        def at(u, v, out=0.0):
            a = u * span / 2
            return (math.sin(a) * (R + out), R * 0.62 - math.cos(a) * (R + out), v * h / 2)
        n, vs, fs, ts = 14, [], [], []
        for out in (0.0, -0.012):
            for v in (-1, -0.33, 0.33, 1):
                for i in range(n + 1):
                    vs.append(at(-1 + 2 * i / n, v, out))
                    ts.append(0.78 if out == 0 else 0.2)
        m = n + 1
        front = [(j * m + i, j * m + i + 1, (j + 1) * m + i + 1, (j + 1) * m + i) for j in range(3) for i in range(n)]
        self.add('tower', (vs[:4 * m], front, ts[:4 * m]), mat, 'heldL')
        self.add('towerback', (vs[4 * m:], front, [0.35] * (4 * m)), 'wood', 'heldL')
        edge = [at(-1 + 2 * i / 10, 1) for i in range(11)] + [at(1 - 2 * i / 10, -1) for i in range(11)]
        self.add('edge', _join([_bar(edge[k], edge[(k + 1) % len(edge)], 0.0095, segs=6, tint=0.75) for k in range(len(edge))]), trim, 'heldL')
        self.add('spine', _join([_bar(at(0, -0.86, 0.004), at(0, 0.86, 0.004), 0.010, segs=6, tint=0.8), _orb(0.036, at(0, 0, 0.004), (1, 0.75, 1.15), 12, 7, 0.95)]), trim, 'heldL')
        # Dos aspas claras a cada lado: el emblema.
        rays = []
        for s in (1, -1):
            for v in (1, -1):
                pts = [at(s * u, v * q, 0.003) for u, q in ((0.22, 0.24), (0.45, 0.45), (0.68, 0.68))]
                rays += [_bar(pts[0], pts[1], 0.008, 0.008, 6, 0.9), _bar(pts[1], pts[2], 0.008, 0.004, 6, 0.9)]
        self.add('rays', _join(rays), 'linen', 'heldL')

    def make_bow(self, size=0.17):
        """El arco recurvado en la mano izquierda; la cuerda sigue a la derecha en 'shoot'. Se apunta a -Y."""
        k = size
        pts = [Vector((0, y * k, z * k)) for y, z in ((-0.12, 1.15), (0.18, 0.98), (0.10, 0.62), (-0.06, 0.28), (0, 0), (-0.06, -0.28), (0.10, -0.62), (0.18, -0.98), (-0.12, -1.15))]
        r = [0.005, 0.009, 0.0125, 0.013, 0.014, 0.013, 0.0125, 0.009, 0.005]
        self.add('bow', _join([_bar(pts[i], pts[i + 1], r[i], r[i + 1], 8, 0.35 + 0.4 * (i % 2)) for i in range(8)]), 'wood', 'heldL')
        self.add('bowgrip', _bar((0, 0, -0.025), (0, 0, 0.025), 0.018, tint=0.3), 'leather', 'heldL')
        cords = [self.add('cord', _bar((0, 0, 0), (0, 0, 1), 0.005, segs=5, tint=0.9), 'feather', 'heldL') for _ in range(2)]
        L = 0.30
        arrow = [self.add('arrow', _bar((0, 0, 0), (0, 0, L), 0.006, segs=6, tint=0.9), 'wood', 'heldL'),
                 self.add('arrowhead', _bar((0, 0, L), (0, 0, L + 0.045), 0.015, 0.002, 6, 0.9), 'steel', 'heldL'),
                 self.add('fletch', _join([_box((0.004, 0.034, 0.05), (0, 0, 0.035), 0.9), _box((0.034, 0.004, 0.05), (0, 0, 0.035), 0.9)]), 'feather', 'heldL', False)]
        self.bow = (pts[1], pts[-2], cords, arrow)

    def quiver(self, side=-1):
        """La aljaba a la espalda, con las plumas asomando por el hombro."""
        b, T = self.b, self.trunk
        a, c = Vector((side * 0.075 * b, 0.115 * b, T * 1.02)), Vector((-side * 0.045 * b, 0.105 * b, T * 0.05))
        d = (a - c).normalized()
        self.add('quiver', _join([_bar(c, a, 0.028, 0.034, 10, 0.55), _bar(a - d * 0.03, a, 0.038, 0.038, 10, 0.9)]), 'hide', 'chest')
        out, fl = [], []
        for i in range(5):
            o = Vector((math.cos(i * 1.26) * 0.017, math.sin(i * 1.26) * 0.017, 0))
            out.append(_bar(a + o, a + o + d * 0.07, 0.005, segs=5, tint=0.7))
            fl.append(_bar(a + o + d * 0.035, a + o * 1.4 + d * 0.085, 0.012, 0.009, 5, 0.9))
        self.add('shafts', _join(out), 'wood', 'chest')
        self.add('fletchings', _join(fl), 'feather', 'chest')

    # ── Las cargas, al hombro izquierdo: el que queda del lado del espectador en las direcciones generadas ──

    def log(self):
        x, z = self.sx * 1.12, self.trunk + 0.052
        a, b = Vector((x + 0.012, -0.27, z - 0.012)), Vector((x - 0.012, 0.27, z + 0.035))
        d = (b - a).normalized()
        n = [self.add('log', _join([_bar(a, b, 0.046, 0.042, 10, 0.45), _bar(a + d * 0.17, a + d * 0.17 + Vector((0.035, -0.02, 0.05)), 0.016, 0.012, 7, 0.7)]), 'bark', 'chest'),
             self.add('logcut', _join([_bar(a - d * 0.004, a, 0.039, tint=0.9, segs=10), _bar(b, b + d * 0.004, 0.036, tint=0.9, segs=10),
                                       _bar(a - d * 0.006, a, 0.017, tint=0.2, segs=8), _bar(b, b + d * 0.006, 0.016, tint=0.2, segs=8)]), 'cut', 'chest')]
        return n

    def basket(self):
        """El capazo de mimbre, colmado de piedra."""
        x, z = self.sx * 1.32, self.trunk + 0.012
        rings = [(0.0, 0.066, 0.066, 0, 0, 0.2)]
        for i in range(6):
            r = 0.072 + 0.0065 * i
            rings += [(0.016 * i + 0.002, r, r, 0, 0.02, 0.9 if i % 2 else 0.35), (0.016 * i + 0.014, r + 0.004, r + 0.004, 0, 0.02, 0.9 if i % 2 else 0.35)]
        rings += [(0.098, 0.112, 0.112, 0, 0, 1.0), (0.108, 0.108, 0.108, 0, 0, 0.8), (0.092, 0.09, 0.09, 0, 0, 0.1)]
        M = Matrix.Translation((x, 0.045, z))
        rnd = random.Random(4)
        rocks = []
        for i, (px, py, pz, r) in enumerate([(0, 0, .118, .056), (.055, .02, .105, .045), (-.055, .015, .105, .044), (.01, -.06, .103, .046), (-.005, .062, .105, .044), (.05, -.045, .10, .036), (-.045, -.048, .10, .036), (.0, -.015, .158, .038)]):
            v, fc, t = _orb(r, segs=7, rows=4, tint=rnd.uniform(.3, 1))
            v = [Vector(q) * rnd.uniform(.86, 1.12) + Vector((px, py, pz)) for q in v]
            rocks.append(_moved((v, fc, t), M))
        return [self.add('basket', _moved(_loft(rings, 22, 11), M), 'wicker', 'chest'), self.add('rocks', _join(rocks), 'rock', 'chest', False)]

    # ── La pose ──

    def show(self, bone, visible):
        """Enseña u oculta lo que lleva en una mano ('heldR' o 'heldL')."""
        for o in self.bone[bone].children:
            o.hide_render = not visible

    def foot_drop(self):
        """Lo que cuelgan los pies por debajo de la cadera, a caballo."""
        return self.leg * 0.80 + self.ankle

    def mount(self, parent, loc=(0, 0, 0), girth=0.13):
        """Sienta la figura: el origen de `root` (el centro de la cadera) queda en `loc` de `parent`."""
        self.girth = girth
        self.root.parent = parent
        self.root.location = loc

    def _put(self, name, loc, rot):
        o = self.bone[name]
        o.location = loc
        o.rotation_quaternion = rot.to_quaternion() if isinstance(rot, Matrix) else rot

    def _limb(self, a, target, l1, l2, pole):
        """Dos huesos de `a` hacia `target` con el codo o la rodilla hacia `pole`. Devuelve (codo, final)."""
        d = target - a
        n = max(abs(l1 - l2) + 1e-3, min(d.length, (l1 + l2) * 0.999))
        u = d.normalized()
        x = (l1 * l1 - l2 * l2 + n * n) / (2 * n)
        h = math.sqrt(max(0.0, l1 * l1 - x * x))
        p = Vector(pole)
        p = (p - u * p.dot(u)).normalized()
        return a + u * x + p * h, a + u * n

    def pose(self, name, t=0.0):
        """`name`: una de POSES, o el dict que devuelven (para fundir dos con `blend`)."""
        p = name if isinstance(name, dict) else POSES[name](self, t)
        self.frame.matrix_basis = Matrix.Identity(4)
        riding = self.girth is not None
        rx = lambda q: Quaternion((1, 0, 0), q)
        rz = lambda q: Quaternion((0, 0, 1), q)
        ry = lambda q: Quaternion((0, 1, 0), q)
        hip = Vector((p.get('sway', 0) * self.leg, p.get('shift', 0) * self.leg, 0 if riding else self.hip_z - p.get('drop', 0) * self.leg))
        qp = rz(p.get('turn', 0))
        self._put('pelvis', hip, qp)
        qc = rz(p.get('twist', 0)) @ ry(p.get('side', 0)) @ rx(-p.get('lean', 0))
        waist = hip + Vector((0, 0, self.chest_z))
        self._put('chest', waist, qc)
        neck = waist + qc @ Vector((0, 0, self.trunk))
        nod, look = p.get('head', (0, 0))
        self._put('head', neck, rz(look) @ rx(-nod))
        self._put('hat', neck, rz(look) @ rx(-nod))
        self._put('cape', neck + qc @ Vector((0, 0.0, -0.012)), rz(p.get('twist', 0)) @ rx(p.get('blow', 0.04)))
        # Los brazos y lo que llevan.
        aim = {k: p.get('aim' + k) for k in 'RL'}
        rot = {k: _basis(aim[k][0], aim[k][1]) for k in 'RL' if aim[k]}
        hands = {}
        for k in 'RL':
            s = 1 if k == 'L' else -1
            a = waist + qc @ Vector((s * (self.sx - 0.004), 0, self.trunk * 0.90))
            if p.get('two') is not None and k == 'L':
                target = hands['R'] + rot['R'] @ Vector((0, 0, p['two']))
            else:
                target = a + Vector(p[k]) * self.arm
            e, w = self._limb(a, target, self.ua, self.fa, p.get('elbow' + k, (s * 0.7, 0.6, -0.5)))
            hands[k] = w
            self._put('upper' + k, a, _basis(a - e, (0, -1, 0.01)))
            self._put('fore' + k, e, _basis(e - w, (-s, -0.3, 0.2)))
            self._put('hand' + k, w, _basis(e - w, (-s, -0.3, 0.2)))
            r = rot.get(k, Matrix.Identity(3))
            self._put('held' + k, w + (e - w).normalized() * -0.012, r)
        # Las piernas.
        thighs = {}
        for k, s in (('L', 1), ('R', -1)):
            a = hip + qp @ Vector((s * self.hx, 0, 0))
            if riding:
                g = self.girth + 0.035 * self.b
                target = Vector((s * (g + 0.012), -0.10 * self.leg, -self.leg * 0.80))
                pole, pitch, yaw = Vector((s * 0.75, -1, 0.35)), -0.12, s * 0.12
            else:
                fx, fy, fz, pitch = p['foot' + k]
                target = Vector((fx * self.leg, fy * self.leg, self.ankle + fz * self.leg))
                pole, yaw = Vector((s * 0.25, -1, 0)), s * p.get('toe', 0.25)
            e, w = self._limb(a, target, self.th, self.sh, pole)
            self._put('thigh' + k, a, _basis(a - e, (0, -1, 0)))
            self._put('shin' + k, e, _basis(e - w, (0, -1, 0)))
            self._put('foot' + k, w, rz(yaw) @ rx(-pitch))
            thighs[s] = (qp.inverted() @ (e - a)).normalized()
        self._skin(thighs, p.get('flat', 0.0))
        if self.bow:
            self._string(hands, p.get('draw', False))
        if 'fall' in p:
            self._tumble(p)
        bpy.context.view_layer.update()

    def _tumble(self, p):
        """Vuelca la figura hacia atrás `fall` radianes, la apoya en el suelo y deja caer lo que llevaba.

        `slide`: adónde van los pies (en Y). `lay`: {hueso: (sitio, eje Z, frente, cuánto ha caído de 0 a 1)}, en el
        sistema de `root`."""
        R = Matrix.Rotation(-p['fall'], 4, 'X')
        self.frame.matrix_basis = Matrix.Translation((0, p.get('slide', 0), 0)) @ R
        low = 1.0
        for name, o in self.bone.items():
            if name in ('head', 'hat', 'cape', 'heldR', 'heldL'):
                continue
            M = R @ Matrix.LocRotScale(o.location, o.rotation_quaternion, None)
            for c in o.children:
                if not c.hide_render:
                    low = min(low, min((M @ v.co).z for v in c.data.vertices))
        F = Matrix.Translation((0, p.get('slide', 0), -low)) @ R
        self.frame.matrix_basis = F
        for name, (loc, z, front, q) in p.get('lay', {}).items():
            o = self.bone[name]
            a = F @ Matrix.LocRotScale(o.location, o.rotation_quaternion, None)
            b = Matrix.Translation(loc) @ _basis(z, front).to_4x4()
            if name == 'hat':
                b = Matrix.Translation(loc) @ self.hat_mid.inverted()
            rot = a.to_quaternion().slerp(b.to_quaternion(), q)
            M = F.inverted() @ Matrix.LocRotScale(a.translation.lerp(b.translation, q), rot, None)
            o.location, o.rotation_quaternion = M.translation, M.to_quaternion()

    def _skin(self, thighs, flat=0.0):
        """La falda sigue a los muslos: cada vértice gira con el suyo, más cuanto más abajo. `flat`: cuánto se
        aplasta sobre las piernas, tendida."""
        down = Vector((0, 0, -1))
        q = {s: down.rotation_difference(d) for s, d in thighs.items()}
        for o, rest in self.skinned:
            for v, r in zip(o.data.vertices, rest):
                w = _smooth((0.03 - r.z) / (self.leg * 0.32)) * 0.92
                k = _smooth(0.5 + r.x / (0.13 * self.b))
                out = {}
                for s in (1, -1):
                    h = Vector((s * self.hx, 0, 0))
                    out[s] = r.lerp(h + q[s] @ (r - h), w)
                v.co = out[-1].lerp(out[1], k)
                v.co.y *= 1 - 0.32 * flat * w
            o.data.update()

    def _string(self, hands, draw):
        a, b, cords, arrow = self.bow
        held = self.bone['heldL']
        M = Matrix.Translation(held.location) @ held.rotation_quaternion.to_matrix().to_4x4()
        nock = M.inverted() @ hands['R'] if draw else Vector((0, a.y, 0))
        for o, tip in zip(cords, (a, b)):
            d = nock - tip
            o.matrix_basis = Matrix.Translation(tip) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4() @ Matrix.Diagonal((1, 1, d.length, 1))
        for o in arrow:
            o.hide_render = not draw
            o.matrix_basis = Matrix.Translation(nock) @ (-nock).to_track_quat('Z', 'Y').to_matrix().to_4x4()


# ── Las poses. Manos: (x, y, z) en largos de brazo desde su hombro (+x, a la izquierda de la figura; -y, delante) ──

def _hold(f, p):
    """Lo que las manos hacen con el arma cuando no se golpea, según `f.style`."""
    if f.style == 'spear':
        p.update(R=(-0.30, -0.42, -0.50), aimR=((0, 0, 1), (0, -1, 0)), L=(0.16, -0.50, -0.56), aimL=((0, -0.05, 1), (0.55, -1, 0)))
    elif f.style == 'sword':
        p.update(R=(-0.30, -0.36, -0.72), aimR=((-0.55, -0.50, 0.70), (-0.4, -0.6, -0.75)), L=(0.16, -0.46, -0.62), aimL=((0, -0.04, 1), (0.5, -1, 0)))
    elif f.style == 'great':
        p.update(R=(-0.14, -0.62, -0.42), aimR=((-0.42, -0.10, 0.9), (-0.5, -0.8, -0.2)), two=-0.17, elbowL=(0.9, 0.2, -0.5))
    elif f.style == 'bow':
        p.update(R=(-0.18, -0.10, -0.93), L=(0.12, -0.42, -0.78), aimL=((0.1, -0.25, 1), (0.2, -1, -0.25)))
    return p


def _idle(f, t):
    p = dict(R=(-0.13, -0.16, -0.93), L=(0.13, -0.12, -0.93), footL=(0.22, -0.05, 0, 0), footR=(-0.22, 0.06, 0, 0), drop=0.02, lean=0.02, head=(0.0, 0.0))
    return _hold(f, p)


def _walk(f, t):
    """Un ciclo de t = 0 a 1; el pie apoyado va de delante atrás y el otro vuelve por el aire."""
    c, n = math.cos(TAU * t), math.sin(TAU * t)
    p = dict(lean=0.10, drop=0.085 + 0.04 * math.cos(2 * TAU * t), sway=0.07 * n, side=-0.05 * n, turn=0.20 * c, twist=-0.24 * c, blow=0.22, toe=0.08)
    for k, s, u in (('L', 1, t), ('R', -1, (t + 0.5) % 1)):
        reach = 0.52
        if u < 0.5:
            q = u * 2
            y, z, pitch = -reach + 2 * reach * q, 0.11 * _smooth((q - 0.6) / 0.4), 0.32 * (1 - _smooth(q * 4)) - 0.60 * _smooth((q - 0.6) / 0.4)
        else:
            q = u * 2 - 1
            y, z, pitch = reach - 2 * reach * _smooth(q), 0.11 * (1 - q) + 0.11 * math.sin(math.pi * q), -0.60 + 0.92 * _smooth(q)
        p['foot' + k] = (s * 0.13, y, z, pitch)
        # El brazo, al revés que su pierna: delante sube y se dobla, detrás se abre.
        sw = math.cos(TAU * u)
        p[k] = (s * (0.20 - 0.10 * sw * -1), 0.62 * sw - 0.08, -0.80 + 0.16 * sw * -1)
    if f.style != 'plain':
        # El arma, en vilo y con el vaivén del paso.
        _hold(f, p)
        for k, s in (('R', 1), ('L', -1)):
            x, y, z = p[k]
            p[k] = (x, y + 0.10 * c * s, z + (0.10 if f.style == 'spear' and k == 'R' else 0.03) + 0.03 * math.cos(2 * TAU * t))
        if f.style == 'spear':
            p['aimR'] = ((0.02, -0.16 + 0.05 * c, 1), (0, -1, 0))
    return p


def _shoulder(f, t, z, x):
    """Andar con algo al hombro izquierdo: la mano izquierda lo sujeta y el tronco va más tieso."""
    p = _walk(f, t)
    p.update(L=(x, -0.40, z), elbowL=(0.5, -0.6, -0.6), lean=0.07, twist=-0.10 * math.cos(TAU * t), side=-0.07 - 0.03 * math.sin(TAU * t))
    return p


def _carry(f, t):
    return _shoulder(f, t, 0.40, 0.06)


def _carry_stone(f, t):
    p = _shoulder(f, t, 0.36, 0.22)
    p['L'] = (0.22, -0.26, 0.36)
    return p


def _work(f, t):
    """El hachazo, cruzado del hombro derecho a la izquierda, para que se vea de frente y de espaldas: 0, arriba; 1, abajo."""
    q = _smooth(t)
    a = 2.15 - 2.45 * q  # el ángulo del mango: 0 adelante, π/2 arriba
    ha = 1.0 - 1.45 * q
    return dict(R=(0.10 + 0.34 * q, -math.cos(ha) * 0.80, math.sin(ha) * 0.72), aimR=((-0.30 * (1 - q * q) + f.cross * q * q, -math.cos(a), math.sin(a)), (0, -math.sin(a), -math.cos(a))), two=-0.075,
                elbowL=(0.9, 0.0, -0.3), elbowR=(-0.9, 0.0, -0.3), lean=-0.10 + 0.50 * q, twist=0.10, drop=0.06 + 0.10 * q, shift=-0.04,
                footL=(0.24, -0.34, 0, 0), footR=(-0.26, 0.30, 0.03, -0.18), head=(0.05 + 0.15 * q, 0))


def _pick(f, t):
    """El golpe de pico, al suelo: 0, arriba; 1, clavado."""
    q = _smooth(t)
    p = _work(f, t)
    a, ha = 2.25 - 2.75 * q, 1.0 - 1.65 * q
    p.update(R=(0.12 + 0.30 * q, -math.cos(ha) * 0.80, math.sin(ha) * 0.76), aimR=((-0.26 * (1 - q * q) + f.cross * q * q, -math.cos(a), math.sin(a)), (0, -math.sin(a), -math.cos(a))),
             lean=-0.12 + 0.66 * q, drop=0.06 + 0.14 * q)
    return p


def _die(f, t):
    """La caída, de 0 (el golpe) a 1 (el cadáver, tendido boca arriba y centrado en su casilla)."""
    keys = (0, .2, .4, .6, .8, 1)
    def at(*v):
        for (a, b), (x, y) in zip(zip(keys, keys[1:]), zip(v, v[1:])):
            if t <= b + 1e-6:
                return x + (y - x) * (t - a) / (b - a)
    fall = at(.10, .36, .80, 1.26, 1.60, math.pi / 2)
    up = at(0, .3, .7, 1, 1, 1)
    gone = at(0, .10, .45, .85, 1, 1)
    p = dict(_hold(f, {}), fall=fall, flat=at(0, 0, .3, .7, 1, 1), slide=at(0, .02, -.08, -.25, -.39, -.42), drop=at(.05, .16, .16, .08, .0, .0), blow=0.0,
             lean=at(-.12, -.18, .10, .12, .0, .0), head=(at(-.15, .10, .25, .15, -.05, -.05), at(0, .1, .2, .3, .45, .45)),
             footL=(.24, at(-.12, -.25, -.10, 0, 0, 0), at(0, .02, .10, .08, .0, .0), .1), footR=(-.28, at(.10, .02, -.18, -.16, -.06, -.06), at(0, .05, .20, .18, .10, .10), 0),
             L=(at(.45, .75, .85, .80, .72, .72), at(-.45, -.45, -.25, -.05, .16, .16), at(-.45, .0, .30, .25, .15, .15)),
             R=(at(-.45, -.75, -.80, -.80, -.66, -.66), at(-.35, -.45, -.25, -.05, .16, .16), at(-.55, -.25, -.10, -.35, -.55, -.55)), elbowL=(.6, .3, -.6), elbowR=(-.6, .3, .4))
    p.pop('two', None)
    # Lo que llevaba: el arma a la derecha del cuerpo, el escudo a la izquierda y boca arriba, el sombrero rodando.
    grip = {'spear': -.10, 'sword': -.05, 'great': -.02}.get(f.style, -.12)
    p['lay'] = {'heldR': ((-.27, grip, .016), (-.10, 1, 0), (-1, 0, .05), gone), 'heldL': ((.30, -.08, .02), (.25, 1, 0), (0, 0, 1), gone)}
    p.setdefault('aimR', ((0, -.5, .8), (0, -1, 0)))
    if any(o.name.startswith('hat') for o in f.bone['hat'].children):
        p['lay']['hat'] = ((.25, .36, .035), (0, 0, 1), (0, -1, 0), at(0, 0, .42, .85, 1, 1))
    return p


def blend(f, a, b, q):
    """La pose a medio camino entre dos dicts de pose (los de POSES)."""
    base = {'elbowR': (-0.7, 0.6, -0.5), 'elbowL': (0.7, 0.6, -0.5), 'head': (0.0, 0.0)}

    def mix(x, y):
        return tuple(mix(i, j) for i, j in zip(x, y)) if isinstance(x, tuple) else x + (y - x) * q
    out = {}
    for k in {**a, **b}:
        x, y = (d.get(k, base.get(k, 0.0 if isinstance({**a, **b}[k], (int, float)) and k not in ('two', 'draw') else None)) for d in (a, b))
        out[k] = (y if x is None else x) if x is None or y is None or isinstance(x, bool) else mix(x, y)
    return out


def _attack(f, t):
    """El golpe, de 0 (armado) a 1 (dado)."""
    q = _smooth(t)
    mix = lambda a, b: tuple(x + (y - x) * q for x, y in zip(a, b))
    p = dict(footL=(0.24, -0.22 - 0.30 * q, 0, 0), footR=(-0.24, 0.40, 0.05 * q, -0.25 * q), drop=0.06 + 0.10 * q, shift=-0.12 * q, lean=0.02 + 0.22 * q, blow=0.15 + 0.15 * q)
    if f.style == 'spear':
        p.update(R=mix((-0.35, 0.35, -0.42), (-0.12, -0.80, -0.30)), aimR=((-0.16, -1, -0.10), (0, 0, -1)), L=(0.12, -0.55, -0.42), aimL=((0, -0.1, 1), (0.75, -0.9, 0)), twist=-0.35 + 0.65 * q)
    elif f.style == 'sword':
        # El tajo: de encima del hombro derecho a la cadera izquierda, cruzando por delante del escudo.
        # De espaldas (`cross` alto) el cuerpo lo taparía y acaba por fuera, a la derecha; de lado (`cross` bajo) lo
        # taparía el escudo y acaba al frente.
        if f.cross > 0.9:
            hand, tip = (-0.46, -0.78, -0.12), (-0.75, -0.80, -0.10)
        elif f.cross > 0.2:
            hand, tip = (0.34, -0.84, -0.30), (0.50, -0.85, -0.42)
        else:
            hand, tip = (-0.02, -0.95, -0.20), (-0.12, -1.0, -0.38)
        p.update(R=mix((-0.42, 0.10, 0.58), hand), aimR=(mix((-0.35, 0.45, 0.85), tip), mix((0.1, -0.9, 0.4), (0.3, -0.2, -1))), L=(0.10, -0.58, -0.45), aimL=((0, -0.08, 1), (0.7, -0.9, 0)), twist=-0.35 + 0.70 * q)
    elif f.style == 'great':
        a = 2.3 - 2.55 * q
        ha = 1.0 - 1.2 * q
        p.update(R=(0.26, -math.cos(ha) * 0.86, math.sin(ha) * 0.75), aimR=((-0.25 * (1 - q * q) + f.cross * q * q, -math.cos(a), math.sin(a)), (0, -math.sin(a), -math.cos(a))), two=-0.15, elbowL=(0.9, 0.0, -0.4), elbowR=(-0.9, 0.0, -0.4), twist=0.15)
    else:
        return _work(f, t)
    if f.girth is not None:
        p.update(lean=0.05 + 0.18 * q)
    return p


def _ride(f, t):
    p = dict(R=(-0.18, -0.40, -0.66), L=(-0.18, -0.68, -0.58), lean=0.02, blow=0.12)
    if f.style == 'spear':
        # La lanza, terciada y con la punta adelante.
        p.update(R=(-0.22, -0.30, -0.66), aimR=((0.02, -0.72, 0.62), (0, -0.6, -0.7)))
    elif f.style == 'sword':
        p.update(R=(-0.25, -0.45, -0.60), aimR=((-0.15, -0.35, 0.9), (0, -1, -0.3)))
    elif f.style == 'bow':
        p.update(L=(0.05, -0.70, -0.45), aimL=((0.25, -0.35, 0.9), (0.2, -1, -0.35)))
    return p


def _shoot(f, t):
    """El arco tenso (0) y la flecha soltada (1)."""
    return dict(L=(-0.22, -0.95, 0.02), aimL=((-0.12, 0, 1), (0.0, -1, 0)), R=(0.30, -0.14, 0.05) if t < 0.5 else (-0.05, 0.05, 0.10), elbowR=(-1, 0.6, 0.05), elbowL=(0.6, 0.2, -0.8),
                draw=t < 0.5, twist=-0.45, lean=-0.03, head=(0, -0.05), footL=(0.22, -0.26, 0, 0), footR=(-0.22, 0.26, 0, 0), drop=0.05)


POSES = {'idle': _idle, 'walk': _walk, 'carry': _carry, 'carry_stone': _carry_stone, 'work': _work, 'pick': _pick, 'die': _die, 'attack': _attack, 'ride': _ride, 'shoot': _shoot}


# ── Los trajes ──

def villager(f, hood=False, tool='axe'):
    f.leggings('wool', 'wrap')
    f.boots('boot', 0.22)
    f.long_sleeves('linen')
    f.tunic('team', 0.54, trim='trim')
    f.belt(pouch=True, knife=True)
    f.hair_cap()
    if hood:
        f.cowl('wool', hood=True)
    else:
        f.collar('linen')
        f.straw_hat()
    if tool:
        getattr(f, tool)()
    f.style = 'plain'


def warrior(f):
    """El guerrero: casco cónico, lanza y escudo redondo; túnica del dueño con mangas de malla."""
    f.leggings('wool', 'wrap')
    f.boots('boot', 0.40)
    f.long_sleeves('hide')
    f.bracers('leather')
    f.mail(True, 0.0)
    f.skirt('team', 0.58, 'trim')
    f.add('surcoat', _loft([(-0.03, 0.098 * f.b, 0.083 * f.b, 0, 0.02), (f.trunk * 0.4, 0.111 * f.b, 0.093 * f.b, 0, 0.03), (f.trunk * 0.72, f.sx * 0.86, 0.10 * f.b, 0.004), (f.trunk * 0.93, f.sx * 0.66, 0.084 * f.b, 0.006), (f.trunk * 1.01, f.sx * 0.52, 0.062 * f.b, 0.006)], 24, 7), 'team', 'chest')
    f.belt(pouch=False)
    f.baldric()
    f.beard()
    f.helm_conical()
    f.spear()
    f.round_shield()
    f.style = 'spear'


def legionary(f):
    """El legionario: coraza de láminas, casco con penacho, escudo curvo y espada corta."""
    f.sandals()
    f.greaves()
    f.sleeve('L', 'team', 0.85)
    f.sleeve('R', 'team', 0.85)
    f.skirt('team', 0.58, 'trim')
    f.pteruges()
    f.lorica()
    f.belt(pouch=False)
    f.bracers('leather')
    f.scabbard()
    f.cape('team', 0.50)
    f.helm_crested()
    f.sword()
    f.tower_shield()
    f.style = 'sword'


def berserker(f):
    """El berserker: piel sobre los hombros, barba y melena rojizas, brazos desnudos y hacha a dos manos."""
    f.leggings('wool', 'furD')
    f.boots('boot', 0.42, cuff='fur')
    f.add('jerkin', f._torso(), 'hide', 'chest')
    f.skirt('team', 0.68, 'furD', folds=8, flare=1.15)
    f.add('sash', _loft([(0.0, 0.085 * f.b, 0.07 * f.b), (0.002, 0.099 * f.b, 0.084 * f.b), (0.085, 0.102 * f.b, 0.086 * f.b, 0, 0, 0.9), (0.09, 0.08 * f.b, 0.07 * f.b)], 24), 'team', 'pelvis')
    f.belt(pouch=True)
    f.bracers('leather')
    f.pelt()
    f.hair_cap(long=True)
    f.beard(long=True)
    f.great_axe()
    f.style = 'great'


OUTFITS = {'VILLAGER': villager, 'WARRIOR': warrior, 'LEGIONARY': legionary, 'BERSERKER': berserker}


def dress(fig, unit, **kw):
    OUTFITS[unit](fig, **kw)
    return fig


def make(unit, prop='B', **kw):
    """Una figura vestida, con su pelo: el atajo para las muestras."""
    return dress(Figure(prop, hair='ginger' if unit == 'BERSERKER' else 'hair'), unit, **kw)
