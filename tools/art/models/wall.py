"""La muralla de la ciudad: rodea el bloque de 7 × 7 en dos mitades (SPEC-CITY-SCALE §4.8).

El cliente pinta una mitad detrás de todos los edificios (`back`: los lados del fondo) y otra delante
(`front`: los dos lados del frente, con la puerta y las torres de las dos esquinas laterales). El ancla
de las dos es el centro del bloque. Las dos se montan en la misma escena y cada una se fotografía con la
otra invisible para la cámara: así comparten luz y sombras, y casan en las torres laterales, que van
enteras en la mitad de delante y tapan los extremos de la de detrás.

Diseño propio: lienzos de sillería con adarve y almenas, cubos redondos y una puerta de arco entre dos
torres cuadradas. El color del jugador va en paños colgados, sin mástiles.
"""
import math

import bpy
from mathutils import Matrix, Vector

import scene as S
from models import kit, patina
from models.kit import UP, Kit

STATES = ('site', 'site2', 'site3', 'ok', 'worn', 'ruin')
ROUGH = {'site3': 0.55, 'ok': 0.0, 'worn': 0.3, 'ruin': 0.55}  # a cuántas almenas les falta algo
HALVES = ('back', 'front')
R_IN = 3.44   # el paramento interior: los edificios llegan a 3,5 sólo a ras de suelo
THICK = 0.3
R_OUT = R_IN + THICK
CORNER = 3.56  # el centro de los cubos de esquina
VIEW = Vector((-1, -1, 0)).normalized()  # hacia el espectador

# Alturas en tiles: `walk`, el adarve; `top`, lo alto de las almenas; las torres y la puerta, con sus almenas.
LOW = {'walk': 0.36, 'top': 0.55, 'tower': 0.86, 'mid': 0.72, 'gate': 1.06, 'r': 0.36}
MID = {'walk': 0.80, 'top': 1.04, 'tower': 1.42, 'mid': 1.24, 'gate': 1.48, 'r': 0.40}
HIGH = {'walk': 0.92, 'top': 1.18, 'tower': 1.66, 'mid': 1.42, 'gate': 1.5, 'r': 0.42}
VARIANTS = {
    'A': {'front': LOW, 'back': LOW, 'side': LOW},
    'B': {'front': MID, 'back': MID, 'side': MID},
    'C': {'front': LOW, 'back': HIGH, 'side': {**HIGH, 'tower': 1.3, 'r': 0.4}},
}

# Los lados: hacia dónde mira el paramento que se ve y a qué distancia del centro está.
# En su sistema local, u crece hacia la izquierda de la pantalla.
SIDES = {'W': ((-1, 0, 0), R_OUT, 'front'), 'S': ((0, -1, 0), R_OUT, 'front'),
         'E': ((-1, 0, 0), -R_IN, 'back'), 'N': ((0, -1, 0), -R_IN, 'back')}

# Las brechas de cada lado: (centro, medio ancho, lo que queda de alto, parte del medio ancho en que sube).
BREACH = {
    'worn': {'W': [(2.35, 0.75, 0.42, 0.4), (-1.9, 0.6, 0.6, 0.4)], 'S': [(-1.7, 0.85, 0.22, 0.45), (0.35, 0.3, 0.72, 0.5), (1.75, 0.65, 0.5, 0.4)],
             'E': [(-1.5, 0.8, 0.5, 0.45), (2.4, 0.4, 0.7, 0.45)], 'N': [(1.7, 0.75, 0.45, 0.45), (-2.0, 0.4, 0.75, 0.45)]},
    'ruin': {'W': [(2.0, 0.95, 0.12, 0.45), (-2.1, 0.6, 0.45, 0.45)], 'S': [(-1.75, 1.35, 0.0, 0.17), (1.6, 0.8, 0.35, 0.45)],
             'E': [(-1.6, 0.95, 0.2, 0.45), (1.8, 0.5, 0.55, 0.45)], 'N': [(1.6, 0.9, 0.25, 0.45), (-1.7, 0.5, 0.6, 0.45)]},
}
# Los tramos que en la dañada han perdido las almenas: (desde, hasta).
BALD = {'W': [(-2.9, -1.1)], 'S': [(-0.7, 0.9), (2.5, 3.0)], 'E': [(-0.9, -0.3)], 'N': [(2.4, 3.0)]}


def _side_frame(K, side):
    n, d, _ = SIDES[side]
    return K.face(Vector(n) * d, n)


def _heights(K, side, top, walk, state):
    """El alto del lienzo en cada u: entero, mordido por sus brechas o a medio levantar."""
    jag = [K.rnd.uniform(-1, 1) for _ in range(80)]

    def at(u):
        j = jag[int((u + 4) * 9) % 80]
        if state == 'site2':
            # Por tramos: cada cuadrilla lleva el suyo a una altura.
            step = (0.5, 0.72, 0.42, 0.62, 0.8, 0.55)[int((u + 4) / 1.35) % 6]
            return top * (step + 0.04 * j)
        if state == 'site':
            # Las primeras hiladas, puestas sólo en parte.
            return (0.27, 0.14, 0.0, 0.14, 0.27, 0.05, 0.14)[int((u + 4) / 0.62) % 7]
        if state == 'site3':
            # Todo a la altura del adarve; el pretil y las almenas, a medio poner.
            return 9.0 if int((u + 4) / 1.05) % 3 else walk + 0.04
        h = 9.0
        for c, half, floor, ramp in BREACH.get(state, {}).get(side, ()):
            t = max(0.0, (abs(u - c) - half * (1 - ramp)) / (half * ramp))
            if t < 1:
                h = min(h, top * max(0.0, floor + (1.0 - floor) * t + 0.1 * j * (1 if floor > 0 or t > 0.1 else 0)))
        return h
    return at


def _merlon(K, F, u, y, z, w, d, h, rough=0.0):
    """Una almena: dos hiladas de sillar y su albardilla clara. `rough`: a cuántas les falta algo."""
    r = K.rnd
    if r.random() < rough:
        if r.random() < 0.5:
            K.box('stone', (w * 0.6, d, h * 0.4), (u - w * 0.15, y, z + h * 0.2), r.uniform(-0.1, 0.1), M=F)
        return
    e = h * 0.42
    K.box('stone', (w, d, e - 0.008), (u, y, z + e / 2), M=F)
    s = r.uniform(-0.12, 0.12) * w
    for a, b in ((-w / 2, s), (s, w / 2)):
        K.box('stone', (b - a - 0.008, d, e - 0.008), (u + (a + b) / 2, y, z + e * 1.5), M=F)
    K.box('pale', (w + 0.03, d + 0.035, h - 2 * e), (u, y, z + (h + 2 * e) / 2), M=F)


def _merlons(K, F, u0, u1, y, z, h, d=0.1, pitch=0.3, keep=None, rough=0.0):
    n = max(2, round((u1 - u0) / pitch))
    p = (u1 - u0) / n
    for i in range(n):
        u = u0 + (i + 0.5) * p
        if keep is None or keep(u):
            _merlon(K, F, u, y, z, p * 0.58, d, h, rough)


def _slit(K, F, u, z, h=0.2):
    """Una saetera con su marco claro."""
    K.box('pale', (0.13, 0.05, h + 0.08), (u, 0.015, z), M=F, tint=0.4)
    K.box('dark', (0.042, 0.056, h), (u, 0.0165, z), M=F, tint=0)


def _curtain(K, side, u0, u1, P, state, slits=True):
    """Un lienzo recto entre u0 y u1: zócalo, sillares, imposta, adarve, pretil y almenas."""
    F = _side_frame(K, side)
    back = SIDES[side][2] == 'back'
    walk, top, t = P['walk'], P['top'], THICK
    rnd = K.rnd
    w, c = u1 - u0, (u0 + u1) / 2
    h = _heights(K, side, top, walk, state)
    whole = state == 'ok'
    G = F @ Matrix.Translation((c, 0, 0))
    breast = walk + (top - walk) * 0.36
    # El pretil corona el lado de fuera: el que se ve en el frente, el de detrás en el fondo.
    py = -t + 0.05 if back else -0.05
    face_top = walk if back else breast

    if state in ('site', 'ruin'):
        # La zanja de los cimientos: vacía en el replanteo, a la vista donde la ruina ya no tiene muro.
        k = max(1, round(w / 0.2))
        for i in range(k):
            u = u0 + (i + 0.5) * w / k
            if h(u) < 0.3:
                if state == 'site':
                    K.box('soil', (w / k + 0.002, t + 0.14, 0.014), (u, -t / 2, 0.007), M=F, tint=rnd.uniform(0.0, 0.5))
                    continue
                # Los cimientos arrancados: tierra removida, de borde roto, y alguna piedra del relleno.
                for _ in range(3):
                    q = rnd.uniform(0.1, 0.24)
                    K.lathe('soil', [(q, 0), (q * 0.7, 0.012), (0.01, 0.016)], (*(F @ Vector((u + rnd.uniform(-0.1, 0.1), -t / 2 + rnd.uniform(-0.12, 0.14), 0))).xy, 0.0), 9, tint=rnd.uniform(0.1, 0.8))
                if rnd.random() < 0.8:
                    K.box('stone', (rnd.uniform(0.09, 0.17), rnd.uniform(0.07, 0.12), 0.05), (u, -t / 2 + rnd.uniform(-0.11, 0.11), 0.025), rnd.uniform(-0.5, 0.5), M=F)
    # El núcleo, a rebanadas: su borde es el de la rotura.
    n = max(1, round(w / 0.1))
    for i in range(n):
        u = u0 + (i + 0.5) * w / n
        hh = min(walk, h(u))
        if hh > 0.03:
            K.box('mortar', (w / n + 0.002, t, hh), (u, -t / 2, hh / 2), M=F, tint=0.5)
            if hh < walk - 0.01:
                for q in range(2):
                    K.box('stone', (w / n * rnd.uniform(0.7, 1), t * 0.42, 0.05), (u, -t * (0.27 + 0.48 * q), hh + rnd.uniform(-0.01, 0.02)), rnd.uniform(-0.2, 0.2), M=F)
        if h(u) > breast:
            K.box('mortar', (w / n + 0.002, 0.09, breast - walk), (u, py, (walk + breast) / 2), M=F, tint=0.5)
    limit = None if whole else (lambda u: h(u + c))
    K.masonry(G, w, 0, face_top, top=limit, size=1.12)
    if back:
        K.masonry(G @ Matrix.Translation((0, -t + 0.09, 0)), w, walk, breast, top=limit, size=0.9)
    # El zócalo saliente y la imposta, a piezas.
    for z, hz, out, mat in ((0.05, 0.1, 0.075, 'stone'), (walk - 0.02, 0.045, 0.065, 'pale')):
        u = u0
        while u < u1 - 0.02:
            ln = min(rnd.uniform(0.22, 0.36), u1 - u)
            if h(u + ln / 2) > z + hz:
                K.box(mat, (ln - 0.012, out, hz), (u + ln / 2, out / 2, z), M=F)
            u += ln
    # Las losas del adarve.
    a, b = (-t + 0.1, 0.03) if back else (-t - 0.02, -0.1)
    u = u0
    while u < u1 - 0.02:
        ln = min(rnd.uniform(0.13, 0.24), u1 - u)
        if h(u + ln / 2) > walk + 0.03:
            K.box('stone', (ln - 0.014, b - a, 0.03), (u + ln / 2, (a + b) / 2, walk + 0.004), M=F, tint=rnd.uniform(0.45, 1))
        u += ln
    if state in ('site', 'site2'):
        return h
    bald = BALD[side] if state == 'worn' else ()
    _merlons(K, F, u0 + 0.02, u1 - 0.02, py, breast, top - breast,
             keep=lambda u: h(u) > top - 0.02 and not any(a < u < b for a, b in bald), rough=ROUGH[state] if state != 'site3' else 0.15)
    if slits and walk > 0.6 and not back:
        k = max(1, round(w / 0.9))
        for i in range(k):
            u = u0 + (i + 0.5) * w / k
            if h(u) > walk:
                _slit(K, F, u, walk * 0.55, 0.22)
    return h


def _drum(K, x, y, r, top, state, seed_cut=None, cloth=(), slits=(), breast=0.075, merlon=0.14, bite=None):
    """Un cubo redondo con su zócalo, su imposta volada y sus almenas. `seed_cut`: lo que queda de alto
    en una ruina; `bite`: (ángulo, medio ancho, lo que queda), un mordisco en la corona; `cloth` y `slits`: hacia dónde miran sus paños y sus saeteras."""
    rnd = K.rnd
    jag = [rnd.uniform(-0.09, 0.09) for _ in range(12)]
    floor = top - breast - merlon
    cut = seed_cut if seed_cut is not None else 1.0

    def lim(a):
        if bite:
            off = abs((a - bite[0] + math.pi) % math.tau - math.pi)
            if off < bite[1]:
                return top * (bite[2] + 0.3 * (off / bite[1]) ** 2) + jag[int(a / math.tau * 12) % 12] * 0.5
        return 9.0 if cut >= 1 else top * (cut + 0.16 * math.sin(a + seed_cut * 40)) + jag[int(a / math.tau * 12) % 12]
    # Rota, el núcleo queda por debajo del anillo de sillares, con cascotes encima.
    solid = 9.0 if cut >= 1 else min(lim(math.tau * (i + 0.5) / 12) for i in range(12)) - 0.02
    if state == 'site':
        K.lathe('soil', [(r + 0.1, 0), (r + 0.1, 0.014)], (x, y, 0), 18, tint=0.2)
        for z in range(2):
            m = 13
            for i in range(m):
                a = math.tau * (i + 0.5 * z) / m
                if z == 0 or i < 7:
                    M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(a, 4, 'Z')
                    K.box('stone', (0.12, math.tau * r / m - 0.012, 0.115), (r - 0.03, 0, 0.065 + 0.12 * z), M=M)
        return
    if bite:
        solid = top * bite[2]
        K.lathe('mortar', [(r * 0.96, 0), (r * 0.96, solid)], (x, y, 0), 20, tint=0.4)
    if cut < 1 or bite:
        for _ in range(26):
            a, q = rnd.uniform(0, math.tau), r * 0.85 * math.sqrt(rnd.random())
            s = rnd.uniform(0.06, 0.13)
            K.box(rnd.choice(('stone', 'stone', 'mortar')), (s * 1.3, s, s * 0.8), (x + math.cos(a) * q, y + math.sin(a) * q, solid + s * 0.3), rnd.uniform(0, 3))
    k = 24
    for i in range(k):
        # El núcleo, en gajos.
        a = math.tau * (i + 0.5) / k
        h = min(floor, solid)
        if h > 0.02 and not bite:
            K.add('mortar', [(0, 0, 0)] + [(math.cos(q) * r, math.sin(q) * r, 0) for q in (a - math.pi / k, a + math.pi / k)]
                  + [(0, 0, h)] + [(math.cos(q) * r, math.sin(q) * r, h) for q in (a - math.pi / k, a + math.pi / k)],
                  [(3, 4, 5), (1, 2, 5, 4), (0, 1, 4, 3), (2, 0, 3, 5)], Matrix.Translation((x, y, 0)), 0.5)

    def ring(z0, z1, rad, depth, mat, size, gap=0.012, tint=None):
        """Una hilada en redondo, con sus piezas."""
        m = max(6, round(math.tau * rad / size))
        off = rnd.random()
        for i in range(m):
            a = (math.tau * (i + off) / m) % math.tau
            if lim(a) < z0 + (z1 - z0) * 0.4:
                continue
            M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(a, 4, 'Z')
            K.box(mat, (depth, math.tau * rad / m - gap, z1 - z0 - gap), (rad - depth / 2 + rnd.uniform(0, 0.01), 0, (z0 + z1) / 2), M=M, tint=tint)
    n = max(2, round(floor / 0.125))
    for i in range(n):
        ring(floor * i / n, floor * (i + 1) / n, r + 0.03, 0.05, 'stone', 0.185)
    ring(0, 0.11, r + 0.07, 0.1, 'stone', 0.2)
    if state in ('site2', 'site3'):
        for i in range(8):
            a = math.tau * i / 8 + 0.2
            p = Vector((x + math.cos(a) * (r + 0.13), y + math.sin(a) * (r + 0.13), 0))
            q = Vector((x + math.cos(a + math.tau / 8) * (r + 0.13), y + math.sin(a + math.tau / 8) * (r + 0.13), 0))
            K.beam('timber', p, p + UP * (top * 1.0 + rnd.uniform(-0.03, 0.05)), 0.036)
            z = UP * top * 0.5
            K.beam('plank', p + z, q + z, 0.03)
            K.beam('plank', p + z * 1.75, q + z * 1.75, 0.024)
    if state == 'site2':
        return
    if cut >= 1:
        ring(floor - 0.05, floor + 0.0, r + 0.075, 0.1, 'pale', 0.15)
        ring(floor, floor + breast, r + 0.06, 0.09, 'stone', 0.19)
        if not bite:
            K.lathe('plank', [(r, 0), (r, 0.012)], (x, y, floor), 18, tint=0.25)
        for q in range(-3, 4) if not bite else ():
            wd = 2 * math.sqrt(max(0.0, (r - 0.03) ** 2 - (q * 0.1) ** 2))
            K.box('plank', (0.088, wd, 0.012), (x + q * 0.1, y, floor + 0.014))
        k = max(7, round(math.tau * r / 0.3))
        for i in range(k):
            a = math.tau * (i + 0.5) / k
            n_ = Vector((math.cos(a), math.sin(a), 0))
            if lim(a) < top:
                continue
            _merlon(K, K.face(Vector((x, y, 0)) + n_ * (r + 0.015), n_), 0, 0, floor + breast, math.tau * r / k * 0.6, 0.09, merlon, ROUGH[state])
    for n_, z, h in slits:
        n_ = Vector(n_).normalized()
        if cut * top > z + h:
            _slit(K, K.face(Vector((x, y, 0)) + n_ * (r + 0.03), n_), 0, z, h)
    for n_, h in cloth:
        n_ = Vector(n_).normalized()
        F = K.face(Vector((x, y, 0)) + n_ * (r + 0.04), n_)
        if state == 'ok':
            K.banner(F, 0, floor - 0.08, 0.24, h, off=0.035)
        elif state == 'worn':
            _torn(K, F, 0, floor - 0.08, 0.24, h * 0.75)


def _torn(K, F, u, z, w, h):
    """Un paño rasgado: cuelga de media vara y le falta un lado."""
    K.box('gold', (w * 1.25, 0.025, 0.025), (u, 0.035, z), 0.12, M=F, axis='Y')
    K.add('cloth', [(u - w / 2, 0.036, z), (u + w * 0.42, 0.036, z), (u + w * 0.3, 0.05, z - h * 0.45), (u + w * 0.05, 0.05, z - h * 0.4),
                    (u - w * 0.1, 0.05, z - h), (u - w * 0.34, 0.05, z - h * 0.72), (u - w / 2, 0.05, z - h * 0.86)], [(0, 1, 2, 3, 4, 5, 6)], F, tint=0.4)


GATE_HALF, GATE_TOWER = 0.34, 0.42  # medio cuerpo del arco y el ancho de cada torre de la puerta
POMMEL = 0.035


def mast(P, state):
    """El mástil desnudo de la puerta, en su torre izquierda (en obras y en ruinas, un palo clavado en lo
    que haya de ella): su pie y su punta. De ahí cuelga el cliente la enseña."""
    foot = Vector((-R_OUT + 0.11, GATE_HALF + GATE_TOWER / 2, 0))
    z0, z1 = {'site': (0.0, 0.92), 'site2': (0.0, P['gate'] * 1.22), 'ruin': (0.1, P['gate'] * 1.08)}.get(state, (P['gate'] - 0.2, P['gate'] + 0.5))
    lean = Vector((0.05, -0.07, 0)) if state == 'ruin' else Vector((0.02, -0.02, 0)) if state == 'worn' else Vector((0, 0, 0))
    return foot + UP * z0, foot + lean + UP * z1


def _gate(K, P, state):
    """La puerta, en medio del lado izquierdo del frente: arco con sus hojas entre dos torres cuadradas."""
    F0 = _side_frame(K, 'W')
    H = P['gate']
    big = P['walk'] > 0.6
    gw, tw, out = 0.5, GATE_TOWER, 0.1  # el hueco, el ancho de cada torre y lo que salen
    half = GATE_HALF
    x1 = -R_IN + 0.02
    spring = 0.46 if big else 0.36
    crest = spring + gw / 2 + 0.16
    breast, merlon = 0.07, 0.13
    built = {'site2': 0.55}.get(state, 1.0)
    foot, tip = mast(P, state)
    K.bar('char' if state == 'ruin' else 'timber', foot, tip, 0.02)
    K.blob('gold', POMMEL, tip)
    if state == 'site':
        # Las plantas de las dos torres y el umbral, replanteados.
        for s in (-1, 1):
            y0, y1 = sorted((s * half, s * (half + tw)))
            x0 = -R_OUT - out
            K.block(x0 - 0.06, x1, y0 - 0.06, y1 + 0.06, 0, 0.014, 'soil')
            z = 0.25 if s > 0 else 0.13
            K.block(x0, x1, y0, y1, 0, z - 0.02)
            K.masonry(K.face((x0, (y0 + y1) / 2, 0), (-1, 0, 0)), tw, 0, z)
            K.masonry(K.face(((x0 + x1) / 2, y0, 0), (0, -1, 0)), x1 - x0, 0, z)
            K.quoins(x0, y0, 0, z)
        return half + tw
    # El cuerpo del arco.
    xf = -R_OUT - 0.03
    F = K.face((xf, 0, 0), (-1, 0, 0))
    zc = (P['walk'] + 0.28 if big else crest) if state != 'site2' else spring + 0.04
    hole = [(-gw / 2 - 0.07, gw / 2 + 0.07, 0, spring + 0.02), (-gw / 2 + 0.0, gw / 2 - 0.0, 0, spring + gw / 2 + 0.06)]
    K.block(xf + 0.03, x1, -half, half, spring + gw / 2 if state != 'site2' else 0, zc)
    K.block(xf + 0.12, x1, -half, half, 0, spring + gw / 2 if state != 'site2' else 0.02)
    K.masonry(F @ Matrix.Translation((0, -0.03, 0)), 2 * half, 0, zc, hole, size=0.9)
    D = F @ Matrix.Translation((0, 0.02, 0))

    def voussoirs(lost=()):
        for i in range(9):
            a = math.pi * (i + 0.5) / 9
            if i not in lost:
                q = gw / 2 + 0.035
                K.box('pale', (q * math.pi / 9 * 0.92, 0.07, 0.1), (math.cos(a) * q, 0.035, spring + math.sin(a) * q), math.pi / 2 - a, M=D, axis='Y')
    if state == 'ruin':
        K.box('dark', (gw, 0.03, spring + 0.02), (0, 0.0, spring / 2), M=D)
        # Una hoja vencida y la otra en el suelo.
        L = D @ Matrix.Translation((gw / 2, 0.02, 0)) @ Matrix.Rotation(0.75, 4, 'Z')
        for i in range(2):
            K.box('plank', (0.11, 0.025, spring * (0.95 - 0.25 * i)), (-0.06 - 0.12 * i, 0, spring * 0.45), M=L)
        for i in range(3):
            K.box('char' if i == 1 else 'plank', (0.1, spring * 1.1, 0.03), (-0.16 + 0.11 * i, 0.24, 0.03 + 0.012 * i), 0.3, M=D)
        voussoirs((3, 4))
    elif state == 'site2':
        K.box('dark', (gw, 0.03, spring), (0, 0.0, spring / 2), M=D)
        # La cimbra del arco, de madera, esperando sus dovelas.
        for s in (-1, 1):
            K.box('plank', (0.05, 0.06, spring), (s * (gw / 2 - 0.02), 0.03, spring / 2), M=D)
        for i in range(8):
            a = math.pi * (i + 0.5) / 8
            K.box('plank' if 1 < i < 6 else 'pale', (gw / 2 * math.pi / 8, 0.07, 0.05 if 1 < i < 6 else 0.1), (math.cos(a) * gw / 2, 0.03, spring + math.sin(a) * gw / 2), math.pi / 2 - a, M=D, axis='Y')
    else:
        if state == 'site3':
            # El arco cerrado sobre su cimbra, todavía sin hojas.
            K.box('dark', (gw, 0.03, spring + 0.02), (0, 0.0, spring / 2), M=D)
            K.lathe('dark', [(gw / 2, 0), (gw / 2, 0.02)], segs=16, M=D @ kit.frame(Vector((0, 0, spring)), Vector((1, 0, 0)), Vector((0, 0, -1)), Vector((0, 1, 0))))
            voussoirs()
            for u in (-0.12, 0.12):
                K.box('plank', (0.04, 0.05, spring + 0.14), (u, 0.03, spring / 2 + 0.07), M=D)
            K.box('plank', (gw, 0.05, 0.04), (0, 0.035, spring), M=D)
        else:
            K.door(D, 0, gw, spring, arch=True, steps=0)
            K.box('gold', (0.05, 0.02, 0.05), (0.06, 0.06, spring * 0.5), math.pi / 4, M=D, axis='Y')
        # El pretil sobre el arco.
        K.box('pale', (2 * half, 0.07, 0.045), (0, 0.02, zc), M=F)
        K.block(xf, xf + 0.09, -half, half, zc, zc + 0.05, 'stone')
        _merlons(K, F, -half, half, -0.045, zc + 0.05, 0.13, 0.09, 0.22, rough=ROUGH[state])
    # Las dos torres.
    for s in (-1, 1):
        y0, y1 = sorted((s * half, s * (half + tw)))
        x0 = -R_OUT - out
        top = H * built
        frac = {'ruin': 0.62 if s > 0 else 0.86}.get(state, 1.0)
        floor = top - breast - merlon if state != 'site2' else top
        jag = [K.rnd.uniform(-0.07, 0.07) for _ in range(9)]

        def lim(u, floor=floor, frac=frac, jag=jag, s=s):
            return 9.0 if frac >= 1 else floor * (frac + 0.45 * u * s) + jag[int((u + 1) * 7) % 9]
        zt = floor if frac >= 1 else floor * (frac - 0.1)
        K.block(x0, x1, y0, y1, 0, zt)
        L = K.face((x0, (y0 + y1) / 2, 0), (-1, 0, 0))
        Q = K.face(((x0 + x1) / 2, y0, 0), (0, -1, 0))
        K.masonry(L, tw, 0, floor, top=lim)
        K.masonry(Q, x1 - x0, 0, floor, top=lim)
        K.quoins(x0, y0, 0, zt)
        K.box('stone', (tw + 0.1, 0.09, 0.1), (0, 0.03, 0.05), M=L)
        K.box('stone', (x1 - x0 + 0.05, 0.09, 0.1), (0, 0.03, 0.05), M=Q)
        if state == 'site2':
            K.scaffold(L, tw + 0.1, H * 0.95, (H * 0.42,), 0.13, ladder=0.0 if s > 0 else None)
            continue
        if frac < 1:
            K.box('stone', (x1 - x0 - 0.05, tw * 0.8, 0.05), ((x0 + x1) / 2, (y0 + y1) / 2, zt + 0.02), 0.15)
            _torn(K, L, 0, zt * 0.85, 0.24, 0.3)
            continue
        e = 0.05
        K.box('pale', (x1 - x0 + 2 * e, tw + 2 * e, 0.05), ((x0 + x1) / 2, (y0 + y1) / 2, floor - 0.005), tint=0.6)
        K.box('plank', (x1 - x0, tw, 0.02), ((x0 + x1) / 2, (y0 + y1) / 2, floor + 0.025), tint=0.3)
        for nn, o, wd in (((-1, 0, 0), (x0 - e, (y0 + y1) / 2, 0), tw + 2 * e), ((0, -1, 0), ((x0 + x1) / 2, y0 - e, 0), x1 - x0 + 2 * e),
                          ((1, 0, 0), (x1 + e, (y0 + y1) / 2, 0), tw + 2 * e), ((0, 1, 0), ((x0 + x1) / 2, y1 + e, 0), x1 - x0 + 2 * e)):
            C = K.face(o, nn)
            K.box('stone', (wd, 0.08, breast), (0, -0.04, floor + 0.02 + breast / 2), M=C)
            _merlons(K, C, -wd / 2, wd / 2, -0.04, floor + 0.02 + breast, merlon - 0.02, 0.08, 0.24, rough=ROUGH[state])
        if state == 'ok':
            K.banner(L, 0, floor - 0.08, 0.25, 0.5 if big else 0.42)
        elif state == 'site3':
            K.scaffold(L, tw + 0.1, H * 0.98, (H * 0.36, H * 0.7), 0.13, ladder=0.0 if s < 0 else None)
        else:
            _torn(K, L, 0, floor - 0.08, 0.25, 0.36)
    # El umbral enlosado.
    K.paving(-R_OUT - 0.42, -R_OUT - 0.02, -0.34, 0.34, skip=0.7 if state == 'ok' else 1.1, size=0.9)
    return half + tw


def _strip(name, K, front, half_w=0.36):
    """El suelo del pie: tierra que se funde con la hierba a los dos lados de la línea del muro."""
    m = kit.rich(name, '#a08651', '#cbb27c', grain=7.0, grain_amt=0.35, ao=0.2)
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
            if hasattr(v, 'links'):
                nt.links.new(v, n.inputs[i])
            elif v is not None:
                n.inputs[i].default_value = v
        return n.outputs[0]
    d = op('MAXIMUM', op('ABSOLUTE', sep.outputs[0]), op('ABSOLUTE', sep.outputs[1]))
    d = op('ABSOLUTE', op('SUBTRACT', d, R_IN + THICK / 2))
    noise = nt.nodes.new('ShaderNodeTexNoise')
    noise.inputs['Scale'].default_value = 5.0
    noise.inputs['Detail'].default_value = 5.0
    nt.links.new(pos, noise.inputs['Vector'])
    d = op('ADD', d, op('MULTIPLY', op('SUBTRACT', noise.outputs[0], 0.5), 0.34))
    a = kit._ramp(nt, d, [(half_w * 0.55, (1, 1, 1, 1)), (half_w, (0, 0, 0, 1))])
    nt.links.new(a, p.inputs['Alpha'])
    # El frente lleva sólo la franja de fuera (lo de dentro lo taparían los edificios); el fondo, la de dentro.
    q, e, c = 4.3, 2.9, R_IN + 0.1
    quads = [(-q, -c, -q, q), (-c, q, -q, -c)] if front else [(e, c, -c, c), (-c, e, e, c)]
    vs, fs = [], []
    for x0, x1, y0, y1 in quads:
        b = len(vs)
        vs += [(x0, y0, 0.003), (x1, y0, 0.003), (x1, y1, 0.003), (x0, y1, 0.003)]
        fs.append((b, b + 1, b + 2, b + 3))
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    o.visible_shadow = False
    bpy.context.scene.collection.objects.link(o)


def _yard(K, side, u, v=0.0):
    """Un punto por fuera del pie de un lado del frente."""
    p = _side_frame(K, side) @ Vector((u, v, 0))
    return p.x, p.y


def _stakes(K, side, v):
    """El cordel del replanteo, a lo largo de un lado."""
    F = _side_frame(K, side)
    pts = [F @ Vector((u, v, 0)) for u in (-3.2, -2.1, -1.0, 1.0, 2.1, 3.2)]
    for p in pts:
        K.beam('plank', p, p + UP * 0.24, 0.036)
    for a, b in zip(pts, pts[1:]):
        K.beam('cream', a + UP * 0.19, b + UP * 0.19, 0.014)


def _back(P, D, state):
    K = Kit(901)
    top_cut = {'ruin': 0.55}.get(state)
    b = CORNER - 0.02
    mid = P['mid']
    for side in ('N', 'E'):
        for u0, u1 in ((-b, -0.2), (0.2, b)):
            _curtain(K, side, u0, u1, P, state)
    grow = 0.55 if state == 'site2' else 1
    if state == 'site':
        _stakes(K, 'N', 0.16)
        _stakes(K, 'E', 0.16)
    m = R_IN + THICK * 0.72
    for x, y in ((0, m), (m, 0)):
        _drum(K, x, y, P['r'] * 0.86, mid * grow, state, {'ruin': 0.72}.get(state) if y else None, slits=() if mid < 1 else ((VIEW, mid * 0.5, 0.2),))
    _drum(K, CORNER, CORNER, P['r'] * 1.06, P['tower'] * grow, state, top_cut, cloth=((VIEW, 0.44),))
    if state in ('worn', 'ruin'):
        for x, y, r, n in ((R_IN - 0.05, 1.5, 0.4, 26), (-1.7, R_IN - 0.05, 0.4, 26)):
            K.rubble(x, y, r if state == 'ruin' else r * 0.6, n * (2 if state == 'ruin' else 1), ('stone', 'stone', 'mortar', 'pale'), 0.12)
    return K


def _front(P, D, state):
    K = Kit(902)
    b = CORNER - 0.02
    gate = _gate(K, P, state) - 0.02
    for u0, u1 in ((-b, -gate), (gate, b)):
        _curtain(K, 'W', u0, u1, P, state)
    # El lado derecho va seguido, sin cubo en medio: con el castillo en ese hueco se empastaban.
    _curtain(K, 'S', -b, b, P, state)
    grow = 0.55 if state == 'site2' else 1
    tall = P['walk'] > 0.6
    slit = 0.2 if tall else 0.16
    left, right = (-1, 0, 0), (0, -1, 0)
    _drum(K, -CORNER, -CORNER, P['r'] * 1.06, P['tower'] * grow, state, 0.74 if state == 'ruin' else None, cloth=((VIEW, 0.5 if tall else 0.4),),
          slits=((left, P['tower'] * 0.42, slit), (right, P['tower'] * 0.42, slit)), bite=(-1.85, 0.75, 0.5) if state == 'worn' else None)
    for x, y, cut in ((-CORNER, CORNER, None), (CORNER, -CORNER, 0.62)):
        _drum(K, x, y, D['r'], D['tower'] * (0.8 if state == 'site2' else 1), state, cut if state == 'ruin' else None,
              bite=(-2.0, 0.55, 0.72) if state == 'worn' and x > 0 else None, cloth=((VIEW, 0.5 if D['tower'] > 1 else 0.4),), slits=((left if y > 0 else right, D['tower'] * 0.42, slit),))
    if state == 'site':
        _stakes(K, 'W', 0.2)
        _stakes(K, 'S', 0.2)
        for side, u, n in (('W', -1.5, 7), ('W', 2.6, 5), ('S', 1.2, 7), ('S', -1.9, 7), ('S', -2.4, 5)):
            K.ashlar(*_yard(K, side, u, 0.12), n)
        for side, u in (('W', 1.6), ('S', 0.1), ('S', -1.2)):
            # La tierra sacada de la zanja.
            K.lathe('soil', [(0.17, 0), (0.12, 0.06), (0.04, 0.11), (0.01, 0.12)], (*_yard(K, side, u, 0.2), 0), 11)
        x, y = _yard(K, 'W', -2.5, 0.2)
        K.lumber(x, y, math.pi / 2, 0.6, 6)
    elif state == 'site3':
        W, Q = _side_frame(K, 'W'), _side_frame(K, 'S')
        for F, u, w in ((W, -2.1, 1.3), (Q, 2.2, 1.2), (Q, -0.6, 1.5)):
            K.scaffold(F @ Matrix.Translation((u, 0.02, 0)), w, P['top'] * 1.2, (P['top'] * 0.58,), 0.17, ladder=0.2)
        for side, u in (('W', 1.6), ('S', 0.75)):
            K.ashlar(*_yard(K, side, u, 0.14), 6)
        x, y = _yard(K, 'S', -2.3, 0.2)
        K.lumber(x, y, 0.0, 0.6, 5)
        K.barrel(*_yard(K, 'W', 2.2, 0.16), 0.9)
    elif state == 'site2':
        W, H = _side_frame(K, 'W'), P['top']
        S_ = _side_frame(K, 'S')
        for F, u, w in ((W, 2.2, 1.5), (S_, 1.8, 1.7), (S_, -2.1, 1.5)):
            K.scaffold(F @ Matrix.Translation((u, 0.02, 0)), w, max(0.62, H * 1.12), (max(0.3, H * 0.52),), 0.17, ladder=0.2)
        for side, u in (('W', -1.7), ('S', 0.55), ('S', -0.8)):
            x, y = _yard(K, side, u, 0.2)
            K.ashlar(x, y, 7)
        x, y = _yard(K, 'W', -2.5, 0.2)
        K.lumber(x, y, math.pi / 2, 0.6, 6)
        K.barrel(*_yard(K, 'W', -1.35, 0.14), 0.9)
    elif state in ('worn', 'ruin'):
        big = 2.6 if state == 'ruin' else 1.0
        mats = ('stone', 'stone', 'mortar', 'pale')
        spots = [('W', 2.3, 0.36, 28), ('W', -1.9, 0.26, 18), ('S', 1.7, 0.3, 20)]
        # En la ruina el cascote del boquete queda fuera y a los lados: el paso se ve libre.
        spots += [('S', -1.7, 0.4, 34)] if state == 'worn' else [('S', -0.5, 0.26, 26), ('S', -3.0, 0.24, 22)]
        for side, u, r, n in spots:
            x, y = _yard(K, side, u, 0.12)
            K.rubble(x, y, r * (1.2 if state == 'ruin' else 1), int(n * big), mats, 0.17 if state == 'ruin' else 0.12)
        W, Q = _side_frame(K, 'W'), _side_frame(K, 'S')
        for F, u in ((W, 1.35), (W, -1.35), (Q, 0.75), (Q, 2.6)):
            K.crack(F, u, 0.02, P['walk'] * 0.98, 0.03, 0.08)
        if state == 'ruin':
            for _ in range(26):
                # Sillares sueltos, esparcidos por delante del paso.
                p = Q @ Vector((K.rnd.uniform(-2.8, -0.7), K.rnd.uniform(0.05, 0.4), 0.03))
                z = K.rnd.uniform(0.05, 0.1)
                K.box('stone', (z * 1.4, z, z * 0.7), p, K.rnd.uniform(0, 3))
            for a, c in (((-2.55, 0.22, 0.03), (-3.05, -0.1, 0.42)), ((-0.95, 0.24, 0.03), (-0.42, -0.1, 0.4))):
                K.beam('char', Q @ Vector(a), Q @ Vector(c), 0.06)
            for F, u, w, z in ((Q, -2.0, 0.55, 0.06), (W, 1.55, 0.36, 0.1)):
                pts = [F @ Vector((u + i * w / 4 - w / 2, 0.14 + 0.13 * j + 0.02 * math.sin(i * 2), z + 0.03 * math.sin(i * 1.9 + j * 2) - 0.02 * j)) for j in range(3) for i in range(5)]
                K.add('cloth', pts, [(j * 5 + i, j * 5 + i + 1, j * 5 + i + 6, j * 5 + i + 5) for j in range(2) for i in range(4) if (i, j) != (3, 1)], tint=0.5)
    return K


def _soot(P, state):
    kit.SOOT.clear()
    if state == 'worn':
        kit.SOOT += [(0.95, -R_OUT, P['walk'], 0.34), (-R_OUT, 1.65, P['walk'], 0.3), (-R_OUT, -1.6, P['walk'], 0.3), (-1.7, -R_OUT, P['walk'], 0.3)]
    elif state == 'ruin':
        kit.SOOT += [(0.55, -R_OUT, P['walk'], 0.3), (-1.4, -R_OUT, P['walk'], 0.24), (-R_OUT, 0.1, 0.75, 0.3), (-R_OUT, 1.4, P['walk'], 0.24)]


W, H, OX, OY = 1320, 780, 560, 450  # el lienzo, y dónde cae en él el centro del bloque


def sprites(variant='C', state='ok'):
    """Las dos mitades de una variante: {'back'|'front': (color, máscara, sombra, origen)}."""
    V = VARIANTS[variant]
    S.reset()
    S.setup(W, H, OX, OY, samples=48)
    # La misma luz que town.py.
    sun = bpy.data.objects['sun'].data
    sun.energy, sun.color = 4.6, (1.0, 0.93, 0.8)
    bpy.data.objects['fill'].data.energy = 0.5
    bpy.data.objects['eo_ground'].scale = (3, 3, 1)
    _soot(V['front'], state)
    parts = {}
    for half in HALVES:
        before = set(bpy.context.scene.objects)
        K = (_back if half == 'back' else _front)(V[half], V['side'], state)
        # El verdín, sólo al pie: con el de los edificios el lienzo bajo del frente sale verde entero.
        K.weather, K.moss = patina.amount(state), (6.0, 0.08)
        K.flush()
        _strip(f'strip_{half}', K, half == 'front')
        parts[half] = [o for o in bpy.context.scene.objects if o not in before]
    out = {}
    for half in HALVES:
        other = parts['front' if half == 'back' else 'back']
        for o in other:
            o.visible_camera = False
        color = S.render_color()
        mask = S.render_mask(color)
        for o in other:
            o.visible_camera, o.hide_render = True, True
        shadow = S.render_shadow()
        for o in other:
            o.hide_render = False
        out[half] = (color, mask, shadow, (OX, OY))
    return out


def flag_point(variant='C', state='ok'):
    """La punta del palo de la puerta en píxeles del lienzo: de ahí cuelga el cliente la enseña."""
    _, p = mast(VARIANTS[variant]['front'], state)
    return OX + (p.x - p.y) * 64, OY - (p.x + p.y) * 32 - (p.z * math.cos(S.ELEVATION) + POMMEL) * S.PX_PER_UNIT


def frames(variant='C', states=STATES):
    """Los fotogramas de las dos mitades para `pack.pack`, con el ancla en el centro del bloque."""
    import pack
    out = {h: [] for h in HALVES}
    for state in states:
        for half, (color, mask, shadow, origin) in sprites(variant, state).items():
            name = 'wallBack' if half == 'back' else 'wallFront'
            flag = flag_point(variant, state) if half == 'front' else None
            out[half].append(pack.Frame(f'img.building.{name}.{state}', origin, color, mask, shadow, flag=flag))
    return out


def generate(atlas_id):
    """El atlas de la muralla (SPEC-BUILDING-SPRITES §4.3): las dos mitades de la C en sus seis estados."""
    assert atlas_id == 'wall'
    both = frames('C')
    return both['back'] + both['front'], 7
