"""La casa (`img.building.house.<estado>`): una casa pequeña de un tile, mediterránea antigua.

Diseño propio: muros enlucidos sobre un zócalo de piedra, tejado a dos aguas de teja curva con
la cumbrera de fondo a frente (el hastial mira a la derecha de la pantalla, a la sombra), puerta
en la fachada iluminada y un toldo de tela sobre ella: el toldo es la zona del color del jugador.
Estados: obra en tres tramos (`site`, `site2`, `site3`), entera (`ok`), dañada (`worn`) y en
ruinas (`ruin`). En coordenadas del modelo, -X es la fachada iluminada (abajo a la izquierda de
la pantalla) y -Y el hastial (abajo a la derecha).
"""
import math
import random

import scene as S
from models import common as C

STATES = ['site', 'site2', 'site3', 'ok', 'worn', 'ruin']

AX, AY = 0.30, 0.36      # medio ancho de los muros en X y en Y
WALL_H = 0.40             # alto de los muros
RISE = 0.27               # alto del tejado sobre los muros
EAVE = 0.07               # vuelo del alero
WALL_T = 0.05


def _materials():
    return {
        'plaster': S.material('plaster', '#d6c6a2', noise=('#c4b28c', 0.5), noise_scale=30),
        'plasterD': S.material('plasterD', '#b9a785', noise=('#a8946f', 0.5), noise_scale=30),
        'stone': S.material('stone', '#a09682', noise=('#7d7566', 0.6), noise_scale=60),
        'tile': S.material('tile', '#a85a38', noise=('#8e4a2c', 0.6), noise_scale=25, rough=0.7),
        'tileD': S.material('tileD', '#8a4628', rough=0.7),
        'wood': S.material('wood', '#7a5a3a', noise=('#5f4329', 0.5), noise_scale=50),
        'woodL': S.material('woodL', '#9a7850', noise=('#80623f', 0.5), noise_scale=50),
        'dark': S.material('dark', '#2e2016'),
        'soot': S.material('soot', '#3a3028', rough=1),
        'dirt': S.material('dirt', '#8f7d5c', noise=('#7a6a4c', 0.6), noise_scale=20, rough=1),
        'cloth': S.mask_material(),
        'clay': S.material('clay', '#b0683e', noise=('#94552f', 0.5), noise_scale=40),
    }


def _walls(M, heights_of=None, z0=0.0):
    """Los cuatro muros. `heights_of(i)` da el perfil del borde de arriba de cada muro."""
    corners = [(-AX, -AY), (AX, -AY), (AX, AY), (-AX, AY)]
    out = []
    for i in range(4):
        p0, p1 = corners[i], corners[(i + 1) % 4]
        # Los muros se solapan medio grueso en las esquinas.
        d = (p1[0] - p0[0], p1[1] - p0[1])
        ln = math.hypot(*d)
        e = (d[0] / ln * WALL_T / 2, d[1] / ln * WALL_T / 2)
        a = (p0[0] - e[0], p0[1] - e[1])
        b = (p1[0] + e[0], p1[1] + e[1])
        hs = heights_of(i) if heights_of else [WALL_H, WALL_H]
        out.append(C.wall(f'wall{i}', a, b, WALL_T, hs, M['plaster'], z0=z0))
    if heights_of is None:
        # Las esquinas de sillares, más claras, que marcan el volumen.
        for k, (x, y) in enumerate(corners):
            for j in range(4):
                z = 0.09 + j * 0.068
                w = 0.075 if j % 2 else 0.055
                C.box(f'quoin{k}_{j}', (WALL_T + 0.012 + (w - 0.055) * (k % 2), WALL_T + 0.012 + (w - 0.055) * (1 - k % 2), 0.05),
                      (x, y, z), mat=M['stone'])
    return out


def _plinth(M):
    C.box('plinth', (2 * AX + 0.06, 2 * AY + 0.06, 0.06), (0, 0, 0.03), mat=M['stone'])


def _gables(M):
    for y, name in ((-AY, 'gableF'), (AY, 'gableB')):
        # El hastial queda un poco por debajo del tablero del tejado, para no asomar entre las tejas.
        top = WALL_H + RISE - 0.02
        C.mesh_from(name, [(-AX, y - WALL_T / 2, WALL_H - 0.02), (AX, y - WALL_T / 2, WALL_H - 0.02), (0, y - WALL_T / 2, top),
                           (-AX, y + WALL_T / 2, WALL_H - 0.02), (AX, y + WALL_T / 2, WALL_H - 0.02), (0, y + WALL_T / 2, top)],
                    [(0, 1, 2), (3, 5, 4), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)], M['plaster'])


def _roof(M, rnd, missing=0.0, hole=None):
    """Las dos aguas: un tablero y encima las tejas curvas (imbrices) de alero a cumbrera."""
    run = AX + EAVE
    drop = RISE * EAVE / AX
    slope = math.atan2(RISE + drop, run)
    length = math.hypot(run, RISE + drop)
    ylen = 2 * AY + 2 * EAVE
    for side in (-1, 1):
        cx = side * run / 2
        cz = WALL_H - drop + (RISE + drop) / 2
        C.box(f'roof{side}', (length, ylen, 0.02), (cx, 0, cz), (0, side * slope, 0), M['tileD'])
        n = 13
        for k in range(n):
            y = -ylen / 2 + (k + 0.5) * ylen / n
            if missing and rnd.random() < missing and (hole is None or hole[0] <= y <= hole[1]) and side == -1:
                continue
            nx, nz = side * math.sin(slope), math.cos(slope)
            off = 0.012
            a = (side * (run - 0.03) + nx * off, y, WALL_H - drop + (RISE + drop) * 0.03 / run + nz * off)
            b = (nx * off, y, WALL_H + RISE + nz * off)
            C.segment(f'imbrex{side}_{k}', a, b, 0.019, mat=M['tile'], segs=6)
        # El canto del alero, que tapa las bocas de las tejas, y las tablas de los hastiales.
        C.box(f'eave{side}', (0.04, ylen + 0.01, 0.045), (side * (run - 0.005), 0, WALL_H - drop + 0.01), mat=M['tileD'])
        # La primera hilada, que tapa las bocas de las tejas.
        C.box(f'course{side}', (0.06, ylen, 0.032), (side * (run - 0.03), 0, WALL_H - drop + (RISE + drop) * 0.03 / run + 0.016),
              (0, side * slope, 0), M['tileD'])
        for y in (-ylen / 2, ylen / 2):
            C.box(f'barge{side}{y:.2f}', (length + 0.02, 0.03, 0.05), (cx, y, cz + 0.015), (0, side * slope, 0), M['tileD'])
    C.segment('ridge', (0, -ylen / 2, WALL_H + RISE + 0.02), (0, ylen / 2, WALL_H + RISE + 0.02), 0.028, mat=M['tile'], segs=8)


def _door_window(M):
    x = -AX - WALL_T / 2 - 0.004
    C.box('door', (0.012, 0.13, 0.21), (x, 0.06, 0.06 + 0.105), mat=M['dark'])
    C.box('doorframe', (0.016, 0.16, 0.02), (x, 0.06, 0.28), mat=M['wood'])
    C.box('step', (0.06, 0.18, 0.03), (x - 0.03, 0.06, 0.015), mat=M['stone'])
    # Una ventana pequeña en cada fachada visible.
    C.box('winL', (0.012, 0.07, 0.07), (x, -0.2, 0.24), mat=M['dark'])
    C.box('winF', (0.07, 0.012, 0.08), (0.08, -AY - WALL_T / 2 - 0.004, 0.24), mat=M['dark'])
    C.box('winG', (0.05, 0.012, 0.05), (0, -AY - WALL_T / 2 - 0.004, WALL_H + 0.1), mat=M['dark'])


def _amphorae(M):
    """Dos ánforas junto a la esquina del hastial: un detalle mediterráneo que da escala."""
    for k, (x, y) in enumerate(((AX + 0.02, -AY - 0.1), (AX - 0.07, -AY - 0.12))):
        C.ball(f'amph{k}', 0.04, (x, y, 0.05), (1, 1, 1.35), M['clay'])
        C.cyl(f'amphNeck{k}', 0.017, 0.014, 0.04, (x, y, 0.105), mat=M['clay'], segs=8, base=True)


def _awning(M, torn=False):
    """El toldo sobre la puerta, en dos postes: la tela es la zona de máscara."""
    x0 = -AX - WALL_T / 2
    out = 0.15
    y0, y1 = 0.06 - 0.13, 0.06 + 0.13
    hi, lo = 0.31, 0.24
    for y in (y0 + 0.01, y1 - 0.01):
        if torn and y > 0.06:
            C.segment('awpole_fallen', (x0 - out, y, 0.01), (x0 - out + 0.05, y - 0.2, 0.03), 0.008, mat=M['wood'], segs=5)
            continue
        C.segment(f'awpole{y:.2f}', (x0 - out, y, 0), (x0 - out, y, lo), 0.008, mat=M['wood'], segs=5)
    if torn:
        # Media tela, colgando de un poste.
        C.mesh_from('awning', [(x0, y0, 0.2), (x0, 0.0, 0.2), (x0 - out * 0.8, -0.03, 0.05), (x0 - out, y0, 0.12)],
                    [(0, 1, 2, 3)], M['cloth'])
        return
    # La tela con un poco de caída: dos tramos y un faldón con picos.
    mid = x0 - out * 0.55
    verts = [(x0, y0, hi), (x0, y1, hi), (mid, y1, (hi + lo) / 2 + 0.005), (mid, y0, (hi + lo) / 2 + 0.005),
             (x0 - out, y1, lo), (x0 - out, y0, lo)]
    faces = [(0, 1, 2, 3), (3, 2, 4, 5)]
    n = 5
    for k in range(n):
        ya = y0 + (y1 - y0) * k / n
        yb = y0 + (y1 - y0) * (k + 1) / n
        verts += [(x0 - out, ya, lo), (x0 - out, yb, lo), (x0 - out - 0.002, (ya + yb) / 2, lo - 0.035)]
        i = len(verts) - 3
        faces.append((i, i + 1, i + 2))
    C.mesh_from('awning', verts, faces, M['cloth'])
    for o in ('awning',):
        pass


def _scaffold(M, frac, rnd, rafters):
    """La obra: la parcela de tierra, los cimientos, los muros a medias y el andamio."""
    C.box('plot', (2 * AX + 0.22, 2 * AY + 0.22, 0.006), (0, 0, 0.003), mat=M['dirt'])
    C.box('found', (2 * AX + 0.06, 2 * AY + 0.06, 0.04), (0, 0, 0.02), mat=M['stone'])
    h = WALL_H * frac

    def heights(i):
        # El borde de arriba por hiladas: un escalón hacia el final de cada muro.
        return [h, h, h, h * 0.8, h * 0.8] if i % 2 else [h * 0.85, h, h, h, h]
    walls = _walls(M, heights, z0=0.04)
    for w in walls:
        S.assign(w, M['stone'] if frac < 0.2 else M['plasterD'])
    top = max(h + 0.12, 0.22)
    sx, sy = AX + 0.09, AY + 0.09
    poles = [(-sx, -sy), (-sx, 0), (-sx, sy), (0, -sy), (sx, -sy)]
    for i, (x, y) in enumerate(poles):
        C.segment(f'pole{i}', (x, y, 0), (x, y, top), 0.011, mat=M['wood'], segs=5)
    levels = [t for t in (0.5 * h + 0.04, h + 0.06) if t > 0.06]
    for j, z in enumerate(levels):
        C.box(f'plankL{j}', (0.06, 2 * sy + 0.04, 0.012), (-sx + 0.015, 0, z), mat=M['woodL'])
        C.box(f'plankF{j}', (2 * sx * 0.55, 0.06, 0.012), (-sx * 0.45, -sy + 0.015, z), mat=M['woodL'])
        C.segment(f'railL{j}', (-sx, -sy, z + 0.07), (-sx, sy, z + 0.07), 0.006, mat=M['wood'], segs=4)
    # Un montón de material junto a la obra: piedras y tablones.
    for k in range(5 if frac < 0.5 else 3):
        C.box(f'block{k}', (0.06, 0.04, 0.035), (-sx - 0.08 + (k % 3) * 0.065, sy - 0.1 - (k // 3) * 0.05, 0.018 + (k // 3) * 0.0), mat=M['stone'])
    for k in range(3):
        C.box(f'board{k}', (0.03, 0.3, 0.015), (sx * 0.2 + k * 0.035, -sy - 0.08, 0.008 + 0.0), mat=M['woodL'])
    if rafters:
        for y in (-AY, 0, AY):
            for side in (-1, 1):
                C.segment(f'rafter{y}{side}', (side * (AX + 0.03), y, h + 0.04), (0, y, h + 0.04 + RISE * 0.9), 0.012, mat=M['wood'], segs=5)
        C.segment('ridgebeam', (0, -AY - 0.03, h + 0.04 + RISE * 0.9), (0, AY + 0.03, h + 0.04 + RISE * 0.9), 0.013, mat=M['wood'], segs=5)


def _cracks(M, rnd, n):
    x = -AX - WALL_T / 2 - 0.003
    for k in range(n):
        y = -AY + 0.1 + rnd.random() * (2 * AY - 0.2)
        z = 0.12 + rnd.random() * 0.18
        C.box(f'crackL{k}', (0.006, 0.01, 0.12), (x, y, z), (rnd.uniform(-0.5, 0.5), 0, 0), M['dark'])
    y = -AY - WALL_T / 2 - 0.003
    for k in range(n - 1):
        xx = -AX + 0.1 + rnd.random() * (2 * AX - 0.2)
        C.box(f'crackF{k}', (0.01, 0.006, 0.11), (xx, y, 0.2), (0, rnd.uniform(-0.5, 0.5), 0), M['dark'])


def _rubble(M, rnd, n, spread, z=0.0):
    for k in range(n):
        a = rnd.uniform(0, 2 * math.pi)
        r = spread[0] + rnd.random() * (spread[1] - spread[0])
        s = rnd.uniform(0.025, 0.05)
        mat = M['stone'] if rnd.random() < 0.6 else M['plasterD']
        C.box(f'rubble{k}', (s, s * 0.8, s * 0.6), (math.cos(a) * r, math.sin(a) * r, z + s * 0.3),
              (rnd.random(), rnd.random(), rnd.random()), mat)


def build(state):
    rnd = random.Random(1000 + STATES.index(state))
    M = _materials()
    if state.startswith('site'):
        frac = {'site': 0.15, 'site2': 0.45, 'site3': 0.78}[state]
        _scaffold(M, frac, rnd, rafters=(state == 'site3'))
        return
    _plinth(M)
    if state == 'ruin':
        # Muros rotos a alturas distintas, sin tejado; vigas quemadas y cascotes.
        profiles = [[0.12, 0.22, 0.3, 0.15, 0.06, 0.1], [0.2, 0.28, 0.33, 0.26, 0.12],
                    [0.3, 0.33, 0.25, 0.3, 0.2], [0.1, 0.05, 0.16, 0.24, 0.3, 0.18]]
        for w in _walls(M, lambda i: profiles[i]):
            S.assign(w, M['plasterD'])
        C.box('soot', (2 * AX, 2 * AY, 0.01), (0, 0, 0.065), mat=M['soot'])
        C.segment('beam0', (-0.2, -0.25, 0.07), (0.25, 0.3, 0.28), 0.02, mat=M['soot'], segs=5)
        C.segment('beam1', (0.15, -0.3, 0.07), (-0.1, 0.2, 0.18), 0.018, mat=M['soot'], segs=5)
        C.segment('beam2', (-0.3, 0.1, 0.07), (0.1, 0.05, 0.08), 0.02, mat=M['wood'], segs=5)
        _rubble(M, rnd, 26, (0.05, 0.28), 0.06)
        _rubble(M, rnd, 10, (0.42, 0.5))
        C.box('door', (0.012, 0.13, 0.15), (-AX - WALL_T / 2 - 0.004, 0.06, 0.06 + 0.075), mat=M['dark'])
        _awning(M, torn=True)
        return
    _walls(M)
    # Una franja de zócalo más oscura y la cornisa bajo el alero.
    _gables(M)
    worn = state == 'worn'
    _roof(M, rnd, missing=0.55 if worn else 0.0, hole=(-0.15, 0.2) if worn else None)
    _door_window(M)
    _awning(M)
    _amphorae(M)
    if worn:
        _cracks(M, rnd, 4)
        # El hueco del tejado: se ve el tablero oscuro y una viga rota.
        C.box('holeShade', (0.16, 0.3, 0.01), (-0.17, 0.03, WALL_H + RISE * 0.45 + 0.01), (0, math.atan2(RISE, AX), 0), M['dark'])
        _rubble(M, rnd, 8, (0.45, 0.52))


def generate():
    import pack
    frames = []
    W, H, OX, OY = 224, 200, 112, 150
    for state in STATES:
        S.reset()
        S.setup(W, H, OX, OY)
        build(state)
        color = S.render_color()
        mask = S.render_mask(color)
        shadow = S.render_shadow()
        frames.append(pack.Frame(f'img.building.house.{state}', (OX, OY), color, mask, shadow))
    rows = [[(f.name, False) for f in frames]]
    return frames, rows
