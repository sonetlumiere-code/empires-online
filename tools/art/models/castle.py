"""El castillo (E50): la defensa de la ciudad, a huella de 2 × 2.

El del juego es el A (SPEC-BUILDING-SPRITES Q1); el B queda para las muestras.
Diseño propio, a partir de la arquitectura militar románica y bizantina. Dos variantes:
- 0 (A): una torre del homenaje alta, con su escalera en una torrecilla, dentro de un recinto bajo
  y almenado, con machones en las esquinas y un portón de arco. Chapitel de pizarra y piedra parda,
  más oscura que la de la muralla.
- 1 (B): un fuerte compacto de cuatro torres cuadradas y un patio con su sala.

Interfaz, como la de `town.py`: `sprite(variant, state)` → (color, máscara, sombra, origen), con el
origen en el centro de la huella. Los estados, en `STATES`; `generate(atlas_id)`
da los seis fotogramas del atlas, con el punto de la enseña.
Ejes: -X es la cara iluminada (abajo a la izquierda) y -Y la de sombra (abajo a la derecha).
"""
import math

from mathutils import Matrix, Vector

from models import kit
from models.kit import UP
from models.kit_extra import BACK_L, BACK_R, LEFT, RIGHT, Kit2, begin, frames, render
from models.town import _profile

VARIANTS = {0: 'A', 1: 'B'}
STATES = {0: ('site', 'site2', 'site3', 'ok', 'worn', 'ruin'), 1: ('site2', 'ok', 'worn', 'ruin')}

# La torre del homenaje de A, su altura hasta la corona, y el adarve del recinto.
KX0, KX1, KY0, KY1 = -0.12, 0.74, -0.12, 0.74
KZ, CZ = 1.9, 0.5
C = 0.745  # el centro de los machones de esquina
WALL = 0.86  # la cara exterior del recinto


class Fort(Kit2):
    """La piedra de A: la misma sillería, más oscura y parda que la de la muralla."""
    alias = {'ashlar': 'dun', 'ashlarC': 'dunC', 'pale': 'dunP'}


def _pier(K, sx, sy, h, cap=True):
    """Un machón de esquina del recinto: cuadrado, macizo y con albardilla en punta. No es una
    torre: así el recinto no se confunde con los cubos almenados de la muralla."""
    x, y, r = sx * C, sy * C, 0.145
    K.tower(x - r, x + r, y - r, y + r, 0, h, plinth=min(0.2, h * 0.7))
    if cap:
        K.box('pale', (2 * r + 0.07, 2 * r + 0.07, 0.04), (x, y, h + 0.02), tint=0.4)
        g = r + 0.025
        K.add('pale', [(x - g, y - g, h + 0.04), (x + g, y - g, h + 0.04), (x + g, y + g, h + 0.04), (x - g, y + g, h + 0.04), (x, y, h + 0.17)],
              [(0, 1, 4), (1, 2, 4), (2, 3, 4), (3, 0, 4)], tint=0.7)


def _curtain(K, side, a, b, z=CZ, t=0.15, ok=None, top=None, merlon=True):
    """Un lienzo del recinto. `side`: 'L' (x = -WALL) o 'R' (y = -WALL), y 'l' y 'r', los del fondo."""
    c, w = (a + b) / 2, b - a
    if side in 'Ll':
        x = -WALL if side == 'L' else WALL - t
        K.block(x, x + t, a, b, 0, z, 'ashlarC')
        F = K.face((x, c, 0), LEFT)
    else:
        y = -WALL if side == 'R' else WALL - t
        K.block(a, b, y, y + t, 0, z, 'ashlarC')
        F = K.face((c, y, 0), RIGHT)
    K.masonry(F, w, 0, z, mat='ashlar', top=top)
    if side in 'LR':
        K.masonry(F @ Matrix.Translation((0, 0.02, 0)), w, 0, 0.12, mat='ashlar')
    # El adarve, de losas, y las almenas en el borde de fuera.
    K.box('pale', (w, t, 0.035), (0, -t / 2, z + 0.01), M=F, tint=0.3)
    if merlon:
        G = F if side in 'LR' else F @ Matrix.Translation((0, -t + 0.055, 0))
        K.merlons(G, w, z + 0.02, mw=0.115, gap=0.08, h=0.13, t=0.07, ok=ok)
    return F


def _gate(K, y, worn=False):
    """El portón: un cuerpo saliente con arco, almenas propias y las hojas de tablas."""
    x0, w, z = -WALL - 0.04, 0.5, 0.76
    dw, dh = 0.26, 0.38
    K.block(x0, x0 + 0.24, y - w / 2, y + w / 2, 0, z, 'ashlarC')
    F = K.face((x0, y, 0), LEFT)
    K.masonry(F, w, 0, z, [(-dw / 2 - 0.05, dw / 2 + 0.05, 0, dh + dw * 0.72)], 'ashlar')
    K.masonry(K.face((x0 + 0.12, y - w / 2, 0), RIGHT), 0.24, CZ - 0.1, z, mat='ashlar')
    K.door(F, 0, dw, dh, 0, arch=True, steps=0)
    K.merlons(F, w, z, mw=0.115, gap=0.08, h=0.13, t=0.08, ok=(lambda u: u > -0.1) if worn else None)
    K.merlons(K.face((x0 + 0.24, y, 0), BACK_R), w, z, mw=0.115, gap=0.08, h=0.13, t=0.08, ok=(lambda u: u < 0) if worn else None)
    K.box('pale', (w, 0.24, 0.02), (0, -0.12, z + 0.005), M=F, tint=0.3)
    return F


def _keep_top(K):
    """Lo que hay en la azotea: el brasero, piedras apiladas y la trampilla."""
    z = KZ + 0.09
    x, y = 0.14, 0.12
    for a in range(3):
        g = a * 2.1
        K.beam('iron', (x + math.cos(g) * 0.08, y + math.sin(g) * 0.08, z), (x - math.cos(g) * 0.03, y - math.sin(g) * 0.03, z + 0.2), 0.02, tint=0.1)
    K.lathe('iron', [(0.05, 0), (0.085, 0.07)], (x, y, z + 0.17), 9, tint=0.1)
    K.blob('ember', 0.066, (x, y, z + 0.25), 0.7)
    for i in range(6):
        K.blob('ashlar', 0.045, (0.5 + 0.09 * (i % 3) + 0.04 * (i // 3), 0.1 + 0.03 * (i // 3), z + 0.04 + 0.06 * (i // 3)))
    K.box('plank', (0.2, 0.2, 0.025), (0.46, 0.46, z + 0.01))


def _turret(K, z0, z1, roof=True, mast=True, burnt=False):
    """La torrecilla de la escalera, en la esquina izquierda de la torre, con su chapitel de teja."""
    x0, x1, y0, y1 = KX0 - 0.075, KX0 + 0.255, KY1 - 0.255, KY1 + 0.075
    L, R = K.tower(x0, x1, y0, y1, z0, z1, plinth=0.0)
    if z1 > KZ:
        K.loop(L, 0, z1 - 0.19, 0.2)
        K.loop(R, 0, z1 - 0.19, 0.2)
    c = ((x0 + x1) / 2, (y0 + y1) / 2)
    if roof:
        K.box('pale', (0.4, 0.4, 0.045), (*c, z1 + 0.02))
        K.tone = 0.5
        # El chapitel, de pizarra: el rojo es de los tejados del centro urbano.
        old = K.alias
        K.alias = {**old, 'shingle': 'slate', 'shingleD': 'slate'}  # el tablero, del mismo tono: por las juntas no asoma negro
        K.wear = -0.12  # ni una pizarra de menos: a este tamaño, un hueco es una mancha
        K.hip_roof(c, 0.36, 0.36, z1 + 0.05, 0.46, eave=0.08, style='shingle')
        K.wear = 0.0
        K.alias = old
        if mast:
            K.mast((*c, z1 + 0.46), 0.3)
    elif burnt:
        # El chapitel, quemado: quedan las limas.
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            K.beam('char', (c[0] + sx * 0.18, c[1] + sy * 0.18, z1), (c[0] + sx * 0.02, c[1] + sy * 0.02, z1 + 0.36), 0.04)
        # El mástil aguanta, más corto: ahí sigue la enseña.
        K.mast((*c, z1), 0.58)
    return c


def _castle_a(state):
    K = Fort(501)
    if state in ('site', 'site2'):
        return _a_site(K, state)
    if state == 'site3':
        return _a_site3(K)
    if state == 'ruin':
        return _a_ruin(K)
    worn = state == 'worn'
    K.paving(-0.72, 0.72, -0.72, 0.72, skip=0.0, size=1.1)
    # El recinto, de atrás adelante.
    _curtain(K, 'l', -C, C)
    _curtain(K, 'r', -C, C)
    F = _curtain(K, 'L', -C, C)
    if worn:
        # La brecha del lienzo de la derecha.
        _curtain(K, 'R', -C, 0.02, ok=lambda u: u > 0.05)
        _curtain(K, 'R', 0.5, C, ok=lambda u: False)
        for a, h in ((0.05, 0.38), (0.12, 0.22), (0.2, 0.12), (0.4, 0.18), (0.46, 0.36)):
            K.box('ashlar', (0.1, 0.14, h), (a, -WALL + 0.075, h / 2))
    else:
        G = _curtain(K, 'R', -C, C)
        for u in (0.42, -0.42):
            K.loop(G, u, 0.3, 0.2)
        K.banner(G, 0, 0.47, 0.2, 0.36)
    K.loop(F, -0.42, 0.3, 0.2)
    # La torre del homenaje.
    if worn:
        _a_keep_worn(K)
    else:
        L, R = K.tower(KX0, KX1, KY0, KY1, 0, KZ, plinth=0.3)
        K.quoins(KX0, KY0, 0.32, KZ - 0.12)
        K.crown(KX0, KX1, KY0, KY1, KZ, 0.075)
        _keep_top(K)
        _turret(K, 0, 2.28)
        # La cara a la luz: el matacán de madera y la enseña larga; una ventana geminada abajo.
        K.gallery(L, -0.13, 1.36, 0.44, 0.27)
        K.loop(L, -0.1, 0.92, 0.26, cross=True)
        # La cara de sombra: la enseña, saeteras y ventana.
        K.banner(R, 0, 1.68, 0.28, 0.72)
        for u in (0.3, -0.3):
            K.loop(R, u, 1.3, 0.26, cross=True)
        for u in (0.3, -0.3):
            K.loop(R, u, 0.8, 0.22)
        # Un cobertizo de tablilla arrimado a la torre.
        for x in (0.1, 0.42, 0.7):
            K.beam('timber', (x, -0.5, 0), (x, -0.5, 0.52), 0.05)
        K.tone = 0.6
        K.slope((0.4, -0.56, 0.5), (1, 0, 0), (0, 0.44, 0.24), 0.76, 0.76, 'shingle')
    # Los machones de las esquinas.
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        if worn and (sx, sy) == (1, -1):
            _pier(K, sx, sy, 0.3, cap=False)
            continue
        _pier(K, sx, sy, 0.68)
    _gate(K, 0.12, worn)
    if worn:
        # Los cascotes, los jirones y las grietas.
        K.crack(F, 0.5, 0.02, 0.5, 0.03)
        K.rubble(0.27, -0.8, 0.1, 40, ('ashlar', 'ashlar', 'ashlarC'), 0.12)
        K.rubble(0.3, -0.6, 0.22, 40, ('ashlar', 'ashlar', 'ashlarC', 'char'), 0.2)
        K.rubble(0.74, -0.74, 0.13, 26, ('ashlar', 'ashlarC'), 0.36)
        K.rubble(-0.5, -0.5, 0.2, 16, ('ashlar', 'ashlarC'), 0.06)
    else:
        K.barrel(-0.5, 0.5)
        K.crate(-0.46, -0.3, 0.2, 0.3)
        K.sack(-0.55, -0.12)
    return K


def _a_keep_worn(K):
    """La torre con la esquina derecha derrumbada: se ve por dentro, con los pisos quemados."""
    lo = 0.95
    kit.SOOT += [(0.72, KY0, 1.2, 0.34), (KX0, 0.2, 1.55, 0.26), (0.55, 0.3, 1.1, 0.4), (KX0, KY0 + 0.05, 1.86, 0.16)]
    L, R = K.tower(KX0, KX1, KY0, KY1, 0, lo, plinth=0.3)
    K.block(KX0 + 0.1, KX1 - 0.05, KY0 + 0.1, KY1 - 0.05, lo, lo + 0.03, 'ash')
    h = _profile(K.rnd, 1.0, L=[KZ] * 4, R=[KZ, KZ, 1.72, 1.42, 1.12, 0.96], l=[0.98, 1.2, 1.5, KZ], r=[KZ, KZ, KZ, KZ])
    K.shell(KX0, KX1, KY0, KY1, h, 0.12, mat='ashlar', core='ashlarC', z0=lo)
    K.quoins(KX0, KY0, 0.32, KZ - 0.1)
    # Los suelos: vigas quemadas que salen de los muros.
    for y in (0.06, 0.26, 0.46, 0.64):
        K.beam('char', (0.0, y, 1.45), (0.36 + 0.2 * ((y * 37) % 1), y, 1.42 - 0.1 * ((y * 53) % 1)), 0.055)
    K.beam('char', (0.2, 0.1, 1.0), (0.66, 0.5, 1.5), 0.06)
    # La corona, sólo donde queda muro; el resto de los canecillos cae con él.
    x1 = 0.24
    for n, o, w in ((LEFT, (KX0, (KY0 + KY1) / 2, 0), KY1 - KY0), (RIGHT, ((KX0 + x1) / 2, KY0, 0), x1 - KX0)):
        F = K.face(o, n)
        for i in range(round(w / 0.115)):
            u = -w / 2 + (i + 0.5) * w / round(w / 0.115)
            K.box('pale', (0.05, 0.1, 0.05), (u, 0.05, KZ - 0.03), M=F, tint=0.5)
        K.box('pale', (w + 0.07, 0.16, 0.05), (0, 0.0, KZ + 0.025), M=F, tint=0.4)
        K.merlons(F @ Matrix.Translation((0, 0.06, 0)), w + 0.06, KZ + 0.05, ok=(lambda u: u > -0.06 or u < -0.34) if n == LEFT else (lambda u: u > -0.05))
    K.merlons(K.face((0.31, KY1, 0), BACK_L), KX1 - KX0, KZ + 0.02, ok=lambda u: abs(u) > 0.12)
    _turret(K, 0, 2.28, roof=False, burnt=True)
    K.gallery(L, -0.1, 1.36, 0.44, 0.27, burnt=True)
    K.loop(L, -0.1, 0.92, 0.26, cross=True)
    K.crack(L, 0.12, 0.35, 1.3, 0.03)
    K.crack(R, 0.1, 0.4, 1.6, 0.035)
    K.loop(R, 0.3, 1.3, 0.26, cross=True)
    for u in (0.3, -0.26):
        K.loop(R, u, 0.8, 0.22)
    # La enseña, rasgada.
    y = 0.05
    K.box('gold', (0.3, 0.025, 0.025), (0.12, y, 1.72), -0.16, M=R, axis='Y')
    K.add('cloth', [(-0.0, y, 1.7), (0.25, y, 1.74), (0.25, y + 0.01, 1.2), (0.2, y + 0.01, 1.32), (0.16, y + 0.01, 1.12), (0.09, y + 0.01, 1.4), (0.03, y + 0.01, 1.3)], [tuple(range(7))], R, tint=0.5)


def _crane(K, foot, head):
    """La grúa de rueda: el mástil, la pluma hacia la derecha de la pantalla y un sillar colgando."""
    b, t = Vector((0.5, 0.5, foot)), Vector((0.5, 0.5, head))
    K.beam('timber', b, t, 0.075)
    for q in ((0.18, 0.62), (0.62, 0.18)):
        K.beam('timber', (*q, foot + 0.02), b.lerp(t, 0.55), 0.045)
    tip, butt = Vector((0.98, 0.02, head + 0.35)), Vector((0.34, 0.66, head - 0.11))
    K.beam('plank', butt, tip, 0.06)
    K.beam('plank', b.lerp(t, 0.66), butt.lerp(tip, 0.5), 0.04)
    K.bar('cream', tip, tip - UP * 0.7, 0.011)
    K.box('pale', (0.17, 0.12, 0.1), tip - UP * 0.76)
    K.bar('cream', tip + UP * 0.03, butt + UP * 0.03, 0.01)
    K.wheel((0.44, 0.44, foot + (head - foot) * 0.74), 0.19, (1, 1, 0))


def _a_site(K, state):
    """`site`: el replanteo, las zanjas y las primeras hiladas. `site2`: el recinto a distintas
    alturas, la torre a media altura con andamio, y la grúa."""
    rnd = K.rnd
    if state == 'site':
        t = 0.16
        w = WALL
        for bx in ((-w, w, -w, -w + t), (-w, w, w - t, w), (-w, -w + t, -w, w), (w - t, w, -w, w)):
            K.block(*bx, 0, 0.014, 'soil')
        K.block(KX0 - 0.05, KX1 + 0.05, KY0 - 0.05, KY1 + 0.05, 0, 0.016, 'soil')
        K.shell(-w, w, -w, w, _profile(rnd, 1.0, l=[0.0, 0.1, 0.13, 0.14], r=[0.0, 0.12, 0.14], L=[0.0, 0.0, 0.0, 0.0], R=[0.0, 0.0, 0.0]), 0.14, mat='ashlar', core='ashlarC')
        # El arranque de la torre: el alambor, con una esquina ya en su tercera hilada.
        K.shell(KX0 - 0.04, KX1, KY0 - 0.04, KY1, _profile(rnd, 1.0, l=[0.13, 0.24, 0.36], r=[0.24, 0.26, 0.36], L=[0.12, 0.13, 0.24], R=[0.12, 0.1, 0.13]), 0.15, mat='ashlar', core='ashlarC')
        e = 0.93
        K.rope([(-e, -e), (e, -e), (e, e), (-e, e)], 0.2)
        K.ashlar(-0.7, -0.46, 7)
        K.ashlar(-0.36, -0.7, 6)
        K.ashlar(0.2, 0.2, 5)
        K.lumber(0.34, -0.5, 0.2, 0.6, 6)
        K.lathe('soil', [(0.2, 0), (0.15, 0.08), (0.05, 0.14), (0.01, 0.15)], (-0.5, 0.1, 0), 11)
        K.beam('plank', (-0.5, 0.1, 0.1), (-0.42, 0.02, 0.44), 0.024)
        K.barrel(-0.56, 0.52, 0.95)
        # El asta de la enseña, en la esquina que ya sube.
        K.mast((KX1 - 0.08, KY1 - 0.08, 0.3), 0.68)
        return K
    K.shell(-WALL, WALL, -WALL, WALL, _profile(rnd, 1.0, l=[0.3, 0.4, 0.5, 0.5], r=[0.3, 0.4, 0.5], L=[0.26, 0.3, 0.0, 0.0, 0.26, 0.36, 0.3], R=[0.26, 0.2, 0.14, 0.12, 0.26]), 0.15, mat='ashlar', core='ashlarC')
    for sx, sy, h in ((1, 1, 0.56), (-1, 1, 0.42), (1, -1, 0.34), (-1, -1, 0.42)):
        _pier(K, sx, sy, h, cap=False)
    K.tower(KX0, KX1, KY0, KY1, 0, 0.5, plinth=0.3)
    K.shell(KX0, KX1, KY0, KY1, _profile(rnd, 1.0, l=[0.9, 1.0, 1.15, 1.15], r=[1.0, 1.1, 1.15], L=[0.66, 0.72, 0.86, 1.0], R=[0.66, 0.6, 0.72, 0.9]), 0.12, mat='ashlar', core='ashlarC', z0=0.5)
    K.block(KX0 + 0.1, KX1 - 0.1, KY0 + 0.1, KY1 - 0.1, 0.5, 0.52, 'dark')
    for y in (0.04, 0.2, 0.36, 0.52):
        K.beam('plank', (KX0 + 0.05, y, 0.62), (KX1 - 0.05, y, 0.62), 0.05)
    L, R = K.face((KX0, 0.31, 0), LEFT), K.face((0.31, KY0, 0), RIGHT)
    K.scaffold(L, 0.86, 1.2, (0.42, 0.8), 0.2, ladder=0.18)
    K.scaffold(R, 0.86, 1.1, (0.4, 0.74), 0.18)
    _crane(K, 0.6, 1.85)
    K.mast((KX0 + 0.06, KY1 - 0.06, 0.8), 0.95)
    K.ashlar(-0.62, -0.5, 7)
    K.ashlar(-0.34, -0.66, 6)
    K.lumber(-0.5, 0.36, 1.4, 0.55, 6)
    K.barrel(-0.6, -0.16, 0.95)
    K.lathe('soil', [(0.15, 0), (0.1, 0.06), (0.02, 0.1)], (0.3, -0.55, 0), 10)
    return K


def _a_site3(K):
    """Casi terminado: la torre a su altura, sin corona ni chapitel, andamiada arriba; el recinto
    cerrado, con las almenas a medio poner."""
    K.paving(-0.72, 0.72, -0.72, 0.72, skip=0.6, size=1.1)
    for side in 'lr':
        _curtain(K, side, -C, C)
    _curtain(K, 'L', -C, C, ok=lambda u: u < 0.1)
    _curtain(K, 'R', -C, C, ok=lambda u: u > 0.2)
    for sx, sy in ((1, 1), (-1, 1), (1, -1), (-1, -1)):
        _pier(K, sx, sy, 0.68 if sx < 0 else 0.56, cap=sx < 0)
    # El cuerpo de la torre, entero, con la última hilada a medias.
    L, R = K.tower(KX0, KX1, KY0, KY1, 0, 1.72, plinth=0.3)
    K.quoins(KX0, KY0, 0.32, 1.62)
    K.shell(KX0, KX1, KY0, KY1, lambda s, q: KZ if (s in 'lr' or q > 0.55) else 1.8 if q > 0.2 else 1.72, 0.12, mat='ashlar', core='ashlarC', z0=1.7)
    K.loop(L, -0.1, 0.92, 0.26, cross=True)
    for u in (0.3, -0.3):
        K.loop(R, u, 1.3, 0.26, cross=True)
        K.loop(R, u, 0.8, 0.22)
    # La torrecilla, con las limas del chapitel ya puestas.
    c = _turret(K, 0, 2.2, roof=False)
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        K.beam('plank', (c[0] + sx * 0.2, c[1] + sy * 0.2, 2.2), (c[0], c[1], 2.72), 0.036)
    K.mast((*c, 2.2), 0.8)
    for q in (0.3, 0.62):
        g = 0.2 * (1 - q)
        for a, b in (((-g, -g), (g, -g)), ((-g, -g), (-g, g))):
            K.beam('plank', (c[0] + a[0], c[1] + a[1], 2.2 + 0.52 * q), (c[0] + b[0], c[1] + b[1], 2.2 + 0.52 * q), 0.024)
    # El andamio de arriba, volado sobre las dos caras, y la escalera de mano.
    for F in (L, R):
        for u in (-0.4, -0.13, 0.13, 0.4):
            if F is L and u > 0.2:
                continue
            K.beam('timber', F @ Vector((u, 0, 1.42)), F @ Vector((u, 0.2, 1.42)), 0.034)
            K.beam('timber', F @ Vector((u, 0.02, 1.2)), F @ Vector((u, 0.18, 1.41)), 0.028)
            K.beam('timber', F @ Vector((u, 0.18, 1.4)), F @ Vector((u, 0.18, 1.98)), 0.032)
        a, b = (-0.44, 0.16) if F is L else (-0.44, 0.44)
        for z in (1.44, 1.72):
            for q in (0.06, 0.15):
                K.box('plank', (b - a, 0.085, 0.022), ((a + b) / 2, q, z), M=F)
        K.beam('plank', F @ Vector((a, 0.18, 1.88)), F @ Vector((b, 0.18, 1.88)), 0.024)
    a = [R @ Vector((0.02 + s * 0.06, 0.3, 0.3)) for s in (-1, 1)]
    b = [R @ Vector((0.02 + s * 0.06, 0.2, 1.52)) for s in (-1, 1)]
    for p, q in zip(a, b):
        K.beam('plank', p, q, 0.026)
    for i in range(1, 12):
        K.beam('plank', a[0].lerp(b[0], i / 12), a[1].lerp(b[1], i / 12), 0.02)
    _gate(K, 0.12)
    K.ashlar(-0.5, -0.5, 7)
    K.lumber(0.4, -0.52, 0.1, 0.55, 6)
    return K


def _a_ruin(K):
    """En ruinas: una esquina de la torre en pie, los cubos partidos y el recinto por el suelo."""
    rnd = K.rnd
    kit.SOOT += [(0.36, KY1, 0.7, 0.26), (KX1, 0.36, 0.66, 0.24), (KX0, KY1, 1.62, 0.16), (-0.5, -0.3, 0.05, 0.2)]
    K.block(-0.8, 0.8, -0.8, 0.8, 0, 0.015, 'ash')
    K.shell(-WALL, WALL, -WALL, WALL, _profile(rnd, 1.0, l=[0.1, 0.3, 0.5, 0.6], r=[0.42, 0.24, 0.5, 0.6], L=[0.34, 0.16, 0.0, 0.0, 0.3, 0.5, 0.42], R=[0.34, 0.42, 0.12, 0.0, 0.0, 0.14]), 0.14, mat='ashlar', core='ashlarC')
    K.shell(KX0, KX1, KY0, KY1, _profile(rnd, 1.0, l=[0.66, 0.86, 0.6, 0.98, 1.22], r=[1.62, 1.5, 1.06, 1.0, 1.22], L=[0.3, 0.42, 0.7, 1.3], R=[0.3, 0.56, 0.44, 0.66]), 0.13, mat='ashlar', core='ashlarC')
    for sx, sy, h in ((1, 1, 0.5), (-1, 1, 0.62), (1, -1, 0.26), (-1, -1, 0.4)):
        _pier(K, sx, sy, h, cap=(sx, sy) == (-1, 1))
        if h < 0.6:
            K.rubble(sx * 0.7, sy * 0.7, 0.12, 14, ('ashlar', 'ashlarC'), 0.3)
    # El tocón de la torrecilla, con un merlón que aguanta; las ventanas del muro del fondo.
    x0, y0 = KX0 - 0.075, KY1 - 0.255
    L, _ = K.tower(x0, x0 + 0.33, y0, y0 + 0.33, 0, 1.5)
    K.shell(x0, x0 + 0.33, y0, y0 + 0.33, _profile(rnd, 1.0, l=[1.62, 1.7], r=[1.95, 1.72], L=[1.6, 1.72, 1.95], R=[1.6, 1.55]), 0.08, mat='ashlar', core='ashlarC', z0=1.5)
    K.loop(L, 0, 1.24, 0.22)
    K.banner(L, 0, 1.0, 0.19, 0.34)
    K.mast((x0 + 0.24, y0 + 0.24, 1.5), 0.72)
    for F, u in ((K.face((KX1 - 0.13, 0.31, 0), LEFT), -0.12), (K.face((0.31, KY1 - 0.13, 0), RIGHT), 0.0)):
        K.loop(F, u, 0.72, 0.24)
    for x in (0.1, 0.34, 0.56):
        K.beam('char', (x, KY1 - 0.1, 0.92), (x + 0.03, KY1 - 0.26 - 0.2 * x, 0.88), 0.06)
    for a, b in (((0.0, 0.0, 0.05), (0.55, 0.5, 0.85)), ((0.62, 0.0, 0.05), (0.3, 0.6, 0.62)), ((-0.1, 0.5, 0.05), (0.4, 0.26, 0.5)), ((-0.6, 0.3, 0.02), (-0.2, 0.0, 0.3))):
        K.beam('char', a, b, 0.065)
    mats = ('ashlar', 'ashlar', 'ashlar', 'ashlarC', 'char')
    K.rubble(0.3, 0.26, 0.4, 100, mats, 0.36)
    K.rubble(-0.42, 0.24, 0.26, 40, mats, 0.14)
    K.rubble(0.44, -0.5, 0.28, 60, mats + ('tile',), 0.16)
    K.rubble(-0.46, -0.44, 0.28, 40, mats, 0.1)
    K.rubble(-0.77, 0.02, 0.12, 18, mats, 0.08)
    # Una hoja del portón, caída.
    K.pre = Matrix.Translation((-0.6, -0.02, 0.1)) @ Matrix.Rotation(0.5, 4, 'Z') @ Matrix.Rotation(1.25, 4, 'Y')
    for i in range(4):
        K.box('plank', (0.03, 0.07, 0.46 - 0.05 * (i % 2)), (0, (i - 1.5) * 0.076, 0.2))
    K.box('iron', (0.045, 0.3, 0.03), (0, 0, 0.12), tint=0.1)
    K.pre = None
    return K


# El fuerte (B): medio lado de una torre, su centro, la cara exterior de los lienzos y su adarve.
BR, BT, BE, BZ = 0.23, 0.675, 0.84, 0.92
# Lo alto de cada torre: fondo, izquierda, derecha y frente.
TOWERS = {(1, 1): 1.72, (-1, 1): 1.5, (1, -1): 1.5, (-1, -1): 1.28}


def _broken_wall(K, side, tops, t=0.16, z0=0.0, back=False):
    """Un lienzo a medias: `tops`, sus alturas repartidas (de la torre del frente hacia fuera, o de la
    torre lateral hacia el fondo). `back`: los lienzos del fondo, que se ven por dentro."""
    w = 2 * BT
    d = -BE + t if not back else BE - t
    F = K.face((-BE if not back else d, 0, 0), LEFT) if side == 'L' else K.face((0, -BE if not back else d, 0), RIGHT)
    sg = 1 if side == 'L' else -1

    def top(u):
        q = min(0.9999, max(0.0, 0.5 + sg * u / w)) * (len(tops) - 1)
        i = int(q)
        return tops[i] + (tops[i + 1] - tops[i]) * (q - i)
    n = 14
    for i in range(n):
        u = -w / 2 + (i + 0.5) * w / n
        h = top(u) + K.rnd.uniform(-0.04, 0.04)
        if h > z0 + 0.05:
            K.box('ashlarC', (w / n + 0.002, t, h), (u, -t / 2, h / 2), M=F, tint=0.5)
            K.box('ashlar', (w / n - 0.01, t, 0.03), (u, -t / 2, h + 0.01), M=F)
    K.masonry(F, w, 0, max(tops), mat='ashlar', top=lambda u: top(u) + 0.03)
    return F


def _b_stump(K, x, y, lo, **sides):
    """Una torre del fuerte rota: maciza hasta `lo` y, por encima, sus cuatro muros a su altura."""
    x, y = x * BT, y * BT
    A, B = K.tower(x - BR, x + BR, y - BR, y + BR, 0, lo, mat='ashlar', plinth=min(0.26, lo * 0.7))
    if sides:
        K.block(x - BR + 0.08, x + BR - 0.08, y - BR + 0.08, y + BR - 0.08, lo, lo + 0.01, 'ash')
        K.shell(x - BR, x + BR, y - BR, y + BR, _profile(K.rnd, 1.0, **sides), 0.09, mat='ashlar', core='ashlarC', z0=lo)
    return A, B


def _b_tower(K, sx, sy, ok=None, torn=False):
    """Una torre entera del fuerte, con su corona, sus saeteras y la enseña de las dos laterales."""
    x, y, z = sx * BT, sy * BT, TOWERS[(sx, sy)]
    A, B = K.tower(x - BR, x + BR, y - BR, y + BR, 0, z, plinth=0.26)
    K.quoins(x - BR, y - BR, 0.28, z - 0.12)
    K.crown(x - BR, x + BR, y - BR, y + BR, z, 0.045, mw=0.12, gap=0.09, h=0.15, t=0.075, ok=ok)
    for F in (A, B):
        K.loop(F, 0, z - 0.4, 0.24, cross=True)
    if sx != sy:
        K.banner(A if sx < 0 else B, 0, 1.0, 0.18, 0.24 if torn else 0.44)


def _b_gate(K, F, burnt=False):
    """El portón de arco del fuerte y el matacán de madera que lo defiende."""
    K.archway(F, 0, 0.32, 0.44)
    for i in range(4):
        if not (burnt and i == 2):
            K.box('plank', (0.066, 0.02, 0.44), (-0.12 + 0.08 * i, 0.05, 0.22), M=F)
    for z in (0.12, 0.33):
        K.box('iron', (0.31, 0.014, 0.028), (0, 0.064, z), M=F, tint=0.2)
    K.gallery(F, 0, 0.79, 0.44, 0.24, 0.13, burnt=burnt)


def _b_hall(K, roof=True):
    """La sala del patio, arrimada al fondo; sin `roof`, con la armadura quemada."""
    K.block(-0.3, 0.68, 0.16, 0.68, 0, 0.82, 'plaster')
    K.timbering(K.face((0.19, 0.16, 0), RIGHT), 0.98, 0.3, 0.82, 5, brace=False)
    if roof:
        K.tone = 0.6
        K.gable_roof((0.2, 0.42), 0.52, 0.98, 0.82, 0.36, 'X', eave=0.08, over=0.04, sag=0.01)
    else:
        K.block(-0.26, 0.64, 0.2, 0.64, 0.82, 0.83, 'dark')
        K.truss((0.2, 0.42), 0.52, 0.98, 0.82, 0.36, 'X', eave=0.08, over=0.0, battens=False, mat='char')


def _castle_b(state):
    """El fuerte: cuatro torres cuadradas, lienzos altos, portón con matacán y la sala del patio."""
    K = Kit2(640)
    if state == 'site2':
        return _b_site(K)
    if state == 'ruin':
        return _b_ruin(K)
    worn = state == 'worn'
    if worn:
        kit.SOOT += [(0.2, 0.16, 0.8, 0.3), (-BE, 0.0, 0.95, 0.24), (0.55, -0.62, 0.7, 0.26), (BT, BT - BR, 1.6, 0.2)]
    K.paving(-0.7, 0.7, -0.7, 0.7, size=1.1)
    e, t, zc = BE, BT, BZ
    # Los lienzos del fondo, por dentro.
    for x0, x1, y0, y1, n, o in ((e - 0.16, e, -t, t, LEFT, (e - 0.16, 0, 0)), (-t, t, e - 0.16, e, RIGHT, (0, e - 0.16, 0))):
        K.block(x0, x1, y0, y1, 0, zc, 'ashlarC')
        F = K.face(o, n)
        K.masonry(F, 2 * t, 0.2, zc, mat='ashlar')
        K.box('pale', (2 * t, 0.16, 0.03), (0, -0.08, zc + 0.01), M=F, tint=0.3)
        K.merlons(F @ Matrix.Translation((0, -0.1, 0)), 2 * t, zc + 0.02, h=0.14, t=0.075, ok=(lambda u: u > -0.05) if worn else None)
    _b_hall(K, not worn)
    # Los lienzos de delante.
    L, _ = K.tower(-e, -e + 0.16, -t, t, 0, zc)
    R = K.face((0, -e, 0), RIGHT)
    if worn:
        _broken_wall(K, 'R', [0.94, 0.94, 0.9, 0.66, 0.4, 0.3, 0.36])
    else:
        K.tower(-t, t, -e, -e + 0.16, 0, zc)
    for F in (L, R):
        K.masonry(F @ Matrix.Translation((0, 0.022, 0)), 2 * t - 0.4, 0, 0.13, mat='ashlar')
        if worn and F is R:
            K.merlons(F, 2 * t, zc + 0.02, h=0.14, t=0.075, ok=lambda u: u > 0.2)
            continue
        K.box('pale', (2 * t, 0.16, 0.03), (0, -0.08, zc + 0.01), M=F, tint=0.3)
        K.merlons(F, 2 * t, zc + 0.02, h=0.14, t=0.075, ok=(lambda u: u < -0.1 or u > 0.3) if worn else None)
    _b_gate(K, L, worn)
    if not worn:
        K.banner(R, 0, 0.78, 0.26, 0.56)
        for q in TOWERS:
            _b_tower(K, *q)
        K.mast((t, t, 1.8), 0.62)
        return K
    # Con daño: la torre de la derecha se ha venido abajo, la del fondo está desmochada.
    A, B = _b_stump(K, 1, 1, 1.4, l=[1.5, 1.72, 1.9], r=[1.86, 1.8, 1.9], L=[1.46, 1.7, 1.86], R=[1.46, 1.42, 1.5])
    K.loop(A, 0, 1.22, 0.24, cross=True)
    K.loop(B, 0, 1.22, 0.24, cross=True)
    _b_tower(K, -1, 1, ok=lambda s, u: not (s in 'Lr' and u > 0.02), torn=True)
    A, B = _b_stump(K, 1, -1, 0.34, l=[0.5, 0.9, 1.12], r=[0.62, 0.9, 1.1], L=[0.4, 0.5, 0.66], R=[0.4, 0.36, 0.5])
    _b_tower(K, -1, -1, ok=lambda s, u: not (s in 'Rl' and u < 0.05))
    front = K.face((-BT, -BT - BR, 0), RIGHT)
    K.crack(front, 0.08, 0.3, 1.2, 0.034, 0.07)
    K.crack(K.face((-BT - BR, BT, 0), LEFT), 0.12, 0.1, 1.35, 0.03, 0.06)
    # Un jirón de la enseña del lienzo.
    y = 0.05
    K.box('gold', (0.28, 0.025, 0.025), (0.2, y, 0.76), 0.2, M=R, axis='Y')
    K.add('cloth', [(0.08, y, 0.77), (0.32, y, 0.73), (0.31, y + 0.01, 0.42), (0.26, y + 0.01, 0.52), (0.2, y + 0.01, 0.34), (0.12, y + 0.01, 0.56)], [tuple(range(6))], R, tint=0.5)
    mats = ('ashlar', 'ashlar', 'ashlar', 'ashlarC')
    K.rubble(0.66, -0.66, 0.2, 50, mats, 0.6)
    K.rubble(0.2, -0.78, 0.13, 36, mats, 0.14)
    K.rubble(0.3, -0.5, 0.26, 40, mats + ('char',), 0.16)
    return K


def _b_site(K):
    """El fuerte a medio hacer: cada torre a su altura, los lienzos bajos, la del fondo con andamio y la grúa."""
    K.block(-0.75, 0.75, -0.75, 0.75, 0, 0.012, 'soil')
    _broken_wall(K, 'L', [0.66, 0.6, 0.72, 0.62], back=True)
    _broken_wall(K, 'R', [0.6, 0.5, 0.62, 0.7], back=True)
    _broken_wall(K, 'L', [0.42, 0.36, 0.0, 0.0, 0.4, 0.5])
    _broken_wall(K, 'R', [0.42, 0.32, 0.22, 0.24, 0.36])
    # La armadura de la sala, plantada.
    for x in (-0.24, 0.12, 0.44):
        for y in (0.16, 0.6):
            K.beam('plank', (x, y, 0), (x, y, 0.8), 0.055)
    for y in (0.16, 0.6):
        K.beam('plank', (-0.3, y, 0.8), (0.5, y, 0.8), 0.055)
    for (sx, sy), z in (((1, 1), 1.12), ((-1, 1), 0.86), ((1, -1), 0.7), ((-1, -1), 0.5)):
        A, B = K.tower(sx * BT - BR, sx * BT + BR, sy * BT - BR, sy * BT + BR, 0, z, plinth=0.26)
        K.paving(sx * BT - BR, sx * BT + BR, sy * BT - BR, sy * BT + BR, z, mat='ashlar')
        # La hilada que se está poniendo.
        K.masonry(A, 2 * BR, z, z + 0.11, mat='ashlar', top=lambda u: 9 if u > 0.0 else 0)
        if (sx, sy) in ((-1, 1), (1, -1)):
            K.scaffold(A if sx < 0 else B, 0.46, z + 0.36, (z * 0.5, z * 0.96), 0.058, ladder=None)
    # La grúa, sobre la torre del fondo.
    b, t = Vector((BT, BT, 1.12)), Vector((BT, BT, 2.0))
    K.beam('timber', b, t, 0.07)
    for q in ((BT - 0.2, BT + 0.1), (BT + 0.1, BT - 0.2)):
        K.beam('timber', (*q, 1.14), b.lerp(t, 0.6), 0.042)
    butt, tip = Vector((BT + 0.16, BT - 0.16, 1.86)), Vector((BT - 0.5, BT + 0.4, 2.36))
    K.beam('plank', butt, tip, 0.055)
    K.beam('plank', b.lerp(t, 0.7), butt.lerp(tip, 0.55), 0.036)
    K.bar('cream', tip, tip - UP * 0.9, 0.011)
    K.box('pale', (0.17, 0.12, 0.1), tip - UP * 0.96)
    K.wheel((BT - 0.06, BT - 0.06, 1.62), 0.17, (1, 1, 0))
    K.ashlar(-0.3, -0.34, 7)
    K.ashlar(0.16, -0.4, 6)
    K.lumber(-0.36, 0.0, 0.6, 0.5, 6)
    K.barrel(-0.5, 0.2, 0.95)
    return K


def _b_ruin(K):
    """El fuerte en ruinas: un colmillo de la torre del fondo, tocones, y la sala quemada."""
    kit.SOOT += [(0.2, 0.5, 0.4, 0.36), (BT, BT - BR, 1.0, 0.18), (-0.4, -0.3, 0.05, 0.22)]
    K.block(-0.78, 0.78, -0.78, 0.78, 0, 0.015, 'ash')
    _broken_wall(K, 'L', [0.3, 0.44, 0.74, 0.8], back=True)
    _broken_wall(K, 'R', [0.66, 0.8, 0.5, 0.74], back=True)
    _b_stump(K, 1, 1, 0.9, l=[1.0, 1.3, 1.66], r=[1.1, 1.52, 1.66], L=[0.94, 1.02, 1.2], R=[0.94, 0.92, 1.0])
    # La sala: medio testero y las vigas caídas.
    K.shell(-0.3, 0.6, 0.16, 0.66, _profile(K.rnd, 1.0, l=[0.3, 0.5, 0.7], r=[0.4, 0.6, 0.7], L=[0.24, 0.5, 0.6], R=[0.24, 0.12, 0.2, 0.34]), 0.07)
    for a, b in (((-0.2, 0.1, 0.05), (0.3, 0.6, 0.76)), ((0.3, 0.0, 0.05), (0.0, 0.6, 0.6)), ((0.5, 0.1, 0.05), (0.42, 0.6, 0.8)), ((-0.5, 0.36, 0.02), (-0.1, 0.1, 0.24))):
        K.beam('char', a, b, 0.06)
    _broken_wall(K, 'L', [0.3, 0.5, 0.0, 0.0, 0.3, 0.6])
    _broken_wall(K, 'R', [0.4, 0.24, 0.0, 0.0, 0.16, 0.2])
    _b_stump(K, -1, 1, 0.56, l=[0.7, 0.8], r=[1.14, 0.84], L=[0.62, 0.9, 1.16], R=[0.62, 0.7])
    _b_stump(K, 1, -1, 0.22, l=[0.5, 0.66], r=[0.34, 0.66], L=[0.26, 0.3], R=[0.26, 0.4, 0.5])
    _b_stump(K, -1, -1, 0.36, l=[0.44, 0.5], r=[0.74, 0.5], L=[0.42, 0.56, 0.76], R=[0.42, 0.38, 0.4])
    mats = ('ashlar', 'ashlar', 'ashlar', 'ashlarC', 'char')
    K.rubble(0.1, -0.2, 0.42, 80, mats + ('tile', 'tile'), 0.12)
    K.rubble(0.3, 0.4, 0.26, 40, mats + ('tile',), 0.24)
    K.rubble(-0.74, 0.0, 0.12, 24, mats, 0.12)
    K.rubble(0.06, -0.76, 0.12, 26, mats, 0.12)
    K.rubble(0.66, -0.66, 0.2, 26, mats, 0.36)
    K.rag((-0.36, -0.28), 0.74, (-0.1, 0.04))
    return K


def sprite(variant=0, state='ok'):
    """(color, máscara, sombra, origen) de una variante (0 = A, 1 = B) en un estado."""
    begin()
    K = _castle_a(state) if variant == 0 else _castle_b(state)
    return render(K, 2, f'castle-{VARIANTS[variant]}.{state}', right=160)


def generate(atlas_id='castle'):
    """Los fotogramas del atlas del juego (la variante A) y el lado de su huella."""
    return frames(atlas_id, STATES[0], _castle_a, 2, 160)
