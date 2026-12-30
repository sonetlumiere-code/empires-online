"""Los edificios v2 (muestras): casa, centro urbano y mercado, paramétricos en la huella.

`footprint` es el lado en tiles (1, 2 o 3). La planta crece con la huella, pero las piezas (tejas,
sillares, puertas, toneles) guardan casi la escala del aldeano: un edificio mayor tiene más piezas,
no piezas más grandes. A huella 1 no caben, y ahí sí encogen.

Diseño propio: arquitectura mediterránea antigua y altomedieval (domus, foro con pórtico, casa de
entramado con cubierta de teja o de paja). -X es la fachada iluminada (abajo a la izquierda de la
pantalla) y -Y la de la sombra (abajo a la derecha); lo alto va al fondo (+X, +Y).
"""
import math

import bpy
from mathutils import Matrix, Vector

import scene as S
from models import kit, patina
from models.kit import Kit, ground_material

KINDS = ('house', 'center', 'market')
# huella → (módulo de las piezas, escala de las alturas)
SCALE = {1: (0.52, 0.52), 2: (1.0, 1.0), 3: (1.12, 1.24)}
LEFT, RIGHT = (-1, 0, 0), (0, -1, 0)
STATES = ('site', 'site2', 'site3', 'ok', 'worn', 'ruin')


def _profile(rnd, scale, **sides):
    """La función de alturas de `Kit.shell`: interpola la lista de cada lado y la rompe a escalones."""
    jag = {k: [rnd.uniform(-0.07, 0.07) for _ in range(16)] for k in sides}

    def height(side, q):
        a = sides.get(side)
        if not a:
            return 0.0
        t = q * (len(a) - 1)
        i = min(int(t), len(a) - 2)
        v = a[i] + (a[i + 1] - a[i]) * (t - i)
        return max(0.0, v + jag[side][min(15, int(q * 16))] * min(1, v * 4)) * scale
    return height


def _roof_flag(K, flags, *args):
    """La bandera de lo alto; sin `flags`, sólo su mástil (mismo azar, para que nada más cambie)."""
    kept = [len(q) for q in K.data.get('cloth', ((), (), ()))]
    K.flag(*args)
    if not flags:
        for q, n in zip(K.data['cloth'], kept):
            del q[n:]


def _ground(kind, f):
    half = f / 2 * (0.99 if f > 1 else 1.1)
    soft = 0.17 * (0.6 if f == 1 else 1)
    colors = ('#ad9058', '#d8bd84') if kind != 'market' else ('#b09868', '#d6c08f')
    mat = ground_material('ground', *colors, half, soft)
    bpy.ops.mesh.primitive_plane_add(size=half * 2.7, location=(0, 0, 0.003))
    o = bpy.context.active_object
    o.name = 'kit_ground'
    o.data.materials.append(mat)
    o.visible_shadow = False


def _house(f, v, state='ok'):
    """Una casa en L: cuerpo de piedra y entramado, ala con el hastial a la luz, patio de labor.
    v = 0, cubierta de teja; v = 1, de paja. Estados: los seis de `STATES`."""
    m, hs = SCALE[f]
    k = f / 2
    K = Kit(10 * f + v, m)
    K.edge = 0.985 * k  # los escombros no salen del hueco
    if state in ('site', 'site2'):
        return _house_site(K, k, m, hs, state)
    if state == 'ruin':
        return _house_ruin(K, k, m, hs)
    raw, worn = state == 'site3', state == 'worn'
    main = 'tile' if v == 0 else 'thatch'
    K.wear = 0.75 if worn else 0.0
    # El cuerpo principal: x0..x1 × y0..y1, cumbrera de fondo a frente.
    x0, x1, y0, y1 = -0.06 * k, 0.82 * k, -0.7 * k, 0.78 * k
    zs, zw, rise = 0.5 * hs, 1.0 * hs, 0.62 * hs * (1.1 if v else 1)
    if f == 3:
        rise *= 1.12
    K.block(x0, x1, y0, y1, 0, zs)
    K.block(x0, x1, y0, y1, zs, zw, 'plaster')
    FL, FR = K.face((x0, (y0 + y1) / 2, 0), LEFT), K.face(((x0 + x1) / 2, y0, 0), RIGHT)
    wl, wr = y1 - y0, x1 - x0
    dw, dh = 0.3 * m, 0.72 * m
    # En la fachada a la luz, u = y − centro; la puerta queda en el patio, delante del ala.
    ud = (-0.42 * k) - (y0 + y1) / 2
    door = (ud - dw / 2 - 0.07 * m, ud + dw / 2 + 0.07 * m, 0, dh + 0.1 * m)
    K.masonry(FL, wl, 0, zs, [door])
    K.masonry(FR, wr, 0, zs)
    K.quoins(x0, y0, 0, zs)
    if raw:
        K.box('dark', (dw, 0.05 * m, dh), (ud, 0.03, dh / 2), M=FL)
    else:
        K.door(FL, ud, dw, dh)
    post = 3 if f == 1 else round(wr / 0.3)
    K.timbering(FR, wr, zs, zw, post, rise=0.0 if worn else rise)
    if worn:
        # Del hastial de delante quedan dos muñones.
        K.add('plaster', [(-wr / 2, 0, zw), (wr / 2, 0, zw), (wr * 0.3, 0, zw + rise * 0.34), (wr * 0.2, 0, zw + rise * 0.13), (wr * 0.02, 0, zw + rise * 0.2),
                          (-wr * 0.12, 0, zw + 0.03), (-wr * 0.38, 0, zw + rise * 0.2)], [tuple(range(7))], FR)
    elif not raw:
        K.gable(FR, wr, zw, rise)
    if not raw:
        K.gable(K.face(((x0 + x1) / 2, y1, 0), (0, 1, 0)), wr, zw, rise)
    K.timbering(FL, wl, zs, zw, round(wl / (0.3 * max(m, 0.6))), [door], brace=False)
    K.window(FR, 0.0, (zs + zw) / 2, 0.17 * m, 0.24 * m, shutters=not raw and not worn)
    if f == 3:
        for u in (-0.42, 0.42):
            K.window(FR, u, (zs + zw) / 2, 0.17 * m, 0.24 * m)
        K.window(FR, 0.0, zw + rise * 0.36, 0.13 * m, 0.18 * m, shutters=False)
    c = ((x0 + x1) / 2, (y0 + y1) / 2)
    if raw:
        K.block(x0 + 0.05, x1 - 0.05, y0 + 0.05, y1 - 0.05, zw, zw + 0.01, 'dark')
        K.truss(c, wr, wl, zw, rise, 'Y')
    elif worn:
        # Media agua se ha caído por delante: a la vista, el piso quemado, las tejas que cayeron y los pares.
        K.tone, cut = 0.42, 0.62 * k
        K.block(x0 - 0.01, x1 + 0.01, y0 - 0.01, y0 + cut + 0.1, zw - 0.02, zw + 0.014, 'ash')
        K.pre = Matrix.Translation((0, 0, zw))
        K.rubble(c[0], y0 + 0.36 * k, 0.3 * k, 46, ('tile', 'tile', 'char', 'char', 'plaster'), 0.17)
        K.pre = None
        K.half_roof(c, wr, wl, zw, rise, 'Y', cut, ((0.12 * k, 1.0, 0.8), (0.3 * k, 0.92, 0.36), (0.47 * k, 0.5, 0.2), (0.6 * k, 0.3, 0.62)), style=main, holes=[(0.72, 0.62, 0.24, 0.3)])
    else:
        K.tone = 0.42
        K.gable_roof(c, wr, wl, zw, rise, 'Y', style=main, sag=0.05)
    # El ala: hastial hacia la izquierda.
    a0, a1, b0, b1 = -0.8 * k, x0 + 0.05, 0.04 * k, 0.72 * k
    aw, ar = 0.82 * hs, 0.46 * hs
    ww, wl2 = b1 - b0, a1 - a0
    az = 0.34 * hs
    K.block(a0, a1, b0, b1, 0, az)
    K.block(a0, a1, b0, b1, az, aw, 'plaster')
    GL, GR = K.face((a0, (b0 + b1) / 2, 0), LEFT), K.face(((a0 + a1) / 2, b0, 0), RIGHT)
    K.masonry(GL, ww, 0, az)
    K.masonry(GR, wl2, 0, az)
    K.quoins(a0, b0, 0, az)
    K.timbering(GL, ww, az, aw, 3 if f < 3 else 4, rise=ar)
    if not raw:
        K.gable(GL, ww, aw, ar)
    K.timbering(GR, wl2, az, aw, 3 if f < 3 else 4, brace=False)
    K.window(GL, 0.0 if f < 3 else 0.17, (az + aw) / 2 + 0.02, 0.16 * m, 0.22 * m, shutters=not raw)
    if f == 3:
        K.window(GL, -0.3, (az + aw) / 2 + 0.02, 0.16 * m, 0.22 * m)
    wc, wlen = ((a0 + x1 * 0.6) / 2, (b0 + b1) / 2), x1 * 0.6 - a0
    if raw:
        K.block(a0 + 0.05, a1, b0 + 0.05, b1 - 0.05, aw, aw + 0.01, 'dark')
        K.truss(((a0 + x0) / 2, wc[1]), ww, x0 - a0, aw, ar, 'X', over=0.06)
    else:
        K.tone = 0.66
        K.gable_roof(wc, ww, wlen, aw, ar, 'X', style='tile', sag=0.02, holes=[(-0.5, 0.42, 0.26, 0.34)] if worn else ())
    if raw:
        K.scaffold(K.face((x0, y0 + 0.33 * k, 0), LEFT), 0.62 * k, 1.32 * hs, (0.52 * hs, 1.0 * hs), 0.2, ladder=-0.1 * k)
        K.scaffold(FR, wr, 1.32 * hs, (0.52 * hs, 1.0 * hs), 0.17)
        K.ashlar(-0.62 * k, -0.3 * k, 6)
        K.lumber(-0.6 * k, -0.68 * k, -0.6, 0.5 * m)
        # Las tejas, en pilas, listas para subir.
        for q in range(3):
            for r in range(5):
                K.box('tile', (0.1 * m, 0.13 * m, 0.024 * m), ((-0.82 + 0.13 * q) * k, -0.08 * k, (0.014 + 0.028 * r) * m), K.rnd.uniform(-0.08, 0.08))
        K.barrel(-0.36 * k, -0.12 * k, 0.9)
        return K
    # El color del dueño: el toldo de la puerta y una enseña en el hastial del ala.
    K.awning(FL, ud, dh + 0.13 * m, 0.56 * m, 0.34 * m, 0.11 * m, torn=worn)
    K.banner(GL, 0, aw + ar * 0.62, 0.17 * m, (0.24 if worn else 0.4) * m)
    chx, chy = x0 + wr * 0.66, y0 + wl * 0.3
    if worn:
        _house_damage(K, k, m, hs, FL, FR, GL, GR, x0, x1, y0, y1, a0, b0, zs, zw, rise, az, aw, chx, chy)
        return K
    K.chimney(chx, chy, zw * 0.9, zw + rise + 0.2 * m)
    # Enseres: leña contra el hastial, toneles junto a la puerta, huerto con valla.
    K.woodpile(FR, 0.16 * k, 0.42 * k + 0.1 * m, 4 if f > 1 else 3, 0.2)
    K.barrel(a0 + 0.24 * k, b0 - 0.14 * m)
    K.barrel(a0 + 0.24 * k + 0.2 * m, b0 - 0.13 * m, 0.85)
    if f > 1:
        K.crate(x0 - 0.13 * m, y0 + 0.04 * k, 0.19, 0.2)
        K.sack(-0.33 * k, b0 - 0.12 * m)
        gx0, gx1, gy0, gy1 = -0.86 * k, -0.46 * k, -0.86 * k, -0.36 * k
        K.garden(gx0 + 0.06, gx1, gy0 + 0.06, gy1)
        K.fence((gx0, gy1 + 0.05), (gx0, gy0))
        K.fence((gx0, gy0), (gx1 + 0.05, gy0))
        K.amphora(x1 - 0.1 * m, y0 - 0.12 * m)
        K.amphora(x1 - 0.26 * m, y0 - 0.1 * m, 0.85)
    if f == 3:
        K.cart(-0.14 * k, -0.86 * k, 0.15)
        K.barrel(a0 + 0.24 * k + 0.1 * m, b0 - 0.32 * m, 0.95)
        K.paving(-0.42 * k, x0 - 0.05, -0.62 * k, -0.2 * k, skip=0.5)
    return K


def _house_damage(K, k, m, hs, FL, FR, GL, GR, x0, x1, y0, y1, a0, b0, zs, zw, rise, az, aw, chx, chy):
    """Lo que hace dañada a la casa: fuego en el tejado, grietas, chimenea rota y enseres por el suelo."""
    kit.SOOT += [(x0 + 0.14 * k, -0.27 * k, zw + rise * 0.42, 0.3 * m), ((x0 + x1) / 2, y0, zw + 0.02, 0.25 * m), (-0.55 * k, b0 + 0.12 * k, aw + 0.12 * m, 0.17 * m)]
    K.wear = 0
    # La chimenea, partida y sin remate.
    w = 0.24 * m
    K.block(chx - w / 2, chx + w / 2, chy - w / 2, chy + w / 2, zw * 0.9, zw + rise * 0.86)
    for o, n in (((chx - w / 2, chy, 0), LEFT), ((chx, chy - w / 2, 0), RIGHT)):
        K.masonry(K.face(o, n), w, zw * 0.9, zw + rise + 0.04 * m, size=0.8, top=lambda u: zw + rise * 0.92 + u * 0.5)
    K.crack(FR, -0.26 * k, 0.02, zw * 0.98, 0.034)
    K.crack(GL, 0.2 * k, 0.02, aw * 1.05, 0.034)
    K.crack(GR, 0.1 * k, 0.0, aw * 0.8, 0.028)
    # Tablas clavadas en cruz en la ventana.
    for a in (-0.5, 0.45):
        K.box('plank', (0.4 * m, 0.02 * m, 0.05 * m), (0, 0.07 * m, (zs + zw) / 2), a, M=FR, axis='Y')
    K.rubble(x0 + 0.5 * k, y0 - 0.09 * m, 0.14 * k, 26, ('stone', 'tile', 'tile', 'mortar'), 0.1)
    # Lo que cayó hacia fuera: dos vigas y un montón de tejas junto al muro.
    K.beam('char', (0.02 * k, -0.84 * k, 0.03), (0.5 * k, -0.72 * k, 0.62 * hs), 0.055 * m)
    K.beam('char', (-0.32 * k, -0.5 * k, 0.03), (-0.08 * k, -0.3 * k, 0.55 * hs), 0.05 * m)
    K.rubble(0.3 * k, -0.81 * k, 0.09 * k, 26, ('tile', 'tile', 'tile', 'stone'), 0.12)
    K.rubble(-0.62 * k, -0.02 * k, 0.15 * k, 20, ('stone', 'tile', 'tile'), 0.07)
    K.rubble(-0.2 * k, -0.62 * k, 0.16 * k, 16, ('tile', 'tile', 'char'), 0.05)
    K.tipped(-0.44 * k, -0.24 * k, 2.6, lambda: K.barrel(0, 0))
    K.tipped(0.62 * k, y0 - 0.1 * m, -0.3, lambda: K.amphora(0, 0), 0.07)
    K.barrel(-0.3 * k, b0 - 0.14 * m, 0.85)
    K.crate(-0.34 * k, -0.8 * k, 0.19, 0.9)
    # El huerto pisoteado y la valla rota.
    for j in range(3):
        K.box('soil', (0.34 * k, 0.09 * m, 0.03 * m), (-0.63 * k, (-0.73 + 0.14 * j) * k, 0.012))
    K.blob('green', 0.045 * m, (-0.72 * k, -0.59 * k, 0.04 * m), 0.8)
    K.fence((-0.86 * k, -0.62 * k), (-0.86 * k, -0.86 * k))
    for a, b, h in (((-0.86, -0.3), (-0.72, -0.4), 0.03), ((-0.7, -0.88), (-0.42, -0.84), 0.03), ((-0.86, -0.42), (-0.84, -0.36), 0.2)):
        K.beam('timber', (a[0] * k, a[1] * k, 0.02), (b[0] * k, b[1] * k, h * m), 0.04 * m)


def _house_site(K, k, m, hs, state):
    """La obra: el replanteo con los cimientos (`site`) y los muros a media altura con andamio (`site2`)."""
    x0, x1, y0, y1 = -0.06 * k, 0.82 * k, -0.7 * k, 0.78 * k
    a0, b0, b1 = -0.8 * k, 0.04 * k, 0.72 * k
    rnd = K.rnd
    if state == 'site':
        # Las zanjas, oscuras, con la primera hilada puesta sólo en parte.
        t = 0.13 * m
        for bx in ((x0, x1, y0, y0 + t), (x0, x1, y1 - t, y1), (x0, x0 + t, y0, y1), (x1 - t, x1, y0, y1), (a0, x0, b0, b0 + t), (a0, x0, b1 - t, b1), (a0, a0 + t, b0, b1)):
            K.block(bx[0], bx[1], bx[2], bx[3], 0, 0.014, 'soil')
        low = _profile(rnd, hs, l=[0.12, 0.13, 0.24, 0.24], r=[0.13, 0.23, 0.24], L=[0.02, 0.02, 0.12, 0.13], R=[0.02, 0.1, 0.11])
        K.shell(x0, x1, y0, y1, low, 0.1)
        K.shell(a0, x0, b0, b1, _profile(rnd, hs, r=[0.02, 0.1, 0.13], L=[0.0, 0.1, 0.11], R=[0.0, 0.0]), 0.1)
        e = 0.07 * m
        K.rope([(x0 - e, y0 - e), (x1 + e, y0 - e), (x1 + e, y1 + e), (a0 - e, y1 + e), (a0 - e, b0 - e), (x0 - e, b0 - e)], 0.2)
        K.ashlar(-0.7 * k, -0.4 * k, 7)
        K.ashlar(-0.4 * k, -0.62 * k, 5)
        K.lumber(0.3 * k, -0.2 * k, 0.3, 0.55 * m, 6)
        # El montón de tierra de las zanjas, con su pala, y la argamasa.
        K.lathe('soil', [(0.2 * m, 0), (0.15 * m, 0.07 * m), (0.05 * m, 0.13 * m), (0.01, 0.14 * m)], (-0.44 * k, -0.16 * k, 0), 11)
        K.beam('plank', (-0.44 * k, -0.16 * k, 0.1 * m), (-0.36 * k, -0.24 * k, 0.42 * m), 0.024 * m)
        K.barrel(-0.74 * k, -0.74 * k, 0.9)
        return K
    K.block(x0, x1, y0, y1, 0, 0.02, 'soil')
    K.block(a0, x0, b0, b1, 0, 0.02, 'soil')
    K.shell(x0, x1, y0, y1, _profile(rnd, hs, l=[0.62, 0.62, 0.78, 0.8], r=[0.6, 0.72, 0.8], L=[0.5, 0.46, 0.0, 0.0, 0.42, 0.55, 0.6, 0.6], R=[0.5, 0.36, 0.42, 0.6]), 0.1)
    K.shell(a0, x0, b0, b1, _profile(rnd, hs, r=[0.5, 0.52, 0.6], L=[0.34, 0.3, 0.5], R=[0.34, 0.24, 0.4]), 0.1)
    FR = K.face(((x0 + x1) / 2, y0, 0), RIGHT)
    K.scaffold(FR, x1 - x0, 0.95 * hs, (0.4 * hs,), 0.15, ladder=0.2 * k)
    K.scaffold(K.face((a0, (b0 + b1) / 2, 0), LEFT), b1 - b0, 0.8 * hs, (0.36 * hs,), 0.15)
    # Los pies derechos del entramado, ya plantados en el cuerpo principal.
    for x, y in ((x0 + 0.05, y1 - 0.05), (x1 - 0.05, y1 - 0.05), (x1 - 0.05, y0 + 0.4 * k), (x1 - 0.05, 0.25 * k)):
        K.beam('plank', (x, y, 0.5 * hs), (x, y, 1.05 * hs), 0.055 * m)
    K.beam('plank', (x1 - 0.05, 0.22 * k, 1.05 * hs), (x1 - 0.05, y1, 1.05 * hs), 0.055 * m)
    K.ashlar(-0.66 * k, -0.36 * k, 7)
    K.ashlar(0.3 * k, 0.1 * k, 5)
    K.lumber(-0.56 * k, -0.7 * k, -0.6, 0.6 * m, 6)
    K.barrel(-0.3 * k, -0.16 * k, 0.95)
    K.sack(-0.18 * k, -0.62 * k)
    return K


def _house_ruin(K, k, m, hs):
    """La ruina: muros rotos, la chimenea en pie, vigas quemadas y un paño de tejado caído."""
    x0, x1, y0, y1 = -0.06 * k, 0.82 * k, -0.7 * k, 0.78 * k
    a0, b0, b1 = -0.8 * k, 0.04 * k, 0.72 * k
    rnd = K.rnd
    kit.SOOT += [(0.36 * k, 0.1 * k, 0.1, 0.5 * m), (x1, 0.3 * k, 0.8 * hs, 0.3 * m), (-0.4 * k, 0.4 * k, 0.1, 0.3 * m), (0.46 * k, 0.44 * k, 1.34 * hs, 0.22 * m)]
    K.block(x0, x1, y0, y1, 0, 0.02, 'ash')
    K.block(a0, x0, b0, b1, 0, 0.02, 'ash')
    K.shell(x0, x1, y0, y1, _profile(rnd, hs, l=[0.62, 0.3, 0.42, 0.9, 1.08, 0.8, 1.0], r=[0.3, 0.72, 0.5, 0.98], L=[0.78, 0.5, 0.0, 0.0, 0.2, 0.5, 0.3], R=[0.78, 0.4, 0.14, 0.16, 0.62]), 0.1)
    K.shell(a0, x0, b0, b1, _profile(rnd, hs, r=[0.62, 0.4, 0.16, 0.3], L=[0.28, 0.5, 0.16, 0.6], R=[0.28, 0.12, 0.0, 0.18]), 0.1)
    K.quoins(x0, y0, 0, 0.62 * hs)
    K.chimney(0.52 * k, 0.5 * k, 0, 1.42 * hs, 0.26)
    # Vigas quemadas, caídas sobre los muros.
    for a, b, w in (((0.1, -0.5, 0.05), (0.72, 0.1, 0.72), 0.07), ((0.66, -0.52, 0.05), (0.2, 0.35, 0.5), 0.06), ((-0.02, 0.3, 0.5), (0.45, 0.02, 0.04), 0.06),
                    ((-0.7, 0.2, 0.05), (-0.25, 0.62, 0.5), 0.055), ((-0.5, 0.08, 0.3), (-0.36, 0.55, 0.05), 0.05), ((-0.02, -0.42, 0.0), (-0.34, -0.66, 0.03), 0.06)):
        K.beam('char', (a[0] * k, a[1] * k, a[2] * hs + 0.02), (b[0] * k, b[1] * k, b[2] * hs + 0.02), w * m, tint=rnd.uniform(0.2, 1))
    for x, y, h in ((x0 + 0.06, 0.1 * k, 0.85), (x1 - 0.1, -0.3 * k, 0.75)):
        K.beam('char', (x, y, 0), (x + 0.03, y + 0.04, h * hs), 0.07 * m)
    K.wear = 1.0
    K.slope((0.2 * k, -0.16 * k, 0.06), (0.5, 1, 0), (0.36 * k, -0.18 * k, 0.24 * hs), 0.55 * k, 0.34 * k, 'tile')
    mats = ('stone', 'stone', 'tile', 'tile', 'char', 'mortar')
    K.rubble(0.4 * k, 0.12 * k, 0.32 * k, 60, mats, 0.2)
    K.rubble(-0.42 * k, 0.36 * k, 0.24 * k, 36, mats, 0.15)
    K.rubble(-0.3 * k, -0.26 * k, 0.2 * k, 34, mats, 0.1)
    K.rubble(0.34 * k, -0.79 * k, 0.12 * k, 20, mats, 0.07)
    K.rubble(-0.62 * k, -0.62 * k, 0.22 * k, 14, mats, 0.03)
    K.tipped(-0.66 * k, -0.24 * k, 0.6, lambda: K.wheel((0, 0, 0), 0.15 * m, (1, 0, 0)), 0.03)
    K.rag((-0.2 * k, -0.5 * k), 0.62 * m, (-0.12, 0.04))
    K.fence((-0.86 * k, -0.7 * k), (-0.86 * k, -0.86 * k))
    return K


def _center(f, v, state='ok', flags=True):
    """El centro urbano: un foro en pequeño. Dos naves en L sobre un basamento, pórtico de columnas
    al patio enlosado y, en el rincón del fondo, la torre con su matacán de madera y la bandera."""
    m, hs = SCALE[f]
    k = f / 2 * 0.9  # las gradas también caben en la huella
    K = Kit(77 + f, m)
    K.roof = 'roja'
    K.tone = 0.6
    zb = 0.1 * hs
    e = 0.93 * k
    K.block(-e, e, -e, e, 0, zb)
    K.masonry(K.face((-e, 0, 0), LEFT), 2 * e, 0, zb, mat='pale')
    K.masonry(K.face((0, -e, 0), RIGHT), 2 * e, 0, zb, mat='pale')
    K.paving(-e, 0.24 * k, -e, 0.34 * k, zb, size=1.15)
    # Las gradas en los dos lados del patio.
    for F in (K.face((-e, -0.34 * k, 0), LEFT), K.face((-0.34 * k, -e, 0), RIGHT)):
        for i in range(2):
            K.box('pale', (0.62 * k, 0.09 * m * (2 - i), zb * (i + 1) / 3), (0, 0.045 * m * (2 - i), zb * (i + 1) / 6), M=F)

    # La nave derecha: cumbrera de fondo a frente, hastial a la sombra, pórtico al patio.
    x0, x1, y0, y1 = 0.24 * k, 0.88 * k, -0.86 * k, 0.5 * k
    zw, rise = zb + 1.02 * hs, 0.42 * hs
    zs = zb + 0.52 * hs
    wr = x1 - x0
    K.block(x0, x1, y0, y1, 0, zs)
    K.block(x0, x1, y0, y1, zs, zw, 'plaster')
    FR = K.face(((x0 + x1) / 2, y0, 0), RIGHT)
    FL = K.face((x0, (y0 + y1) / 2, 0), LEFT)
    dw, dh = 0.3 * m, 0.56 * m
    K.masonry(FR, wr, zb, zs)
    K.masonry(FL, y1 - y0, zb, zs)
    K.quoins(x0, y0, zb, zw)
    K.window(FR, 0, zb + 0.72 * hs, 0.18 * m, 0.26 * m)
    if f == 3:
        for u in (-0.3, 0.3):
            K.window(FR, u, zb + 0.72 * hs, 0.15 * m, 0.24 * m, shutters=False)
    K.gable(FR, wr, zw, rise)
    K.box('pale', (wr - 0.1 * m, 0.07 * m, 0.06 * m), (0, 0.035 * m, zw), M=FR)
    K.banner(FR, 0, zw + rise * 0.6, 0.2 * m, 0.46 * m if f > 1 else 0.3 * m)
    K.gable_roof(((x0 + x1) / 2, (y0 + y1) / 2), wr, y1 - y0, zw, rise, 'Y', sag=0.02)
    # El pórtico: columnas claras, arquitrabe, faldón y paños entre columnas.
    px = x0 - 0.26 * k
    pz = zb + 0.7 * hs
    n = {1: 4, 2: 4, 3: 6}[f]
    ya, yb = y0 + 0.05 * k, 0.24 * k
    for i in range(n):
        K.column(px, ya + (yb - ya) * i / (n - 1), zb, pz)
    K.box('pale', (0.1 * m, yb - ya + 0.2 * m, 0.08 * m), (px, (ya + yb) / 2, pz + 0.04 * m), tint=0.7)
    out = x0 - px + 0.12 * m
    slope_v = (out, 0, 0.24 * hs)
    K.slope((px - 0.12 * m, (ya + yb) / 2, pz + 0.07 * m), (0, 1, 0), slope_v, yb - ya + 0.3 * m, yb - ya + 0.3 * m)
    P = K.face((px, 0, 0), LEFT)
    for i in range(n - 1):
        c = ya + (yb - ya) * (i + 0.5) / (n - 1)
        w = (yb - ya) / (n - 1) - 0.17 * m
        K.add('cloth', [(c - w / 2, 0.02, pz), (c + w / 2, 0.02, pz), (c + w / 2, 0.02, pz - 0.13 * m), (c, 0.02, pz - 0.2 * m), (c - w / 2, 0.02, pz - 0.13 * m)],
              [(0, 1, 2, 3, 4)], P)

    # La nave izquierda: hastial a la luz, con el portón de arco.
    a0, a1, b0, b1 = -0.88 * k, 0.4 * k, 0.3 * k, 0.88 * k
    aw, ar = zb + 1.12 * hs, 0.44 * hs
    ww = b1 - b0
    K.block(a0, a1, b0, b1, 0, aw)
    GL, GR = K.face((a0, (b0 + b1) / 2, 0), LEFT), K.face(((a0 + a1) / 2, b0, 0), RIGHT)
    gate = (-dw * 0.72, dw * 0.72, 0, zb + dh + dw * 0.75)
    K.masonry(GL, ww, 0, aw, [gate])
    K.quoins(a0, b0, zb, aw)
    K.door(GL, 0, dw, dh, zb, arch=True, steps=2)
    K.gable(GL, ww, aw, ar)
    K.box('pale', (ww - 0.1 * m, 0.07 * m, 0.06 * m), (0, 0.035 * m, aw), M=GL)
    K.banner(GL, 0, aw + ar * 0.62, 0.2 * m, 0.42 * m if f > 1 else 0.24 * m)
    wg = a1 - a0
    holes = []
    nw = {1: 2, 2: 2, 3: 3}[f]
    for i in range(nw):
        u = 0.5 * wg - (i + 0.6) * (0.36 * k if f < 3 else 0.32 * k) + 0.02
        holes.append((u - 0.1 * m, u + 0.1 * m, zb + 0.52 * hs, zb + 0.9 * hs))
        K.window(GR, u, zb + 0.72 * hs, 0.16 * m, 0.28 * m)
    K.masonry(GR, wg, zb, aw, holes)
    K.gable_roof(((a0 + a1) / 2, (b0 + b1) / 2), ww, wg, aw, ar, 'X', sag=0.02)

    # La torre del rincón.
    t = 0.3 * k if f > 1 else 0.32 * k
    tx, ty = 0.58 * k, 0.58 * k
    z1 = zb + 2.05 * hs
    K.block(tx - t, tx + t, ty - t, ty + t, 0, z1)
    for n_, o in ((LEFT, (tx - t, ty, 0)), (RIGHT, (tx, ty - t, 0))):
        T = K.face(o, n_)
        K.masonry(T, 2 * t, 0.8 * hs, z1)
        K.window(T, 0, z1 - 0.3 * hs, 0.09 * m, 0.24 * m, shutters=False)
        # El matacán: ménsulas, paño de tablas, y huecos.
        for i in range(4):
            K.box('timber', (0.05 * m, 0.13 * m, 0.09 * m), (-t + 0.03 + (2 * t - 0.06) * i / 3, 0.06 * m, z1 - 0.03 * m), M=T)
    g = t + 0.11 * m
    z2 = z1 + 0.4 * hs
    K.block(tx - g, tx + g, ty - g, ty + g, z1, z2, 'dark')
    for n_, o in ((LEFT, (tx - g, ty, 0)), (RIGHT, (tx, ty - g, 0))):
        T = K.face(o, n_)
        c = max(5, round(2 * g / (0.1 * m)))
        for i in range(c):
            K.box('plank', (2 * g / c - 0.008, 0.03 * m, 0.2 * hs), (-g + (i + 0.5) * 2 * g / c, 0.015 * m, z1 + 0.1 * hs), M=T)
        K.timbering(T, 2 * g, z1, z2, 4, brace=False)
        K.box('timber', (2 * g + 0.04, 0.06 * m, 0.045 * m), (0, 0.03 * m, z1 + 0.2 * hs), M=T)
        K.add('cloth', [(-g * 0.42, 0.065 * m, z1 + 0.2 * hs), (g * 0.42, 0.065 * m, z1 + 0.2 * hs), (g * 0.42, 0.065 * m, z1 - 0.2 * hs),
                        (0, 0.065 * m, z1 - 0.36 * hs), (-g * 0.42, 0.065 * m, z1 - 0.2 * hs)], [(0, 1, 2, 3, 4)], T)
        K.box('gold', (0.09 * m, 0.012, 0.09 * m), (0, 0.075 * m, z1 - 0.02 * hs), math.pi / 4, M=T, axis='Y')
    K.tone = 0.36
    K.hip_roof((tx, ty), 2 * g, 2 * g, z2, 0.62 * hs, eave=0.12)
    _roof_flag(K, flags, (tx, ty, z2 + 0.58 * hs), 0.62 * m, 0.52 * m, 0.27 * m)

    # El patio: el pozo, género y dos estandartes en la entrada.
    K.well(-0.36 * k, -0.3 * k, 1.0 if f > 1 else 0.9)
    # El pozo se apoya en el basamento.
    if f > 1:
        K.crate(-0.72 * k, 0.12 * k, 0.2, 0.3, zb)
        K.crate(-0.72 * k + 0.24 * m, 0.14 * k, 0.17, -0.2, zb, 'red')
        K.barrel(-0.38 * k, 0.17 * k, 1, zb)
        K.sack(-0.18 * k, 0.17 * k, 1, zb)
        K.amphora(-0.06 * k, -0.8 * k, 1, zb)
        K.amphora(-0.2 * k, -0.82 * k, 0.9, zb)
    for x, y in ((-0.86 * k, 0.05 * k), (0.05 * k, -0.86 * k)):
        K.flag((x, y, zb), 0.86 * m, 0.34 * m, 0.2 * m)
    return K


def _tent(K, c, half, z, rise, over=0.04):
    """Un pabellón de lona a rayas, de cuatro aguas: color del dueño en lo alto del mercado."""
    apex = Vector((c, c, z + rise))
    h = half + over * K.m
    ring = [Vector((c - h, c + h, z)), Vector((c - h, c - h, z)), Vector((c + h, c - h, z)), Vector((c + h, c + h, z))]
    n = 5
    for a, b in zip(ring, ring[1:] + ring[:1]):
        for i in range(n):
            p, q = a.lerp(b, i / n), a.lerp(b, (i + 1) / n)
            drop = Vector((0, 0, 0.07 * K.m))
            K.add('cream' if i % 2 else 'cloth', [p, q, apex, q - drop, (p + q) / 2 - drop * 1.5, p - drop], [(0, 1, 2), (0, 5, 4, 3, 1)], tint=0.5)


def _fallen_canvas(K):
    """La lona del pabellón, caída de lo alto: cuelga del poyo a la plaza, arrugada y rota, con dos palos de su armazón."""
    rnd = K.rnd
    nu, nv = 10, 8
    M = Matrix.Translation((-0.34, -0.3, 0)) @ Matrix.Rotation(-0.75, 4, 'Z')
    P = []
    for j in range(nv + 1):
        v = j / nv
        row = []
        for i in range(nu + 1):
            u = i / nu
            # Un palo por debajo levanta un lomo en diagonal; el resto cae en pliegues que se aplastan en el suelo.
            spine = max(0.0, 1 - abs(u - 0.32 - 0.25 * v) / 0.3)
            z = 0.035 + 0.17 * spine * (1 - 0.75 * v) + 0.028 * (1 + math.sin(u * 19 + v * 4)) * (1 - 0.5 * v)
            x = (u - 0.5) * (0.66 - 0.16 * v) + 0.03 * math.sin(v * 7 + u * 3)
            y = (0.5 - v) * 0.56 + 0.045 * math.sin(u * 8 + 1)
            if j in (0, nv) or i in (0, nu):
                x, y, z = x + rnd.uniform(-0.03, 0.03), y + rnd.uniform(-0.05, 0.05), z * 0.6
            row.append((x, y, z))
        P.append(row)
    for j in range(nv):
        for i in range(nu):
            if (i, j) in ((7, 0), (8, 0), (8, 1), (2, 7), (3, 7), (6, 7), (9, 5)):
                continue  # los rotos
            K.add('cream' if (i // 2) % 2 else 'cloth', [P[j][i], P[j][i + 1], P[j + 1][i + 1], P[j + 1][i]], [(0, 1, 2), (0, 2, 3)], M, tint=0.5)
    K.beam('char', M @ Vector((-0.2, 0.34, 0.2)), M @ Vector((0.14, -0.4, 0.05)), 0.032)
    K.beam('timber', M @ Vector((0.24, 0.3, 0.16)), M @ Vector((0.36, -0.22, 0.03)), 0.03)


def _market_ruin():
    """La lonja, reconocible en su ruina: el poyo de piedra, los postes del fondo con sus dinteles, un cuarto del
    tejado todavía colgado de ellos y, delante, la lona a rayas de lo alto, caída como un trapo."""
    K = Kit(311)
    K.edge = 0.985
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
    K.shell(c - half, c + half, c - half, c + half, _profile(rnd, 1.0, l=[0.15, 0.3, 0.62, 0.7], r=[0.5, 0.36, 0.7, 0.7]), 0.08)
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
    _fallen_canvas(K)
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


def _market(f, v, state='ok', flags=True):
    """El mercado: una lonja abierta de postes con cubierta de tablilla a cuatro aguas, un pabellón de
    lona en lo alto y puestos con toldo a rayas. Estados: los seis de `STATES`."""
    if state == 'ruin' and f == 2:
        return _market_ruin()
    m, hs = SCALE[f]
    k = f / 2
    K = Kit(300 + f, m)
    rnd = K.rnd
    level = STATES.index(state)
    build, worn, ruin = level < 3, state == 'worn', state == 'ruin'
    if state == 'site':
        K.paving(0.0, 0.92 * k, 0.0, 0.92 * k, skip=0.5, size=1.2)
    else:
        K.paving(-0.92 * k, 0.92 * k, -0.92 * k, 0.92 * k, skip={'site2': 1.0, 'site3': 0.7, 'ok': 0.5}.get(state, 0.9), size=1.2)
    # La lonja, al fondo.
    c, half = 0.36 * k, 0.48 * k
    zp, rise = 0.92 * hs, 0.66 * hs
    n = 3 if f < 3 else 4
    K.block(c - half, c + half, c - half, c + half, 0, 0.05 * hs, 'ash' if ruin else 'mortar')
    K.masonry(K.face((c - half, c, 0), LEFT), 2 * half, 0, 0.05 * hs + 0.02, mat='pale')
    K.masonry(K.face((c, c - half, 0), RIGHT), 2 * half, 0, 0.05 * hs + 0.02, mat='pale')
    q = half - 0.06 * m
    wood = 'plank' if build else 'char' if ruin else 'timber'
    for i in range(n):
        for j in range(n):
            if 0 < i < n - 1 and 0 < j < n - 1:
                continue
            x, y = c - q + 2 * q * i / (n - 1), c - q + 2 * q * j / (n - 1)
            K.box('pale', (0.12 * m, 0.12 * m, 0.12 * m), (x, y, 0.1 * hs))
            if state == 'site':
                # Sólo los dos postes del fondo, apuntalados.
                if i == n - 1 and j > 0:
                    K.beam(wood, (x, y, 0.1 * hs), (x, y, zp), 0.075 * m)
                    K.beam(wood, (x - 0.3 * m, y, 0.05 * hs), (x, y, zp * 0.6), 0.035 * m)
                continue
            if ruin:
                h = (0.3, 0.95, 0.5, 0.2, 0.62, 0.36, 0.8, 0.25)[(i * 3 + j) % 8]
                K.beam(wood, (x, y, 0.1 * hs), (x + rnd.uniform(-0.09, 0.09), y + rnd.uniform(-0.09, 0.09), h * zp), 0.075 * m)
                continue
            K.beam(wood, (x, y, 0.1 * hs), (x, y, zp), 0.075 * m)
            for dy in (1, -1) if i in (0, n - 1) else ():
                if abs(y + dy * 0.18 * m - c) < q:
                    K.beam(wood, (x, y, zp - 0.2 * m), (x, y + dy * 0.18 * m, zp - 0.02), 0.04 * m)
            for dx in (1, -1) if j in (0, n - 1) else ():
                if abs(x + dx * 0.18 * m - c) < q:
                    K.beam(wood, (x, y, zp - 0.2 * m), (x + dx * 0.18 * m, y, zp - 0.02), 0.04 * m)
    if state not in ('site', 'ruin'):
        for s in (-1, 1):
            K.beam(wood, (c + s * q, c - half, zp), (c + s * q, c + half, zp), 0.09 * m)
            K.beam(wood, (c - half, c + s * q, zp), (c + half, c + s * q, zp), 0.09 * m)
    if state in ('ok', 'worn'):
        # El fondo de la lonja, cerrado: da oscuridad bajo el tejado.
        K.block(c - half, c + half, c + half - 0.05, c + half, 0, zp, 'plaster')
        K.block(c + half - 0.05, c + half, c - half, c + half, 0, zp, 'plaster')
        K.wear, K.tone = (0.8, 0.4) if worn else (0.0, 0.52)
        K.hip_roof((c, c), 2 * half, 2 * half, zp, rise, eave=0.2, style='shingle',
                   left=[(-0.24, 0.32, 0.26, 0.2)] if worn else (), right=[(0.18, 0.38, 0.28, 0.24)] if worn else ())
        K.wear = 0
        w = 0.17 * k
        zl = zp + rise + 0.1 * hs
        K.block(c - w, c + w, c - w, c + w, zp + rise * 0.6, zl, 'dark')
        for nn, o in ((LEFT, (c - w, c, 0)), (RIGHT, (c, c - w, 0))):
            K.timbering(K.face(o, nn), 2 * w, zp + rise * 0.74, zl, 3, brace=False)
        if worn:
            # El pabellón, vencido: quedan el armazón y unos jirones.
            for x, y in ((-w, -w), (w, -w), (-w, w), (w, w)):
                K.beam('timber', (c + x * 1.2, c + y * 1.2, zl), (c, c, zl + 0.3 * hs), 0.03 * m)
            K.add('cloth', [(c - w * 1.2, c + w * 1.2, zl), (c - w * 1.2, c - w * 0.2, zl), (c, c, zl + 0.3 * hs), (c - w * 1.3, c + w * 0.4, zl - 0.12 * hs)], [(0, 1, 2), (0, 3, 1)], tint=0.5)
            K.add('cloth', [(c + w * 0.1, c - w * 1.2, zl), (c + w * 0.7, c - w * 1.2, zl), (c, c, zl + 0.3 * hs), (c + w * 0.5, c - w * 1.35, zl - 0.17 * hs)], [(0, 1, 2), (0, 3, 1)], tint=0.5)
            kit.SOOT += [(c, c - half * 0.7, zp + rise * 0.3, 0.3 * m), (c - half * 0.7, c + 0.1, zp + rise * 0.26, 0.24 * m)]
        else:
            _tent(K, c, w * 1.15, zl, 0.34 * hs)
            _roof_flag(K, flags, (c, c, zl + 0.3 * hs), 0.42 * m, 0.4 * m, 0.21 * m)
        for i in range(2 if f < 3 else 3):
            K.barrel(c - half + 0.2 * m + 0.23 * m * i, c - half + 0.2 * m, 1.05, 0.05 * hs)
            K.sack(c - half + 0.18 * m, c - 0.06 * k + 0.2 * m * i, 1.1, 0.05 * hs)
    elif state == 'site3':
        _hip_frame(K, c, half, zp, rise)
        K.wear = 0.2
        # La cubierta sube desde el alero: dos faldones a medias.
        e = 0.2 * m
        hx, z0 = half + e, zp - e * rise / half
        for foot, up, u in (((c - hx, c, z0), (hx, 0, rise + zp - z0), (0, 1, 0)), ((c, c - hx, z0), (0, hx, rise + zp - z0), (1, 0, 0))):
            K.slope(foot, u, Vector(up) * 0.4, 2 * hx, 2 * hx * 0.6, 'shingle')
        K.wear = 0
    elif ruin:
        kit.SOOT += [(c, c, 0.3, 0.55 * m)]
        K.shell(c - half, c + half, c - half, c + half, _profile(rnd, hs, l=[0.1, 0.5, 0.75, 0.5, 0.85], r=[0.0, 0.3, 0.55, 0.8]), 0.08)
        # El tejado, desplomado entero sobre la lonja.
        K.wear, K.tone = 1.0, 0.25
        K.pre = Matrix.Translation((c - 0.04, c - 0.06, 0)) @ Matrix.Rotation(0.2, 4, 'Z') @ Matrix.Rotation(0.1, 4, 'X') @ Matrix.Translation((-c, -c, 0))
        K.hip_roof((c, c), 1.5 * half, 1.5 * half, 0.16 * hs, 0.4 * hs, eave=0.04, style='shingle', left=[(0.1, 0.4, 0.42, 0.34)], right=[(-0.15, 0.36, 0.4, 0.3)])
        K.pre = None
        K.wear = 0
        for a, b in (((0.0, 0.1, 0.05), (0.42, 0.5, 0.85)), ((0.2, -0.06, 0.05), (0.62, 0.3, 0.62)), ((0.66, 0.0, 0.05), (0.3, 0.44, 0.7)), ((-0.1, 0.62, 0.05), (0.4, 0.7, 0.6))):
            K.beam('char', (a[0] * k, a[1] * k, a[2] * hs), (b[0] * k, b[1] * k, b[2] * hs), 0.06 * m)
        K.rubble(c, c, 0.5 * k, 60, ('stone', 'shingle', 'char', 'char', 'mortar'), 0.16)
    # Los puestos, mirando a los dos lados que se ven.
    w, d = 0.56 * m, 0.34 * m
    if f == 3:
        left, right = [(-0.7, 0.62), (-0.7, 0.02)], [(0.64, -0.7), (0.06, -0.7)]
    else:
        left, right = [(-0.62, 0.5)], [(0.5, -0.62)]
    goods = [('red', 'green', 'yellow'), ('yellow', 'clay', 'green'), ('green', 'red', 'sack'), ('clay', 'yellow', 'red')]
    for i, ((x, y), nn) in enumerate([(p, LEFT) for p in left] + [(p, RIGHT) for p in right]):
        x, y = x * k, y * k
        F = K.face((x, y, 0), nn)
        if state in ('ok', 'worn'):
            K.stall(x, y, nn, w, d, goods[i % 4] if not worn else ('dark', goods[i % 4][1], 'dark')[:3], torn=worn)
        elif state == 'site3':
            K.stall(x, y, nn, w, d, (), cloth=False)
        elif state == 'site2':
            for s in (-1, 1):
                for e, h in ((-d / 2, 0.86 * m), (d / 2, 0.68 * m)):
                    if (s, e > 0) != (1, True):
                        K.beam('plank', F @ Vector((s * w / 2, e, 0)), F @ Vector((s * w / 2, e, h)), 0.035 * m)
            K.beam('plank', F @ Vector((-w / 2 - 0.04, -d / 2, 0.84 * m)), F @ Vector((w / 2 + 0.04, -d / 2, 0.84 * m)), 0.032 * m)
            K.beam('plank', F @ Vector((-w / 2, -d / 2, 0.84 * m)), F @ Vector((-w / 2, d / 2, 0.67 * m)), 0.028 * m)
        elif ruin:
            # Un armazón caído: dos postes vencidos, el mostrador partido y el toldo por el suelo.
            K.beam('char', F @ Vector((-w / 2, -d / 2, 0)), F @ Vector((-w / 2 + 0.12, -d / 2 + 0.05, 0.62 * m)), 0.04 * m)
            K.beam('timber', F @ Vector((w / 2, -d / 2, 0.02)), F @ Vector((-w * 0.2, d * 0.5, 0.2 * m)), 0.036 * m)
            K.beam('char', F @ Vector((w / 2, d / 2, 0.0)), F @ Vector((w / 2 - 0.1, d / 2 - 0.05, 0.34 * m)), 0.04 * m)
            K.box('plank', (w * 0.55, d * 0.5, 0.03 * m), (-w * 0.16, d * 0.2, 0.11 * m), 0.35, M=F, axis='Y')
            for t in range(5):
                a = -w * 0.42 + t * w * 0.17
                zz = [(0.05 + 0.05 * math.sin(t * 2.1 + g)) * m for g in range(4)]
                K.add('cream' if t % 2 else 'cloth', [(a, -d * 0.1, zz[0] + 0.05), (a + w * 0.17, -d * 0.1, zz[1] + 0.05), (a + w * 0.17, d * (0.5 + 0.12 * (t % 3)), zz[2]), (a, d * (0.45 + 0.1 * (t % 2)), zz[3])],
                      [(0, 1, 2, 3)], F, tint=0.5)
    if build:
        K.lumber(-0.5 * k, -0.46 * k, -0.7, 0.62 * m, 6)
        K.ashlar(-0.2 * k, -0.74 * k, 6 if state != 'site3' else 4)
        if state == 'site':
            e = 0.92
            K.rope([(-e * k, -e * k), (e * k, -e * k), (e * k, -0.24 * k), (-0.24 * k, -0.24 * k), (-0.24 * k, e * k), (-e * k, e * k)], 0.2)
            for x, y in left + right:
                for sx in (-1, 1):
                    for sy in (-1, 1):
                        K.box('soil', (0.09 * m, 0.09 * m, 0.02), (x * k + sx * 0.2 * m, y * k + sy * 0.2 * m, 0.01), tint=0)
            K.lathe('soil', [(0.17 * m, 0), (0.12 * m, 0.06 * m), (0.03 * m, 0.11 * m)], (-0.7 * k, 0.1 * k, 0), 11)
            K.pre = Matrix.Translation((0, 0, 0.05 * hs))
            K.lumber(0.36 * k, 0.3 * k, -0.7, 0.6 * m, 5)
            K.pre = None
        else:
            K.scaffold(K.face((c, c - half, 0), RIGHT), 1.5 * half, (0.8 if state == 'site2' else 1.0) * hs, (0.5 * hs,), 0.16, ladder=0.1 * k)
            # Las lonas, enrolladas y sin teñir.
            for t in range(3):
                K.bar('cream', (-0.8 * k, (-0.2 + 0.1 * t) * k, 0.045 * m), (-0.42 * k, (-0.16 + 0.1 * t) * k, 0.045 * m), 0.042 * m, 8)
        K.barrel(-0.82 * k, 0.86 * k, 0.9)
        return K
    if ruin:
        K.rubble(-0.4 * k, -0.4 * k, 0.32 * k, 30, ('stone', 'plank', 'char', 'clay'), 0.05)
        K.tipped(-0.3 * k, -0.62 * k, 0.4, lambda: K.wheel((0, 0, 0), 0.16 * m, (1, 0, 0)), 0.03)
        K.tipped(-0.72 * k, -0.1 * k, 2.2, lambda: K.barrel(0, 0))
        K.rag((-0.34 * k, -0.2 * k), 0.75 * m, (-0.1, 0.06))
        return K
    if worn:
        # El carro volcado, las cajas abiertas y la mercancía por el suelo.
        K.pre = Matrix.Translation((-0.42 * k, -0.42 * k, 0.17 * m)) @ Matrix.Rotation(-0.5, 4, 'Z') @ Matrix.Rotation(1.75, 4, 'X') @ Matrix.Translation((0, 0, -0.16 * m))
        K.cart(0, 0, 0, None)
        K.pre = None
        for x, y, mat, r in ((-0.66, -0.12, 'yellow', 0.2), (-0.08, -0.72, 'red', 0.2), (-0.62, -0.66, 'green', 0.17), (0.2, -0.86, 'yellow', 0.1)):
            for _ in range(13):
                a, t = rnd.uniform(0, 6.28), math.sqrt(rnd.random()) * r
                K.blob(mat, 0.036 * m, ((x + math.cos(a) * t) * k, (y + math.sin(a) * t) * k, 0.045 * m))
        K.tipped(-0.78 * k, -0.02 * k, 1.0, lambda: K.crate(0, 0, 0.2), 0.1)
        K.tipped(0.0, -0.86 * k, 0.2, lambda: K.sack(0, 0), 0.08)
        K.tipped(-0.84 * k, 0.86 * k, -0.4, lambda: K.amphora(0, 0), 0.07)
        K.tipped(-0.22 * k, -0.2 * k, 2.4, lambda: K.barrel(0, 0))
        K.rubble(-0.1 * k, 0.1 * k, 0.24 * k, 24, ('shingle', 'shingle', 'char'), 0.03)
        K.rubble(0.1 * k, -0.24 * k, 0.24 * k, 20, ('shingle', 'shingle', 'plank'), 0.03)
        return K
    # Delante: el carro cargado, cajas, ánforas y sacos.
    if f > 1:
        K.cart(-0.32 * k, -0.5 * k, -0.55, 'sacks')
        K.crate(-0.78 * k, 0.02 * k if f == 2 else -0.36 * k, 0.2, 0.2, load='yellow')
        K.crate(0.0 * k if f == 2 else -0.36 * k, -0.78 * k, 0.2, 0.5, load='red')
    else:
        K.crate(-0.5 * k, -0.5 * k, 0.24, 0.3, load='yellow')
    K.amphora(-0.86 * k, 0.84 * k)
    K.amphora(-0.7 * k, 0.86 * k, 0.9)
    K.sack(0.84 * k, -0.86 * k + (0.24 * m if f == 1 else 0))
    K.sack(0.85 * k, -0.7 * k + (0.24 * m if f == 1 else 0), 0.9)
    return K


def _hip_frame(K, c, half, z, rise):
    """La armadura de la cubierta a cuatro aguas: limatesas, péndola y pares."""
    m = K.m
    h = half + 0.2 * m
    z0 = z - 0.2 * m * rise / half
    apex = Vector((c, c, z + rise))
    K.beam('timber', (c, c, z), apex, 0.06 * m)
    for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        K.beam('plank', (c + sx * h, c + sy * h, z0), apex, 0.055 * m)
    for j in range(1, 6):
        q = -1 + j / 3
        for p, n in (((c - h, c + q * h, z0), (h * (1 - abs(q)), 0)), ((c + h, c + q * h, z0), (-h * (1 - abs(q)), 0)),
                     ((c + q * h, c - h, z0), (0, h * (1 - abs(q)))), ((c + q * h, c + h, z0), (0, -h * (1 - abs(q))))):
            t = 1 - abs(q)
            K.beam('plank', p, (p[0] + n[0], p[1] + n[1], z0 + (z + rise - z0) * t), 0.036 * m)


BUILD = {'house': _house, 'center': _center, 'market': _market}


def sprite(kind, footprint, zoom=1.0, variant=0, state='ok', flags=True, turned=False):
    """Los tres pases de un edificio: (color, máscara, sombra, origen). `zoom` lo dibuja más grande
    sin cambiar el modelo (la opción A2). `flags=False`: el centro y el mercado, con el mástil de lo alto
    sin su paño y, en los demás estados del mercado, con un palo para la enseña (`POLES`). `turned`: vuelto a la otra calle."""
    f = footprint
    tall = 80 * f + 60 if kind == 'center' else 0
    W, H = int((128 * f + 260 + tall) * zoom), int((190 * f + 190 + tall) * zoom)
    W, H = W + W % 2, H + H % 2
    OX, OY = int((64 * f + 60) * zoom), int((158 * f + 160 + tall) * zoom)
    S.reset()
    scene = S.setup(W, H, OX, OY, samples=48)
    scene.camera.data.ortho_scale /= zoom
    # Una luz algo más cálida y con más contraste que la del piloto, desde el mismo sitio.
    sun = bpy.data.objects['sun'].data
    sun.energy, sun.color = 4.6, (1.0, 0.93, 0.8)
    bpy.data.objects['fill'].data.energy = 0.5
    # Los lienzos altos ven más allá del suelo que recoge la sombra: sin esto, el vacío cuenta como sombra.
    bpy.data.objects['eo_ground'].scale = (3, 3, 1)
    kit.SOOT.clear()
    K = BUILD[kind](f, variant, state, **({} if flags else {'flags': False}))
    if kind == 'market' and not flags and state in POLES:
        _pole(K, state)
    if turned:
        K.swap()
    K.weather = patina.amount(state)
    if K.extent() > f / 2:
        print(f'AVISO: {kind} {state} se sale de su huella: {K.extent():.2f} > {f / 2}')
    K.flush()
    _ground(kind, f)
    color = S.render_color()
    return color, S.render_mask(color), S.render_shadow(), (OX, OY)


# ── Los atlas del juego (SPEC-CITY-SCALE §4.8) ──

# id del atlas → (modelo, huella, estados). El cliente llama `city` al centro urbano.
ATLASES = {'house': ('house', 2, STATES), 'market': ('market', 2, STATES), 'city': ('center', 3, ('ok',))}


# El palo de la enseña del mercado en cada estado sin su mástil: (pie, punta, material), a huella 2.
POLES = {
    'site': ((0.78, 0.78, 0.9), (0.78, 0.78, 1.3), 'timber'),
    'site2': ((0.78, 0.78, 0.9), (0.78, 0.78, 1.42), 'timber'),
    'site3': ((0.36, 0.36, 1.5), (0.36, 0.36, 2.02), 'timber'),
    'worn': ((0.36, 0.36, 1.9), (0.38, 0.34, 2.34), 'timber'),
    'ruin': ((0.0, 0.0, 0.0), (0.07, -0.03, 1.62), 'char'),
}
POMMEL = 0.035


def _pole(K, state):
    """Un palo con su pomo, clavado en la obra o entre los escombros. De su punta cuelga la enseña."""
    a, b, mat = POLES[state]
    K.bar(mat, a, b, 0.02)
    K.blob('gold', POMMEL, b)


def generate(atlas_id):
    """Los fotogramas de un atlas, con el origen en el centro de la huella. El centro urbano y el mercado
    llevan el mástil desnudo (o, en obras y con daño, un palo) y dicen dónde está su punta: de ahí cuelga
    el cliente la enseña (SPEC-BUILDING-SPRITES §4.4). La casa no tiene: la lleva sobre la cumbrera."""
    import pack
    kind, f, states = ATLASES[atlas_id]
    frames = []
    for state in states:
        color, mask, shadow, origin = sprite(kind, f, state=state, flags=kind == 'house')
        flag = None
        if kind != 'house':
            if state in POLES:
                x, y, z = POLES[state][1]
                flag = (origin[0] + (x - y) * 64, origin[1] - (x + y) * 32 - (z * math.cos(S.ELEVATION) + POMMEL) * S.PX_PER_UNIT)
            else:
                # El mástil está en el eje del ancla y su punta es lo más alto del dibujo.
                flag = (origin[0], pack.bbox(color[..., 3])[1])
        frames.append(pack.Frame(f'img.building.{atlas_id}.{state}', origin, color, mask, shadow, flag=flag))
    if kind == 'house':
        # La casa girada (SPEC-BUILDING-VARIANTS Q2): otro render, no un espejo; sus obras son las de siempre.
        for state in ('ok', 'worn', 'ruin'):
            color, mask, shadow, origin = sprite(kind, f, state=state, turned=True)
            frames.append(pack.Frame(f'img.building.houseTurned.{state}', origin, color, mask, shadow))
    return frames, f
