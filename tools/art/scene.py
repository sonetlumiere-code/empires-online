"""La escena fija de ADR-054 §2: cámara, luz y los tres pases (color, sombra y máscara).

Convenciones (SPEC-WORLD-SPRITES §4.2):
- 1 unidad de Blender = 1 tile. La cámara es ortográfica, a 30° de elevación y 45° de giro,
  y un tile del suelo sale como un rombo de 128 × 64 píxeles de imagen (densidad 2).
- El suelo es el plano XY y Z sube. La cámara mira hacia +X+Y; la pantalla:
  derecha = (1, -1)/√2, abajo (hacia el espectador) = (-1, -1)/√2.
- Un modelo mira hacia su -Y local; `face(root, dir)` lo gira a una dirección de pantalla.
- La luz principal viene de la izquierda de la pantalla y de arriba; la sombra arrojada cae
  hacia la derecha (un poco hacia el fondo), como `shadow()` de apps/web/src/render/art/draw.ts.
"""
import math
import os

import bpy
import numpy as np
from mathutils import Vector

# Píxeles de imagen por unidad en horizontal: la diagonal del tile (√2) mide 128 px.
PX_PER_UNIT = 128 / math.sqrt(2)
ELEVATION = math.radians(30)
YAW = math.radians(45)

# Hacia dónde mira (ángulo en el plano XY, en grados) cada dirección de PANTALLA.
SCREEN_YAW = {'s': -135, 'sw': 180, 'w': 135, 'nw': 90, 'n': 45, 'se': -90, 'e': -45, 'ne': 0}
# El espejo de pantalla de cada dirección generada (lo que el cliente obtiene al espejar).
MIRROR = {'sw': 'se', 'w': 'e', 'nw': 'ne'}

# La luz: el sol viaja hacia la derecha de la pantalla, girado 15° hacia el fondo, y baja 48°.
SUN_ELEVATION = math.radians(48)
SUN_TOWARD_BACK = math.radians(15)

TMP = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'out', 'tmp')

_RIGHT = Vector((1, -1, 0)).normalized()
_FORWARD = Vector((1, 1, 0)).normalized()


def srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_rgb(h):
    h = h.lstrip('#')
    return tuple(srgb_to_linear(int(h[i:i + 2], 16) / 255) for i in (0, 2, 4))


def reset():
    """Escena vacía, sin nada de la configuración de fábrica."""
    global _holdout, _white
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _holdout = _white = None


def _engine(scene):
    for name in ('BLENDER_EEVEE', 'BLENDER_EEVEE_NEXT'):
        try:
            scene.render.engine = name
            return name
        except TypeError:
            continue
    raise RuntimeError('No hay EEVEE en esta versión de Blender')


def setup(width, height, ox, oy, samples=24):
    """Prepara cámara, luces, mundo y salida. El origen del mundo cae en el píxel (ox, oy),
    contado desde la esquina superior izquierda (en la esquina de píxel, no en su centro)."""
    scene = bpy.context.scene
    _engine(scene)
    r = scene.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = width, height, 100
    r.film_transparent = True
    r.filter_size = 1.2
    r.image_settings.file_format = 'PNG'
    r.image_settings.color_mode = 'RGBA'
    r.image_settings.color_depth = '8'
    r.use_compositing = False
    r.use_sequencer = False
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    scene.view_settings.exposure = 0
    scene.view_settings.gamma = 1
    scene.eevee.taa_render_samples = samples

    cam_data = bpy.data.cameras.new('cam')
    cam_data.type = 'ORTHO'
    maxdim = max(width, height)
    cam_data.ortho_scale = maxdim / PX_PER_UNIT
    cam_data.shift_x = (width / 2 - ox) / maxdim
    cam_data.shift_y = (oy - height / 2) / maxdim
    cam_data.clip_start, cam_data.clip_end = 0.1, 100
    cam = bpy.data.objects.new('cam', cam_data)
    scene.collection.objects.link(cam)
    view = Vector((math.cos(ELEVATION) * _FORWARD.x, math.cos(ELEVATION) * _FORWARD.y, -math.sin(ELEVATION)))
    cam.location = -view * 20
    cam.rotation_euler = (math.radians(90) - ELEVATION, 0, -YAW)
    scene.camera = cam

    # El sol principal, con sombras marcadas (ángulo pequeño).
    travel_h = (_RIGHT * math.cos(SUN_TOWARD_BACK) + _FORWARD * math.sin(SUN_TOWARD_BACK)).normalized()
    travel = Vector((travel_h.x * math.cos(SUN_ELEVATION), travel_h.y * math.cos(SUN_ELEVATION), -math.sin(SUN_ELEVATION)))
    sun_data = bpy.data.lights.new('sun', 'SUN')
    sun_data.energy = 3.6
    sun_data.angle = math.radians(1.5)
    sun_data.color = (1.0, 0.97, 0.9)
    sun = bpy.data.objects.new('sun', sun_data)
    sun.rotation_euler = travel.to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(sun)

    # El relleno: suave, frío, desde la derecha y el frente, sin sombras.
    fill_dir = Vector((-_RIGHT.x * 0.7 + _FORWARD.x * 0.7, -_RIGHT.y * 0.7 + _FORWARD.y * 0.7, -0.6)).normalized()
    fill_data = bpy.data.lights.new('fill', 'SUN')
    fill_data.energy = 0.35
    fill_data.color = (0.85, 0.9, 1.0)
    fill_data.use_shadow = False
    fill = bpy.data.objects.new('fill', fill_data)
    fill.rotation_euler = fill_dir.to_track_quat('-Z', 'Y').to_euler()
    scene.collection.objects.link(fill)

    world = bpy.data.worlds.new('world')
    world.use_nodes = True
    bg = world.node_tree.nodes.get('Background')
    bg.inputs['Color'].default_value = (0.42, 0.45, 0.5, 1)
    bg.inputs['Strength'].default_value = 0.42
    scene.world = world

    # El suelo que recoge la sombra: blanco mate, sólo visible en el pase de sombra.
    bpy.ops.mesh.primitive_plane_add(size=30)
    ground = bpy.context.active_object
    ground.name = 'eo_ground'
    gm = bpy.data.materials.new('eo_ground')
    gm.use_nodes = True
    p = gm.node_tree.nodes['Principled BSDF']
    p.inputs['Base Color'].default_value = (1, 1, 1, 1)
    p.inputs['Roughness'].default_value = 1
    _set(p, ('Specular IOR Level', 'Specular'), 0)
    ground.data.materials.append(gm)
    ground.hide_render = True

    os.makedirs(TMP, exist_ok=True)
    return scene


def _set(node, names, value):
    for n in names:
        if n in node.inputs:
            node.inputs[n].default_value = value
            return


def material(name, hex_color, rough=0.85, noise=None, noise_scale=40.0, emission=None):
    """Un material mate. `noise` = (color2, mezcla): grano procedural entre dos tonos."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes['Principled BSDF']
    p.inputs['Roughness'].default_value = rough
    _set(p, ('Specular IOR Level', 'Specular'), 0.15)
    c1 = hex_rgb(hex_color) + (1,)
    if noise is None:
        p.inputs['Base Color'].default_value = c1
    else:
        c2_hex, amount = noise
        tex = nt.nodes.new('ShaderNodeTexNoise')
        tex.inputs['Scale'].default_value = noise_scale
        tex.inputs['Detail'].default_value = 3
        ramp = nt.nodes.new('ShaderNodeValToRGB')
        ramp.color_ramp.elements[0].position = 0.5 - amount / 2
        ramp.color_ramp.elements[1].position = 0.5 + amount / 2
        ramp.color_ramp.elements[0].color = c1
        ramp.color_ramp.elements[1].color = hex_rgb(c2_hex) + (1,)
        nt.links.new(tex.outputs['Fac'], ramp.inputs['Fac'])
        nt.links.new(ramp.outputs['Color'], p.inputs['Base Color'])
    m['eo_base'] = hex_color
    return m


# El gris neutro claro de las zonas de máscara en el pase de color (SPEC §4.4).
MASK_GRAY = '#c4c4c4'


def mask_material(name='eo_mask'):
    m = material(name, MASK_GRAY, rough=0.9)
    m['eo_mask'] = True
    return m


def assign(obj, mat):
    obj.data.materials.clear()
    obj.data.materials.append(mat)
    return obj


def face(root, direction):
    """Gira un modelo (que mira a su -Y) hacia una dirección de pantalla."""
    root.rotation_euler.z = math.radians(SCREEN_YAW[direction] + 90)


# ── Los pases ──

_holdout = None
_white = None


def _special_materials():
    global _holdout, _white
    if _holdout is None:
        _holdout = bpy.data.materials.new('eo_holdout')
        _holdout.use_nodes = True
        nt = _holdout.node_tree
        nt.nodes.clear()
        out = nt.nodes.new('ShaderNodeOutputMaterial')
        h = nt.nodes.new('ShaderNodeHoldout')
        nt.links.new(h.outputs[0], out.inputs['Surface'])
        _white = bpy.data.materials.new('eo_white')
        _white.use_nodes = True
        nt = _white.node_tree
        nt.nodes.clear()
        out = nt.nodes.new('ShaderNodeOutputMaterial')
        e = nt.nodes.new('ShaderNodeEmission')
        e.inputs['Color'].default_value = (1, 1, 1, 1)
        nt.links.new(e.outputs[0], out.inputs['Surface'])
    return _holdout, _white


def model_objects():
    return [o for o in bpy.context.scene.objects if o.type == 'MESH' and o.name != 'eo_ground' and not o.hide_render]


def has_mask():
    return any(s.material is not None and s.material.get('eo_mask') for o in model_objects() for s in o.material_slots)


def _render_array(tag):
    scene = bpy.context.scene
    path = os.path.join(TMP, f'{tag}.png')
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = 'Non-Color'
    w, h = img.size
    a = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]
    bpy.data.images.remove(img)
    return np.clip(np.rint(a * 255), 0, 255).astype(np.uint8)


def render_color():
    return _render_array('color')


def render_mask(color):
    """La máscara: la luminancia del pase de color, con el alfa = la cobertura de las piezas
    marcadas (las demás tapan como un recorte, holdout). Devuelve None si no hay máscara."""
    if not has_mask():
        return None
    holdout, white = _special_materials()
    saved = []
    for o in model_objects():
        for i, s in enumerate(o.material_slots):
            saved.append((s, s.material))
            s.material = white if (s.material is not None and s.material.get('eo_mask')) else holdout
    try:
        cov = _render_array('mask')
    finally:
        for s, m in saved:
            s.material = m
    lum = np.rint(0.299 * color[..., 0] + 0.587 * color[..., 1] + 0.114 * color[..., 2]).astype(np.uint8)
    out = np.zeros_like(color)
    out[..., 0] = out[..., 1] = out[..., 2] = lum
    out[..., 3] = np.minimum(cov[..., 3], color[..., 3])
    out[out[..., 3] == 0] = 0
    return out


def render_shadow():
    """La sombra arrojada: el suelo blanco con sólo el sol, el modelo invisible para la cámara.
    Devuelve píxeles negros con alfa = cobertura de la sombra."""
    scene = bpy.context.scene
    ground = bpy.data.objects['eo_ground']
    fill = bpy.data.objects['fill']
    bg = scene.world.node_tree.nodes['Background']
    strength = bg.inputs['Strength'].default_value
    objs = model_objects()
    ground.hide_render = False
    fill.hide_render = True
    bg.inputs['Strength'].default_value = 0
    for o in objs:
        o.visible_camera = False
    try:
        a = _render_array('shadow').astype(np.float32)
    finally:
        ground.hide_render = True
        fill.hide_render = False
        bg.inputs['Strength'].default_value = strength
        for o in objs:
            o.visible_camera = True
    lum = a[..., :3].mean(axis=2)
    lit = np.percentile(lum, 99)
    cover = np.clip(1 - lum / max(lit, 1), 0, 1)
    cover[cover < 0.04] = 0
    out = np.zeros(a.shape, dtype=np.uint8)
    out[..., 3] = np.rint(cover * 255).astype(np.uint8)
    return out
