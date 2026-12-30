"""El paso del tiempo de los edificios (SPEC-BUILDING-VARIANTS §4.3): la teja vieja y el desgaste de la piedra.

`TILES` da el tono de la teja, uno por edificio y todos menos saturados que la teja nueva. `weather` ensucia un material
ya hecho y `damp` mide, por vértice, lo cerca que cada muro tiene algo que vuele encima, que es donde chorrea. Lo aplica
`Kit.flush`; nada de esto gasta el azar de los modelos, así que no mueve ninguna pieza.
"""
import bpy
from mathutils import Vector
from mathutils.bvhtree import BVHTree

import scene as S
from models.kit import UP, _g, _mix, _node, _ramp

# Las tejas: material → (oscuro, claro) de cada tono.
TILES = {
    'suave': {'tile': ('#75402a', '#c07d58'), 'tileD': ('#643420', '#713d28')},
    'roja': {'tile': ('#6d3829', '#b87055'), 'tileD': ('#5c2e20', '#693626')},
    'rosada': {'tile': ('#7d483a', '#c78f78'), 'tileD': ('#653d32', '#72473b')},
    'tostada': {'tile': ('#704932', '#ba8962'), 'tileD': ('#5c3824', '#69422b')},
    'vieja': {'tile': ('#6e4a35', '#bc8c5c'), 'tileD': ('#553a2b', '#624534')},
}
STONE = ('stone', 'pale', 'mortar', 'ashlar', 'ashlarC', 'dun', 'dunC', 'dunP', 'brick')
WEATHERED = STONE + ('plaster', 'tile', 'shingle', 'slate')
MOSS = (2.6, 0.32)
# La piedra de una obra acaba de ponerse: casi sin desgaste.
FRESH = 0.35


def amount(state):
    """Cuánto desgaste lleva un estado."""
    return FRESH if state.startswith('site') else 1.0


def weather(m, name, amt, moss=MOSS):
    """Añade a un material de `kit.rich` el desgaste: sillares de tono variado, humedad bajo lo que vuela y verdín.
    `amt`, de 0 a 1; `moss`: lo deprisa que el verdín se acaba al subir y cuánto cubre la cara de sombra."""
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
        n = _node(nt, 'ShaderNodeTexNoise', Scale=scale, Detail=detail)
        v = pos
        if stretch:
            mp = nt.nodes.new('ShaderNodeMapping')
            mp.inputs['Scale'].default_value = stretch
            nt.links.new(pos, mp.inputs['Vector'])
            v = mp.outputs[0]
        nt.links.new(v, n.inputs['Vector'])
        return n.outputs[0]

    def ramp(src, a, b):
        return _ramp(nt, src, [(a, _g(0)), (b, _g(1))])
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
        col = _mix(nt, 'MULTIPLY', 0.62 * amt, col, r.outputs[0])
    if stone or name == 'plaster':
        # Chorreras bajo cornisas y aleros: `damp` dice cuánto tiene encima, a menos de 0,6 tiles, cada punto.
        streak = ramp(noise(1.0, (13, 13, 1.3)), 0.4, 0.66)
        wet = math_('MULTIPLY', math_('MULTIPLY', streak, attr('damp')), (1.0 if stone else 0.7) * amt, True)
        col = _mix(nt, 'MULTIPLY', wet, col, S.hex_rgb('#6f6b5a') + (1,))
        # Verdín: al pie, y algo más en la cara de sombra.
        foot = math_('SUBTRACT', 1.0, math_('MULTIPLY', sep.outputs[2], moss[0] if stone else moss[0] + 0.8), True)
        shade = math_('MULTIPLY', math_('LESS_THAN', nor.outputs[1], -0.5), moss[1] if stone else moss[1] * 0.3)
        green = math_('MULTIPLY', math_('ADD', math_('MULTIPLY', foot, 0.85), shade), ramp(noise(5.5, None, 6.0), 0.43, 0.55))
        col = _mix(nt, 'MIX', math_('MULTIPLY', green, 0.74 * amt, True), col, S.hex_rgb('#5c6a2e') + (1,))
    if name in ('tile', 'shingle', 'slate'):
        # Líquenes y suciedad a manchas, no teja a teja.
        spots = math_('MULTIPLY', ramp(noise(3.1, None, 6.0), 0.52, 0.66), 0.34 * amt)
        col = _mix(nt, 'MIX', spots, col, S.hex_rgb('#6f6844' if name == 'tile' else '#5f6440') + (1,))
    nt.links.new(col, target)
    return m


def damp(objs):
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
