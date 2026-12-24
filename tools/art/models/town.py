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
from mathutils import Matrix

import scene as S
from models.kit import Kit, ground_material

KINDS = ('house', 'center', 'market')
# huella → (módulo de las piezas, escala de las alturas)
SCALE = {1: (0.52, 0.52), 2: (1.0, 1.0), 3: (1.12, 1.24)}
LEFT, RIGHT = (-1, 0, 0), (0, -1, 0)


def _ground(kind, f):
    half = f / 2 * 1.12
    soft = 0.24 * (0.6 if f == 1 else 1)
    colors = ('#8d7750', '#b39a6b') if kind != 'market' else ('#958463', '#b7a57e')
    mat = ground_material('ground', *colors, half, soft)
    bpy.ops.mesh.primitive_plane_add(size=half * 2.7, location=(0, 0, 0.003))
    o = bpy.context.active_object
    o.name = 'kit_ground'
    o.data.materials.append(mat)
    o.visible_shadow = False


def _house(f, v):
    """Una casa en L: cuerpo de piedra y entramado, ala con el hastial a la luz, patio de labor.
    v = 0, cubierta de teja; v = 1, de paja y con el ala más baja."""
    m, hs = SCALE[f]
    k = f / 2
    K = Kit(10 * f + v, m)
    main = 'tile' if v == 0 else 'thatch'
    wing = 'tile'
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
    K.door(FL, ud, dw, dh)
    post = 3 if f == 1 else round(wr / 0.3)
    K.timbering(FR, wr, zs, zw, post, rise=rise)
    K.gable(FR, wr, zw, rise)
    K.gable(K.face(((x0 + x1) / 2, y1, 0), (0, 1, 0)), wr, zw, rise)
    K.timbering(FL, wl, zs, zw, round(wl / (0.3 * max(m, 0.6))), [door], brace=False)
    K.window(FR, 0.0, (zs + zw) / 2, 0.17 * m, 0.24 * m)
    if f == 3:
        for u in (-0.42, 0.42):
            K.window(FR, u, (zs + zw) / 2, 0.17 * m, 0.24 * m)
        K.window(FR, 0.0, zw + rise * 0.36, 0.13 * m, 0.18 * m, shutters=False)
    K.gable_roof(((x0 + x1) / 2, (y0 + y1) / 2), wr, wl, zw, rise, 'Y', style=main, sag=0.05)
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
    K.gable(GL, ww, aw, ar)
    K.timbering(GR, wl2, az, aw, 3 if f < 3 else 4, brace=False)
    K.window(GL, 0.0 if f < 3 else 0.17, (az + aw) / 2 + 0.02, 0.16 * m, 0.22 * m)
    if f == 3:
        K.window(GL, -0.3, (az + aw) / 2 + 0.02, 0.16 * m, 0.22 * m)
    K.gable_roof(((a0 + x1 * 0.6) / 2, (b0 + b1) / 2), ww, x1 * 0.6 - a0, aw, ar, 'X', style=wing, sag=0.02)
    # El color del dueño: el toldo de la puerta y una enseña en el hastial del ala.
    K.awning(FL, ud, dh + 0.13 * m, 0.56 * m, 0.34 * m, 0.11 * m)
    K.banner(GL, 0, aw + ar * 0.62, 0.17 * m, 0.4 * m)
    K.chimney(x0 + wr * 0.66, y0 + wl * 0.3, zw * 0.9, zw + rise + 0.2 * m)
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


def _center(f, v):
    """El centro urbano: un foro en pequeño. Dos naves en L sobre un basamento, pórtico de columnas
    al patio enlosado y, en el rincón del fondo, la torre con su matacán de madera y la bandera."""
    m, hs = SCALE[f]
    k = f / 2
    K = Kit(77 + f, m)
    zb = 0.1 * hs
    e = 0.93 * k
    K.block(-e, e, -e, e, 0, zb)
    K.masonry(K.face((-e, 0, 0), LEFT), 2 * e, 0, zb, mat='pale')
    K.masonry(K.face((0, -e, 0), RIGHT), 2 * e, 0, zb, mat='pale')
    K.paving(-e, 0.24 * k, -e, 0.34 * k, zb, size=1.15)
    # Las gradas en los dos lados del patio.
    for F in (K.face((-e, -0.34 * k, 0), LEFT), K.face((-0.34 * k, -e, 0), RIGHT)):
        for i in range(2):
            K.box('pale', (0.62 * k, 0.11 * m * (2 - i), zb * (i + 1) / 3), (0, 0.055 * m * (2 - i), zb * (i + 1) / 6), M=F)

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
    K.hip_roof((tx, ty), 2 * g, 2 * g, z2, 0.62 * hs, eave=0.12)
    K.flag((tx, ty, z2 + 0.58 * hs), 0.62 * m, 0.52 * m, 0.27 * m)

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


def _market(f, v):
    """El mercado: una lonja abierta de postes con cubierta a cuatro aguas y puestos con toldo a rayas."""
    m, hs = SCALE[f]
    k = f / 2
    K = Kit(300 + f, m)
    K.paving(-0.92 * k, 0.92 * k, -0.92 * k, 0.92 * k, skip=0.5, size=1.2)
    # La lonja, al fondo.
    c, half = 0.36 * k, 0.48 * k
    zp, rise = 0.92 * hs, 0.66 * hs
    n = 3 if f < 3 else 4
    K.block(c - half, c + half, c - half, c + half, 0, 0.05 * hs)
    K.masonry(K.face((c - half, c, 0), LEFT), 2 * half, 0, 0.05 * hs + 0.02, mat='pale')
    K.masonry(K.face((c, c - half, 0), RIGHT), 2 * half, 0, 0.05 * hs + 0.02, mat='pale')
    q = half - 0.06 * m
    for i in range(n):
        for j in range(n):
            if 0 < i < n - 1 and 0 < j < n - 1:
                continue
            x, y = c - q + 2 * q * i / (n - 1), c - q + 2 * q * j / (n - 1)
            K.box('pale', (0.12 * m, 0.12 * m, 0.12 * m), (x, y, 0.1 * hs))
            K.beam('timber', (x, y, 0.1 * hs), (x, y, zp), 0.075 * m)
            for dx, dy in ((0, 1), (0, -1)) if i in (0, n - 1) else ():
                if abs(y + dy * 0.18 * m - c) < q:
                    K.beam('timber', (x, y, zp - 0.2 * m), (x, y + dy * 0.18 * m, zp - 0.02), 0.04 * m)
            for dx in (1, -1) if j in (0, n - 1) else ():
                if abs(x + dx * 0.18 * m - c) < q:
                    K.beam('timber', (x, y, zp - 0.2 * m), (x + dx * 0.18 * m, y, zp - 0.02), 0.04 * m)
    for s in (-1, 1):
        K.beam('timber', (c + s * q, c - half, zp), (c + s * q, c + half, zp), 0.09 * m)
        K.beam('timber', (c - half, c + s * q, zp), (c + half, c + s * q, zp), 0.09 * m)
    # El fondo de la lonja, cerrado: da oscuridad bajo el tejado.
    K.block(c - half, c + half, c + half - 0.05, c + half, 0, zp, 'plaster')
    K.block(c + half - 0.05, c + half, c - half, c + half, 0, zp, 'plaster')
    K.hip_roof((c, c), 2 * half, 2 * half, zp, rise, eave=0.2)
    # La linterna del centro, con su propio tejadillo y la bandera.
    w = 0.17 * k
    K.block(c - w, c + w, c - w, c + w, zp + rise * 0.6, zp + rise + 0.12 * hs, 'plaster')
    for nn, o in ((LEFT, (c - w, c, 0)), (RIGHT, (c, c - w, 0))):
        T = K.face(o, nn)
        K.timbering(T, 2 * w, zp + rise * 0.74, zp + rise + 0.12 * hs, 3, brace=False)
        K.box('dark', (w * 1.1, 0.02 * m, 0.09 * hs), (0, 0.01, zp + rise + 0.03 * hs), M=T)
    K.hip_roof((c, c), 2 * w, 2 * w, zp + rise + 0.12 * hs, 0.26 * hs, eave=0.09)
    K.flag((c, c, zp + rise + 0.34 * hs), 0.5 * m, 0.44 * m, 0.23 * m)
    # Dentro de la lonja: género.
    for i in range(2 if f < 3 else 3):
        K.barrel(c - half + 0.2 * m + 0.23 * m * i, c - half + 0.2 * m, 1.05, 0.05 * hs)
        K.sack(c - half + 0.18 * m, c - 0.06 * k + 0.2 * m * i, 1.1, 0.05 * hs)
    # Los puestos, mirando a los dos lados que se ven.
    w, d = 0.56 * m, 0.34 * m
    if f == 3:
        left, right = [(-0.7, 0.62), (-0.7, 0.02)], [(0.64, -0.7), (0.06, -0.7)]
    else:
        left, right = [(-0.62, 0.5)], [(0.5, -0.62)]
    goods = [('red', 'green', 'yellow'), ('yellow', 'clay', 'green'), ('green', 'red', 'sack'), ('clay', 'yellow', 'red')]
    for i, (x, y) in enumerate(left):
        K.stall(x * k, y * k, LEFT, w, d, goods[i])
    for i, (x, y) in enumerate(right):
        K.stall(x * k, y * k, RIGHT, w, d, goods[2 + i])
    # Delante: el carro cargado, cajas, ánforas y sacos.
    if f > 1:
        K.cart(-0.36 * k, -0.5 * k, -0.55, 'sacks')
        K.crate(-0.78 * k, 0.02 * k if f == 2 else -0.36 * k, 0.2, 0.2, load='yellow')
        K.crate(0.0 * k if f == 2 else -0.36 * k, -0.78 * k, 0.2, 0.5, load='red')
    else:
        K.crate(-0.5 * k, -0.5 * k, 0.24, 0.3, load='yellow')
    K.amphora(-0.86 * k, 0.86 * k)
    K.amphora(-0.7 * k, 0.88 * k, 0.9)
    K.sack(0.86 * k, -0.86 * k + (0.24 * m if f == 1 else 0))
    K.sack(0.88 * k, -0.7 * k + (0.24 * m if f == 1 else 0), 0.9)
    return K


BUILD = {'house': _house, 'center': _center, 'market': _market}


def sprite(kind, footprint, zoom=1.0, variant=0):
    """Los tres pases de un edificio: (color, máscara, sombra, origen). `zoom` lo dibuja más grande
    sin cambiar el modelo (la opción A2)."""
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
    BUILD[kind](f, variant).flush()
    _ground(kind, f)
    color = S.render_color()
    return color, S.render_mask(color), S.render_shadow(), (OX, OY)
