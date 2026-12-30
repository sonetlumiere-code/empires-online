"""BOCETOS para decidir «las casas distintas y el repaso de la ciudad»: nada de aquí sale en un atlas del juego.

Tres casas nuevas de 2 × 2, el daño de la casa y la ruina del mercado rehechos, y un «aspecto» que se aplica a
cualquier modelo sin tocarlo: otra teja, desgaste de la piedra y el giro a la otra calle. `town.py`, `kit.py` y los
demás modelos no se cambian: el aspecto sustituye unas funciones suyas mientras dura el `with look(...)` y las repone.

Las casas salen de la arquitectura popular (la casa de corredor, la casa baja con parra y horno, la casa con palomar y
corral), con los materiales de la de hoy: valen para las cuatro civilizaciones.
Ejes, como en `town.py`: -X es la cara a la luz (abajo a la izquierda) y -Y la de sombra (abajo a la derecha).
"""
import contextlib
import math
import random

import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import scene as S
from models import kit, kit_extra, town
from models.kit import CUBE_F, UP, Kit
from models.kit_extra import LEFT, RIGHT, Kit2

HOUSES = ('hoy', 'corredor', 'parra', 'palomar')

# Las tejas: material → (oscuro, claro) de cada tono. `None` en `look` deja las de hoy.
TILES = {
    'suave': {'tile': ('#75402a', '#c07d58'), 'tileD': ('#643420', '#713d28')},
    'parda': {'tile': ('#694731', '#b18561'), 'tileD': ('#4e3929', '#5b4431')},
    'rosada': {'tile': ('#7d483a', '#c78f78'), 'tileD': ('#653d32', '#72473b')},
    'vieja': {'tile': ('#6e4a35', '#bc8c5c'), 'tileD': ('#553a2b', '#624534')},
}
STONE = ('stone', 'pale', 'mortar', 'ashlar', 'ashlarC', 'dun', 'dunC', 'dunP', 'brick')


# ── El aspecto ──

_now = {'tile': None, 'weather': 0.0, 'swap': False}
_jitter = random.Random(9)
MEASURE = {}  # lo que mide el último modelo: a ras de suelo y en alto


def _weather(m, name, amt):
    """Añade a un material de `kit.rich` el desgaste: sillares de tono variado, humedad bajo lo que vuela y verdín."""
    nt = m.node_tree
    link = nt.nodes['Principled BSDF'].inputs['Base Color'].links[0]
    col, target = link.from_socket, link.to_socket
    stone = name in STONE

    def math_(kind, a, b=None, clamp=False):
        n = nt.nodes.new('ShaderNodeMath')
        n.operation, n.use_clamp = kind, clamp
        for i, v in enumerate((a, b)):
            if hasattr(v, 'links'):
                nt.links.new(v, n.inputs[i])
            elif v is not None:
                n.inputs[i].default_value = v
        return n.outputs[0]

    def attr(which):
        n = nt.nodes.new('ShaderNodeAttribute')
        n.attribute_name = which
        return n.outputs['Fac']
    geo = nt.nodes.new('ShaderNodeNewGeometry')
    pos, sep, nor = geo.outputs['Position'], nt.nodes.new('ShaderNodeSeparateXYZ'), nt.nodes.new('ShaderNodeSeparateXYZ')
    nt.links.new(pos, sep.inputs[0])
    nt.links.new(geo.outputs['Normal'], nor.inputs[0])

    def noise(scale, stretch=None, detail=4.0):
        n = kit._node(nt, 'ShaderNodeTexNoise', Scale=scale, Detail=detail)
        v = pos
        if stretch:
            mp = nt.nodes.new('ShaderNodeMapping')
            mp.inputs['Scale'].default_value = stretch
            nt.links.new(pos, mp.inputs['Vector'])
            v = mp.outputs[0]
        nt.links.new(v, n.inputs['Vector'])
        return n.outputs[0]

    def ramp(src, a, b):
        return kit._ramp(nt, src, [(a, kit._g(0)), (b, kit._g(1))])
    if stone:
        # Cada sillar, de una veta: gris frío, ocre, claro u oscuro. Sale de su propio tono, así que no gasta azar.
        w = nt.nodes.new('ShaderNodeTexWhiteNoise')
        w.noise_dimensions = '1D'
        nt.links.new(math_('MULTIPLY', attr('tint'), 977.0), w.inputs['W'])
        r = nt.nodes.new('ShaderNodeValToRGB')
        e = r.color_ramp.elements
        r.color_ramp.interpolation = 'CONSTANT'
        tones = ('#fffaf0', '#ecdcba', '#dcdfdd', '#d8cfb6', '#f6ead4', '#cbcac2')
        while len(e) < len(tones):
            e.new(0.5)
        for i, t in enumerate(tones):
            e[i].position, e[i].color = i / len(tones), S.hex_rgb(t) + (1,)
        nt.links.new(w.outputs['Value'], r.inputs[0])
        col = kit._mix(nt, 'MULTIPLY', 0.62 * amt, col, r.outputs[0])
    if stone or name == 'plaster':
        # Chorreras bajo cornisas y aleros: `damp` dice cuánto tiene encima, a menos de 0,6 tiles, cada punto.
        streak = ramp(noise(1.0, (13, 13, 1.3)), 0.4, 0.66)
        wet = math_('MULTIPLY', math_('MULTIPLY', streak, attr('damp')), (1.0 if stone else 0.7) * amt, True)
        col = kit._mix(nt, 'MULTIPLY', wet, col, S.hex_rgb('#6f6b5a') + (1,))
        # Verdín: al pie, y algo más en la cara de sombra.
        foot = math_('SUBTRACT', 1.0, math_('MULTIPLY', sep.outputs[2], 2.6 if stone else 3.4), True)
        shade = math_('MULTIPLY', math_('LESS_THAN', nor.outputs[1], -0.5), 0.32 if stone else 0.1)
        green = math_('MULTIPLY', math_('ADD', math_('MULTIPLY', foot, 0.85), shade), ramp(noise(5.5, None, 6.0), 0.43, 0.55))
        col = kit._mix(nt, 'MIX', math_('MULTIPLY', green, 0.74 * amt, True), col, S.hex_rgb('#5c6a2e') + (1,))
    if name in ('tile', 'shingle', 'slate'):
        # Líquenes y suciedad a manchas, no teja a teja.
        spots = math_('MULTIPLY', ramp(noise(3.1, None, 6.0), 0.52, 0.66), 0.34 * amt)
        col = kit._mix(nt, 'MIX', spots, col, S.hex_rgb('#6f6844' if name == 'tile' else '#5f6440') + (1,))
    nt.links.new(col, target)
    return m


def _damp(objs):
    """`damp`, por vértice: lo cerca que queda encima algo que vuela (un alero, una cornisa, un matacán)."""
    vs, fs = [], []
    for o in objs:
        n = len(vs)
        vs += [v.co.copy() for v in o.data.vertices]
        fs += [[n + i for i in p.vertices] for p in o.data.polygons]
    tree = BVHTree.FromPolygons(vs, fs)
    for o in objs:
        if o.data.materials[0].name.split('.')[0] not in STONE + ('plaster',):
            continue
        out = []
        for v in o.data.vertices:
            _, _, _, d = tree.ray_cast(v.co + Vector((-0.035, -0.035, 0.012)), UP, 0.6)
            out.append(0.0 if d is None else 1 - d / 0.6)
        o.data.attributes.new('damp', 'FLOAT', 'POINT').data.foreach_set('value', out)


@contextlib.contextmanager
def look(tile=None, weather=0.0, swap=False):
    """Todo lo que se dibuje dentro lleva otra teja (`TILES`), desgaste (0 a 1) y, con `swap`, el modelo vuelto a la
    otra calle: se cambian sus dos ejes y se ilumina de nuevo, así que la luz sigue viniendo de la izquierda."""
    old = dict(_now)
    saved = (kit.rich, kit_extra.rich, Kit.flush, Kit2.flush, Kit.masonry, Kit.box)
    _now.update(tile=tile, weather=weather, swap=swap)
    _jitter.seed(9)
    rich0, _, flush0, flush2, masonry0, box0 = saved

    def rich(name, dark, light, *a, **kw):
        dark, light = TILES[tile].get(name, (dark, light)) if tile else (dark, light)
        m = rich0(name, dark, light, *a, **kw)
        return _weather(m, name, weather) if weather and name in STONE + ('plaster', 'tile', 'shingle', 'slate') else m

    def flusher(real):
        def flush(self):
            if swap:
                self.data = {n: ([Vector((v.y, v.x, v.z)) for v in vs], [f[::-1] for f in fs], ts) for n, (vs, fs, ts) in self.data.items()}
                kit.SOOT[:] = [(y, x, z, r) for x, y, z, r in kit.SOOT]
            MEASURE.update(ground=self.extent(), top=max(v.z for vs, _, _ in self.data.values() for v in vs))
            before = set(bpy.context.scene.objects)
            real(self)
            if weather:
                _damp([o for o in bpy.context.scene.objects if o not in before and o.type == 'MESH'])
        return flush

    def masonry(self, *a, **kw):
        self._laying = True
        masonry0(self, *a, **kw)
        self._laying = False

    def box(self, mat, size, loc=(0, 0, 0), rot=0.0, M=None, tint=None, axis='Z'):
        if getattr(self, '_laying', False):
            # Juntas irregulares: cada sillar algo más chico, corrido y vencido.
            j, q = _jitter, 0.009 * weather
            size = (size[0] - j.uniform(0, q), size[1] * j.uniform(0.75, 1.12), size[2] - j.uniform(0, q))
            loc = (loc[0] + j.uniform(-q, q) * 0.4, loc[1], loc[2] + j.uniform(-q, q) * 0.4)
            rot, axis = j.gauss(0, 0.02 * weather), 'Y'
        box0(self, mat, size, loc, rot, M, tint, axis)
    kit.rich = kit_extra.rich = rich
    Kit.flush, Kit2.flush = flusher(flush0), flusher(flush2)
    if weather:
        Kit.masonry, Kit.box = masonry, box
    try:
        yield
    finally:
        kit.rich, kit_extra.rich, Kit.flush, Kit2.flush, Kit.masonry, Kit.box = saved
        _now.update(old)


# ── Las casas nuevas ──

def _cloth_drape(K, F, u, z, w, h, y=0.03):
    """Un paño del dueño doblado sobre una baranda."""
    K.add('cloth', [(u - w / 2, y, z), (u + w / 2, y, z), (u + w / 2, y + 0.01, z - h), (u, y + 0.01, z - h * 1.12), (u - w / 2, y + 0.01, z - h)], [(0, 1, 2, 3, 4)], F, tint=0.5)


def _corredor(state):
    """Dos plantas, con el hastial a la luz y un corredor de madera volado en todo su ancho, sobre soportal."""
    K, worn = Kit2(841), state == 'worn'
    K.wear, K.tone = (0.7 if worn else 0.0), 0.5
    x0, x1, y0, y1, g = -0.3, 0.8, -0.5, 0.74, 0.3
    zs, zw, rise = 0.7, 1.34, 0.56
    cy, wl, wr = (y0 + y1) / 2, y1 - y0, x1 - x0
    K.block(x0, x1, y0, y1, 0, zs)
    K.block(x0, x1, y0, y1, zs, zw, 'plaster')
    FL, FR = K.face((x0, cy, 0), LEFT), K.face(((x0 + x1) / 2, y0, 0), RIGHT)
    K.masonry(FL, wl, 0, zs, [(-0.24, 0.24, 0, 0.62)])
    K.masonry(FR, wr, 0, zs)
    K.quoins(x0, y0, 0, zs)
    K.door(FL, 0, 0.32, 0.56)
    K.window(FR, 0.12, 0.42, 0.14, 0.2, shutters=False)
    K.timbering(FR, wr, zs, zw, 5)
    for u in (0.27, -0.27):
        K.window(FR, u, 1.04, 0.17, 0.25, shutters=not worn)
    K.timbering(FL, wl, zs, zw, 5, [(-0.2, 0.2, 0, 9)], rise=rise, brace=False)
    K.gable(FL, wl, zw, rise)
    K.box('dark', (0.28, 0.05, 0.48), (0, 0.0, zs + 0.27), M=FL)
    K.box('plank', (0.13, 0.03, 0.46), (0.2, 0.04, zs + 0.27), M=FL)
    # El corredor: pies derechos sobre basas, piso de tablas, baranda y dintel.
    G = K.face((x0 - g, cy, 0), LEFT)
    posts = 4
    for i in range(posts):
        u = -wl / 2 + 0.04 + (wl - 0.08) * i / (posts - 1)
        K.box('pale', (0.12, 0.12, 0.1), (u, -0.03, 0.05), M=G)
        K.box('timber', (0.062, 0.062, zw - 0.1), (u, -0.03, 0.1 + (zw - 0.1) / 2), M=G)
        for s in (-1, 1):
            if abs(u + s * 0.13) < wl / 2:
                K.beam('timber', G @ Vector((u, -0.03, zw - 0.16)), G @ Vector((u + s * 0.13, -0.03, zw - 0.02)), 0.036)
    K.box('timber', (wl, 0.07, 0.07), (0, -0.03, zs), M=G)
    K.box('timber', (wl, 0.07, 0.07), (0, -0.03, zw), M=G)
    for i in range(12):
        K.box('plank', (wl / 12 - 0.008, g, 0.035), (-wl / 2 + (i + 0.5) * wl / 12, -g / 2, zs + 0.04), M=G)
    K.box('timber', (wl, 0.05, 0.036), (0, -0.02, zs + 0.29), M=G)
    for i in range(15):
        if not (worn and i in (2, 3, 4, 9)):
            K.box('plank', (0.028, 0.028, 0.24), (-wl / 2 + 0.05 + (wl - 0.1) * i / 14, -0.02, zs + 0.16), M=G)
    K.gable_roof(((x0 - g + x1) / 2, cy), wl, wr + g, zw, rise, 'X', sag=0.12 if worn else 0.03,
                 over=0.1, holes=[(-0.42, 0.5, 0.3, 0.3), (0.45, 0.3, 0.17, 0.2)] if worn else ())
    _cloth_drape(K, G, 0.27, zs + 0.31, 0.3, 0.3 if not worn else 0.14)
    _cloth_drape(K, G, -0.32, zs + 0.31, 0.2, 0.24)
    if worn:
        kit.SOOT += [(0.0, y0, zw, 0.3), (-0.1, y0 + 0.2, zw + 0.3, 0.34)]
        K.crack(FR, 0.05, 0.02, 1.2, 0.034)
        K.rubble(0.2, y0 - 0.16, 0.24, 40, ('stone', 'tile', 'tile', 'char'), 0.1)
        K.rubble(x0 - g - 0.12, -0.5, 0.2, 24, ('tile', 'tile', 'plank'), 0.05)
        K.beam('timber', (-0.75, -0.2, 0.03), (-0.6, -0.45, 0.4), 0.05)
        return K
    K.chimney(0.52, 0.42, zw * 0.9, zw + rise + 0.06)
    K.barrel(x0 - 0.13, 0.62)
    K.barrel(x0 - 0.13, 0.38, 0.9)
    K.sack(x0 - 0.12, -0.36)
    K.woodpile(FR, -0.3, 0.42, 4, 0.2)
    K.crate(-0.78, 0.5, 0.2, 0.2, load='yellow')
    K.amphora(-0.74, -0.52)
    K.amphora(-0.6, -0.66, 0.85)
    K.cart(0.0, -0.74, 0.0, None)
    return K


def _parra(state):
    """Baja y larga: una planta con el faldón entero a la luz, emparrado delante, cobertizo y horno de pan."""
    K, worn = Kit2(853), state == 'worn'
    K.wear, K.tone = (0.7 if worn else 0.0), 0.5
    x0, x1, y0, y1 = 0.16, 0.8, -0.72, 0.84
    zs, zw, rise = 0.3, 0.64, 0.44
    cx, cy, wl, wr = (x0 + x1) / 2, (y0 + y1) / 2, y1 - y0, x1 - x0
    K.block(x0, x1, y0, y1, 0, zs)
    K.block(x0, x1, y0, y1, zs, zw, 'plaster')
    FL, FR = K.face((x0, cy, 0), LEFT), K.face((cx, y0, 0), RIGHT)
    ud = 0.3 - cy
    hole = (ud - 0.22, ud + 0.22, 0, 0.62)
    K.masonry(FL, wl, 0, zs, [hole])
    K.masonry(FR, wr, 0, zs)
    K.quoins(x0, y0, 0, zs)
    K.door(FL, ud, 0.28, 0.5)
    K.timbering(FL, wl, zs, zw, 8, [hole], brace=False)
    K.window(FL, 0.68 - cy, 0.46, 0.13, 0.17)
    K.timbering(FR, wr, zs, zw, 4, rise=rise)
    K.gable(FR, wr, zw, rise)
    K.window(FR, 0, 0.47, 0.15, 0.2, shutters=not worn)
    K.gable_roof((cx, cy), wr, wl, zw, rise, 'Y', sag=0.12 if worn else 0.05, over=0.1,
                 holes=[(0.45, 0.5, 0.25, 0.34), (-0.4, 0.6, 0.12, 0.2)] if worn else ())
    # El cobertizo de los aperos, de tablilla, con su heno.
    for y in (-0.64, -0.14):
        K.beam('timber', (-0.26, y, 0), (-0.26, y, 0.42), 0.055)
    K.beam('timber', (-0.26, -0.68, 0.42), (-0.26, -0.1, 0.42), 0.055)
    K.slope((-0.34, -0.39, 0.4), (0, 1, 0), (0.5, 0, 0.2), 0.68, 0.68, 'shingle', [(0.1, 0.45, 0.4, 0.4)] if worn else ())
    if not worn:
        for _ in range(60):
            K.box('thatch', (0.18, 0.03, 0.03), (K.rnd.uniform(-0.12, 0.1), K.rnd.uniform(-0.56, -0.2), K.rnd.uniform(0.03, 0.26)), K.rnd.uniform(-1.2, 1.2))
    # El emparrado: pies, varas y la parra encima.
    X, Y0, Y1, zp = -0.52, 0.04, 0.8, 0.62
    for y in (Y0, (Y0 + Y1) / 2, Y1):
        K.beam('timber', (X, y, 0), (X, y, zp), 0.05)
    K.beam('timber', (X, Y0 - 0.07, zp), (X, Y1 + 0.06, zp), 0.045)
    for i in range(7):
        y = Y0 + (Y1 - Y0) * i / 6
        if not (worn and i in (1, 2)):
            K.beam('plank', (X - 0.08, y, zp + 0.03), (x0, y, zp + 0.03), 0.03)
    K.bar('timber', (X + 0.05, Y0 - 0.02, 0), (X + 0.02, Y0 + 0.06, zp), 0.024)
    for _ in range(40 if worn else 130):
        x, y = K.rnd.uniform(X - 0.1, x0 - 0.06), K.rnd.uniform(Y0 - 0.06, Y1 + 0.05)
        K.blob('green', K.rnd.uniform(0.04, 0.075), (x, y, zp + K.rnd.uniform(0.05, 0.12)), 0.6, tint=K.rnd.uniform(0, 0.55))
    for i in range(6):
        y = Y0 + 0.08 + 0.13 * i
        K.blob('uva', 0.028, (X - 0.03, y, zp - 0.03), 1.3)
    # La mesa, a la sombra.
    if not worn:
        K.box('plank', (0.2, 0.4, 0.03), (-0.26, 0.42, 0.22))
        for y in (0.28, 0.56):
            K.box('timber', (0.05, 0.05, 0.21), (-0.26, y, 0.1))
        K.amphora(-0.28, 0.44, 0.5, 0.235)
    # El horno de pan: cúpula de barro sobre su poyo, con la boca a la luz.
    ox, oy = -0.42, -0.72
    K.lathe('stone', [(0.23, 0), (0.22, 0.12)], (ox, oy, 0), 12)
    K.lathe('plaster', [(0.2, 0.12), (0.2, 0.18), (0.17, 0.27), (0.1, 0.34), (0.02, 0.365)], (ox, oy, 0), 16)
    O = K.face((ox - 0.19, oy, 0), LEFT)
    K.box('pale', (0.18, 0.04, 0.15), (0, 0, 0.19), M=O)
    K.box('dark', (0.11, 0.05, 0.1), (0, 0.005, 0.175), M=O)
    # La colada tendida, del color del dueño.
    a, b = Vector((-0.86, 0.06, 0.52)), Vector((-0.8, -0.52, 0.52))
    for p in (a, b):
        K.beam('timber', (p.x, p.y, 0), p, 0.034)
    K.beam('cream', a, b, 0.012)
    for t0, t1, h in ((0.08, 0.36, 0.26), (0.42, 0.62, 0.2), (0.68, 0.94, 0.28)):
        if worn and t0 > 0.4:
            continue
        p, q = a.lerp(b, t0), a.lerp(b, t1)
        K.add('cloth', [p, q, q - UP * h, p - UP * h * 0.96], [(0, 1, 2, 3)], tint=0.5)
    if worn:
        kit.SOOT += [(0.42, -0.35, 0.95, 0.3), (0.5, y0, 0.7, 0.22)]
        K.crack(FR, -0.14, 0.02, 0.62, 0.03)
        K.rubble(0.3, y0 - 0.1, 0.16, 26, ('stone', 'tile', 'tile'), 0.08)
        K.rubble(-0.08, -0.05, 0.2, 26, ('tile', 'tile', 'char'), 0.06)
        return K
    K.chimney(0.56, 0.44, zw * 0.9, zw + rise + 0.18, 0.2)
    K.woodpile(FR, 0, 0.44, 3, 0.18)
    K.sack(0.05, 0.89, 0.85)
    return K


def _palomar(state):
    """La casa con palomar: una nave baja al fondo, la torrecilla encalada con sus nidos y un corral con olivo."""
    K, worn = Kit2(867), state == 'worn'
    K.wear, K.tone = (0.7 if worn else 0.0), 0.5
    a0, a1, b0, b1 = -0.34, 0.86, 0.24, 0.84
    zs, zw, rise = 0.44, 0.86, 0.42
    K.block(a0, a1, b0, b1, 0, zs)
    K.block(a0, a1, b0, b1, zs, zw, 'plaster')
    wn, cn = a1 - a0, (a0 + a1) / 2
    FR = K.face((cn, b0, 0), RIGHT)
    hole = (-0.05, 0.37, 0, 0.66)
    K.masonry(FR, wn, 0, zs, [hole])
    K.door(FR, 0.16, 0.28, 0.54)
    K.timbering(FR, wn, zs, zw, 6, [hole], brace=False)
    K.window(FR, -0.3, 0.65, 0.17, 0.2, shutters=not worn)
    K.gable_roof((cn, (b0 + b1) / 2), b1 - b0, wn, zw, rise, 'X', sag=0.1 if worn else 0.03, holes=[(0.3, 0.5, 0.3, 0.36)] if worn else ())
    K.gable(K.face((a1, (b0 + b1) / 2, 0), (1, 0, 0)), b1 - b0, zw, rise)
    # La torre: sillar abajo y encalado arriba, con tres filas de nidos y su repisa.
    t0, t1, u0, u1, zt = -0.84, -0.3, 0.27, 0.81, 1.46
    K.block(t0, t1, u0, u1, 0, 0.6)
    K.block(t0, t1, u0, u1, 0.6, zt, 'cream')
    tw = t1 - t0
    for n, o in ((LEFT, (t0, (u0 + u1) / 2, 0)), (RIGHT, ((t0 + t1) / 2, u0, 0))):
        T = K.face(o, n)
        K.masonry(T, tw, 0, 0.6)
        K.box('timber', (tw + 0.05, 0.05, 0.045), (0, 0.02, 0.62), M=T)
        K.box('plank', (tw * 0.86, 0.11, 0.025), (0, 0.05, 0.98), M=T)
        for r in range(3):
            for c in range(4 - r % 2):
                K.box('dark', (0.058, 0.03, 0.07), ((c - (3 - r % 2) / 2) * 0.115, 0.0, 1.05 + 0.115 * r), M=T, tint=0)
        K.box('timber', (tw + 0.04, 0.05, 0.05), (0, 0.02, zt - 0.02), M=T)
    K.quoins(t0, u0, 0, 0.6)
    c = ((t0 + t1) / 2, (u0 + u1) / 2)
    K.tone = 0.42
    K.hip_roof(c, tw, tw, zt, 0.34, eave=0.1, left=[(0.1, 0.4, 0.4, 0.3)] if worn else ())
    K.blob('clay', 0.045, (*c, zt + 0.37))
    # El corral: tapia baja con albardilla de teja y un portillo en el lado de la luz.
    e, h = 0.86, 0.32
    t = 0.09
    for x in (e - t,):
        K.block(x, e, -e, b0, 0, h)
    K.masonry(K.face((e - t, (b0 - e) / 2, 0), LEFT), b0 + e, 0, h)
    K.block(-e, e, -e, -e + t, 0, h)
    K.masonry(K.face((0, -e, 0), RIGHT), 2 * e, 0, h)
    gate = (-0.46, -0.12)
    for p, q in ((-e, gate[0]), (gate[1], u0)):
        K.block(-e, -e + t, p, q, 0, h)
        K.masonry(K.face((-e, (p + q) / 2, 0), LEFT), q - p, 0, h)
        K.ridge((-e + t / 2, p, h + 0.02), (-e + t / 2, q, h + 0.02))
    K.quoins(-e, -e, 0, h)
    if not worn:
        K.ridge((-e, -e + t / 2, h + 0.02), (e, -e + t / 2, h + 0.02))
        K.ridge((e - t / 2, -e, h + 0.02), (e - t / 2, b0, h + 0.02))
    for y in gate:
        K.box('pale', (0.13, 0.11, 0.62), (-e + t / 2, y, 0.31))
    K.box('timber', (0.12, gate[1] - gate[0] + 0.24, 0.06), (-e + t / 2, sum(gate) / 2, 0.64))
    # El color del dueño: el toldo de la puerta, la enseña de la torre.
    K.awning(FR, 0.16, 0.7, 0.54, 0.3, 0.1, torn=worn)
    K.banner(K.face((t0, c[1], 0), LEFT), 0, 0.93, 0.18, 0.2 if worn else 0.4, off=0.12)
    K.paving(-0.7, 0.2, -0.42, 0.1, skip=0.6)
    # El olivo.
    ox, oy = 0.42, -0.4
    K.bar('timber', (ox, oy, 0), (ox - 0.03, oy + 0.02, 0.4), 0.05, r2=0.035)
    if worn:
        kit.SOOT += [(0.3, b0 + 0.1, zw + 0.15, 0.3), (0.05, b0, zw, 0.2)]
        for d in ((0.2, 0.1), (-0.18, 0.05), (0.02, -0.2)):
            K.bar('char', (ox - 0.03, oy + 0.02, 0.38), (ox + d[0], oy + d[1], 0.66), 0.022)
        K.crack(FR, -0.12, 0.02, 0.84, 0.03)
        K.rubble(0.2, 0.0, 0.26, 40, ('stone', 'tile', 'tile', 'char'), 0.1)
        K.rubble(-0.3, -0.92, 0.07, 14, ('stone', 'tile'), 0.05)
        return K
    for i in range(46):
        a, d = K.rnd.uniform(0, 6.28), math.sqrt(K.rnd.random()) * 0.24
        z = 0.52 + K.rnd.uniform(-0.08, 0.2) * (1 - d / 0.3)
        K.blob('olive', K.rnd.uniform(0.06, 0.1), (ox + math.cos(a) * d, oy + math.sin(a) * d, z), 0.8, tint=K.rnd.uniform(0.1, 1) * (0.4 + z))
    K.chimney(0.66, 0.6, zw * 0.9, zw + rise + 0.12, 0.2)
    K.barrel(-0.18, 0.1)
    K.amphora(0.7, 0.08)
    K.amphora(0.6, 0.12, 0.85)
    K.garden(-0.66, -0.2, -0.76, -0.54)
    return K


kit_extra.EXTRA.setdefault('uva', lambda: kit.rich('uva', '#3a2342', '#5d3c63'))
kit_extra.EXTRA.setdefault('olive', lambda: kit.rich('olive', '#4e5a34', '#8f9a68', grain=16))


# ── El daño de la casa ──

class _Broken(Kit):
    """Intercepta el tejado y el hastial de la casa dañada de `town.py`: la mitad de delante se ha caído."""

    CUT = 0.62  # cuánto falta de la cumbrera, desde el frente

    def gable_roof(self, c, span, length, z, rise, axis='Y', **kw):
        if axis != 'Y':
            kw['holes'] = [(-0.5, 0.42, 0.26, 0.34)]
            return super().gable_roof(c, span, length, z, rise, axis, **kw)
        y0 = c[1] - length / 2
        cut = y0 + self.CUT
        kw.update(sag=0.1, holes=[(0.72, 0.62, 0.24, 0.3)])
        super().gable_roof((c[0], (cut + y0 + length) / 2), span, y0 + length - cut, z, rise, axis, over=0.09, **kw)
        # Lo de dentro, a la vista: el piso quemado y las tejas que cayeron.
        x0, x1 = c[0] - span / 2, c[0] + span / 2
        self.block(x0 - 0.01, x1 + 0.01, y0 - 0.01, cut + 0.1, z - 0.02, z + 0.014, 'ash')
        old, self.pre = self.pre, Matrix.Translation((0, 0, z))
        self.rubble(c[0], y0 + 0.36, 0.3, 46, ('tile', 'tile', 'char', 'char', 'plaster'), 0.17)
        self.pre = old
        # El hastial del fondo de lo que queda, negro, y los pares quemados: de cada par falta más cuanto más adelante.
        self.gable(self.face((c[0], cut + 0.05, 0), RIGHT), span, z, rise * 0.96, mat='dark')
        top = Vector((c[0], 0, z + rise))
        for y, l, r in ((cut - 0.12, 1.0, 0.8), (cut - 0.3, 0.92, 0.36), (cut - 0.47, 0.5, 0.2), (y0 + 0.02, 0.3, 0.62)):
            for s, q in ((-1, l), (1, r)):
                foot = Vector((c[0] + s * (span / 2 + 0.06), y, z - 0.08))
                self.beam('char', foot, foot.lerp(Vector((top.x, y, top.z)), q), 0.05, tint=self.rnd.uniform(0.2, 1))
        self.beam('char', (c[0], cut + 0.1, z + rise - 0.03), (c[0] + 0.02, y0 + 0.24, z + rise - 0.16), 0.055)

    def gable(self, F, w, z, rise, thick=0.05, mat='plaster'):
        if mat == 'plaster' and abs(F.translation.y + 0.7) < 0.01:
            # Del hastial de delante quedan dos muñones.
            self.add(mat, [(-w / 2, 0, z), (w / 2, 0, z), (w * 0.3, 0, z + rise * 0.34), (w * 0.2, 0, z + rise * 0.13), (w * 0.02, 0, z + rise * 0.2), (-w * 0.12, 0, z + 0.03), (-w * 0.38, 0, z + rise * 0.2)],
                     [tuple(range(7))], F)
            return
        super().gable(F, w, z, rise, thick, mat)

    def timbering(self, F, w, z0, z1, posts, holes=(), rise=0.0, brace=True):
        front = abs(F.translation.y + 0.7) < 0.01
        super().timbering(F, w, z0, z1, posts, holes, 0.0 if front else rise, brace)


def house_worn():
    old = town.Kit
    town.Kit = _Broken
    try:
        K = town._house(2, 0, 'worn')
    finally:
        town.Kit = old
    # Lo que cayó hacia fuera: un paño de tejas entero junto al muro y dos vigas.
    K.beam('char', (0.02, -0.84, 0.03), (0.5, -0.72, 0.62), 0.055)
    K.beam('char', (-0.32, -0.5, 0.03), (-0.08, -0.3, 0.55), 0.05)
    K.rubble(0.3, -0.81, 0.09, 26, ('tile', 'tile', 'tile', 'stone'), 0.12)
    return K


# ── La ruina del mercado ──

def market_ruin(f, v, state='ruin', flags=True):
    """La lonja, reconocible en su ruina: el poyo de piedra, los postes del fondo con sus dinteles, un cuarto del
    tejado todavía colgado de ellos y, delante, el pabellón a rayas caído de lo alto."""
    K = Kit(311)
    rnd = K.rnd
    K.paving(-0.92, 0.92, -0.92, 0.92, skip=0.9, size=1.2)
    c, half, zp, rise = 0.36, 0.48, 0.92, 0.66
    kit.SOOT += [(0.5, 0.5, 0.2, 0.5), (0.8, 0.5, 1.0, 0.3)]
    K.block(c - half, c + half, c - half, c + half, 0, 0.05, 'ash')
    K.masonry(K.face((c - half, c, 0), LEFT), 2 * half, 0, 0.07, mat='pale')
    K.masonry(K.face((c, c - half, 0), RIGHT), 2 * half, 0, 0.07, mat='pale')
    q = half - 0.06
    # Los postes: los del fondo, enteros; los de delante, tocones.
    tall = {(2, 2): zp, (2, 1): zp, (1, 2): zp, (0, 2): zp * 0.94, (2, 0): zp * 0.6, (0, 1): 0.34, (0, 0): 0.5, (1, 0): 0.2}
    for (i, j), h in tall.items():
        x, y = c - q + q * i, c - q + q * j
        K.box('pale', (0.12, 0.12, 0.12), (x, y, 0.1))
        lean = 0 if h > 0.8 else rnd.uniform(-0.05, 0.05)
        K.beam('char', (x, y, 0.1), (x + lean, y - lean, h), 0.08, tint=rnd.uniform(0.3, 1))
    K.beam('char', (c + q, c + q + 0.06, zp), (c - q - 0.06, c + q, zp - 0.05), 0.09)
    K.beam('char', (c + q, c + q + 0.06, zp), (c + q, c - 0.1, zp), 0.09)
    K.beam('char', (c + q, c - 0.12, zp - 0.02), (c + q - 0.05, c - q - 0.06, 0.2), 0.07)
    # El muro del fondo, roto a escalones.
    K.shell(c - half, c + half, c - half, c + half, town._profile(rnd, 1.0, l=[0.15, 0.3, 0.62, 0.7], r=[0.5, 0.36, 0.7, 0.7]), 0.08)
    # Lo que cuelga del tejado: los dos faldones del rincón del fondo, vistos por dentro, y sus pares pelados.
    apex, h2, z0 = Vector((c + 0.02, c + 0.04, zp + rise * 0.86)), half + 0.16, zp - 0.16
    corner = Vector((c + h2, c + h2, z0))
    for p, sty in ((Vector((c - h2 * 0.5, c + h2, z0)), 1), (Vector((c + h2, c - h2 * 0.1, z0)), 0)):
        n = 6
        for i in range(n + 1):
            foot = corner.lerp(p, i / n)
            reach = (1.0, 0.92, 0.98, 0.7, 0.86, 0.5, 0.62)[i]
            K.beam('char', foot, foot.lerp(apex, reach), 0.042, tint=rnd.uniform(0.2, 1))
        for r in range(5):
            a, b = corner.lerp(apex, 0.05 + r * 0.13), p.lerp(apex, 0.05 + r * 0.13)
            k = max(3, int((b - a).length / 0.085))
            for i in range(k):
                if rnd.random() < 0.18 + 0.13 * r:
                    continue
                m = a.lerp(b, (i + 0.5) / k)
                up = (apex - m).normalized()
                along = (b - a).normalized()
                F = kit.frame(m, along, up, along.cross(up))
                K.box('shingle', (0.078, 0.18, 0.022), (0, 0.03, 0.03), rnd.gauss(0, 0.08), M=F, tint=min(1, max(0, rnd.gauss(0.4, 0.2))))
    # El pabellón, caído de lo alto a la plaza, volcado sobre su armazón.
    K.pre = Matrix.Translation((-0.3, -0.3, 0.1)) @ Matrix.Rotation(0.5, 4, 'Z') @ Matrix.Rotation(-0.62, 4, 'Y')
    town._tent(K, 0, 0.2, 0.05, 0.32)
    K.block(-0.17, 0.17, -0.17, 0.17, -0.06, 0.05, 'char')
    K.pre = None
    # El resto del tejado, en el suelo de la lonja.
    K.rubble(c - 0.1, c - 0.12, 0.36, 90, ('shingle', 'shingle', 'shingle', 'char', 'char'), 0.2)
    for a, b in (((0.0, 0.1, 0.05), (0.5, 0.42, 0.5)), ((0.3, -0.1, 0.04), (0.5, 0.45, 0.34)), ((-0.1, 0.55, 0.04), (0.3, 0.3, 0.3))):
        K.beam('char', a, b, 0.055)
    # Un paño de tablilla que cayó entero y quedó apoyado en el poste de la izquierda.
    K.wear, K.tone = 0.8, 0.55
    K.slope((c - half - 0.06, c + 0.2, 0.06), (0, 1, 0), (0.36, 0.0, 0.72), 0.5, 0.36, 'shingle')
    K.wear = 0
    # Los puestos: uno, un armazón vencido; del otro, el mostrador.
    for x, y, nn, whole in ((-0.62, 0.5, LEFT, True), (0.5, -0.62, RIGHT, False)):
        F = K.face((x, y, 0), nn)
        w, d = 0.56, 0.34
        for s, e, h in ((-1, -1, 0.84), (1, -1, 0.7), (-1, 1, 0.5), (1, 1, 0.2)):
            h *= 1 if whole else 0.45
            K.beam('char', F @ Vector((s * w / 2, e * d / 2, 0)), F @ Vector((s * w / 2 + 0.07, e * d / 2 + 0.04, h)), 0.04)
        for i in range(5):
            K.box('plank' if i % 2 else 'char', (w / 5 - 0.012, 0.03, (0.3, 0.2, 0.27, 0.1, 0.24)[i]), (-w / 2 + (i + 0.5) * w / 5, d / 2, 0.12), rnd.uniform(-0.1, 0.1), M=F, axis='Y')
        for t in range(5):
            a, zz = -w * 0.42 + t * w * 0.17, 0.05 + 0.04 * math.sin(t * 2.1)
            K.add('cream' if t % 2 else 'cloth', [(a, d * 0.1, zz + 0.2), (a + w * 0.17, d * 0.1, zz + 0.18), (a + w * 0.17, d * (0.8 + 0.1 * (t % 3)), zz), (a, d * (0.75 + 0.1 * (t % 2)), zz)], [(0, 1, 2, 3)], F, tint=0.5)
    K.tipped(-0.72, -0.1, 2.2, lambda: K.barrel(0, 0))
    K.tipped(0.05, -0.72, 0.4, lambda: K.wheel((0, 0, 0), 0.16, (1, 0, 0)), 0.03)
    K.rubble(-0.55, -0.6, 0.25, 16, ('stone', 'plank', 'char', 'clay'), 0.03)
    return K


# ── La puerta de entrada ──

def _house(which, state):
    """Los estados de una casa nueva. `ok` y `worn` son suyos; las obras y la ruina, APROXIMADOS: los de la casa de hoy
    con otra semilla (otros sillares y otros escombros), sólo para medir el peso."""
    seed = HOUSES.index(which)
    if which == 'hoy':
        return house_worn() if state == 'worn2' else town._house(2, 0, state)
    if state in ('ok', 'worn'):
        return {'corredor': _corredor, 'parra': _parra, 'palomar': _palomar}[which](state)
    return town._house(2, seed, state)


def sprite(kind, state='ok', tile=None, weather=0.0, swap=False):
    """(color, máscara, sombra, origen) de `kind`: una de `HOUSES`, 'city' o 'market' ('worn2' y 'ruin2' son las
    propuestas), con el aspecto dado. Con el de fábrica, la casa de hoy sale igual que la de `town.sprite`."""
    with look(tile, weather, swap):
        if kind in HOUSES:
            real = town.BUILD['house']
            town.BUILD['house'] = lambda f, v, s: _house(kind, s)
            try:
                return town.sprite('house', 2, state=state)
            finally:
                town.BUILD['house'] = real
        if kind == 'market' and state == 'ruin2':
            real = town.BUILD['market']
            town.BUILD['market'] = market_ruin
            try:
                return town.sprite('market', 2, state='ruin', flags=False)
            finally:
                town.BUILD['market'] = real
        k, f, _ = town.ATLASES[kind]
        return town.sprite(k, f, state=state, flags=False)
