"""Las muestras de «el bosque y los adornos»: maquetas para decidir la spec, no el generador de los atlas.

    blender -b -P tools/art/sample_decor.py -- [arbol-altura] [arbol-variantes] [bosque-densidad] [prado-piezas]
        [prado-adornos] [colina-montana] [sombra] [tapado] [comparada] [pesos] [--rehacer]

Sin nombres de hoja, todas. Escribe en tools/art/out/samples-e52/, a densidad 2 y a la mitad (`.half`, lo que ve una
pantalla normal a zoom 1). Los modelos son los de `models/decor_draft.py`; el suelo se pinta con las texturas publicadas
(`ground-*.webp`) y el pintor de `sample_ground.py`; la ciudad, las unidades y los árboles de hoy se leen de los atlas
del juego. Los recortes quedan en una caché (out/tmp) que se tira sola al cambiar los modelos, y a mano con `--rehacer`.
"""
import hashlib
import math
import os
import pickle
import sys
import time
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import ground  # noqa: E402
import pack  # noqa: E402
import samples as SM  # noqa: E402
import scene as S  # noqa: E402
from models import decor_draft as D  # noqa: E402


def _painter():
    """El módulo de sample_ground.py sin su última línea, que lanza sus hojas."""
    path = os.path.join(HERE, 'sample_ground.py')
    with open(path) as fh:
        src = fh.read()
    body, tail = src.rsplit('\nmain()\n', 1)
    assert not tail.strip()
    mod = types.ModuleType('sample_ground_lib')
    mod.__file__ = path
    exec(compile(body, path, 'exec'), mod.__dict__)
    return mod


SG = _painter()
OUT = os.path.join(HERE, 'out', 'samples-e52')
SM.OUT = OUT
BLUE, RED = pack.TEAM['blue'], pack.TEAM['red']
TODAY_ALPHA = 0.34  # SHADOW_ALPHA de apps/web/src/render/scene.ts
A, B, C = 1.1, 1.7, 2.3
FRESH = False


# ── El suelo publicado ──

_ground = {}


def _published_ground(kind, _style):
    """La textura del juego, ampliada de densidad 1 a 2 como lo hace la pantalla (bilineal, dando la vuelta)."""
    kind = {'road': 'earth'}.get(kind, kind)
    if kind not in _ground:
        a = ground.read(os.path.join(SM.ART, f'ground-{kind}.webp')).astype(np.float32) / 255
        for axis in (0, 1):
            before, after = np.roll(a, 1, axis), np.roll(a, -1, axis)
            pair = np.stack([a * 0.75 + before * 0.25, a * 0.75 + after * 0.25], axis=axis + 1)
            shape = list(a.shape)
            shape[axis] *= 2
            a = pair.reshape(shape)
        _ground[kind] = a
    return _ground[kind]


SG.tex = _published_ground
SG.LAND = ['grass', 'forest', 'hill', 'mountain']
SG.BIAS = {'grass': 0.0, 'forest': 0.03, 'hill': 0.02, 'mountain': 0.04}


def land(where):
    """{(tx, ty): terreno}; `where(x, y)` da el terreno o None (hierba)."""
    R = SG.R
    return {(x, y): where(x, y) or 'grass' for x in range(-R, R + 1) for y in range(-R, R + 1)}


# ── Los recortes ──

def _key():
    h = hashlib.sha1()
    for f in ('models/decor_draft.py', 'models/kit.py', 'scene.py'):
        with open(os.path.join(HERE, f), 'rb') as fh:
            h.update(fh.read())
    return h.hexdigest()[:10]


KEY = _key()
_made = {}


def raw(kind, name, height=B):
    """Los pases de un modelo, con caché: {'color', 'shadow', 'origin', 'top', 'secs'}."""
    k = (kind, name, height if kind == 'tree' else 0)
    if k not in _made:
        path = os.path.join(S.TMP, f'e52-{k[0]}-{k[1]}-{k[2]}-{KEY}.pkl')
        if os.path.exists(path) and not FRESH:
            with open(path, 'rb') as fh:
                _made[k] = pickle.load(fh)
        else:
            t = time.time()
            color, shadow, origin, top = D.sprite(kind, name, height)
            _made[k] = {'color': color, 'shadow': shadow, 'origin': origin, 'top': top, 'secs': time.time() - t}
            for tag, a in (('color', color), ('sombra', shadow)):
                e = a[..., 3]
                if e[0].any() or e[-1].any() or e[:, 0].any() or e[:, -1].any():
                    print('AVISO: recorte cortado', k, tag)
            os.makedirs(S.TMP, exist_ok=True)
            with open(path, 'wb') as fh:
                pickle.dump(_made[k], fh)
        v = _made[k]
        x0, y0, x1, y1 = pack.bbox(v['color'][..., 3])
        sx0, sy0, sx1, sy1 = pack.bbox(v['shadow'][..., 3])
        print(f'MEDIDA {kind} {name} {k[2]}: {x1 - x0}x{y1 - y0} px, sombra {sx1 - sx0}x{sy1 - sy0} px, alto {v["top"]:.2f} tiles, {v["secs"]:.1f} s')
    return _made[k]


def art(kind, name, height=B):
    v = raw(kind, name, height)
    return SM._cut(v['shadow'], v['origin']), SM._cut(v['color'], v['origin']), None


def tree(name, height=B):
    return art('tree', name, height)


def old_tree(v):
    return SM.pilot('decor', f'img.decor.tree.{v}')


def _polygon(rgba, pts, color):
    pts = np.array(pts, float)
    h, w = rgba.shape[:2]
    s = 4
    yy, xx = np.mgrid[0:h * s, 0:w * s]
    px, py = (xx + 0.5) / s, (yy + 0.5) / s
    inside = np.zeros(px.shape, bool)
    for (ax, ay), (bx, by) in zip(pts, np.roll(pts, -1, axis=0)):
        if ay != by:
            inside ^= ((ay > py) != (by > py)) & (px < (bx - ax) * (py - ay) / (by - ay) + ax)
    c = inside.reshape(h, s, w, s).mean(axis=(1, 3))[..., None]
    a = rgba[..., 3:4]
    out = c + a * (1 - c)
    rgba[..., :3] = np.where(out > 0, (pack._rgb(color) * c + rgba[..., :3] * a * (1 - c)) / np.maximum(out, 1e-6), 0)
    rgba[..., 3:4] = out


_code = {}


def code(kind, v):
    """La roca y el pico de hoy: los mismos polígonos de `rock` y `peak` en apps/web/src/render/art/catalog.ts."""
    if (kind, v) not in _code:
        z = ({'rock': [1, 0.8, 0.9, 0.7], 'peak': [1, 0.85, 0.95, 0.78]}[kind][v]) * 2
        if kind == 'rock':
            f = -1 if v % 2 else 1
            shapes = [([(f * -15, 0), (f * -9, -14), (f, -19), (f * 10, -12), (f * 15, 0), (f * 2, 4)], '#625c52'),
                      ([(-15, 0), (-9, -14), (0, -18), (-1, -7), (-5, 2)], '#989081'), ([(0, -18), (9, -12), (4, -8), (-1, -7)], '#7a7366')]
            rx, ry = 13, 4
        else:
            shapes = [([(-28, 4), (-12, -26), (-2, -42), (12, -22), (28, 4), (0, 10)], '#55524c'),
                      ([(-28, 4), (-12, -26), (-2, -42), (-4, -14), (-8, 8)], '#8a867d'), ([(-7, -34), (-2, -42), (4, -34), (0, -30), (-3, -31)], '#d9d8d2')]
            rx, ry = 22, 7
        a = np.zeros((130, 130, 4), np.float32)
        for pts, color in shapes:
            _polygon(a, [(65 + x * z, 100 + y * z) for x, y in pts], color)
        sh = np.zeros((130, 180, 4), np.float32)
        yy, xx = np.mgrid[0:130, 0:180]
        sh[..., 3] = (((xx - 65 - rx * z * 0.45) / (rx * z * 1.25)) ** 2 + ((yy - 100) / (ry * z * 1.2)) ** 2) < 1
        _code[(kind, v)] = (SM._cut(sh, (65, 100)), SM._cut(a, (65, 100)), None)
    return _code[(kind, v)]


# ── La escena ──

_text = {}


class Scene(SM.Sheet):
    """Una maqueta. Cada cosa entra como adorno (`decor`), edificio (`put`) o unidad (`unit`), y `render` las pinta de una
    de estas formas: 'hoy' (los adornos, siempre debajo de los edificios y las unidades, como la capa del cliente),
    'orden' (todo de atrás adelante) o 'silueta' (como 'orden', con lo tapado de cada unidad a la vista)."""

    def __init__(self, w, h, cx, cy, m, earth=None):
        self.w, self.h, self.cx, self.cy = w, h, cx, cy
        self.rgb = SG.Ground(w, h, cx, cy).paint(m, earth=earth)
        self.things = []

    def _add(self, layer, sprite, x, y, depth, team):
        self.things.append((x + y if depth is None else depth, len(self.things), layer, sprite, x, y, team))

    def decor(self, sprite, x, y):
        self._add('decor', sprite, x, y, None, BLUE)

    def put(self, sprite, x, y, depth=None, team=BLUE):
        self._add('building', sprite, x, y, depth, team)

    def unit(self, sprite, x, y, team=BLUE):
        self._add('unit', sprite, x, y, None, team)

    def _region(self, x, y, layer):
        dx, dy, a = layer
        px, py = self.at(x, y)
        l, t = int(round(px)) + dx, int(round(py)) + dy
        h, w = a.shape[:2]
        x0, y0, x1, y1 = max(0, l), max(0, t), min(self.w, l + w), min(self.h, t + h)
        if x0 >= x1 or y0 >= y1:
            return None
        return (slice(y0, y1), slice(x0, x1)), a[y0 - t:y1 - t, x0 - l:x1 - l]

    def render(self, mode='orden', alpha=TODAY_ALPHA):
        cover = np.zeros((self.h, self.w), np.float32)
        for *_, s, x, y, _ in self.things:
            r = self._region(x, y, s[0])
            if r:
                cover[r[0]] = np.maximum(cover[r[0]], r[1][..., 3])
        self.rgb = self.rgb * (1 - alpha * cover)[..., None]
        back = sorted(self.things, key=lambda i: ((i[2] != 'decor') if mode == 'hoy' else 0, -i[0], i[1]))
        for n, (_, _, layer, s, x, y, team) in enumerate(back):
            for a, tint in ((s[1], np.ones(3, np.float32)), (s[2], pack._rgb(team))):
                r = self._region(x, y, a) if a is not None else None
                if r:
                    k = r[1][..., 3:4]
                    self.rgb[r[0]] = self.rgb[r[0]] * (1 - k) + r[1][..., :3] * tint * k
        if mode == 'silueta':
            for n, (_, _, layer, s, x, y, team) in enumerate(back):
                if layer == 'unit':
                    self._ghost(back[n + 1:], s, x, y, team)
        return self.rgb

    def _ghost(self, front, s, x, y, team):
        """Lo que tapan de una unidad: un relleno del color del dueño al 45 % y su contorno claro."""
        hidden = np.zeros((self.h, self.w), np.float32)
        for _, _, layer, f, fx, fy, _ in front:
            r = self._region(fx, fy, f[1]) if layer != 'unit' else None
            if r:
                hidden[r[0]] = np.maximum(hidden[r[0]], r[1][..., 3])
        body = np.zeros((self.h, self.w), np.float32)
        r = self._region(x, y, s[1])
        body[r[0]] = r[1][..., 3]
        grown = body.copy()
        for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, -1), (-1, 1), (1, 1)):
            grown = np.maximum(grown, np.roll(np.roll(body, dy, 0), dx, 1))
        tint = pack._rgb(team)
        k = (body * hidden * 0.45)[..., None]
        self.rgb = self.rgb * (1 - k) + tint * k
        k = ((grown - body) * hidden * 0.85)[..., None]
        self.rgb = self.rgb * (1 - k) + (tint * 0.45 + 0.55) * k

    def label(self, text, x=18, y=14, size=26):
        write(self.rgb, text, x, y, size)


def write(rgb, text, x=18, y=14, size=26):
    if (text, size) not in _text:
        _text[(text, size)] = SM.text_image(text, size)
    a = _text[(text, size)]
    h, w = a.shape
    rgb[y:y + h + 16, x:x + w + 28] *= 0.32
    r = rgb[y + 8:y + 8 + h, x + 14:x + 14 + w]
    k = a[:r.shape[0], :r.shape[1], None]
    r[:] = r * (1 - k) + k


def unit(kind, pose='s.idle.0', flip=False):
    return SM.pilot(kind, f'img.unit.{kind.upper()}.{pose}', flip)


def building(kind):
    return SM.pilot(kind, f'img.building.{kind}.ok')


def city(sc):
    """La ciudad amurallada publicada, en el centro. Las mitades de la muralla, como en `sample_wall`."""
    sc.put(SM.pilot('wall-2', 'img.building.wallBack.ok'), 0, 0, 0.1)
    sc.put(SM.pilot('wall-4', 'img.building.wallFront.ok'), 0, 0, -0.1)
    for kind, x, y in SG.TOWN:
        sc.put(building(kind), x, y, (x + y) * 0.01)


# ── Dónde va cada adorno ──

def _rng(*key):
    return np.random.default_rng([abs(int(k)) + (5000 if k < 0 else 0) for k in key])


def shift(x, y, px, py):
    """Mueve un punto del mundo (px, py) píxeles de escena en pantalla."""
    a, b = px / 32, -py / 16
    return x + (a + b) / 2, y + (b - a) / 2


def species(x, y, r):
    """La especie de un árbol: por rodales de 7 tiles, con alguno suelto de la otra clase (como `variantOf`)."""
    gx, gy = math.floor((x + r.integers(0, 3)) / 7), math.floor((y + r.integers(0, 3)) / 7)
    pines = _rng(gx, gy, 93).random() < 0.38
    if r.random() < 0.09:
        pines = not pines
    # Cada rodal tiene su especie dominante: las seis mezcladas por igual hacen un muestrario, no un bosque.
    main = _rng(gx, gy, 94).random()
    if pines:
        p = (0.66, 0.3, 0.04) if main < 0.45 else (0.24, 0.72, 0.04)
    else:
        p = (0.6, 0.2, 0.2) if main < 0.45 else (0.28, 0.58, 0.14) if main < 0.7 else (0.32, 0.14, 0.54)
    return str(r.choice(D.PINES if pines else D.LEAFY, p=p))


def forest(sc, m, per_tile, height, old=False, skip=None):
    """Los árboles de los tiles de bosque. Con 2, los sitios del cliente (`SPOTS`); con 1, sueltos en todo el tile."""
    for (tx, ty), k in sorted(m.items()):
        if k != 'forest' or (skip and skip(tx, ty)):
            continue
        for i in range(per_tile):
            r = _rng(tx, ty, i)
            sx, sy = (0, 0) if per_tile == 1 else ((-11, -2), (10, 4))[i]
            jx, jy = (r.uniform(-15, 15), r.uniform(-7, 7)) if per_tile == 1 else (r.integers(-8, 9), r.integers(-4, 5))
            x, y = shift(tx, ty, sx + jx, sy + jy)
            if old:
                name = species(tx, ty, r)
                sc.decor(old_tree((2 if name in D.PINES else 0) + int(r.integers(0, 2))), x, y)
            else:
                sc.decor(tree(species(tx, ty, r), height), x, y)


GROUPS = [('arbusto', 'mata', 'matas', 'piedra'), ('amapolas', 'matas', 'amapolas', 'pajiza'), ('piedra', 'guijarros', 'mata', 'arbustoGris'),
          ('margaritas', 'matas', 'amarillas', 'mata'), ('arbustoGris', 'lavanda', 'pajiza', 'guijarros'), ('arbusto', 'arbusto', 'mata', 'margaritas')]


def meadow(sc, x0, x1, y0, y1, groups, loose, seed=5, free=lambda x, y: True, size=(4, 7), spread=1.1):
    """Los adornos del prado: `groups` corros separados entre sí, y `loose` piezas sueltas."""
    r = _rng(seed)
    centers, tries = [], 0
    apart = 0.75 * math.sqrt((x1 - x0) * (y1 - y0) / max(1, groups))
    while len(centers) < groups and tries < 4000:
        tries += 1
        c = (r.uniform(x0, x1), r.uniform(y0, y1))
        if free(*c) and all(math.hypot(c[0] - q[0], c[1] - q[1]) > apart for q in centers):
            centers.append(c)
    for i, (x, y) in enumerate(centers):
        kinds = GROUPS[i % len(GROUPS)]
        for k in range(int(r.integers(*size))):
            a, d = r.uniform(0, 2 * math.pi), (0 if k == 0 else spread * r.uniform(0.35, 1))
            p = (x + math.cos(a) * d, y + math.sin(a) * d)
            if free(*p):
                sc.decor(art('meadow', kinds[k % 4]), *p)
    for _ in range(loose):
        p = (r.uniform(x0, x1), r.uniform(y0, y1))
        if free(*p):
            sc.decor(art('meadow', str(r.choice(['mata', 'matas', 'guijarros', 'pajiza', 'margaritas']))), *p)


def rocks(sc, m, style):
    """Las rocas y los picos: 'hoy' (por código, dos y uno por tile), 'chica' (con imagen, lo mismo) o 'grande' (menos y mayores)."""
    for (tx, ty), k in sorted(m.items()):
        if k not in ('hill', 'mountain'):
            continue
        r = _rng(tx, ty, 7)
        inner = all(m.get((tx + a, ty + b)) == k for a, b in ((1, 0), (-1, 0), (0, 1), (0, -1)))
        if k == 'hill':
            if style == 'grande':
                if _rng(tx, ty, 8).random() < 0.34:
                    p = shift(tx, ty, r.uniform(-14, 14), r.uniform(-7, 7))
                    sc.decor(art('rock', ('rocaG1', 'rocaG2')[int(r.integers(0, 2))]), *p)
                elif r.random() < 0.5:
                    sc.decor(art('meadow', ('piedra', 'guijarros', 'pajiza')[int(r.integers(0, 3))]), *shift(tx, ty, r.uniform(-12, 12), r.uniform(-6, 6)))
                continue
            for i, (sx, sy) in enumerate(((-11, -2), (10, 4))):
                p = shift(tx, ty, sx + r.integers(-8, 9), sy + r.integers(-4, 5))
                sc.decor(code('rock', int(r.integers(0, 4))) if style == 'hoy' else art('rock', ('roca1', 'roca2')[int(r.integers(0, 2))]), *p)
        elif style == 'grande':
            if inner and (tx + 2 * ty) % 5 in (0, 2):
                sc.decor(art('rock', ('picoG1', 'picoG2')[(tx + 2 * ty) % 5 // 2]), *shift(tx, ty, r.uniform(-6, 6), r.uniform(-3, 3)))
            elif not inner and r.random() < 0.6:
                sc.decor(art('rock', ('pico1', 'pico2')[int(r.integers(0, 2))]), *shift(tx, ty, r.uniform(-6, 6), r.uniform(-3, 3)))
        else:
            p = shift(tx, ty, r.integers(-8, 9), r.integers(-4, 5))
            sc.decor(code('peak', int(r.integers(0, 4))) if style == 'hoy' else art('rock', ('pico1', 'pico2')[int(r.integers(0, 2))]), *p)


# ── Las hojas ──

def join(parts, axis):
    return SG.join(parts, axis)


def heights():
    """El mismo bosquete, junto a una casa y dos unidades, con los árboles de hoy y los nuevos a tres alturas."""
    spots = [(-2.6, 2.4, 'roble', 0), (-1.5, 3.1, 'abeto', 2), (-2.9, 1.2, 'encina', 1), (-0.4, 2.9, 'haya', 0), (-1.7, 1.7, 'roble', 1),
             (-3.6, 2.0, 'pinonero', 3), (-2.2, 0.4, 'cipres', 3), (-0.9, 1.9, 'encina', 1), (-3.3, 3.2, 'haya', 0), (-2.4, 3.7, 'pinonero', 2),
             (2.9, -3.5, 'roble', 0)]
    m = land(lambda x, y: 'forest' if -4 <= x <= -1 and 1 <= y <= 3 else None)
    cells = []
    for title, h in (('Hoy: 1,1 tiles, árboles del piloto', None), ('A · 1,1 tiles', A), ('B · 1,7 tiles', B), ('C · 2,3 tiles', C)):
        sc = Scene(980, 640, 510, 420, m)
        for x, y, name, v in spots:
            sc.decor(old_tree(v) if h is None else tree(name, h), x, y)
        sc.put(building('house'), 1.2, -0.9)
        sc.unit(unit('villager'), -1.5, -0.7)
        sc.unit(unit('warrior'), -0.6, -2.0)
        sc.render()
        sc.label(title)
        cells.append(sc.rgb)
    SM.save('arbol-altura', join([join(cells[:2], 1), join(cells[2:], 1)], 0))


def _line(sc, items, x, y, step, names=True, size=20):
    """Una fila de modelos con su rótulo; `x`, `y`, en píxeles de la hoja."""
    for i, (sprite, text) in enumerate(items):
        px = x + i * step
        a, b = (px - sc.cx) / 64, -(y - sc.cy) / 32
        sc.decor(sprite, (a + b) / 2, (b - a) / 2)
        if names:
            sc.notes.append((text, px - len(text) * size // 4 - 14, y + 34, size))


def _sheet(w, h):
    sc = Scene(w, h, w // 2, h // 2, land(lambda x, y: None))
    sc.notes = []
    return sc


def _finish(sc, zoom=1):
    """Pinta la hoja, la amplía y le pone sus rótulos al tamaño final."""
    rgb = sc.render()
    if zoom > 1:
        rgb = rgb.repeat(zoom, 0).repeat(zoom, 1)
    for text, x, y, size in sc.notes:
        write(rgb, text, max(4, int(x)), int(y), size)
    return rgb


def variants():
    new = [(tree(n), D.TREES[n][3]) for n in D.TREES] + [(art('stump', 0), 'Tocón, frondoso'), (art('stump', 1), 'Tocón, pino')]
    a = _sheet(2400, 300)
    _line(a, [(unit('villager'), 'Aldeano')] + new, 90, 225, 178)
    _line(a, [(old_tree(v), f'Hoy {v + 1}') for v in range(4)], 1750, 225, 160)
    a.notes.append(('El juego propuesto (altura B, 1,7 tiles) y los cuatro de hoy, a tamaño real', 18, 10, 24))
    out = [_finish(a)]
    for some in (new[:4], new[4:]):
        b = _sheet(1200, 280)
        _line(b, some, 150, 220, 290, names=False)
        for i, (_, text) in enumerate(some):
            b.notes.append((text, (150 + i * 290) * 2 - len(text) * 7 - 14, 495, 28))
        if some is new[:4]:
            b.notes.append(('Ampliados ×2', 18, 10, 24))
        out.append(_finish(b, 2))
    SM.save('arbol-variantes', join(out, 0))


def _wood(x, y):
    return 'forest' if abs(x) <= 4 and abs(y) <= 4 and not (x <= -4 and y <= -3) and not (x >= 4 and y <= -3) and not (x <= -4 and y >= 4) else None


def density():
    m = land(_wood)
    out = []
    for title, n, h in (('1 · dos por tile, bajos (1,1): como hoy, con los árboles nuevos', 2, A), ('2 · uno por tile, altos (1,7), en masa', 1, B),
                        ('3 · dos por tile, altos (1,7): cerrado', 2, B)):
        sc = Scene(1360, 860, 680, 470, m)
        forest(sc, m, n, h)
        for kind, x, y in (('villager', -5.4, 1.0), ('warrior', 1.2, -5.6), ('warrior', 5.4, -1.0)):
            sc.unit(unit(kind), x, y)
        trees = [t for t in sc.things if t[2] == 'decor']
        sc.render()
        print(f'BOSQUE {title}: {len(trees)} árboles en {sum(k == "forest" for k in m.values())} tiles')
        sc.label(title)
        out.append(sc.rgb)
    SM.save('bosque-densidad', join(out, 0))


def pieces():
    """Cada adorno del prado, a tamaño real junto al aldeano y ampliado."""
    items = [(art('meadow', n), D.MEADOW[n][2]) for n in D.MEADOW]
    a = _sheet(2000, 210)
    _line(a, [(unit('villager'), 'Aldeano')] + items, 80, 130, 165)
    a.notes.append(('Los adornos del prado, a tamaño real y ampliados ×3', 18, 8, 22))
    out = [_finish(a)]
    for some in (items[:6], items[6:]):
        b = _sheet(668, 110)
        _line(b, some, 60, 78, 110, names=False)
        out.append(_finish(b, 3)[:, :2000])
    SM.save('prado-piezas', join(out, 0))


def meadows():
    m = land(lambda x, y: None)
    out = []
    for title, groups, loose, size in (('1 · nada, como hoy', 0, 0, None), ('2 · escasos: corros con claros', 6, 7, (4, 7)), ('3 · densos', 20, 60, (5, 9))):
        sc = Scene(1400, 760, 640, 400, m)
        if groups:
            meadow(sc, -6, 6, -4.5, 4.5, groups, loose, size=size)
        sc.unit(unit('villager'), -1.6, 0.6)
        sc.unit(unit('warrior'), 2.0, -2.4)
        sc.render()
        print(f'PRADO {title}: {len(sc.things) - 2} adornos en 108 tiles')
        sc.label(title)
        out.append(sc.rgb)
    SM.save('prado-adornos', join(out, 0))


def _heights(x, y):
    if (x - 3) ** 2 + (y + 2) ** 2 * 1.1 < 9.5:
        return 'mountain'
    if (x + 2.5) ** 2 + (y - 2.5) ** 2 < 9.5:
        return 'hill'
    return None


def hills():
    m = land(_heights)
    out = []
    for title, style in (('Hoy: por código', 'hoy'), ('1 · con imagen, al tamaño de hoy: dos rocas y un pico por tile', 'chica'),
                         ('2 · con imagen, menos y mayores, con piedra suelta entre medias', 'grande')):
        sc = Scene(1400, 780, 700, 430, m)
        rocks(sc, m, style)
        for kind, x, y in (('villager', -4.0, -1.0), ('warrior', -0.6, -1.4), ('villager', -2.4, 2.3)):
            sc.unit(unit(kind), x, y)
        sc.render('hoy' if style == 'hoy' else 'orden')
        sc.label(title)
        out.append(sc.rgb)
    SM.save('colina-montana', join(out, 0))


def shadows():
    m = land(lambda x, y: 'forest' if -7 <= x <= -4 and 0 <= y <= 5 and x + y < 0 else None)
    out = []
    for title, alpha in (('34 %, como hoy', 0.34), ('45 %', 0.45), ('55 %', 0.55)):
        sc = Scene(1500, 860, 830, 480, m, earth=7)
        city(sc)
        forest(sc, m, 1, B)
        for kind, x, y in (('villager', -1.8, -5.2), ('warrior', 1.0, -5.0), ('warrior', -5.0, -2.2), ('villager', 5.6, -3.0)):
            sc.unit(unit(kind), x, y)
        sc.render(alpha=alpha)
        sc.label(title)
        out.append(sc.rgb)
    SM.save('sombra', join(out, 0))


def hidden():
    m = land(lambda x, y: 'forest' if abs(x) <= 2 and abs(y) <= 2 else None)
    out = []
    for title, mode in (('1 · la unidad, siempre delante (hoy)', 'hoy'), ('2 · ordenada con los árboles: queda tapada', 'orden'), ('3 · tapada, con su silueta a la vista', 'silueta')):
        sc = Scene(900, 700, 450, 400, m)
        forest(sc, m, 1, B)
        # El guerrero ajeno, detrás del bosque; un aldeano propio, dentro; otro guerrero propio, delante.
        sc.unit(unit('warrior'), 2.7, 2.2, RED)
        sc.unit(unit('villager'), 0.35, 0.3, BLUE)
        sc.unit(unit('warrior', 's.idle.0'), -1.2, 1.1, RED)
        sc.unit(unit('warrior'), -2.6, -2.4, BLUE)
        sc.render(mode)
        sc.label(title, size=24)
        out.append(sc.rgb)
    SM.save('tapado', join(out, 1))
    SM.save('tapado-x2', join([p[130:560, 190:720].repeat(2, 0).repeat(2, 1) for p in out], 1))


def _country(x, y):
    if (x + 7) ** 2 + (y - 2.5) ** 2 * 0.8 < 11 or (x + 6.4) ** 2 + (y + 1.2) ** 2 < 4.5:
        return 'forest'
    if (x - 7.5) ** 2 + (y + 5) ** 2 < 6.5:
        return 'mountain'
    if (x - 4.5) ** 2 + (y + 7.5) ** 2 < 6.5:
        return 'hill'
    if 8 <= x <= 12 and 1 <= y <= 5:
        return 'forest'
    return None


def compared():
    m = land(_country)
    urban = lambda x, y: max(abs(x), abs(y)) < 4.6  # noqa: E731
    out = []
    for title, new in (('Hoy', False), ('Propuesta: árboles de 1,7 en masa, adornos escasos, rocas y peñascos con imagen, sombra al 45 %, todo ordenado', True)):
        sc = Scene(2080, 1180, 920, 560, m, earth=7)
        city(sc)
        forest(sc, m, 1 if new else 2, B, old=not new, skip=urban)
        rocks(sc, m, 'grande' if new else 'hoy')
        if new:
            meadow(sc, -10, 12, -12, 10, 20, 24, free=lambda x, y: not urban(x, y) and m.get((round(x), round(y))) == 'grass')
        for kind, x, y in (('villager', -2.4, -5.6), ('warrior', 0.4, -5.2), ('warrior', -5.2, -4.2), ('villager', -5.6, 1.6), ('warrior', 2.6, -7.0), ('villager', 6.0, 0.6)):
            sc.unit(unit(kind), x, y)
        sc.render('silueta' if new else 'hoy', 0.45 if new else TODAY_ALPHA)
        sc.label(title)
        out.append(sc.rgb)
    SM.save('comparada', join(out, 0))


def weights():
    """Lo que pesaría el atlas, con la paleta de 256 colores, para las alturas B y C y por partes."""
    os.makedirs(S.TMP, exist_ok=True)
    path = os.path.join(S.TMP, 'e52-peso.png')
    print(f'PESO hoy: decor.png, {os.path.getsize(os.path.join(SM.ART, "decor.png"))} bytes')

    def frames(kind, names, h=B):
        out = []
        for n in names:
            v = raw(kind, n, h)
            out.append(pack.Frame(f'img.decor.{kind}.{n}', v['origin'], v['color'], None, v['shadow']))
        return out
    stumps, field = frames('stump', (0, 1)), frames('meadow', D.MEADOW)
    big, small = frames('rock', [n for n in D.ROCKS if 'G' in n]), frames('rock', [n for n in D.ROCKS if 'G' not in n])
    for tag, h in (('B', B), ('C', C)):
        trees = frames('tree', D.TREES, h)
        four = [f for f in trees if f.name.split('.')[-1] in ('roble', 'encina', 'pinonero', 'abeto')]
        for text, some in (('4 árboles y 2 tocones', four + stumps), ('6 árboles y 2 tocones', trees + stumps), ('+ 11 adornos del prado', trees + stumps + field),
                           ('+ 4 rocas y picos chicos', trees + stumps + field + small), ('+ 4 rocas y peñascos grandes', trees + stumps + field + small + big)):
            atlas, meta = pack.pack(some, 'peso.png')
            pack.write_png_indexed(path, *pack.quantize(atlas))
            print(f'PESO {tag} {text}: {meta["width"]}x{meta["height"]}, {os.path.getsize(path)} bytes con paleta')
            os.remove(path)


SHEETS = {'arbol-altura': heights, 'arbol-variantes': variants, 'bosque-densidad': density, 'prado-piezas': pieces, 'prado-adornos': meadows,
          'colina-montana': hills, 'sombra': shadows, 'tapado': hidden, 'comparada': compared, 'pesos': weights}


def main():
    global FRESH
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    FRESH = '--rehacer' in args
    os.makedirs(OUT, exist_ok=True)
    wrong = [a for a in args if a not in SHEETS and a != '--rehacer']
    if wrong:
        raise SystemExit(f'Hojas desconocidas: {wrong}; las hay: {list(SHEETS)}')
    for name in [a for a in args if a in SHEETS] or list(SHEETS):
        SHEETS[name]()
        print('HECHA', name)


main()
