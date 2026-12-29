"""El taller (E50): donde se elabora el bien de la civilización, a huella de 2 × 2.

Diseño propio, a partir de los obradores antiguos y medievales. Vale para las cuatro
civilizaciones (vino, seda, especias y pieles): los enseres son de oficio, no de un solo género.
- 0 (A): una nave de piedra con tejado de pizarra y lucernario, portón abierto, y delante una
  fragua de chimenea ancha y un cobertizo con la prensa y las tinajas. Es el del juego (Q2).
- 1 (B): un patio de artesanos: un porche de teja en escuadra, con telar, prensa de viga, tinajas
  y fardos, y en el rincón un horno de botella.

Interfaz, como la de `castle.py`: `sprite(variant, state)` → (color, máscara, sombra, origen), con
el origen en el centro de la huella. Los estados, en `STATES`; `generate(atlas_id)` da
los seis fotogramas del atlas, con la punta del asta de la enseña.
"""
import math

from mathutils import Matrix, Vector

from models import kit
from models.kit import UP
from models.kit_extra import LEFT, RIGHT, Kit2, begin, frames, render
from models.town import _profile

VARIANTS = {0: 'A', 1: 'B'}
STATES = {0: ('site', 'site2', 'site3', 'ok', 'worn', 'ruin'), 1: ('ok',)}

# La nave de A: cumbrera de izquierda a fondo (eje X), hastial a la luz.
X0, X1, Y0, Y1 = -0.84, 0.86, 0.14, 0.84
ZW, RISE = 0.86, 0.46
# La fragua: el macizo de la chimenea, delante de la nave.
FX0, FX1, FY0 = 0.34, 0.82, -0.36
SX0 = -0.62  # el arranque del cobertizo
# El asta de la enseña, corta, en la cumbrera del hastial: (pie, alto).
POLE = ((X0 - 0.03, (Y0 + Y1) / 2, ZW + RISE), 0.36)


class Shop(Kit2):
    alias = {'shingle': 'slate', 'shingleD': 'slateD'}


def _stack(K, top, broken=False, glow=True, cap=True):
    """La fragua y su chimenea: un macizo con el hogar abierto a la izquierda y el cañón ancho."""
    zb = 0.92
    hole = (-0.13, 0.13, 0.2, 0.52)
    K.tower(FX0, FX1, FY0, Y0, 0, zb, mat='stone', holes_l=[hole])
    F = K.face((FX0, (FY0 + Y0) / 2, 0), LEFT)
    # El hogar: arco de ladrillo, brasas y la repisa.
    K.box('dark', (0.26, 0.02, 0.32), (0, 0.004, 0.36), M=F, tint=0)
    if glow:
        K.box('glow', (0.2, 0.02, 0.2), (0, 0.008, 0.32), M=F)
        for i in range(9):
            K.blob('ember', 0.03, F @ Vector((-0.1 + 0.025 * i, 0.03 + 0.02 * (i % 3), 0.235 + 0.014 * (i % 2))), 0.7)
    for s in (-1, 1):
        for j in range(4):
            K.box('brick', (0.05, 0.05, 0.07), (s * 0.15, 0.025, 0.235 + j * 0.076), M=F)
    K.box('pale', (0.4, 0.06, 0.06), (0, 0.03, 0.55), M=F)
    K.box('stone', (0.36, 0.13, 0.18), (0, 0.065, 0.09), M=F)
    K.box('pale', (0.4, 0.16, 0.035), (0, 0.08, 0.195), M=F)
    # Los hombros y el cañón.
    cx, cy = (FX0 + FX1) / 2, (FY0 + Y0) / 2 + 0.02
    for g, z in ((0.03, 0.0), (-0.03, 0.05), (-0.055, 0.1)):
        K.box('pale' if g > 0 else 'stone', (FX1 - FX0 + 2 * g, Y0 - FY0 + 2 * g, 0.055), (cx, (FY0 + Y0) / 2, zb + z + 0.025), tint=0.5)
    w = 0.17
    if broken:
        K.block(cx - w, cx + w, cy - w, cy + w, zb, top - 0.12)
        for o, n in (((cx - w, cy, 0), LEFT), ((cx, cy - w, 0), RIGHT)):
            K.masonry(K.face(o, n), 2 * w, zb + 0.1, top + 0.06, size=0.85, top=lambda u: top - 0.04 + u * 0.55)
        return
    K.tower(cx - w, cx + w, cy - w, cy + w, zb, top, mat='stone')
    K.quoins(cx - w, cy - w, zb + 0.12, top - 0.06)
    if not cap:
        return
    # El remate: dos cornisas de ladrillo y el tiro.
    for g, z, m in ((0.03, 0.0, 'brick'), (0.06, 0.05, 'pale')):
        K.box(m, (2 * w + 2 * g, 2 * w + 2 * g, 0.05), (cx, cy, top + z + 0.025), tint=0.6)
    for sx in (-1, 1):
        for sy in (-1, 1):
            K.box('brick', (0.07, 0.07, 0.12), (cx + sx * 0.12, cy + sy * 0.12, top + 0.16))
    K.box('dark', (0.24, 0.24, 0.01), (cx, cy, top + 0.105), tint=0)
    K.box('pale', (0.38, 0.38, 0.04), (cx, cy, top + 0.235), tint=0.7)


def _portal(K, G, open_=True):
    """El portón de arco de la nave, abierto, con tinajas en el umbral y las hojas a los lados."""
    w, h = 0.4, 0.42
    K.archway(G, 0, w, h)
    if open_:
        # Dentro, el género: una tinaja y un fardo en el umbral.
        for u, r in ((0.09, 0.5), (-0.07, 0.42)):
            p = G @ Vector((u, 0.068, 0))
            K.dolium(p.x, p.y, r)
        for s in (-1, 1):
            K.pre = G @ Matrix.Translation((s * (w / 2 + 0.05), 0.05, 0)) @ Matrix.Rotation(s * 0.5, 4, 'Z')
            for i in range(3):
                K.box('plank', (0.058, 0.022, h + 0.05 + 0.05 * i), (s * (0.03 + 0.062 * i), 0, (h + 0.05 + 0.05 * i) / 2))
            for z in (0.1, 0.36):
                K.box('iron', (0.18, 0.034, 0.026), (s * 0.09, 0, z), tint=0.2)
            K.pre = None


def _bench(K, x0, x1, y, tools=True):
    """El banco de trabajo, con su torno, mazos y piezas a medio hacer."""
    c, w = (x0 + x1) / 2, x1 - x0
    for x in (x0 + 0.04, x1 - 0.04):
        for d in (-0.08, 0.08):
            K.beam('timber', (x, y + d, 0), (x, y + d, 0.3), 0.045)
    K.box('plank', (w, 0.23, 0.045), (c, y, 0.32), tint=0.8)
    K.box('plank', (w * 0.9, 0.17, 0.025), (c, y, 0.12), tint=0.2)
    if tools:
        K.box('timber', (0.1, 0.045, 0.045), (x0 + 0.12, y - 0.03, 0.37), 0.4)
        K.bar('plank', (x0 + 0.12, y - 0.03, 0.37), (x0 + 0.26, y - 0.08, 0.36), 0.012)
        K.amphora(x0 + 0.3, y + 0.05, 0.6, 0.34)
        K.blob('ochre', 0.045, (x1 - 0.12, y - 0.02, 0.37))
        K.box('hide', (0.13, 0.11, 0.02), (x1 - 0.25, y - 0.04, 0.352), 0.3)


def _hide_rack(K, a, b, h=0.5, mat='hide'):
    """Un bastidor con una piel (o un paño) tensada."""
    a, b = Vector((*a, 0)), Vector((*b, 0))
    d = (b - a).normalized()
    for p in (a, b):
        K.beam('timber', p, p + UP * h, 0.035)
    K.beam('timber', a + UP * (h - 0.02) - d * 0.04, b + UP * (h - 0.02) + d * 0.04, 0.03)
    K.beam('timber', a + UP * 0.08, b + UP * 0.08, 0.026)
    L = (b - a).length
    pts = [(0.14, 0.93), (0.5, 0.86), (0.86, 0.93), (0.8, 0.62), (0.9, 0.28), (0.62, 0.34), (0.5, 0.22), (0.38, 0.34), (0.1, 0.28), (0.2, 0.62)]
    n = d.cross(UP) * 0.012
    for s in (-1, 1):
        K.add(mat, [a + d * (L * u) + UP * (h * v) + n * s for u, v in pts], [tuple(range(len(pts)))], tint=0.6)


def _louver(K, x0, x1, burnt=False):
    """El lucernario de la cumbrera: por donde sale el humo."""
    yc, zr = (Y0 + Y1) / 2, ZW + RISE
    c, w, d = (x0 + x1) / 2, x1 - x0, 0.2
    wood = 'char' if burnt else 'timber'
    K.block(x0 + 0.02, x1 - 0.02, yc - d / 2 + 0.02, yc + d / 2 - 0.02, zr - 0.14, zr + 0.12, 'dark')
    for x in (x0, x1):
        for y in (yc - d / 2, yc + d / 2):
            K.beam(wood, (x, y, zr - 0.16), (x, y, zr + 0.13), 0.035)
    for z in (0.0, 0.055, 0.11):
        K.box('plank', (w, 0.02, 0.026), (c, yc - d / 2, zr + z - 0.02), 0.5, axis='X')
        K.box('plank', (0.02, d, 0.026), (x0, yc, zr + z - 0.02))
    if not burnt:
        K.gable_roof((c, yc), d, w, zr + 0.13, 0.12, 'X', eave=0.06, over=0.06, style='shingle', sag=0, barge=True)


def _nave(K, state):
    """Los muros de la nave y su cubierta. Devuelve el hastial y el costado."""
    worn = state == 'worn'
    G, S = K.tower(X0, X1, Y0, Y1, 0, ZW, mat='stone', holes_l=[(-0.26, 0.26, 0, 0.68)])
    K.quoins(X0, Y0, 0, ZW)
    w = Y1 - Y0
    K.gable(G, w, ZW, RISE)
    K.timbering(G, w, ZW - 0.06, ZW, 2, rise=RISE, brace=False)
    _portal(K, G, not worn)
    K.window(S, 0.42, 0.62, 0.15, 0.2, shutters=False)
    c = ((X0 + X1) / 2, (Y0 + Y1) / 2)
    K.tone = 0.5
    if worn:
        # La mitad del fondo se ha hundido: quedan los pares quemados.
        xm = 0.06
        K.wear = 0.8
        K.gable_roof(((X0 + xm) / 2, c[1]), w, xm - X0, ZW, RISE, 'X', eave=0.1, over=0.07, style='shingle', sag=0.1, holes=[(0.1, 0.5, 0.26, 0.24)])
        K.wear = 0
        K.block(xm + 0.05, X1 - 0.08, Y0 + 0.08, Y1 - 0.08, ZW, ZW + 0.01, 'dark')
        for i, (x, q) in enumerate(((0.2, 0.86), (0.36, 0.5), (0.52, 0.72), (0.68, 0.34), (0.8, 0.92))):
            a = Vector((x, Y0 - 0.06, ZW - 0.06))
            b = Vector((x, c[1], ZW + RISE - 0.02))
            K.beam('char', a, a.lerp(b, q), 0.05)
            a2 = Vector((x, Y1 + 0.02, ZW - 0.02))
            K.beam('char', a2, a2.lerp(b, (q * 1.7) % 1), 0.05)
        K.beam('char', (0.1, c[1], ZW + RISE - 0.06), (0.5, c[1], ZW + 0.12), 0.06)
        return G, S
    K.gable_roof(c, w, X1 - X0, ZW, RISE, 'X', eave=0.1, over=0.07, style='shingle', sag=0.03)
    return G, S


def _shed(K, worn=False):
    """El cobertizo abierto, entre la fragua y el portón, con su faldón de tabla."""
    x0, x1, yf, zf, zb = SX0, FX0 - 0.02, FY0 - 0.02, 0.84, 1.0
    for x in (x0 + 0.04,):  # por la derecha, la carrera se apoya en la fragua
        K.beam('timber', (x, yf, 0), (x, yf, zf), 0.055)
        for s in (-1, 1):
            if x0 < x + s * 0.13 < x1:
                K.beam('timber', (x, yf, zf - 0.15), (x + s * 0.13, yf, zf - 0.01), 0.032)
    K.beam('timber', (x0 - 0.03, yf, zf), (x1, yf, zf), 0.055)
    c, n = (x0 + x1) / 2, 11
    pw = (x1 - x0 + 0.08) / n
    a, b = Vector((0, yf - 0.09, zf + 0.0)), Vector((0, Y0 + 0.1, zb + 0.02))
    for i in range(n):
        if worn and i in (3, 4, 7, 8, 9):
            if i != 8:
                q = a.lerp(b, 0.62)
                x = Vector((x0 - 0.04 + (i + 0.5) * pw, 0, 0))
                K.beam('char', x + q, x + b, 0.045)
            continue
        x = x0 - 0.04 + (i + 0.5) * pw
        for q0, q1, lift in ((0.0, 0.56, 0.0), (0.46, 1.0, 0.022)):
            p, r = a.lerp(b, q0) + UP * lift, a.lerp(b, q1) + UP * lift
            d = r - p
            M = Matrix.Translation((x, *((p + r) / 2).yz)) @ Matrix.Rotation(math.atan2(d.z, d.y), 4, 'X')
            K.box('plank', (pw - 0.01, d.length, 0.024), M=M)
    if not worn:
        for y, z in ((a.y + 0.05, a.z + 0.03), ((a.y + b.y) / 2, (a.z + b.z) / 2 + 0.03)):
            K.box('timber', (x1 - x0 + 0.06, 0.03, 0.02), (c, y, z))
    # La lona del dueño: cubre la mitad del faldón que da a la luz y cuelga por el alero.
    d = (b - a) / 4
    u0, u1 = x0 - 0.07, x0 + 0.56
    n = 6
    cols = [u0 + (u1 - u0) * i / n for i in range(n + 1)]

    def at(i, j):
        """Un punto de la lona: j = -1, el borde que cuelga; de 0 a 4, por el faldón."""
        if j < 0:
            return Vector((cols[i], a.y - 0.03, a.z - (0.05 if i % 2 else 0.1)))
        return Vector((cols[i], 0, 0)) + a + d * j + UP * (0.075 + 0.01 * math.sin(i * 1.9 + j * 1.3))
    for i in range(n):
        for j in range(-1, 4):
            if worn and (j > 2 or (i + 2 * j) % 5 == 1 or (i > 3 and j > 0)):
                continue
            K.add('cloth', [at(i, j), at(i + 1, j), at(i + 1, j + 1), at(i, j + 1)], [(0, 1, 2, 3)], tint=0.5)
    if not worn:
        for x in (u0 + 0.01, u1 - 0.01):
            K.beam('cream', Vector((x, 0, 0.05)) + a, Vector((x, 0, 0.05)) + a + d * 4, 0.014)
    # Y el guardapolvo, en el resto del alero.
    F = K.face((0, yf - 0.09, 0), RIGHT)
    k, w = 4, x1 + 0.03 - u1
    for i in range(k):
        q0, q1 = -(u1 + i * w / k), -(u1 + (i + 1) * w / k)
        if worn and i != 2:
            continue
        h = 0.15
        K.add('cloth', [(q0, 0.012, zf), (q1, 0.012, zf), (q1, 0.02, zf - h * 0.7), ((q0 + q1) / 2, 0.022, zf - h), (q0, 0.02, zf - h * 0.7)], [(0, 1, 2, 3, 4)], F, tint=0.5)


def _workshop_a(state):
    K = Shop(721)
    if state in ('site', 'site2'):
        return _wa_site(K, state)
    if state == 'site3':
        return _wa_site3(K)
    if state == 'ruin':
        return _wa_ruin(K)
    worn = state == 'worn'
    K.mast(*POLE)
    if worn:
        kit.SOOT += [(0.1, Y0, ZW + 0.1, 0.28), (0.6, Y0, 0.86, 0.26), (X0, 0.34, 0.75, 0.2), (0.5, -0.1, 1.2, 0.2)]
    K.paving(-0.62, 0.34, -0.42, 0.14, skip=0.4, size=1.1)
    G, S = _nave(K, state)
    if not worn:
        _louver(K, -0.36, 0.1)
    _stack(K, 1.34 if worn else 1.86, broken=worn, glow=not worn)
    _shed(K, worn)
    K.banner(G, 0, ZW + RISE * 0.6, 0.2, 0.22 if worn else 0.36)
    if worn:
        K.crack(G, 0.3, 0.05, 0.8, 0.03)
        K.crack(K.face(((FX0 + FX1) / 2, FY0, 0), RIGHT), 0.0, 0.05, 0.9, 0.035)
        K.tipped(-0.1, -0.24, 0.5, lambda: _bench(K, -0.2, 0.2, 0, False), 0.16)
        K.dolium(-0.44, -0.2, 0.75)
        K.rubble(0.56, -0.52, 0.16, 40, ('stone', 'brick', 'mortar', 'stone'), 0.14)
        K.rubble(-0.2, -0.56, 0.22, 24, ('slate', 'slate', 'plank', 'char'), 0.04)
        K.rubble(-0.74, -0.14, 0.14, 18, ('slate', 'stone', 'plank'), 0.05)
        K.tipped(-0.5, -0.7, 0.4, lambda: K.barrel(0, 0))
        K.tipped(-0.72, -0.5, 1.9, lambda: K.dolium(0, 0, 0.75), 0.12)
        K.bale(0.02, -0.82, 0.95, 0.9)
        K.crate(0.72, -0.76, 0.2, 0.7)
        return K
    # La prensa de viga, en la boca del cobertizo (más adentro la tapa el alero), y sus tinajas.
    _press(K, -0.2, -0.61)
    K.dolium(-0.44, -0.06, 0.8, lid=True)
    K.dolium(-0.76, -0.42, 0.75)
    # La cuba del tinte y el agua.
    K.lathe('plank', [(0.13, 0), (0.15, 0.18)], (0.52, -0.78, 0), 14)
    K.lathe('iron', [(0.148, 0.09), (0.15, 0.112)], (0.52, -0.78, 0), 14, tint=0.2)
    K.lathe('madder', [(0.125, 0), (0.125, 0.004)], (0.52, -0.78, 0.181), 14)
    # El patio: pieles y paños en el bastidor, tinajas, fardos y leña.
    _hide_rack(K, (-0.9, 0.02), (-0.76, -0.22), 0.42)
    K.bale(-0.76, -0.76, 0.95, 0.5, mat='wool')
    K.bale(-0.54, -0.86, 0.95, -0.1)
    R = K.face(((FX0 + FX1) / 2, FY0, 0), RIGHT)
    K.woodpile(R, 0.0, 0.44, 4, 0.2)
    K.sack(0.76, -0.76)
    K.sack(0.86, -0.62, 0.9)
    return K


def _wa_site(K, state):
    """`site`: el replanteo, las zanjas y las primeras hiladas. `site2`: muros de la nave a medias, la
    fragua a media altura y las primeras cerchas."""
    rnd = K.rnd
    if state == 'site':
        t = 0.13
        for bx in ((X0, X1, Y0, Y0 + t), (X0, X1, Y1 - t, Y1), (X0, X0 + t, Y0, Y1), (X1 - t, X1, Y0, Y1), (FX0, FX1, FY0, Y0)):
            K.block(*bx, 0, 0.014, 'soil')
        K.shell(X0, X1, Y0, Y1, _profile(rnd, 1.0, l=[0.13, 0.24, 0.26], r=[0.1, 0.14, 0.24, 0.26], L=[0.0, 0.0, 0.0, 0.12], R=[0.0, 0.0, 0.1, 0.13]), 0.1)
        # La solera de la fragua, la primera en levantarse.
        K.shell(FX0, FX1, FY0, Y0, _profile(rnd, 1.0, l=[0.2, 0.26], r=[0.24, 0.26], L=[0.12, 0.22], R=[0.12, 0.24]), 0.1)
        for x in (SX0 + 0.04, -0.1):
            K.box('soil', (0.12, 0.12, 0.02), (x, FY0, 0.01), tint=0)
        e = 0.07
        K.rope([(X0 - e, Y0 - e), (FX0 - e, Y0 - e), (FX0 - e, FY0 - e), (X1 + e, FY0 - e), (X1 + e, Y1 + e), (X0 - e, Y1 + e)], 0.2)
        K.ashlar(-0.66, -0.36, 7)
        K.ashlar(-0.2, -0.6, 6)
        K.lumber(0.0, 0.48, 0.15, 0.6, 6)
        K.lathe('soil', [(0.19, 0), (0.14, 0.07), (0.05, 0.13), (0.01, 0.14)], (-0.14, -0.16, 0), 11)
        K.beam('plank', (-0.14, -0.16, 0.1), (-0.06, -0.24, 0.42), 0.024)
        K.barrel(0.3, -0.74, 0.95)
        K.mast((X0 + 0.07, Y1 - 0.07, 0), 0.98)
        return K
    K.block(X0, X1, Y0, Y1, 0, 0.02, 'soil')
    K.shell(X0, X1, Y0, Y1, _profile(rnd, 1.0, l=[0.7, 0.76, 0.84, 0.84], r=[0.62, 0.8, 0.84], L=[0.5, 0.3, 0.0, 0.0, 0.3, 0.6], R=[0.5, 0.36, 0.4, 0.56, 0.7]), 0.1)
    # Dos cerchas, plantadas al fondo.
    c = (Y0 + Y1) / 2
    for x in (0.34, 0.76):
        K.beam('plank', (x, Y0 - 0.02, ZW), (x, Y1 + 0.02, ZW), 0.055)
        for y in (Y0 - 0.04, Y1 + 0.04):
            K.beam('plank', (x, y, ZW), (x, c, ZW + RISE), 0.055)
        K.beam('plank', (x, c, ZW), (x, c, ZW + RISE), 0.045)
        K.beam('plank', (x, Y0 + 0.04, 0.5), (x, Y0 + 0.04, ZW), 0.055)
    K.beam('timber', (0.28, c, ZW + RISE), (0.84, c, ZW + RISE), 0.055)
    K.mast((0.34, c, ZW + RISE), 0.36)
    K.tower(FX0, FX1, FY0, Y0, 0, 0.56, mat='stone', holes_l=[(-0.13, 0.13, 0.2, 0.52)])
    K.box('dark', (0.26, 0.02, 0.32), (0, 0.004, 0.36), M=K.face((FX0, (FY0 + Y0) / 2, 0), LEFT), tint=0)
    K.shell(FX0, FX1, FY0, Y0, _profile(rnd, 1.0, l=[0.8, 0.98], r=[0.8, 0.98], L=[0.62, 0.72], R=[0.62, 0.7]), 0.1, z0=0.56)
    K.scaffold(K.face(((FX0 + FX1) / 2, FY0, 0), RIGHT), 0.5, 1.12, (0.42, 0.82), 0.17, ladder=0.02)
    K.scaffold(K.face((X0, c, 0), LEFT), 0.7, 0.92, (0.44,), 0.12)
    # Los pies del cobertizo.
    for x in (-0.56, -0.14):
        K.beam('plank', (x, FY0, 0), (x, FY0, 0.76), 0.055)
    K.beam('plank', (-0.62, FY0, 0.76), (-0.08, FY0, 0.76), 0.055)
    K.lumber(-0.4, -0.7, -0.35, 0.6, 6)
    K.ashlar(-0.8, -0.42, 7)
    K.ashlar(0.0, -0.6, 6)
    for q in range(3):
        for j in range(5):
            K.box('slate', (0.1, 0.12, 0.022), (-0.42 + 0.13 * q, -0.12, 0.014 + 0.026 * j), rnd.uniform(-0.08, 0.08))
    K.barrel(0.24, -0.82, 0.95)
    K.lathe('soil', [(0.13, 0), (0.09, 0.05), (0.02, 0.09)], (0.72, -0.78, 0), 10)
    return K


def _wa_site3(K):
    """Casi terminado: los muros enteros, la armadura completa con la pizarra subiendo desde el alero,
    la chimenea sin remate entre andamios y el cobertizo en pies derechos."""
    w, c = Y1 - Y0, ((X0 + X1) / 2, (Y0 + Y1) / 2)
    G, S = K.tower(X0, X1, Y0, Y1, 0, ZW, mat='stone', holes_l=[(-0.26, 0.26, 0, 0.68)])
    K.quoins(X0, Y0, 0, ZW)
    _portal(K, G, False)
    K.mast(*POLE)
    K.window(S, 0.42, 0.62, 0.15, 0.2, shutters=False)
    K.block(X0 + 0.05, X1 - 0.05, Y0 + 0.05, Y1 - 0.05, ZW, ZW + 0.01, 'dark')
    K.truss(c, w, X1 - X0, ZW, RISE, 'X', eave=0.1, over=0.07, battens=False)
    k = RISE / (w / 2)
    # Los listones, y las primeras hiladas de pizarra: más arriba en la mitad de la izquierda.
    e = w / 2 + 0.1
    for q in (0.3, 0.5, 0.7, 0.88):
        K.beam('timber', (X0 - 0.05, c[1] - e * (1 - q), ZW - 0.1 * k + e * k * q + 0.03), (X1 + 0.05, c[1] - e * (1 - q), ZW - 0.1 * k + e * k * q + 0.03), 0.022)
    K.tone = 0.5
    for x0, x1, q in ((X0 - 0.07, -0.2, 0.62), (-0.2, X1 + 0.07, 0.34)):
        K.slope(((x0 + x1) / 2, c[1] - e, ZW - 0.1 * k), (1, 0, 0), (0, e * q, e * k * q), x1 - x0, x1 - x0, 'shingle')
    # La fragua y el cañón, sin remate, con su andamio.
    _stack(K, 1.5, glow=False, cap=False)
    R = K.face(((FX0 + FX1) / 2, FY0, 0), RIGHT)
    K.scaffold(R, 0.5, 1.62, (0.5, 0.94, 1.32), 0.17, ladder=0.02)
    # El cobertizo: pies, carrera y pares, sin tablas.
    x0, x1, yf, zf = SX0, FX0 - 0.02, FY0 - 0.02, 0.84
    for x in (x0 + 0.04, x1 - 0.05):
        K.beam('plank', (x, yf, 0), (x, yf, zf), 0.055)
    K.beam('plank', (x0 - 0.03, yf, zf), (x1, yf, zf), 0.055)
    for i in range(5):
        x = x0 + 0.02 + i * (x1 - x0 - 0.06) / 4
        K.beam('plank', (x, yf - 0.09, zf), (x, Y0 + 0.06, 1.0), 0.04)
    # Lo que queda por poner: pizarra y tablas, y la primera tinaja.
    for q in range(3):
        for j in range(6):
            K.box('slate', (0.1, 0.12, 0.022), (-0.74 + 0.13 * q, -0.24, 0.014 + 0.026 * j), K.rnd.uniform(-0.08, 0.08))
    K.lumber(-0.36, -0.72, -0.35, 0.6, 7)
    K.ashlar(0.0, -0.66, 5)
    K.dolium(-0.12, -0.08, 0.75)
    K.barrel(0.26, -0.84, 0.95)
    return K


def _wa_ruin(K):
    """En ruinas: el cañón partido, el hastial en pie a medias y el tejado por el suelo."""
    rnd = K.rnd
    kit.SOOT += [(0.0, 0.5, 0.1, 0.6), (X0, 0.4, 0.8, 0.2), (0.5, -0.1, 0.9, 0.24), (0.8, 0.8, 0.8, 0.3)]
    K.block(X0, X1, Y0, Y1, 0, 0.02, 'ash')
    K.shell(X0, X1, Y0, Y1, _profile(rnd, 1.0, l=[0.2, 0.42, 0.7, 0.56], r=[0.96, 0.5, 0.3, 0.42, 0.24, 0.5], L=[0.5, 0.6, 0.0, 0.0, 0.72, 0.96], R=[0.5, 0.24, 0.1, 0.0, 0.2, 0.3]), 0.11)
    K.quoins(X0, Y0, 0, 0.46)
    _stack(K, 1.16, broken=True, glow=False)
    for a, b in (((-0.6, 0.2, 0.05), (-0.2, 0.8, 0.66)), ((-0.1, 0.3, 0.05), (0.3, 0.78, 0.6)), ((0.1, 0.7, 0.05), (0.56, 0.2, 0.66)), ((-0.36, -0.36, 0.0), (-0.2, 0.16, 0.42)), ((0.66, 0.3, 0.05), (0.8, 0.8, 0.7))):
        K.beam('char', a, b, 0.06)
    for x, h, q in ((-0.56, 0.6, -0.05), (-0.14, 0.34, 0.08)):
        K.beam('char', (x, FY0, 0), (x + q, FY0 + 0.03, h), 0.055)
    K.wear = 1.0
    K.slope((-0.36, -0.12, 0.04), (1, 0.3, 0), (-0.08, 0.34, 0.2), 0.5, 0.36, 'shingle')
    mats = ('stone', 'stone', 'slate', 'slate', 'char', 'mortar')
    K.rubble(0.0, 0.48, 0.34, 70, mats, 0.2)
    K.rubble(0.58, 0.5, 0.26, 40, mats, 0.2)
    K.rubble(0.4, -0.6, 0.26, 50, ('stone', 'brick', 'stone', 'mortar'), 0.14)
    K.rubble(-0.5, -0.56, 0.28, 30, mats, 0.05)
    K.tipped(-0.76, -0.4, 1.9, lambda: K.dolium(0, 0, 0.75), 0.12)
    K.lathe('clay', [(0.06, 0), (0.12, 0.1), (0.13, 0.16)], (-0.64, -0.1, 0), 12)
    K.lathe('dark', [(0.11, 0), (0.11, 0.004)], (-0.64, -0.1, 0.158), 12, tint=0)
    K.banner(K.face((X0, (Y0 + Y1) / 2, 0), LEFT), 0.26, 0.66, 0.15, 0.3)
    K.mast((X0 + 0.07, Y1 - 0.09, 0.6), 0.75)
    return K


def _workshop_b(state):
    """El patio de artesanos: porche en escuadra, horno de botella, prensa, telar y tinajas."""
    K = Kit2(808)
    K.paving(-0.9, 0.42, -0.9, 0.42, skip=0.55, size=1.15)
    e, d = 0.88, 0.5  # la cara de atrás y el fondo del porche
    zb, zf = 1.18, 0.74
    f = e - d
    # Los muros del fondo, enlucidos por dentro, con zócalo.
    K.block(e - 0.09, e, -0.84, e, 0, zb, 'plaster')
    K.block(-0.84, e, e - 0.09, e, 0, zb, 'plaster')
    K.masonry(K.face((e - 0.09, 0, 0), LEFT), 1.7, 0, 0.3)
    K.masonry(K.face((0, e - 0.09, 0), RIGHT), 1.7, 0, 0.3)
    # Los testeros de los dos cuerpos, a la vista: un muro de piedra que cierra cada extremo.
    for F, sg in ((K.face((-0.84, e - d / 2, 0), LEFT), 1), (K.face((e - d / 2, -0.84, 0), RIGHT), -1)):
        n = 7
        for i in range(n):
            u = -d / 2 + (i + 0.5) * d / n
            q = 0.5 + sg * u / d
            K.box('mortar', (d / n + 0.002, 0.1, zf + (zb - zf) * q), (u, -0.05, (zf + (zb - zf) * q) / 2), M=F)
        K.masonry(F, d, 0, zb, top=lambda u, s=sg: zf + (zb - zf) * (0.5 + s * u / d) + 0.02)
        K.banner(F, 0, 0.68, 0.2, 0.44)
    # Los pies derechos del porche, sobre basas.
    for x in (-0.72, -0.36, 0.0, f):
        K.box('pale', (0.1, 0.1, 0.07), (x, f, 0.035))
        K.beam('timber', (x, f, 0.05), (x, f, zf), 0.058)
    for y in (-0.72, -0.36, 0.0):
        K.box('pale', (0.1, 0.1, 0.07), (f, y, 0.035))
        K.beam('timber', (f, y, 0.05), (f, y, zf), 0.058)
    K.beam('timber', (-0.84, f, zf), (f, f, zf), 0.07)
    K.beam('timber', (f, -0.84, zf), (f, f, zf), 0.07)
    # Los dos faldones, a una sola agua hacia el patio, con su lima hoya.
    K.tone = 0.55
    ov = 0.12
    k = (zb - zf) / d
    v = d + ov + 0.05
    for side in (0, 1):
        # Trapecio: el alero acaba en el rincón y la cumbrera llega al fondo.
        lo, hi = -0.92, f - ov
        _skew_slope(K, side, (lo + hi) / 2, f - ov, zf - k * ov + 0.05, hi - lo, v, k)
    # El horno de botella, en el rincón, con su boca de lumbre.
    x = y = 0.56
    prof = [(0.3, 0), (0.3, 1.0), (0.27, 1.2), (0.2, 1.45), (0.13, 1.66), (0.115, 1.86)]
    n = 26
    for i in range(n):
        z = 1.86 * (i + 0.5) / n
        for (r0, z0), (r1, z1) in zip(prof, prof[1:]):
            if z0 <= z <= z1:
                r = r0 + (r1 - r0) * (z - z0) / (z1 - z0)
        m = max(8, round(2 * math.pi * r / 0.13))
        for j in range(m):
            a = 2 * math.pi * (j + 0.5 * (i % 2)) / m
            M = Matrix.Translation((x, y, 0)) @ Matrix.Rotation(a, 4, 'Z')
            K.box('brick', (0.06, 2 * r * math.tan(math.pi / m) - 0.007, 1.86 / n - 0.008), (r - 0.012 + K.rnd.uniform(0, 0.008), 0, z), M=M)
    K.lathe('mortar', [(r - 0.02, z) for r, z in prof], (x, y, 0), 18)
    K.lathe('pale', [(0.15, 0), (0.17, 0.03), (0.17, 0.07), (0.14, 0.09)], (x, y, 1.84), 16, tint=0.6)
    K.lathe('dark', [(0.1, 0), (0.1, 0.004)], (x, y, 1.931), 14, tint=0)
    for r, z in ((0.31, 1.0), (0.24, 1.36)):
        K.lathe('iron', [(r, z - 0.014), (r, z + 0.014)], (x, y, 0), 20, tint=0.2)
    # El patio: la prensa de viga, delante y a la izquierda.
    _press(K, -0.5, -0.02)
    # El telar, bajo el ala derecha, y paños tendidos.
    _loom(K, 0.36, -0.56)
    # Tinajas, fardos, cuba de tinte y sacos.
    for a, b, s, lid in ((-0.72, 0.52, 0.8, True), (-0.46, 0.55, 0.8, False), (-0.2, 0.53, 0.8, True)):
        K.dolium(a, b, s, lid=lid)
    K.lathe('plank', [(0.16, 0), (0.18, 0.2)], (-0.02, -0.68, 0), 14)
    K.lathe('iron', [(0.178, 0.1), (0.18, 0.125)], (-0.02, -0.68, 0), 14, tint=0.2)
    K.lathe('madder', [(0.155, 0), (0.155, 0.004)], (-0.02, -0.68, 0.201), 14)
    K.bale(-0.4, -0.76, 1.0, 0.4, mat='wool')
    K.bale(-0.6, -0.62, 1.0, -0.3)
    K.bale(-0.5, -0.69, 0.95, 0.1, 0.15)
    K.crate(-0.84, -0.34, 0.2, 0.2, load='ochre')
    K.sack(0.2, -0.86)
    K.amphora(-0.86, 0.16)
    K.amphora(-0.84, 0.02, 0.9)
    # El color del dueño: guardapolvos entre el alero del porche y las enseñas de los testeros.
    for x0, x1 in ((-0.92, -0.62), (-0.62, -0.32), (-0.32, -0.02), (-0.02, f - ov)):
        _swag(K, K.face(((x0 + x1) / 2, f - ov - 0.01, 0), RIGHT), x1 - x0 - 0.03, zf - k * ov + 0.05)
        _swag(K, K.face((f - ov - 0.01, (x0 + x1) / 2, 0), LEFT), x1 - x0 - 0.03, zf - k * ov + 0.05)
    return K


def _swag(K, F, w, z, h=0.17):
    K.add('cloth', [(-w / 2, 0.0, z), (w / 2, 0.0, z), (w / 2, 0.01, z - h * 0.6), (0, 0.012, z - h), (-w / 2, 0.01, z - h * 0.6)], [(0, 1, 2, 3, 4)], F, tint=0.5)


def _skew_slope(K, side, c, front, z, w, v, k):
    """Un faldón de teja a una agua que por el rincón se corta en diagonal (la lima hoya).
    `side` 0: el ala izquierda (alero mirando a -Y); 1: la derecha (alero mirando a -X)."""
    # Por hileras: cada una más larga que la anterior.
    rows = 5
    for i in range(rows):
        q0, q1 = i / rows, (i + 1.12) / rows
        ww = w + v * i / rows
        cc = c + v * i / rows / 2
        foot = Vector((cc, front + v * q0, z + k * v * q0 + 0.004 * i))
        up = Vector((0, v * (q1 - q0), k * v * (q1 - q0)))
        u = (1, 0, 0)
        if side:
            foot, up, u = Vector((foot.y, foot.x, foot.z)), Vector((up.y, up.x, up.z)), (0, 1, 0)
        K.slope(foot, u, up, ww, ww, 'tile')


def _press(K, x, y):
    """La prensa de viga: dos guiaderas, la viga larga, el husillo con su contrapeso y la cuba."""
    for d in (-0.09, 0.09):
        K.beam('timber', (x - 0.3, y + d, 0), (x - 0.3, y + d, 0.72), 0.06)
    K.beam('timber', (x - 0.3, y - 0.14, 0.72), (x - 0.3, y + 0.14, 0.72), 0.06)
    K.beam('plank', (x - 0.36, y, 0.5), (x + 0.46, y, 0.6), 0.085, tint=0.9)
    K.lathe('stone', [(0.17, 0), (0.17, 0.09)], (x - 0.06, y, 0), 14, tint=0.8)
    K.lathe('plank', [(0.13, 0), (0.13, 0.2)], (x - 0.06, y, 0.09), 12, tint=0.4)
    for z in (0.13, 0.24):
        K.lathe('iron', [(0.134, 0), (0.134, 0.02)], (x - 0.06, y, z), 12, tint=0.2)
    K.lathe('timber', [(0.12, 0), (0.12, 0.05)], (x - 0.06, y, 0.29), 12)
    K.box('timber', (0.1, 0.1, 0.17), (x - 0.06, y, 0.42))
    K.bar('plank', (x + 0.4, y, 0.12), (x + 0.4, y, 0.76), 0.03, 8)
    for i in range(7):
        K.lathe('timber', [(0.036, 0), (0.036, 0.014)], (x + 0.4, y, 0.2 + 0.075 * i), 8)
    K.lathe('stone', [(0.1, 0), (0.12, 0.06), (0.1, 0.15)], (x + 0.4, y, 0), 12, tint=0.5)
    K.beam('timber', (x + 0.32, y - 0.1, 0.68), (x + 0.48, y + 0.1, 0.68), 0.026)


def _loom(K, x, y):
    """Un telar vertical, mirando a la luz, con la pieza a medio tejer en el color del dueño."""
    F = K.face((x - 0.08, y, 0), LEFT)
    for s in (-1, 1):
        K.beam('timber', F @ Vector((s * 0.2, 0, 0)), F @ Vector((s * 0.2, 0, 0.6)), 0.04)
    for z in (0.58, 0.12):
        K.beam('timber', F @ Vector((-0.23, 0, z)), F @ Vector((0.23, 0, z)), 0.04)
    K.box('wool', (0.34, 0.01, 0.42), (0, 0.005, 0.35), M=F, tint=0.8)
    K.box('cloth', (0.34, 0.014, 0.24), (0, 0.012, 0.44), M=F, tint=0.5)
    for i in range(6):
        K.blob('stone', 0.022, F @ Vector((-0.15 + 0.06 * i, 0.03, 0.12)))


def sprite(variant=0, state='ok'):
    """(color, máscara, sombra, origen) de una variante (0 = A, 1 = B) en un estado."""
    begin()
    K = _workshop_a(state) if variant == 0 else _workshop_b(state)
    return render(K, 2, f'workshop-{VARIANTS[variant]}.{state}', right=100)


def generate(atlas_id='workshop'):
    """Los fotogramas del atlas del juego (la variante A) y el lado de su huella."""
    return frames(atlas_id, STATES[0], _workshop_a, 2, 100)
