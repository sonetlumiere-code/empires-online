"""El kit de piezas de los edificios v2: mampostería, entramado, tejados, vanos y enseres.

Todo es geometría por piezas (cada sillar, teja, tabla o manojo de paja es una pieza con su tono),
porque a 90 píxeles por tile el grano procedural casi no se lee y el despiece sí. Las piezas se
acumulan por material y al final (`Kit.flush`) salen en una malla por material.

Medidas en tiles. `m` es el módulo: el tamaño de las piezas (1 = la escala del aldeano).
"""
import math
import random

import bpy
from mathutils import Matrix, Vector

import scene as S

UP = Vector((0, 0, 1))
# Los fuegos del edificio que se está montando: (x, y, z, radio). Los lee `rich`.
SOOT = []


def _node(nt, kind, **values):
    n = nt.nodes.new(kind)
    for k, v in values.items():
        n.inputs[k].default_value = v
    return n


def _mix(nt, blend, fac, a, b):
    """Mezcla de color; `fac`, `a` y `b` son un enchufe o un valor."""
    n = nt.nodes.new('ShaderNodeMixRGB')
    n.blend_type = blend
    for i, v in enumerate((fac, a, b)):
        if hasattr(v, 'links'):
            nt.links.new(v, n.inputs[i])
        else:
            n.inputs[i].default_value = v
    return n.outputs[0]


def _ramp(nt, src, stops):
    r = nt.nodes.new('ShaderNodeValToRGB')
    e = r.color_ramp.elements
    e[0].position, e[0].color = stops[0]
    e[1].position, e[1].color = stops[-1]
    nt.links.new(src, r.inputs[0])
    return r.outputs[0]


def _g(v):
    return (v, v, v, 1)


def rich(name, dark, light, grain=9.0, grain_amt=0.28, ao=0.12, rough=0.9, flakes=None, mask=False):
    """Material con tono por pieza (atributo `tint`, de `dark` a `light`), mancha procedural y
    oclusión en los rincones. `flakes`: colores del ladrillo que asoma donde falta el enlucido."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value = rough
    p.inputs['Specular IOR Level'].default_value = 0.1
    at = nt.nodes.new('ShaderNodeAttribute')
    at.attribute_name = 'tint'
    pos = nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    col = _ramp(nt, at.outputs['Fac'], [(0, S.hex_rgb(dark) + (1,)), (1, S.hex_rgb(light) + (1,))])
    noise = _node(nt, 'ShaderNodeTexNoise', Scale=grain, Detail=4.0)
    nt.links.new(pos, noise.inputs['Vector'])
    col = _mix(nt, 'MULTIPLY', 1.0, col, _ramp(nt, noise.outputs[0], [(0.3, _g(1 - grain_amt)), (0.7, _g(1.0))]))
    if flakes:
        # (x + y, z) sirve de coordenada en cualquier muro alineado con los ejes.
        sep = nt.nodes.new('ShaderNodeSeparateXYZ')
        nt.links.new(pos, sep.inputs[0])
        add = nt.nodes.new('ShaderNodeMath')
        nt.links.new(sep.outputs[0], add.inputs[0])
        nt.links.new(sep.outputs[1], add.inputs[1])
        comb = nt.nodes.new('ShaderNodeCombineXYZ')
        nt.links.new(add.outputs[0], comb.inputs[0])
        nt.links.new(sep.outputs[2], comb.inputs[1])
        br = _node(nt, 'ShaderNodeTexBrick', Scale=1.0)
        br.inputs['Color1'].default_value = S.hex_rgb(flakes[0]) + (1,)
        br.inputs['Color2'].default_value = S.hex_rgb(flakes[1]) + (1,)
        br.inputs['Mortar'].default_value = S.hex_rgb('#8a7a5e') + (1,)
        br.inputs['Mortar Size'].default_value = 0.008
        br.inputs['Brick Width'].default_value = 0.11
        br.inputs['Row Height'].default_value = 0.05
        nt.links.new(comb.outputs[0], br.inputs['Vector'])
        hole = _node(nt, 'ShaderNodeTexNoise', Scale=3.6, Detail=3.0)
        nt.links.new(pos, hole.inputs['Vector'])
        col = _mix(nt, 'MIX', _ramp(nt, hole.outputs[0], [(0.545, _g(0)), (0.565, _g(1))]), col, br.outputs[0])
    occ = _node(nt, 'ShaderNodeAmbientOcclusion', Distance=0.42)
    col = _mix(nt, 'MULTIPLY', 1.0, col, _ramp(nt, occ.outputs['AO'], [(0.25, _g(ao * 2)), (0.92, _g(1.0))]))
    for x, y, z, r in SOOT:
        # El tizne: una mancha negra de borde roto alrededor de cada fuego.
        off = nt.nodes.new('ShaderNodeVectorMath')
        off.operation = 'DISTANCE'
        off.inputs[1].default_value = (x, y, z)
        nt.links.new(pos, off.inputs[0])
        jag = nt.nodes.new('ShaderNodeMath')
        jag.operation = 'MULTIPLY_ADD'
        nt.links.new(noise.outputs[0], jag.inputs[0])
        jag.inputs[1].default_value = r * 0.9
        nt.links.new(off.outputs['Value'], jag.inputs[2])
        col = _mix(nt, 'MULTIPLY', 1.0, col, _ramp(nt, jag.outputs[0], [(r * 0.8, _g(0.04)), (r * 1.65, _g(1.0))]))
    nt.links.new(col, p.inputs['Base Color'])
    if mask:
        m['eo_mask'] = True
    return m


def ground_material(name, dark, light, half, soft):
    """La mancha del suelo: opaca en el centro y fundida con la hierba por un borde irregular."""
    m = rich(name, dark, light, grain=7.0, grain_amt=0.35, ao=0.2)
    m.surface_render_method = 'BLENDED'
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    pos = nt.nodes.new('ShaderNodeNewGeometry').outputs['Position']
    sep = nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(pos, sep.inputs[0])

    def op(kind, a, b=None):
        n = nt.nodes.new('ShaderNodeMath')
        n.operation = kind
        for i, v in enumerate((a, b)):
            if v is None:
                continue
            if hasattr(v, 'links'):
                nt.links.new(v, n.inputs[i])
            else:
                n.inputs[i].default_value = v
        return n.outputs[0]
    # Distancia de esquina redonda, (x⁴ + y⁴)^¼, más ruido.
    x4 = op('POWER', op('ABSOLUTE', sep.outputs[0]), 4.0)
    y4 = op('POWER', op('ABSOLUTE', sep.outputs[1]), 4.0)
    d = op('POWER', op('ADD', x4, y4), 0.25)
    n1 = _node(nt, 'ShaderNodeTexNoise', Scale=5.0, Detail=5.0)
    nt.links.new(pos, n1.inputs['Vector'])
    d = op('ADD', d, op('MULTIPLY', op('SUBTRACT', n1.outputs[0], 0.5), soft * 1.8))
    full = half * 1.4
    a = _ramp(nt, op('DIVIDE', d, full), [((half - soft) / full, _g(1)), (half / full, _g(0))])
    nt.links.new(a, p.inputs['Alpha'])
    return m


def materials(tile):
    """Los materiales del kit; `tile`, los tonos de la teja (`patina.TILES`)."""
    return {
        'stone': rich('stone', '#857a66', '#cdbf9f', ao=0.1),
        'mortar': rich('mortar', '#6f6553', '#6f6553'),
        'pale': rich('pale', '#c9bc9c', '#efe5cb', grain_amt=0.18),
        'plaster': rich('plaster', '#e6d5ab', '#e6d5ab', grain=4.0, grain_amt=0.2, flakes=('#a8673f', '#c08050')),
        'timber': rich('timber', '#4c3320', '#6d4b2e', grain=20),
        'plank': rich('plank', '#74502f', '#b58750', grain=20),
        'tile': rich('tile', *tile['tile'], grain_amt=0.2, ao=0.14, rough=0.75),
        'tileD': rich('tileD', *tile['tileD']),
        'thatch': rich('thatch', '#7f6432', '#cfae66', grain=25, grain_amt=0.2),
        'thatchD': rich('thatchD', '#6b5022', '#7d5f2a'),
        'dark': rich('dark', '#1d140d', '#2a1d13'),
        'char': rich('char', '#17120f', '#352a22', grain=20),
        'ash': rich('ash', '#3b352e', '#544b40'),
        'moss': rich('moss', '#7a5a36', '#96774a'),
        'shingle': rich('shingle', '#5b4c3a', '#a8916c', grain=22, grain_amt=0.22, ao=0.14),
        'shingleD': rich('shingleD', '#3f3428', '#4c3f31'),
        'soil': rich('soil', '#54402a', '#6a5236'),
        'iron': rich('iron', '#4a4a4c', '#77777a', rough=0.5),
        'clay': rich('clay', '#a35531', '#cf7f4c'),
        'sack': rich('sack', '#a98c5c', '#d8c08c'),
        'cream': rich('cream', '#efe4c6', '#efe4c6', grain_amt=0.1),
        'cloth': rich('cloth', '#d2d2d2', '#d2d2d2', grain_amt=0.1, ao=0.22, mask=True),
        'red': rich('red', '#a83222', '#d4553a'),
        'green': rich('green', '#58752f', '#8fae48'),
        'yellow': rich('yellow', '#cf9a2a', '#ecc353'),
        'water': rich('water', '#33596a', '#33596a', rough=0.2),
        'gold': rich('gold', '#c99a35', '#e3bb55', rough=0.4),
    }


CUBE_V = [(x, y, z) for x in (-.5, .5) for y in (-.5, .5) for z in (-.5, .5)]
CUBE_F = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]


def frame(o, x, y, z):
    """La matriz de un sistema local con origen `o` y ejes x, y, z."""
    m = Matrix.Identity(4)
    for i, v in enumerate((x, y, z, o)):
        for r in range(3):
            m[r][i] = v[r]
    return m


class Kit:
    def __init__(self, seed, m=1.0):
        self.rnd = random.Random(seed)
        self.m = m
        self.data = {}
        self.warp = None  # deformación opcional de lo que se añade (tejados vencidos)
        self.pre = None   # matriz de lo que se añade (enseres volcados)
        self.tone = 0.5   # tono medio de las tejas
        self.wear = 0.0   # desgaste: tejas que faltan o se han corrido
        self.roof = 'suave'    # el tono de la teja (`patina.TILES`)
        self.weather = 1.0     # cuánto ha envejecido la piedra (`patina.weather`)
        self.moss = None       # el verdín, si no es el de siempre (`patina.MOSS`)
        self.joints = random.Random(9)  # las juntas irregulares: aparte, para no mover el azar del modelo
        self.edge = None       # hasta dónde pueden rodar los escombros, desde el centro

    # ── Primitivas ──

    def add(self, mat, verts, faces, M=None, tint=None):
        vs, fs, ts = self.data.setdefault(mat, ([], [], []))
        base = len(vs)
        for v in verts:
            v = Vector(v)
            if M is not None:
                v = M @ v
            if self.pre is not None:
                v = self.pre @ v
            if self.warp:
                v = self.warp(v)
            vs.append(v)
        t = self.rnd.random() if tint is None else tint
        for f in faces:
            fs.append([base + i for i in f])
            ts.append(t)

    def box(self, mat, size, loc=(0, 0, 0), rot=0.0, M=None, tint=None, axis='Z'):
        L = Matrix.Translation(loc) @ Matrix.Rotation(rot, 4, axis) @ Matrix.Diagonal((*size, 1))
        self.add(mat, CUBE_V, CUBE_F, M @ L if M is not None else L, tint)

    def lathe(self, mat, profile, loc=(0, 0, 0), segs=10, M=None, tint=None):
        """Un cuerpo de revolución: `profile` es una lista de (radio, z)."""
        vs, fs = [], []
        for r, z in profile:
            vs += [(math.cos(2 * math.pi * k / segs) * r, math.sin(2 * math.pi * k / segs) * r, z) for k in range(segs)]
        for i in range(len(profile) - 1):
            for k in range(segs):
                j = (k + 1) % segs
                fs.append((i * segs + k, i * segs + j, (i + 1) * segs + j, (i + 1) * segs + k))
        fs.append(tuple(range(segs))[::-1])
        fs.append(tuple(range((len(profile) - 1) * segs, len(profile) * segs)))
        L = Matrix.Translation(loc)
        self.add(mat, vs, fs, M @ L if M is not None else L, tint)

    def bar(self, mat, a, b, r, segs=6, r2=None, tint=None):
        a, b = Vector(a), Vector(b)
        d = b - a
        M = Matrix.Translation(a) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        self.lathe(mat, [(r, 0), (r if r2 is None else r2, d.length)], segs=segs, M=M, tint=tint)

    def beam(self, mat, a, b, w, tint=None):
        a, b = Vector(a), Vector(b)
        d = b - a
        M = Matrix.Translation((a + b) / 2) @ d.to_track_quat('Z', 'Y').to_matrix().to_4x4()
        self.box(mat, (w, w, d.length), M=M, tint=tint)

    def blob(self, mat, r, loc, squash=1.0, tint=None):
        self.lathe(mat, [(r * math.sin(a), -r * math.cos(a) * squash) for a in (0.25, 0.8, 1.4, 2.0, 2.6, 2.95)], loc, 8, tint=tint)

    def extent(self):
        """Lo que ocupa a ras de suelo: el mayor |x| o |y| por debajo de z = 0,15."""
        return max(max(abs(v.x), abs(v.y)) for vs, _, _ in self.data.values() for v in vs if v.z < 0.15)

    def tipped(self, x, y, heading, fn, lift=0.09):
        """Lo que añade `fn`, volcado: tumbado en el suelo en (x, y), apuntando a `heading`."""
        self.pre = Matrix.Translation((x, y, lift * self.m)) @ Matrix.Rotation(heading, 4, 'Z') @ Matrix.Rotation(math.pi / 2, 4, 'Y')
        fn()
        self.pre = None

    def swap(self):
        """El modelo, vuelto a la otra calle: cambia sus dos ejes. Se ilumina después, así que la luz no se gira."""
        self.data = {n: ([Vector((v.y, v.x, v.z)) for v in vs], [f[::-1] for f in fs], ts) for n, (vs, fs, ts) in self.data.items()}
        SOOT[:] = [(y, x, z, r) for x, y, z, r in SOOT]

    def material(self, name, mats):
        return mats[name]

    def flush(self):
        from models import patina
        mats = materials(patina.TILES[self.roof])
        made = []
        for name, (vs, fs, ts) in self.data.items():
            me = bpy.data.meshes.new(name)
            me.from_pydata([tuple(v) for v in vs], [], fs)
            at = me.attributes.new('tint', 'FLOAT', 'FACE')
            at.data.foreach_set('value', ts)
            m = self.material(name, mats)
            if self.weather and name in patina.WEATHERED:
                patina.weather(m, name, self.weather, self.moss or patina.MOSS)
            me.materials.append(m)
            o = bpy.data.objects.new('kit_' + name, me)
            bpy.context.scene.collection.objects.link(o)
            made.append(o)
        if self.weather:
            patina.damp(made)

    # ── Muros ──

    def face(self, o, n):
        """Un paramento: `o`, el centro de su pie; `n`, hacia dónde mira. En su sistema local,
        x va hacia la izquierda de la pantalla, y hacia fuera y z hacia arriba."""
        n = Vector(n)
        return frame(Vector(o), n.cross(UP), n, UP)

    def masonry(self, F, w, z0, z1, holes=(), mat='stone', top=None, size=1.0, gap=0.012):
        """Sillares irregulares, a hiladas trabadas. `holes`: (u0, u1, z0, z1); `top(u)`: el límite de arriba."""
        rnd, m = self.rnd, self.m * size
        n = max(1, round((z1 - z0) / (0.115 * m)))
        h = (z1 - z0) / n
        for i in range(n):
            z = z0 + (i + 0.5) * h
            u = -w / 2
            first = True
            while u < w / 2 - 1e-4:
                ln = rnd.uniform(0.13, 0.26) * m * (0.6 if first and i % 2 else 1)
                first = False
                if w / 2 - (u + ln) < 0.08 * m:
                    ln = w / 2 - u
                c = u + ln / 2
                u += ln
                if top is not None and z + h * 0.4 > top(c):
                    continue
                if any(c + ln * 0.35 > a and c - ln * 0.35 < b and z + h * 0.3 > p and z - h * 0.3 < q for a, b, p, q in holes):
                    continue
                d = rnd.uniform(0.022, 0.04) * m
                # Juntas irregulares: cada sillar algo más chico, corrido y vencido.
                j, q = self.joints, 0.009 * m
                size = (ln - gap * m - j.uniform(0, q), d * j.uniform(0.75, 1.12), h - gap * m - j.uniform(0, q))
                at = (c + j.uniform(-q, q) * 0.4, d / 2, z + j.uniform(-q, q) * 0.4)
                self.box(mat, size, at, j.gauss(0, 0.02), M=F, axis='Y')

    def block(self, x0, x1, y0, y1, z0, z1, mat='mortar'):
        self.box(mat, (x1 - x0, y1 - y0, z1 - z0), ((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))

    def quoins(self, x, y, z0, z1, mat='pale'):
        """La cadena de sillares de una esquina exterior, alternando largo y corto."""
        m = self.m
        n = max(2, round((z1 - z0) / (0.14 * m)))
        h = (z1 - z0) / n
        for i in range(n):
            a, b = (0.2 * m, 0.12 * m) if i % 2 else (0.12 * m, 0.2 * m)
            self.box(mat, (a, b, h - 0.012), (x + a / 2 - 0.045 * m, y + b / 2 - 0.045 * m, z0 + (i + 0.5) * h))

    def timbering(self, F, w, z0, z1, posts, holes=(), rise=0.0, brace=True):
        """Entramado de madera sobre el enlucido; con `rise`, sigue el piñón de un hastial."""
        t = 0.055 * self.m
        d = 0.035 * self.m

        def on(u, z, sw, sh, ang=0.0):
            self.box('timber', (sw, d, sh), (u, d / 2, z), ang, M=F, axis='Y')
        on(0, z0 + t / 2, w, t * 1.2)
        on(0, z1 - t / 2, w, t * 1.2)
        for i in range(posts):
            u = -w / 2 + t / 2 + (w - t) * i / (posts - 1)
            if any(a < u < b for a, b, _, _ in holes):
                continue
            on(u, (z0 + z1) / 2, t, z1 - z0)
        if brace:
            step = (w - t) / (posts - 1)
            for side in (-1, 1):
                a = Vector((side * (w / 2 - t), z0 + t))
                b = Vector((side * (w / 2 - step + t), z1 - t))
                c, e = (a + b) / 2, b - a
                on(c.x, c.y, t * 0.8, e.length, math.atan2(e.x, e.y))
        if rise:
            on(0, z1 + rise * 0.42, t, rise * 0.84)
            for side in (-1, 1):
                a, b = Vector((side * w / 2, z1)), Vector((0, z1 + rise))
                c, e = (a + b) / 2, b - a
                on(c.x, c.y - t * 0.6, t * 1.2, e.length, math.atan2(e.x, e.y))
                on(side * w * 0.24, z1 + rise * 0.24, t * 0.8, rise * 0.48)

    def gable(self, F, w, z, rise, thick=0.05, mat='plaster'):
        z -= 0.045 * self.m  # por debajo de las tejas
        self.add(mat, [(-w / 2, 0, z), (w / 2, 0, z), (0, 0, z + rise), (-w / 2, -thick, z), (w / 2, -thick, z), (0, -thick, z + rise)],
                 [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], F)

    # ── Vanos ──

    def door(self, F, u, w, h, z=0.0, arch=False, steps=1):
        """Una puerta de tablas con herrajes, su marco (o su arco de dovelas) y sus escalones."""
        m = self.m
        n = 4
        self.box('dark', (w + 0.02, 0.05 * m, h), (u, 0.0, z + h / 2), M=F)
        for i in range(n):
            pw = w / n
            self.box('plank', (pw - 0.012 * m, 0.02 * m, h * 0.96), (u - w / 2 + (i + 0.5) * pw, 0.03 * m, z + h * 0.48), M=F)
        for k in (0.24, 0.72):
            self.box('iron', (w * 0.92, 0.014 * m, 0.03 * m), (u, 0.046 * m, z + h * k), M=F, tint=0.2)
        j = 0.065 * m
        if arch:
            r = w / 2 + j / 2
            k = 9
            D = F @ frame(Vector((u, 0, z + h)), Vector((1, 0, 0)), Vector((0, 0, -1)), Vector((0, 1, 0)))
            self.lathe('plank', [(w / 2, 0), (w / 2, 0.04 * m)], segs=16, M=D, tint=0.15)
            for i in range(k):
                a = math.pi * (i + 0.5) / k
                self.box('pale', (r * math.pi / k * 0.92, 0.07 * m, j * 1.5), (u + math.cos(a) * r, 0.035 * m, z + h + math.sin(a) * r),
                         math.pi / 2 - a, M=F, axis='Y')
            for s in (-1, 1):
                self.masonry(F @ Matrix.Translation((u + s * (w / 2 + j / 2), 0.03 * m, 0)), j * 1.2, z, z + h, mat='pale')
        else:
            for s in (-1, 1):
                self.box('timber', (j, 0.07 * m, h + j), (u + s * (w / 2 + j / 2), 0.03 * m, z + (h + j) / 2), M=F)
            self.box('timber', (w + 3.4 * j, 0.08 * m, j * 1.2), (u, 0.035 * m, z + h + j * 0.6), M=F)
        for i in range(steps):
            # El escalón de más arriba (i = 0) es el menos profundo.
            dp, top = 0.12 * m * (i + 1) + 0.03 * m, max(z, 0.045 * m) * (steps - i) / steps
            self.box('pale', (w + (0.16 + 0.08 * i) * m, dp, top), (u, dp / 2, top / 2), M=F)

    def window(self, F, u, z, w, h, shutters=True):
        m = self.m
        t = 0.035 * m
        self.box('dark', (w, 0.03 * m, h), (u, 0.012 * m, z), M=F)
        self.box('timber', (t * 0.7, 0.04 * m, h), (u, 0.022 * m, z), M=F)
        self.box('timber', (w + 3 * t, 0.06 * m, t * 1.2), (u, 0.03 * m, z + h / 2 + t / 2), M=F)
        self.box('pale', (w + 4 * t, 0.09 * m, t * 1.2), (u, 0.045 * m, z - h / 2 - t / 2), M=F)
        for s in (-1, 1):
            self.box('timber', (t, 0.05 * m, h), (u + s * (w / 2 + t / 2), 0.025 * m, z), M=F)
            if shutters:
                sw = w * 0.52
                self.box('plank', (sw, 0.02 * m, h * 1.02), (u + s * (w / 2 + t + sw / 2), 0.055 * m, z), M=F)

    def awning(self, F, u, z, w, out, drop, striped=False, poles=True, valance=0.09, torn=False):
        """Un toldo que sale del paramento; la tela es la zona del color del jugador. `torn`: hecho jirones."""
        m = self.m
        n = max(4, round(w / (0.13 * m)))
        n += 1 - n % 2
        sw = w / n
        for i in range(n):
            a, b = u - w / 2 + i * sw, u - w / 2 + (i + 1) * sw
            mat = 'cream' if striped and i % 2 else 'cloth'
            mid = -0.04 * m
            pts = [(a, 0, z), (b, 0, z), (b, out * 0.55, z - drop * 0.55 + mid), (a, out * 0.55, z - drop * 0.55 + mid),
                   (b, out, z - drop), (a, out, z - drop), (b, out + 0.004, z - drop - valance * m * 0.6),
                   ((a + b) / 2, out + 0.004, z - drop - valance * m), (a, out + 0.004, z - drop - valance * m * 0.6)]
            if torn:
                # Cada tira acaba donde se rasgó, y cuelga.
                q = (0.95, 0.3, 0.62, 0.0, 0.45, 0.85, 0.2)[(i * 3 + 1) % 7]
                if q:
                    y, zz, h = out * q, z - drop * q - 0.06 * m, 0.16 * m
                    self.add(mat, [(a, 0, z), (b, 0, z), (b, y, zz), (a, y, zz), (b - sw * 0.25, y + 0.01, zz - h), (a, y + 0.01, zz - h * 0.45)],
                             [(0, 1, 2, 3), (3, 2, 4, 5)], F, tint=0.5)
                continue
            self.add(mat, pts, [(0, 1, 2, 3), (3, 2, 4, 5), (5, 4, 6, 7, 8)], F, tint=0.5)
        if poles:
            for s in (-1, 1):
                a = F @ Vector((u + s * (w / 2 - 0.02 * m), out - 0.01, z - drop))
                self.bar('timber', (a.x, a.y, 0), a, 0.018 * m)

    def banner(self, F, u, z, w, h, off=0.05):
        """Una enseña colgada de una vara, en cola de golondrina."""
        m = self.m
        y = off * m
        self.box('gold', (w * 1.25, 0.025 * m, 0.025 * m), (u, y, z), M=F)
        self.add('cloth', [(u - w / 2, y, z), (u + w / 2, y, z), (u + w / 2, y + 0.015, z - h), (u, y + 0.015, z - h * 0.78), (u - w / 2, y + 0.015, z - h)],
                 [(0, 1, 2, 3, 4)], F)
        self.box('gold', (w * 0.36, 0.012 * m, w * 0.36), (u, y + 0.012, z - h * 0.38), math.pi / 4, M=F, axis='Y')

    def flag(self, p, h, w, fh):
        """Un mástil con bandera ondeando hacia la derecha de la pantalla."""
        p = Vector(p)
        m = self.m
        self.bar('timber', p, p + Vector((0, 0, h)), 0.02 * m)
        self.blob('gold', 0.035 * m, p + Vector((0, 0, h + 0.02 * m)))
        d = Vector((1, -1, 0)).normalized()
        s = Vector((1, 1, 0)).normalized()
        k = 6
        top, bot = [], []
        for i in range(k + 1):
            t = i / k
            q = p + d * (w * t) + s * (math.sin(t * 5.5) * 0.05 * m) + Vector((0, 0, h - 0.04 * m - 0.05 * m * math.sin(t * 4)))
            top.append(q)
            bot.append(q - Vector((0, 0, fh * (1 - 0.3 * t))))
        for i in range(k):
            self.add('cloth', [top[i], top[i + 1], bot[i + 1], bot[i]], [(0, 1, 2, 3)])

    # ── Tejados ──

    def slope(self, p, u, v, wb, wt, style='tile', holes=()):
        """Un faldón: `p`, el centro del alero; `u`, a lo largo del alero; `v`, hasta la cumbrera
        (con su largo); `wb` y `wt`, el ancho abajo y arriba. `holes`: (x, y, rx, ry), en partes
        del faldón (x de -1 a 1, y de 0 a 1), donde no queda cubierta y asoman los listones."""
        rnd, m = self.rnd, self.m
        p, u, v = Vector(p), Vector(u).normalized(), Vector(v)
        L = v.length
        d = v.normalized()
        n = u.cross(d).normalized()
        if n.z < 0:
            u, n = -u, -n
        F = frame(p, u, d, n)
        a, b = wb / 2, wt / 2
        th = 0.05 * m
        # El tablero, por tramos para que siga la deformación.
        seg = 6
        for i in range(seg):
            q0, q1 = -1 + 2 * i / seg, -1 + 2 * (i + 1) / seg
            pts = [(q0 * a, 0, 0), (q1 * a, 0, 0), (q1 * b, L, 0), (q0 * b, L, 0)]
            self.add({'tile': 'tileD', 'thatch': 'thatchD', 'shingle': 'shingleD'}[style], pts + [(x, y, -th) for x, y, _ in pts],
                     [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], F)
        for hx, hy, rx, ry in holes:
            k = 14
            ring = [(1 + rnd.uniform(-0.16, 0.16), 2 * math.pi * i / k) for i in range(k)]
            self.add('dark', [((hx + rx * q * math.cos(g)) * a, (hy + ry * q * math.sin(g)) * L, 0.012 * m) for q, g in ring], [tuple(range(k))], F, tint=0)
            for i in range(max(2, round(2 * rx * a / (0.16 * m)))):
                x = (hx - rx * 0.8) * a + i * 0.16 * m
                if x < (hx + rx * 0.85) * a:
                    self.box('timber', (0.03 * m, 2 * ry * L * 0.92, 0.03 * m), (x, hy * L, 0.022 * m), M=F, tint=1)

        def gone(x, y):
            if any(((x / a - hx) / rx) ** 2 + ((y / L - hy) / ry) ** 2 < rnd.uniform(0.75, 1.1) for hx, hy, rx, ry in holes):
                return True
            return rnd.random() < 0.012 + self.wear * 0.1
        if style == 'shingle':
            # Tablillas de madera, a hiladas.
            rows = max(3, round(L / (0.13 * m)))
            rl = L / rows
            for r in range(rows):
                w = a + (b - a) * (r + 0.5) / rows
                x, row = -w, self.tone + rnd.uniform(-0.14, 0.14)
                while x < w:
                    sw = rnd.uniform(0.05, 0.1) * m
                    y = r * rl - rnd.uniform(0.0, 0.03) * m
                    if not gone(x + sw / 2, y + rl / 2):
                        tilt = Matrix.Translation((x + sw / 2, y, 0.03 * m)) @ Matrix.Rotation(-0.11, 4, 'X') @ Matrix.Rotation(rnd.gauss(0, 0.02 + 0.09 * self.wear), 4, 'Z')
                        self.box('shingle', (sw - 0.008 * m, rl * 1.3, 0.022 * m), (0, rl * 0.65, 0), M=F @ tilt, tint=min(1, max(0, rnd.gauss(row, 0.2))))
                    x += sw
        elif style == 'tile':
            rows = max(3, round(L / (0.17 * m)))
            rl = L / rows
            cols = max(2, round(wb / (0.105 * m)))
            tw = wb / cols
            for r in range(rows):
                y0 = r * rl
                w = a + (b - a) * (r + 0.5) / rows
                row = self.tone + rnd.uniform(-0.16, 0.16)
                for c in range(cols):
                    x = -a + (c + 0.5) * tw
                    if abs(x) > w + 0.01 or gone(x, y0 + rl / 2):
                        continue
                    x += rnd.uniform(-1, 1) * (0.006 + 0.02 * self.wear) * m
                    lift = rnd.uniform(0.0, 0.01) * m
                    y = y0 - 0.03 * m + rnd.uniform(-1, 1) * 0.01 * m
                    vs = []
                    for yy, rr, zz in ((y, tw * 0.43, 0.028 * m + lift), (y + rl * 1.15, tw * 0.36, 0.004 * m)):
                        vs += [(x + math.cos(g) * rr, yy, zz + math.sin(g) * rr * 0.85) for g in (math.pi * k / 5 for k in range(6))]
                    fs = [(k, k + 1, k + 7, k + 6) for k in range(5)] + [(5, 4, 3, 2, 1, 0)]
                    self.add('moss' if rnd.random() < 0.025 and r < rows / 2 else 'tile', vs, fs, F, tint=min(1, max(0, rnd.gauss(row, 0.2))))
        else:
            rows = max(4, round(L / (0.15 * m)))
            rl = L / rows
            for r in range(rows):
                w = a + (b - a) * (r + 0.4) / rows
                x = -w  # la paja no lleva huecos todavía
                while x < w:
                    sw = rnd.uniform(0.016, 0.034) * m
                    y = r * rl - rnd.uniform(0.0, 0.09) * m
                    ln = rl * 1.5
                    tilt = Matrix.Translation((x + sw / 2, y, 0.05 * m + rnd.uniform(0, 0.014) * m)) @ Matrix.Rotation(-0.14, 4, 'X') @ Matrix.Rotation(rnd.uniform(-0.12, 0.12), 4, 'Z')
                    self.box('thatch', (sw * 1.1, ln, 0.04 * m * rnd.uniform(0.8, 1.3)), (0, ln / 2, 0), M=F @ tilt)
                    x += sw

    def ridge(self, a, b, style='tile'):
        a, b = Vector(a), Vector(b)
        m, rnd = self.m, self.rnd
        L = (b - a).length
        d = (b - a).normalized()
        if style == 'shingle':
            self.beam('shingle', a, b, 0.075 * m, tint=0.75)
        elif style == 'tile':
            n = max(2, round(L / (0.17 * m)))
            for i in range(n):
                p = a + d * (L * i / n)
                if rnd.random() < self.wear * 0.3:
                    continue
                self.bar('tile', p, p + d * (L / n * 1.12), 0.06 * m, 8, 0.052 * m)
        else:
            n = max(3, round(L / (0.09 * m)))
            low = UP * 0.02 * m
            for i in range(n):
                p = a + d * (L * i / n)
                self.bar('thatch', p - low, p + d * (L / n * 1.1) - low, 0.085 * m * rnd.uniform(0.9, 1.1), 8)
            for t in (0.12, 0.37, 0.62, 0.87):
                p = a + d * (L * t)
                self.bar('timber', p, p + d * 0.03 * m, 0.1 * m, 8)

    def gable_roof(self, c, span, length, z, rise, axis='Y', eave=0.12, over=0.12, style='tile', sag=0.03, barge=True, holes=()):
        """A dos aguas sobre un cuerpo de `span` × `length` centrado en `c`; la cumbrera, en `axis`."""
        m = self.m
        c = Vector((c[0], c[1], 0))
        along = Vector((0, 1, 0)) if axis == 'Y' else Vector((1, 0, 0))
        across = Vector((1, 0, 0)) if axis == 'Y' else Vector((0, 1, 0))
        half, W = span / 2, length + 2 * over * m
        k = rise / half
        e = eave * m
        top = c + UP * (z + rise)
        if sag:
            def warp(v):
                t = (v - c).dot(along) / (W / 2)
                high = min(1.0, max(0.0, (v.z - z) / rise))
                return v - UP * (sag * m * high * max(0.0, 1 - t * t))
            self.warp = warp
        for s in (-1, 1):
            foot = c + across * (s * (half + e)) + UP * (z - k * e)
            self.slope(foot, along, top - foot, W, W, style, holes if s < 0 else ())
            if barge:
                for q in (-1, 1):
                    o = along * (q * W / 2) - UP * 0.02 * m
                    self.beam('timber', foot + o, top + o, 0.05 * m)
        lift = UP * 0.02 * m
        self.ridge(top - along * (W / 2) + lift, top + along * (W / 2) + lift, style)
        self.warp = None

    def half_roof(self, c, span, length, z, rise, axis, cut, rafters, **kw):
        """Un tejado a dos aguas al que le falta su extremo de delante, `cut` tiles: la armadura quemada queda al aire.
        `rafters`: por cada par, (a cuánto del corte, cuánto queda del lado de la luz, cuánto del otro)."""
        k = 0 if axis == 'X' else 1
        front = c[k] - length / 2
        edge = front + cut
        mid = list(c)
        mid[k] = (edge + front + length) / 2
        self.gable_roof(mid, span, length - cut, z, rise, axis, over=0.07, sag=0.09, **kw)

        def at(a, q, h):
            return Vector((a, c[1] + q, h)) if axis == 'X' else Vector((c[0] + q, a, h))
        # El tímpano del corte, negro: es el hueco de la casa.
        self.gable(self.face(at(edge + 0.04, 0, 0), (-1, 0, 0) if axis == 'X' else (0, -1, 0)), span, z, rise * 0.96, mat='dark')
        for d, near, far in rafters:
            for s, q in ((-1, near), (1, far)):
                if q:
                    foot = at(edge - d, s * (span / 2 + 0.05), z - 0.07)
                    self.beam('char', foot, foot.lerp(at(edge - d, 0, z + rise), q), 0.048, tint=self.rnd.uniform(0.2, 1))
        self.beam('char', at(edge + 0.1, 0, z + rise - 0.03), at(edge - cut * 0.55, 0.02, z + rise - 0.12), 0.055)

    def hip_roof(self, c, sx, sy, z, rise, eave=0.12, style='tile', left=(), right=()):
        """A cuatro aguas (pirámide si es cuadrada); `left` y `right`, los huecos de los dos faldones que se ven."""
        m = self.m
        e = eave * m
        hx, hy = sx / 2 + e, sy / 2 + e
        z0 = z - e * rise / (min(sx, sy) / 2)
        r = min(hx, hy)
        c = Vector((c[0], c[1], 0))
        tx, ty = hx - r, hy - r
        zt = z + rise
        for s in (-1, 1):
            f, t = c + Vector((s * hx, 0, z0)), c + Vector((s * tx, 0, zt))
            self.slope(f, (0, 1, 0), t - f, 2 * hy, 2 * ty, style, left if s < 0 else ())
            f, t = c + Vector((0, s * hy, z0)), c + Vector((0, s * ty, zt))
            self.slope(f, (1, 0, 0), t - f, 2 * hx, 2 * tx, style, right if s < 0 else ())
            for q in (-1, 1):
                self.ridge(c + Vector((s * hx, q * hy, z0 + 0.02 * m)), c + Vector((s * tx, q * ty, zt + 0.02 * m)), style)
        if tx > 0.01 or ty > 0.01:
            self.ridge(c + Vector((-tx, -ty, zt + 0.02 * m)), c + Vector((tx, ty, zt + 0.02 * m)), style)

    def chimney(self, x, y, z0, z1, w=0.24):
        m = self.m
        w *= m
        self.block(x - w / 2, x + w / 2, y - w / 2, y + w / 2, z0, z1)
        self.masonry(self.face((x - w / 2, y, 0), (-1, 0, 0)), w, z0, z1, size=0.8)
        self.masonry(self.face((x, y - w / 2, 0), (0, -1, 0)), w, z0, z1, size=0.8)
        self.box('pale', (w + 0.1 * m, w + 0.1 * m, 0.05 * m), (x, y, z1 + 0.02 * m))
        self.lathe('clay', [(0.06 * m, 0), (0.05 * m, 0.13 * m)], (x, y, z1 + 0.04 * m))
        self.lathe('dark', [(0.035 * m, 0), (0.035 * m, 0.004)], (x, y, z1 + 0.172 * m))

    # ── Suelo ──

    def paving(self, x0, x1, y0, y1, z=0.0, skip=0.0, size=1.0, mat='stone'):
        """Losas irregulares; `skip`: cuántas faltan hacia los bordes."""
        rnd, s = self.rnd, 0.17 * self.m * size
        ny = max(1, round((y1 - y0) / s))
        sy = (y1 - y0) / ny
        for j in range(ny):
            x = x0
            while x < x1 - 0.02:
                ln = min(rnd.uniform(0.7, 1.5) * s, x1 - x)
                cx, cy = x + ln / 2, y0 + (j + 0.5) * sy
                edge = max(abs(2 * (cx - x0) / (x1 - x0) - 1), abs(2 * (cy - y0) / (y1 - y0) - 1))
                x += ln
                if rnd.random() < skip * max(0.0, edge - 0.35) * 2.2:
                    continue
                self.box(mat, (ln - 0.018 * self.m, sy - 0.018 * self.m, 0.03), (cx, cy, z + 0.002 + rnd.uniform(0, 0.006)), rnd.uniform(-0.04, 0.04))

    # ── Enseres ──

    def barrel(self, x, y, s=1.0, z=0.0):
        s *= self.m
        self.lathe('plank', [(0.075 * s, 0), (0.098 * s, 0.1 * s), (0.098 * s, 0.15 * s), (0.075 * s, 0.25 * s)], (x, y, z), 12)
        for h, r in ((0.045, 0.09), (0.195, 0.092)):
            self.lathe('iron', [(r * s, 0), (r * s, 0.022 * s)], (x, y, z + h * s), 12, tint=0.2)
        self.lathe('timber', [(0.06 * s, 0), (0.06 * s, 0.004)], (x, y, z + 0.251 * s), 12)

    def crate(self, x, y, s=0.2, rot=0.0, z=0.0, load=None):
        s *= self.m
        M = Matrix.Translation((x, y, z)) @ Matrix.Rotation(rot, 4, 'Z')
        self.box('dark', (s * 0.9, s * 0.9, s * 0.7), (0, 0, s * 0.36), M=M)
        for k in range(3):
            h = s * (0.13 + 0.27 * k)
            for q in (-1, 1):
                self.box('plank', (s, s * 0.08, s * 0.22), (0, q * s * 0.47, h), M=M)
                self.box('plank', (s * 0.08, s, s * 0.22), (q * s * 0.47, 0, h), M=M)
        if load:
            self.heap(M @ Vector((0, 0, s * 0.72)), s * 0.4, load)
        else:
            for k in range(3):
                self.box('plank', (s, s * 0.3, s * 0.08), (0, (k - 1) * s * 0.33, s * 0.8), M=M)

    def heap(self, p, r, mat):
        """Un montón de fruta u hortaliza."""
        p, q = Vector(p), 0.034 * self.m
        for k in range(12):
            a, d = k * 2.4, r * math.sqrt(k / 12)
            self.blob(mat, q, p + Vector((math.cos(a) * d, math.sin(a) * d, q * 0.6 + (r - d) * 0.45)))

    def sack(self, x, y, s=1.0, z=0.0):
        s *= self.m
        self.lathe('sack', [(0.06 * s, 0), (0.092 * s, 0.05 * s), (0.08 * s, 0.13 * s), (0.032 * s, 0.17 * s), (0.05 * s, 0.205 * s)], (x, y, z), 9)

    def amphora(self, x, y, s=1.0, z=0.0):
        s *= self.m
        self.lathe('clay', [(0.022 * s, 0), (0.075 * s, 0.1 * s), (0.078 * s, 0.16 * s), (0.03 * s, 0.235 * s), (0.028 * s, 0.28 * s), (0.042 * s, 0.3 * s)],
                   (x, y, z), 10)

    def woodpile(self, F, u, w, rows=4, depth=0.26):
        """Leña apilada contra un paramento, con los cortes hacia fuera."""
        m = self.m
        r = 0.042 * m
        n = int(w / (2 * r))
        for j in range(rows):
            for i in range(n - j % 2):
                x = u - w / 2 + r * (1 + 2 * i + j % 2)
                q = r * self.rnd.uniform(0.85, 1.05)
                a = F @ Vector((x, 0.02, r + j * r * 1.75))
                b = F @ Vector((x, (depth + self.rnd.uniform(-0.03, 0.02)) * m, r + j * r * 1.75))
                self.bar('timber', a, b, q, 7)
                self.bar('sack', b, b + (b - a).normalized() * 0.004, q * 0.82, 7)

    def wheel(self, c, r, n):
        """Una rueda de radios de centro `c` y eje `n`."""
        c, n = Vector(c), Vector(n).normalized()
        u = n.cross(UP).normalized()
        k = 12
        pts = [c + (u * math.cos(2 * math.pi * i / k) + UP * math.sin(2 * math.pi * i / k)) * r for i in range(k)]
        for i in range(k):
            self.beam('timber', pts[i], pts[(i + 1) % k], 0.034 * self.m)
        for i in range(0, k, 2):
            self.beam('plank', c, pts[i], 0.022 * self.m)
        self.bar('timber', c - n * 0.04 * self.m, c + n * 0.04 * self.m, 0.035 * self.m)

    def cart(self, x, y, rot=0.0, load='hay'):
        m = self.m
        M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(rot, 4, 'Z')
        r = 0.16 * m
        for s in (-1, 1):
            self.wheel(M @ Vector((0, s * 0.2 * m, r)), r, M.to_3x3() @ Vector((0, 1, 0)))
            self.beam('timber', M @ Vector((-0.25 * m, s * 0.13 * m, r + 0.03 * m)), M @ Vector((-0.68 * m, s * 0.1 * m, 0.05 * m)), 0.028 * m)
            for k in range(2):
                self.box('plank', (0.56 * m, 0.02 * m, 0.06 * m), (0, s * 0.155 * m, r + (0.08 + 0.075 * k) * m), M=M)
        for k in range(4):
            self.box('plank', (0.56 * m, 0.075 * m, 0.02 * m), (0, (k - 1.5) * 0.08 * m, r + 0.04 * m), M=M)
        if load == 'hay':
            for k in range(70):
                x1, y1 = self.rnd.uniform(-0.25, 0.25), self.rnd.uniform(-0.13, 0.13)
                z = r + (0.1 + 0.17 * (1 - (x1 / 0.3) ** 2)) * m
                self.box('thatch', (0.16 * m, 0.03 * m, 0.03 * m), (x1 * m, y1 * m, z), self.rnd.uniform(-0.9, 0.9), M=M)
            self.box('thatchD', (0.5 * m, 0.27 * m, 0.14 * m), (0, 0, r + 0.13 * m), M=M)
        elif load:
            for px in (-0.16, 0.02, 0.18):
                p = M @ Vector((px * m, 0.02 * m, r + 0.05 * m))
                self.sack(p.x, p.y, 0.95, p.z)

    def fence(self, a, b):
        a, b = Vector((*a, 0)), Vector((*b, 0))
        m = self.m
        n = max(1, round((b - a).length / (0.26 * m)))
        for i in range(n + 1):
            p = a.lerp(b, i / n)
            self.beam('timber', p, p + UP * self.rnd.uniform(0.25, 0.31) * m, 0.04 * m)
        for h in (0.1, 0.2):
            self.beam('plank', a + UP * h * m, b + UP * (h + self.rnd.uniform(-0.02, 0.02)) * m, 0.028 * m)

    def garden(self, x0, x1, y0, y1):
        m = self.m
        n = max(2, round((y1 - y0) / (0.14 * m)))
        for j in range(n):
            y = y0 + (j + 0.5) * (y1 - y0) / n
            self.box('soil', (x1 - x0, 0.09 * m, 0.03 * m), ((x0 + x1) / 2, y, 0.012))
            k = max(2, round((x1 - x0) / (0.11 * m)))
            for i in range(k):
                self.blob('green', 0.045 * m, (x0 + (i + 0.5) * (x1 - x0) / k, y, 0.05 * m), 0.8)

    def well(self, x, y, s=1.0):
        m = self.m * s
        for j in range(3):
            for k in range(10):
                a = 2 * math.pi * (k + 0.5 * (j % 2)) / 10
                M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(a, 4, 'Z')
                self.box('stone', (0.07 * m, 0.115 * m, 0.075 * m), (0.17 * m, 0, 0.04 * m + j * 0.082 * m), M=M)
        self.lathe('water', [(0.14 * m, 0), (0.14 * m, 0.01)], (x, y, 0.13 * m), 12)
        for q in (-1, 1):
            self.beam('timber', (x, y + q * 0.2 * m, 0), (x, y + q * 0.2 * m, 0.6 * m), 0.045 * m)
        self.bar('timber', (x, y - 0.24 * m, 0.52 * m), (x, y + 0.24 * m, 0.52 * m), 0.025 * m)
        old, self.m = self.m, m * 0.7
        self.gable_roof((x, y), 0.32 * m, 0.4 * m, 0.58 * m, 0.15 * m, eave=0.08, over=0.04, sag=0, barge=False)
        self.m = old

    def column(self, x, y, z0, z1, r=0.055):
        r *= self.m
        self.box('pale', (r * 2.9, r * 2.9, r), (x, y, z0 + r / 2), tint=0.6)
        self.lathe('pale', [(r * 1.25, 0), (r, r), (r * 0.86, z1 - z0 - r * 2.2), (r * 1.4, z1 - z0 - r)], (x, y, z0), 12, tint=0.85)
        self.box('pale', (r * 3, r * 3, r), (x, y, z1 - r / 2), tint=0.8)

    def stall(self, x, y, n, w, d, goods, cloth=True, torn=False):
        """Un puesto: cuatro postes, toldo a rayas y mostrador con género. `n`, hacia dónde mira."""
        m = self.m
        F = self.face((x, y, 0), n)
        for s in (-1, 1):
            for q, h in ((-d / 2, 0.86 * m), (d / 2, 0.68 * m)):
                a = F @ Vector((s * w / 2, q, 0))
                self.beam('timber', a, a + UP * h, 0.035 * m)
        B = F @ Matrix.Translation((0, -d / 2 - 0.05 * m, 0))
        if cloth:
            self.awning(B, 0, 0.9 * m, w + 0.1 * m, d + 0.16 * m, 0.24 * m, striped=True, poles=False, valance=0.13, torn=torn)
        if not cloth or torn:
            for q, h in ((-d / 2, 0.86 * m), (d / 2, 0.68 * m)):
                self.beam('plank', F @ Vector((-w / 2 - 0.03, q, h)), F @ Vector((w / 2 + 0.03, q, h)), 0.03 * m)
            for s in (-1, 0, 1):
                self.beam('plank', F @ Vector((s * w / 2, -d / 2, 0.87 * m)), F @ Vector((s * w / 2, d / 2, 0.69 * m)), 0.026 * m)
        k = max(3, round(w / (0.1 * m)))
        for i in range(k):
            self.box('plank', (w / k - 0.01, 0.03 * m, 0.3 * m), (-w / 2 + (i + 0.5) * w / k, d / 2 - 0.02 * m, 0.15 * m), M=F)
        self.box('plank', (w, d * 0.55, 0.03 * m), (0, d * 0.24, 0.31 * m), M=F)
        j = len(goods)
        for i, g in enumerate(goods):
            u = -w / 2 + (i + 0.5) * w / j
            self.box('timber', (w / j * 0.86, d * 0.46, 0.05 * m), (u, d * 0.26, 0.34 * m), M=F)
            self.heap(F @ Vector((u, d * 0.26, 0.36 * m)), min(w / j, d) * 0.3, g)

    # ── Obras y ruinas ──

    def shell(self, x0, x1, y0, y1, height, t=0.09, mat='stone', core='mortar', z0=0.0):
        """Cuatro muros huecos. `height(lado, q)` da el alto en cada punto (lado: 'L' y 'R', los de
        delante; 'l' y 'r', los del fondo, que se ven por dentro; q, de 0 a 1 hacia el fondo o la derecha)."""
        t *= self.m
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        sides = {
            'l': (self.face((x1 - t, cy, 0), (-1, 0, 0)), y1 - y0, -t / 2, 1), 'r': (self.face((cx, y1 - t, 0), (0, -1, 0)), x1 - x0, -t / 2, -1),
            'L': (self.face((x0, cy, 0), (-1, 0, 0)), y1 - y0, -t / 2, 1), 'R': (self.face((cx, y0, 0), (0, -1, 0)), x1 - x0, -t / 2, -1),
        }
        for side, (F, w, off, sg) in sides.items():
            def h(u, side=side, w=w, sg=sg):
                return height(side, min(1.0, max(0.0, 0.5 + sg * u / w)))
            n = max(4, round(w / (0.12 * self.m)))
            for i in range(n):
                u = -w / 2 + (i + 0.5) * w / n
                hh = h(u)
                if hh > z0 + 0.02:
                    self.box(core, (w / n + 0.002, t, hh - z0), (u, off, z0 + (hh - z0) / 2), M=F, tint=0.5)
                    if mat == 'stone':
                        # La coronación, con sus piedras a la vista.
                        self.box(mat, (w / n - 0.01, t * 1.05, 0.03 * self.m), (u, off, hh + 0.01 * self.m), M=F)
            top = max(h(-w / 2 + w * i / 20) for i in range(21))
            if mat == 'stone' and top > z0 + 0.05:
                self.masonry(F, w, z0, top, top=lambda u, h=h: h(u) + 0.03)

    def truss(self, c, span, length, z, rise, axis='Y', eave=0.12, over=0.12, battens=True, mat='plank'):
        """La armadura de un tejado a dos aguas, a la vista: pares, cumbrera, tirantes y listones."""
        m = self.m
        c = Vector((c[0], c[1], 0))
        along = Vector((0, 1, 0)) if axis == 'Y' else Vector((1, 0, 0))
        across = Vector((1, 0, 0)) if axis == 'Y' else Vector((0, 1, 0))
        half, W = span / 2, length + over * m
        top = c + UP * (z + rise)
        e = eave * m
        n = max(3, round(W / (0.24 * m)))
        for i in range(n + 1):
            o = along * (-W / 2 + W * i / n)
            for s in (-1, 1):
                self.beam(mat, c + across * (s * (half + e)) + UP * (z - rise / half * e) + o, top + o, 0.045 * m)
            if i % 2 == 0:
                self.beam(mat, c - across * half * 0.55 + UP * (z + rise * 0.45) + o, c + across * half * 0.55 + UP * (z + rise * 0.45) + o, 0.035 * m)
        self.beam('timber', top - along * (W / 2 + 0.04), top + along * (W / 2 + 0.04), 0.06 * m)
        if battens:
            for j in range(5):
                q = (j + 0.4) / 6
                p = c - across * (half + e) * (1 - q) + UP * (z - rise / half * e + (rise + rise / half * e) * q + 0.03 * m)
                self.beam('timber', p - along * W / 2, p + along * W / 2, 0.022 * m)

    def scaffold(self, F, w, h, levels, out=0.2, ladder=None):
        """Un andamio delante de un paramento: pies derechos, tablones, barandas y escalera."""
        m = self.m
        out *= m
        n = max(1, round(w / (0.42 * m)))
        for i in range(n + 1):
            u = -w / 2 + w * i / n
            self.beam('timber', F @ Vector((u, out, 0)), F @ Vector((u + self.rnd.uniform(-0.015, 0.015), out, h)), 0.036 * m)
        for z in levels:
            for q in range(2):
                self.box('plank', (w + 0.08 * m, out * 0.46, 0.022 * m), (0, out * (0.3 + 0.48 * q), z), M=F)
            for i in range(n + 1):
                self.beam('timber', F @ Vector((-w / 2 + w * i / n, 0, z - 0.025 * m)), F @ Vector((-w / 2 + w * i / n, out + 0.03, z - 0.025 * m)), 0.028 * m)
            if z + 0.16 * m < h:
                self.beam('plank', F @ Vector((-w / 2, out, z + 0.16 * m)), F @ Vector((w / 2, out, z + 0.16 * m)), 0.024 * m)
        self.beam('timber', F @ Vector((-w / 2, out + 0.02, 0.03)), F @ Vector((-w / 2 + w / n, out + 0.02, h * 0.92)), 0.026 * m)
        if ladder is not None:
            z = levels[-1] + 0.1 * m
            a = [F @ Vector((ladder + s * 0.065 * m, out + 0.11 * m, 0)) for s in (-1, 1)]
            b = [F @ Vector((ladder + s * 0.065 * m, out - 0.02 * m, z)) for s in (-1, 1)]
            for p, q in zip(a, b):
                self.beam('plank', p, q, 0.026 * m)
            k = max(3, round(z / (0.1 * m)))
            for i in range(1, k):
                self.beam('plank', a[0].lerp(b[0], i / k), a[1].lerp(b[1], i / k), 0.02 * m)

    def crack(self, F, u, z0, z1, width=0.03, spread=0.09):
        """Una grieta en zigzag, más ancha por arriba."""
        m = self.m
        k = 6
        pts = [(u + (0 if i == 0 else self.rnd.choice((-1, 1)) * self.rnd.uniform(0.3, 1) * spread * m), z0 + (z1 - z0) * i / k) for i in range(k + 1)]
        for i in range(k):
            wa, wb = width * m * (0.25 + 0.75 * i / k), width * m * (0.25 + 0.75 * (i + 1) / k)
            (a, za), (b, zb) = pts[i], pts[i + 1]
            y = 0.052 * m
            self.add('dark', [(a - wa, y, za), (a + wa, y, za), (b + wb, y, zb), (b - wb, y, zb)], [(0, 1, 2, 3)], F, tint=0)

    def rubble(self, x, y, r, n, mats=('stone', 'stone', 'mortar', 'tile'), high=0.12):
        """Un montón de escombros que se apoya en el suelo."""
        rnd, m = self.rnd, self.m
        old = self.warp
        if self.edge:
            e = self.edge
            self.warp = lambda v: Vector((min(e, max(-e, v.x)), min(e, max(-e, v.y)), v.z))
        for _ in range(n):
            a, d = rnd.uniform(0, 2 * math.pi), math.sqrt(rnd.random())
            s = rnd.uniform(0.04, 0.12) * m
            z = high * m * (1 - d) * rnd.uniform(0.3, 1) + s * 0.25
            L = Matrix.Translation((x + math.cos(a) * d * r, y + math.sin(a) * d * r, z)) @ Matrix.Rotation(rnd.uniform(0, 3), 4, 'Z') @ Matrix.Rotation(rnd.uniform(-0.6, 0.6), 4, 'X')
            mat = rnd.choice(mats)
            self.box(mat, (s * 1.3, s, s * (0.25 if mat in ('tile', 'shingle', 'plank') else 0.7)), M=L)
        self.warp = old

    def lumber(self, x, y, rot, length, n=5, mat='plank'):
        """Una pila de tablones."""
        m = self.m
        M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(rot, 4, 'Z')
        for i in range(n):
            j, c = divmod(i, 3)
            self.box(mat, (length * self.rnd.uniform(0.9, 1), 0.07 * m, 0.035 * m), (self.rnd.uniform(-0.02, 0.02), (c - 1) * 0.08 * m + j * 0.03 * m, (0.02 + 0.038 * j) * m), M=M)

    def ashlar(self, x, y, n=7):
        """Sillares apilados, listos para la obra."""
        m = self.m
        for i in range(n):
            j = 0 if i < 4 else 1 if i < 6 else 2
            c = i - (0, 4, 6)[j]
            self.box('stone', (0.13 * m, 0.09 * m, 0.075 * m), (x + (c % 2 + 0.5 * (j % 2)) * 0.14 * m, y + (c // 2 if j == 0 else 0.4) * 0.1 * m, (0.04 + 0.078 * j) * m), self.rnd.uniform(-0.1, 0.1))

    def rope(self, pts, h=0.13):
        """El replanteo: estacas con una cuerda tensa."""
        m = self.m
        pts = [Vector((*p, 0)) for p in pts]
        for p in pts:
            self.beam('plank', p, p + UP * (h + 0.06) * m, 0.035 * m)
        for a, b in zip(pts, pts[1:] + pts[:1]):
            self.beam('cream', a + UP * h * m, b + UP * h * m, 0.013 * m)

    def rag(self, p, h, lean=(0.1, 0.05)):
        """Un palo vencido con un jirón de enseña: el color del dueño que queda en una ruina."""
        m = self.m
        a = Vector((*p, 0))
        b = a + Vector((lean[0], lean[1], h))
        self.bar('char', a, b, 0.02 * m)
        d = Vector((1, -1, 0)).normalized()
        t, q = b, b - (b - a) * 0.42
        self.add('cloth', [t, t + d * 0.2 * m - UP * 0.05 * m, t + d * 0.11 * m - UP * 0.12 * m, t + d * 0.25 * m - UP * 0.2 * m, q + d * 0.07 * m, q], [(0, 1, 2, 3, 4, 5)], tint=0.5)
