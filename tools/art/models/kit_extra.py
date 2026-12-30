"""Lo que el castillo y el taller añaden al kit de los edificios (`kit.py`, que no se toca).

`Kit2` es el `Kit` de siempre con más materiales y con las piezas que faltaban: cubos (torres
redondas) de sillería, almenas, saeteras, coronas voladas, portones abiertos y brasas.
`render` monta la escena de `town.sprite` (la misma luz) y saca los tres pases.
"""
import math

import bpy
from mathutils import Matrix, Vector

import scene as S
from models import kit, town
from models.kit import Kit, UP, rich

LEFT, RIGHT, BACK_L, BACK_R = (-1, 0, 0), (0, -1, 0), (0, 1, 0), (1, 0, 0)


def _ember(name, base, glow, strength):
    m = S.material(name, base)
    p = m.node_tree.nodes['Principled BSDF']
    p.inputs['Emission Color'].default_value = S.hex_rgb(glow) + (1,)
    p.inputs['Emission Strength'].default_value = strength
    return m


# Los materiales de más; sólo se crean los que use el modelo.
EXTRA = {
    'ashlar': lambda: rich('ashlar', '#7f7a6d', '#cbc4b1', ao=0.1),
    'ashlarC': lambda: rich('ashlarC', '#6a655a', '#6a655a'),
    # La piedra del castillo: más oscura y más parda que la de la muralla ('stone' y 'pale').
    'dun': lambda: rich('dun', '#655948', '#aa987c', ao=0.1),
    'dunC': lambda: rich('dunC', '#52493c', '#52493c'),
    'dunP': lambda: rich('dunP', '#8f7e64', '#bba886', grain_amt=0.2),
    'slate': lambda: rich('slate', '#54534f', '#98948a', grain=22, grain_amt=0.22, ao=0.14),
    'slateD': lambda: rich('slateD', '#383734', '#45433f'),
    'brick': lambda: rich('brick', '#87492d', '#bd7852', grain=18),
    'hide': lambda: rich('hide', '#87592f', '#c08d58', grain=14, grain_amt=0.35),
    'wool': lambda: rich('wool', '#b9a888', '#e6dcc4', grain=16, grain_amt=0.2),
    'ochre': lambda: rich('ochre', '#b9822e', '#d9a94e', grain_amt=0.15),
    'madder': lambda: rich('madder', '#8c3226', '#b4503a', grain_amt=0.15),
    'uva': lambda: rich('uva', '#3a2342', '#5d3c63'),
    'olive': lambda: rich('olive', '#4e5a34', '#8f9a68', grain=16),
    'ember': lambda: _ember('ember', '#ff8a2a', '#ff7a1c', 1.5),
    'glow': lambda: _ember('glow', '#6a2c10', '#a83c0c', 0.45),
}


class Kit2(Kit):
    alias = {}
    flag_at = None  # la punta del asta (x, y, z) de la que el cliente cuelga la enseña

    def add(self, mat, *a, **kw):
        super().add(self.alias.get(mat, mat), *a, **kw)

    def flush(self):
        mats = kit.materials()
        for name, (vs, fs, ts) in self.data.items():
            me = bpy.data.meshes.new(name)
            me.from_pydata([tuple(v) for v in vs], [], fs)
            me.attributes.new('tint', 'FLOAT', 'FACE').data.foreach_set('value', ts)
            me.materials.append(mats[name] if name in mats else EXTRA[name]())
            o = bpy.data.objects.new('kit_' + name, me)
            bpy.context.scene.collection.objects.link(o)

    def shell(self, *a, mat='stone', **kw):
        """`Kit.shell` sólo pone sillares si el material es 'stone': con otro, se le cambia el nombre."""
        old = self.alias
        if mat != 'stone':
            self.alias = {**old, 'stone': old.get(mat, mat)}
        super().shell(*a, **kw)
        self.alias = old

    # ── Fortificación ──

    def tower(self, x0, x1, y0, y1, z0, z1, mat='ashlar', holes_l=(), holes_r=(), plinth=0.0):
        """Un cuerpo macizo con sillería en las dos caras que se ven. Devuelve sus dos paramentos."""
        self.block(x0, x1, y0, y1, z0, z1, 'ashlarC')
        L, R = self.face((x0, (y0 + y1) / 2, 0), LEFT), self.face(((x0 + x1) / 2, y0, 0), RIGHT)
        self.masonry(L, y1 - y0, z0, z1, holes_l, mat)
        self.masonry(R, x1 - x0, z0, z1, holes_r, mat)
        if plinth:
            # El alambor: dos hiladas que ensanchan el pie.
            for g, h in ((0.055, plinth * 0.55), (0.03, plinth)):
                self.block(x0 - g, x1, y0 - g, y1, z0, z0 + h, 'ashlarC')
                self.masonry(self.face((x0 - g, (y0 + y1 - g) / 2, 0), LEFT), y1 - y0 + g, z0, z0 + h, mat=mat)
                self.masonry(self.face(((x0 + x1 - g) / 2, y0 - g, 0), RIGHT), x1 - x0 + g, z0, z0 + h, mat=mat)
        return L, R

    def merlons(self, F, w, z, mw=0.13, gap=0.085, h=0.16, t=0.085, ok=None, mat='ashlar', low=0.055):
        """Un pretil con almenas sobre el borde de un paramento; `ok(u)` dice cuáles siguen en pie."""
        n = max(2, round((w + gap) / (mw + gap)))
        pitch = (w - mw) / (n - 1)
        for i in range(n):
            u = -w / 2 + mw / 2 + i * pitch
            if ok is not None and not ok(u):
                continue
            c = min(w / 2, max(-w / 2, u))
            if low:
                self.box(mat, (min(pitch, w) if i < n - 1 else mw, t, low), (c + (pitch - mw) / 2 if i < n - 1 else c, -t / 2 + 0.03, z + low / 2), M=F)
            self.box(mat, (mw, t, h), (u, -t / 2 + 0.03, z + low + h / 2), M=F)
            self.box('pale', (mw + 0.022, t + 0.025, 0.028), (u, -t / 2 + 0.03, z + low + h + 0.012), M=F)

    def crown(self, x0, x1, y0, y1, z, out=0.06, ok=None, mat='ashlar', step=0.115, floor=True, **mk):
        """La corona de una torre: canecillos, losa volada, adarve y almenas por los cuatro lados.
        `ok(lado, u)`: qué almenas siguen (lados 'L', 'R', 'l' y 'r')."""
        for n, o, w in ((LEFT, (x0, (y0 + y1) / 2, 0), y1 - y0), (RIGHT, ((x0 + x1) / 2, y0, 0), x1 - x0)):
            F = self.face(o, n)
            k = max(2, round(w / step))
            for i in range(k):
                u = -w / 2 + (i + 0.5) * w / k
                self.box('pale', (0.05, out + 0.03, 0.05), (u, (out + 0.03) / 2, z - 0.03), M=F, tint=0.5)
                self.box('pale', (0.05, out * 0.55 + 0.03, 0.05), (u, (out * 0.55 + 0.03) / 2, z - 0.08), M=F, tint=0.3)
        X0, X1, Y0, Y1 = x0 - out, x1 + out, y0 - out, y1 + out
        self.block(X0, X1, Y0, Y1, z, z + 0.05, 'pale')
        if floor:
            self.paving(X0 + 0.07, X1 - 0.07, Y0 + 0.07, Y1 - 0.07, z + 0.04, size=0.75, mat=mat)
        cx, cy = (X0 + X1) / 2, (Y0 + Y1) / 2
        for side, n, o, w in (('r', BACK_L, (cx, Y1, 0), X1 - X0), ('l', BACK_R, (X1, cy, 0), Y1 - Y0),
                              ('L', LEFT, (X0, cy, 0), Y1 - Y0), ('R', RIGHT, (cx, Y0, 0), X1 - X0)):
            # Los lados del fondo tienen el eje u al revés: se pasa al de su lado de delante.
            sg = -1 if side in 'lr' else 1
            self.merlons(self.face(o, n), w, z + 0.05, ok=None if ok is None else (lambda u, s=side, g=sg: ok(s, u * g)), mat=mat, **mk)

    def drum(self, x, y, r, z0, z1, mat='ashlar', batter=0.02, top=None):
        """Un cubo: una torre redonda de sillares. `top(a)`: hasta dónde llega en cada ángulo."""
        rnd = self.rnd
        n = max(1, round((z1 - z0) / 0.115))
        h = (z1 - z0) / n
        if top is None:
            self.lathe('ashlarC', [(r + batter, z0), (r, z0 + 0.25), (r, z1)], (x, y, 0), 20)
        else:
            self.lathe('ashlarC', [(r * 0.75, z0), (r * 0.75, z0 + 0.25)], (x, y, 0), 16)
        k = max(7, round(2 * math.pi * r / 0.165))
        for i in range(n):
            z = z0 + (i + 0.5) * h
            rr = r + batter * max(0.0, 1 - (z - z0) / 0.3)
            off = (i % 2) * 0.5 + rnd.uniform(-0.12, 0.12)
            for j in range(k):
                a = 2 * math.pi * (j + off) / k
                if top is not None and z + h * 0.3 > top(a):
                    continue
                M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(a, 4, 'Z')
                d = rnd.uniform(0.05, 0.065) if top is None else 0.1
                self.box(mat, (d, 2 * rr * math.tan(math.pi / k) - 0.008, h - 0.012), (rr + 0.028 - d / 2, 0, z), M=M)

    def drum_crown(self, x, y, r, z, k=7, ok=None, out=0.035, mat='ashlar', phase=0.0):
        r += out
        self.lathe('pale', [(r - 0.03, z - 0.05), (r + 0.02, z), (r + 0.02, z + 0.045)], (x, y, 0), 20, tint=0.5)
        self.lathe(mat, [(r - 0.06, z + 0.045), (r - 0.06, z + 0.052)], (x, y, 0), 16, tint=0.45)
        for j in range(k):
            a = 2 * math.pi * (j + phase) / k
            if ok is not None and not ok(a):
                continue
            M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(a, 4, 'Z')
            w = 2 * math.pi * r / k
            self.box(mat, (0.07, w * 1.02, 0.05), (r - 0.02, 0, z + 0.07), M=M)
            self.box(mat, (0.07, w * 0.6, 0.15), (r - 0.02, 0, z + 0.165), M=M)
            self.box('pale', (0.09, w * 0.6 + 0.02, 0.026), (r - 0.02, 0, z + 0.25), M=M)

    def loop(self, F, u, z, h=0.24, cross=False):
        """Una saetera: la ranura oscura en su marco claro; con `cross`, también en cruz."""
        self.box('pale', (0.13, 0.05, h + 0.07), (u, 0.02, z), M=F, tint=0.7)
        self.box('dark', (0.038, 0.012, h), (u, 0.046, z), M=F, tint=0)
        if cross:
            self.box('dark', (0.1, 0.012, 0.034), (u, 0.046, z + h * 0.12), M=F, tint=0)

    def archway(self, F, u, w, h, z=0.0, depth=0.05, fill='dark'):
        """Un vano de arco abierto: el hueco (oscuro) y sus dovelas."""
        self.box(fill, (w, 0.05, h), (u, 0.02, z + h / 2), M=F, tint=0)
        D = F @ kit.frame(Vector((u, 0, z + h)), Vector((1, 0, 0)), Vector((0, 0, -1)), Vector((0, 1, 0)))
        self.lathe(fill, [(w / 2, 0), (w / 2, 0.045)], segs=20, M=D, tint=0)
        k, j = 9, 0.075
        r = w / 2 + j / 2
        for i in range(k):
            a = math.pi * (i + 0.5) / k
            self.box('pale', (r * math.pi / k * 0.9, depth + 0.03, j * 1.35), (u + math.cos(a) * r, depth / 2, z + h + math.sin(a) * r), math.pi / 2 - a, M=F, axis='Y')
        for s in (-1, 1):
            self.masonry(F @ Matrix.Translation((u + s * r, depth / 2, 0)), j * 1.2, z, z + h, mat='pale')

    def gallery(self, F, u, z, w, h, out=0.15, burnt=False):
        """El matacán de madera: una caja de tablas volada sobre tornapuntas, con su tejadillo."""
        T = F @ Matrix.Translation((u, 0, 0))
        dark, wood = ('char', 'char') if burnt else ('timber', 'plank')
        for s in (-1, 0, 1):
            x = s * (w / 2 - 0.03)
            self.beam(dark, T @ Vector((x, 0.0, z)), T @ Vector((x, out + 0.03, z)), 0.045)
            self.beam(dark, T @ Vector((x, 0.03, z - 0.17)), T @ Vector((x, out, z - 0.02)), 0.036)
        self.box('dark', (w - 0.04, out - 0.03, h - 0.02), (0, out / 2, z + h / 2), M=T)
        n = max(4, round(w / 0.085))
        for i in range(n):
            if burnt and i % 3 == 1:
                continue
            self.box(wood, (w / n - 0.008, 0.022, h * 0.56), (-w / 2 + (i + 0.5) * w / n, out, z + h * 0.28), M=T)
        for s in (-1, 1):
            self.box(wood, (0.022, out, h * 0.56), (s * w / 2, out / 2, z + h * 0.28), M=T)
            self.box(dark, (0.04, 0.04, h), (s * (w / 2 - 0.01), out, z + h / 2), M=T)
        self.box(dark, (0.036, 0.036, h), (0, out, z + h / 2), M=T)
        self.box(dark, (w + 0.05, 0.05, 0.035), (0, out + 0.005, z + h * 0.58), M=T)
        if not burnt:
            p = T @ Vector((0, out + 0.07, z + h - 0.03))
            v = (T @ Vector((0, 0.0, z + h + 0.12))) - p
            self.slope(p, T.to_3x3() @ Vector((1, 0, 0)), v, w + 0.12, w + 0.12, 'shingle')

    def mast(self, p, h):
        """Un mástil desnudo: la enseña del dueño la pinta el cliente."""
        p = Vector(p)
        self.bar('timber', p, p + UP * h, 0.018)
        self.blob('gold', 0.032, p + UP * (h + 0.015))
        self.flag_at = tuple(p + UP * h)

    def bale(self, x, y, s=1.0, rot=0.0, z=0.0, mat='sack'):
        """Un fardo atado con dos cuerdas."""
        M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(rot, 4, 'Z')
        a, b, c = 0.24 * s, 0.17 * s, 0.15 * s
        self.box(mat, (a, b, c * 0.8), (0, 0, c / 2), M=M)
        self.box(mat, (a * 0.94, b * 0.92, c), (0, 0, c / 2), M=M)
        for q in (-1, 1):
            self.box('timber', (0.016, b + 0.012, c + 0.012), (q * a * 0.25, 0, c / 2), M=M)

    def dolium(self, x, y, s=1.0, z=0.0, lid=False):
        """Una tinaja grande, a media altura de una persona."""
        self.lathe('clay', [(0.07 * s, 0), (0.15 * s, 0.13 * s), (0.17 * s, 0.24 * s), (0.13 * s, 0.36 * s), (0.085 * s, 0.4 * s), (0.105 * s, 0.44 * s)], (x, y, z), 14)
        if lid:
            self.lathe('plank', [(0.1 * s, 0), (0.1 * s, 0.025 * s)], (x, y, z + 0.44 * s), 12)
        else:
            self.lathe('dark', [(0.08 * s, 0), (0.08 * s, 0.004)], (x, y, z + 0.441 * s), 12, tint=0)


def _canvas(f, right):
    return 128 * f + 260 + right, 190 * f + 190, 64 * f + 60, 158 * f + 160


def project(p, f):
    """Un punto del modelo (tiles) a píxeles del lienzo, el mismo sistema que el origen."""
    _, _, ox, oy = _canvas(f, 0)
    return ox + (p[0] - p[1]) * 64, oy - (p[0] + p[1]) * 32 - p[2] * S.PX_PER_UNIT * math.cos(S.ELEVATION)


def frames(atlas_id, states, build, f, right):
    """Los fotogramas de un atlas, con el punto de la enseña en cada uno."""
    import pack
    out = []
    for state in states:
        begin()
        K = build(state)
        color, mask, shadow, origin = render(K, f, f'{atlas_id}.{state}', right)
        flag = None if K.flag_at is None else project(K.flag_at, f)
        out.append(pack.Frame(f'img.building.{atlas_id}.{state}', origin, color, mask, shadow, flag=flag))
    return out, f


def render(K, footprint, name, right=0):
    """Los tres pases de un modelo ya montado, con la luz y el lienzo de `town.sprite`: (color,
    máscara, sombra, origen). Hay que llamar antes a `begin`. `right`: píxeles de más para la sombra."""
    f = footprint
    W, H, OX, OY = _canvas(f, right)
    S.setup(W, H, OX, OY, samples=48)
    sun = bpy.data.objects['sun'].data
    sun.energy, sun.color = 4.6, (1.0, 0.93, 0.8)
    bpy.data.objects['fill'].data.energy = 0.5
    bpy.data.objects['eo_ground'].scale = (3, 3, 1)
    e = K.extent()
    top = max(v.z for vs, _, _ in K.data.values() for v in vs)
    print(f'MEDIDA {name}: a ras de suelo {e:.3f} de {f / 2}; lo más alto, z = {top:.2f}')
    if e > f / 2:
        print(f'AVISO: {name} se sale de su huella')
    K.flush()
    town._ground('house', f)
    color = S.render_color()
    return color, S.render_mask(color), S.render_shadow(), (OX, OY)


def begin():
    """Escena vacía y sin fuegos del modelo anterior."""
    S.reset()
    kit.SOOT.clear()
