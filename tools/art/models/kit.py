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
        hole = _node(nt, 'ShaderNodeTexNoise', Scale=3.1, Detail=3.0)
        nt.links.new(pos, hole.inputs['Vector'])
        col = _mix(nt, 'MIX', _ramp(nt, hole.outputs[0], [(0.6, _g(0)), (0.63, _g(1))]), col, br.outputs[0])
    occ = _node(nt, 'ShaderNodeAmbientOcclusion', Distance=0.3)
    col = _mix(nt, 'MULTIPLY', 1.0, col, _ramp(nt, occ.outputs['AO'], [(0.15, _g(ao * 3)), (0.85, _g(1.0))]))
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
    d = op('ADD', d, op('MULTIPLY', op('SUBTRACT', n1.outputs[0], 0.5), soft * 2.6))
    full = half * 1.4
    a = _ramp(nt, op('DIVIDE', d, full), [((half - soft) / full, _g(1)), (half / full, _g(0))])
    nt.links.new(a, p.inputs['Alpha'])
    return m


def materials():
    return {
        'stone': rich('stone', '#857a66', '#cdbf9f', ao=0.1),
        'mortar': rich('mortar', '#6f6553', '#6f6553'),
        'pale': rich('pale', '#c9bc9c', '#efe5cb', grain_amt=0.18),
        'plaster': rich('plaster', '#e6d5ab', '#e6d5ab', grain=4.0, grain_amt=0.2, flakes=('#a8673f', '#c08050')),
        'timber': rich('timber', '#4c3320', '#6d4b2e', grain=20),
        'plank': rich('plank', '#74502f', '#b58750', grain=20),
        'tile': rich('tile', '#7d3a22', '#c9754a', grain_amt=0.2, ao=0.14, rough=0.75),
        'tileD': rich('tileD', '#6d2e18', '#7c381e'),
        'thatch': rich('thatch', '#7f6432', '#cfae66', grain=25, grain_amt=0.2),
        'thatchD': rich('thatchD', '#6b5022', '#7d5f2a'),
        'dark': rich('dark', '#1d140d', '#2a1d13'),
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

    # ── Primitivas ──

    def add(self, mat, verts, faces, M=None, tint=None):
        vs, fs, ts = self.data.setdefault(mat, ([], [], []))
        base = len(vs)
        for v in verts:
            v = Vector(v)
            if M is not None:
                v = M @ v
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

    def flush(self):
        mats = materials()
        for name, (vs, fs, ts) in self.data.items():
            me = bpy.data.meshes.new(name)
            me.from_pydata([tuple(v) for v in vs], [], fs)
            at = me.attributes.new('tint', 'FLOAT', 'FACE')
            at.data.foreach_set('value', ts)
            me.materials.append(mats[name])
            o = bpy.data.objects.new('kit_' + name, me)
            bpy.context.scene.collection.objects.link(o)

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
                self.box(mat, (ln - gap * m, d, h - gap * m), (c, d / 2, z), M=F)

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

    def awning(self, F, u, z, w, out, drop, striped=False, poles=True, valance=0.09):
        """Un toldo que sale del paramento; la tela es la zona del color del jugador."""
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

    def slope(self, p, u, v, wb, wt, style='tile'):
        """Un faldón: `p`, el centro del alero; `u`, a lo largo del alero; `v`, hasta la cumbrera
        (con su largo); `wb` y `wt`, el ancho abajo y arriba."""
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
            self.add('tileD' if style == 'tile' else 'thatchD', pts + [(x, y, -th) for x, y, _ in pts],
                     [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)], F)
        if style == 'tile':
            rows = max(3, round(L / (0.17 * m)))
            rl = L / rows
            cols = max(2, round(wb / (0.105 * m)))
            tw = wb / cols
            for r in range(rows):
                y0 = r * rl
                w = a + (b - a) * (r + 0.5) / rows
                for c in range(cols):
                    x = -a + (c + 0.5) * tw
                    if abs(x) > w + 0.01 or rnd.random() < 0.012:
                        continue
                    x += rnd.uniform(-1, 1) * 0.006 * m
                    lift = rnd.uniform(0.0, 0.01) * m
                    y = y0 - 0.03 * m + rnd.uniform(-1, 1) * 0.01 * m
                    vs = []
                    for yy, rr, zz in ((y, tw * 0.43, 0.028 * m + lift), (y + rl * 1.15, tw * 0.36, 0.004 * m)):
                        vs += [(x + math.cos(g) * rr, yy, zz + math.sin(g) * rr * 0.85) for g in (math.pi * k / 5 for k in range(6))]
                    fs = [(k, k + 1, k + 7, k + 6) for k in range(5)] + [(5, 4, 3, 2, 1, 0)]
                    self.add('tile', vs, fs, F, tint=min(1, max(0, rnd.gauss(0.5, 0.27))))
        else:
            rows = max(4, round(L / (0.15 * m)))
            rl = L / rows
            for r in range(rows):
                w = a + (b - a) * (r + 0.4) / rows
                x = -w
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
        if style == 'tile':
            n = max(2, round(L / (0.17 * m)))
            for i in range(n):
                p = a + d * (L * i / n)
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

    def gable_roof(self, c, span, length, z, rise, axis='Y', eave=0.12, over=0.12, style='tile', sag=0.03, barge=True):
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
            self.slope(foot, along, top - foot, W, W, style)
            if barge:
                for q in (-1, 1):
                    o = along * (q * W / 2) - UP * 0.02 * m
                    self.beam('timber', foot + o, top + o, 0.05 * m)
        lift = UP * 0.02 * m
        self.ridge(top - along * (W / 2) + lift, top + along * (W / 2) + lift, style)
        self.warp = None

    def hip_roof(self, c, sx, sy, z, rise, eave=0.12, style='tile'):
        """A cuatro aguas (pirámide si es cuadrada)."""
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
            self.slope(f, (0, 1, 0), t - f, 2 * hy, 2 * ty, style)
            f, t = c + Vector((0, s * hy, z0)), c + Vector((0, s * ty, zt))
            self.slope(f, (1, 0, 0), t - f, 2 * hx, 2 * tx, style)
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
        else:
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

    def stall(self, x, y, n, w, d, goods):
        """Un puesto: cuatro postes, toldo a rayas y mostrador con género. `n`, hacia dónde mira."""
        m = self.m
        F = self.face((x, y, 0), n)
        for s in (-1, 1):
            for q, h in ((-d / 2, 0.86 * m), (d / 2, 0.68 * m)):
                a = F @ Vector((s * w / 2, q, 0))
                self.beam('timber', a, a + UP * h, 0.035 * m)
        B = F @ Matrix.Translation((0, -d / 2 - 0.05 * m, 0))
        self.awning(B, 0, 0.9 * m, w + 0.1 * m, d + 0.16 * m, 0.24 * m, striped=True, poles=False, valance=0.13)
        k = max(3, round(w / (0.1 * m)))
        for i in range(k):
            self.box('plank', (w / k - 0.01, 0.03 * m, 0.3 * m), (-w / 2 + (i + 0.5) * w / k, d / 2 - 0.02 * m, 0.15 * m), M=F)
        self.box('plank', (w, d * 0.55, 0.03 * m), (0, d * 0.24, 0.31 * m), M=F)
        j = len(goods)
        for i, g in enumerate(goods):
            u = -w / 2 + (i + 0.5) * w / j
            self.box('timber', (w / j * 0.86, d * 0.46, 0.05 * m), (u, d * 0.26, 0.34 * m), M=F)
            self.heap(F @ Vector((u, d * 0.26, 0.36 * m)), min(w / j, d) * 0.3, g)
