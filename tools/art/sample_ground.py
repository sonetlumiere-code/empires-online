"""Las muestras del suelo (SPEC-GROUND, en Draft): texturas, transiciones, orilla y tierra de la ciudad.

    blender -b -P tools/art/sample_ground.py -- [comparada] [textura] [transicion] [orilla] [ciudad] [campo] [respaldo] [pesos]

Sin nombres de hoja, todas. Escribe en tools/art/out/samples-e51/. Todo sale de numpy: ruido periódico (sin
costuras), sombreado con la luz de la escena (desde la izquierda) y mezcla por cobertura de vecinos con el borde
deformado por ruido. No abre ninguna imagen de fuera: sólo lee los atlas publicados del juego para poner encima la
ciudad, los árboles y las unidades. Es una maqueta para decidir la spec, no el generador de los atlas.
"""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pack  # noqa: E402
import samples as SM  # noqa: E402

OUT = os.path.join(HERE, 'out', 'samples-e51')
SM.OUT = OUT
BLUE = pack.TEAM['blue']

# Los tonos de hoy (apps/web/src/render/art/draw.ts, PALETTE): cuatro por terreno, uno por tile.
TODAY = {
    'grass': ['#70884a', '#6b8246', '#748b4d', '#678044'],
    'forest': ['#475c31', '#43572e', '#4b6134', '#40532c'],
    'hill': ['#857c61', '#7d745a', '#8a8166', '#796f56'],
    'water': ['#38667f', '#356179', '#3b6a83', '#325c73'],
    'road': ['#a08e69', '#98865f', '#a79570', '#918058'],
}
LAND = ['grass', 'forest', 'hill', 'road']
# Quién invade a quién en el borde: un sesgo sobre la cobertura (la hierba se come el borde del camino).
BIAS = {'grass': 0.0, 'forest': 0.03, 'hill': 0.02, 'road': -0.07}
TEX = 1024  # lado de una textura, a densidad 2: 8 tiles de ancho y 16 de alto en pantalla


# ── Ruido ──

def periodic(shape, lo, hi, seed, squash=2.0):
    """Ruido periódico entre dos longitudes de onda (en píxeles), aplastado en vertical como el suelo visto en
    isométrico. Media 0 y desviación 1."""
    h, w = shape
    rng = np.random.default_rng(seed)
    f = np.fft.fft2(rng.standard_normal((h, w)))
    ky, kx = np.meshgrid(np.fft.fftfreq(h), np.fft.fftfreq(w), indexing='ij')
    k = np.sqrt(kx ** 2 + (ky / squash) ** 2) + 1e-9
    band = np.exp(-(k * lo) ** 2) * (1 - np.exp(-(k * hi) ** 2)) / k
    a = np.real(np.fft.ifft2(f * band))
    return ((a - a.mean()) / (a.std() + 1e-9)).astype(np.float32)


def _hash(ix, iy, seed):
    n = (ix.astype(np.int64) * 374761393 + iy.astype(np.int64) * 668265263 + seed * 2147483647) & 0xFFFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0xFFFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF).astype(np.float32) / 65535.0


def value(x, y, scale, seed):
    """Ruido de valor en coordenadas del mundo (tiles), de 0 a 1: el mismo sitio da siempre lo mismo."""
    x, y = x / scale, y / scale
    ix, iy = np.floor(x), np.floor(y)
    fx, fy = x - ix, y - iy
    fx, fy = fx * fx * (3 - 2 * fx), fy * fy * (3 - 2 * fy)
    a, b = _hash(ix, iy, seed), _hash(ix + 1, iy, seed)
    c, d = _hash(ix, iy + 1, seed), _hash(ix + 1, iy + 1, seed)
    return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy


def fbm(x, y, scale, seed, octaves=3):
    out, amp, total = 0.0, 1.0, 0.0
    for o in range(octaves):
        out = out + amp * value(x, y, scale / 2 ** o, seed + o * 17)
        total += amp
        amp *= 0.5
    return out / total


# ── Las texturas: un rectángulo en pantalla que casa consigo mismo ──

def _strokes(tex, n, length, colors, alpha, seed, lean=0.35):
    """Briznas: trazos cortos hacia arriba, que dan la vuelta en los bordes."""
    h, w = tex.shape[:2]
    rng = np.random.default_rng(seed)
    x, y = rng.integers(0, w, n), rng.integers(0, h, n)
    ln = rng.integers(length[0], length[1] + 1, n)
    dx = rng.uniform(-lean, lean, n)
    col = np.stack([pack._rgb(c) for c in colors])[rng.integers(0, len(colors), n)]
    for i in range(length[1]):
        on = ln > i
        yy, xx = (y[on] - i) % h, np.rint(x[on] + dx[on] * i).astype(int) % w
        k = alpha * (1 - i / (length[1] + 1))
        tex[yy, xx] = tex[yy, xx] * (1 - k) + col[on] * k


def _dots(tex, n, radius, colors, alpha, seed):
    """Piedras y motas: óvalos aplastados, con el lado de la luz más claro."""
    h, w = tex.shape[:2]
    rng = np.random.default_rng(seed)
    col = np.stack([pack._rgb(c) for c in colors])
    for _ in range(n):
        cx, cy, r = rng.integers(0, w), rng.integers(0, h), rng.uniform(*radius)
        c = col[rng.integers(0, len(col))]
        ry = max(1.0, r * 0.55)
        ys, xs = np.mgrid[-int(ry) - 1:int(ry) + 2, -int(r) - 1:int(r) + 2]
        d = (xs / r) ** 2 + (ys / ry) ** 2
        k = np.clip(1.2 - d, 0, 1)[..., None] * alpha
        lit = (1.0 - 0.22 * (xs / r) - 0.18 * (ys / ry))[..., None]
        yy, xx = (cy + ys) % h, (cx + xs) % w
        tex[yy, xx] = tex[yy, xx] * (1 - k) + c * lit * k


def texture(kind, style, seed=1):
    """La textura de un terreno. `style`: 'A' fina y apagada, 'B' más marcada."""
    s = {'A': 1.0, 'B': 1.9}[style]
    shape = (TEX, TEX)
    big, mid, fine = periodic(shape, 140, 520, seed), periodic(shape, 22, 90, seed + 1), periodic(shape, 2.2, 9, seed + 2)
    relief = mid * 0.6 + fine * 0.5
    shade = (np.roll(relief, -1, 1) - np.roll(relief, 1, 1)) * 0.5 + (np.roll(relief, -1, 0) - np.roll(relief, 1, 0)) * 0.25

    def mix(c0, c1, t):
        t = np.clip(t, 0, 1)[..., None]
        return pack._rgb(c0) * (1 - t) + pack._rgb(c1) * t
    if kind == 'grass':
        tex = mix('#6d8648', '#7d8a4c', 0.5 + big * 0.22 * s)
        tex = tex * (1 + 0.030 * s * mid + 0.022 * s * fine + 0.07 * s * shade)[..., None]
        _strokes(tex, int(5200 * s), (3, 7), ['#8a9c5a', '#56703a', '#93a160', '#4f6835'], 0.30 + 0.12 * s, seed + 5)
    elif kind == 'dry':
        tex = mix('#8b8a52', '#9a9159', 0.5 + big * 0.22 * s)
        tex = tex * (1 + 0.030 * s * mid + 0.022 * s * fine + 0.07 * s * shade)[..., None]
        _strokes(tex, int(4200 * s), (3, 7), ['#a7a268', '#74733f', '#b1a86c'], 0.30 + 0.12 * s, seed + 5)
    elif kind == 'forest':
        tex = mix('#46592f', '#544f30', 0.45 + big * 0.25 * s)
        tex = tex * (1 + 0.04 * s * mid + 0.03 * s * fine + 0.09 * s * shade)[..., None]
        _dots(tex, int(900 * s), (1.5, 4.0), ['#6a5a34', '#5d4a2b', '#39492a', '#73663c'], 0.55, seed + 6)
        _strokes(tex, int(1800 * s), (2, 5), ['#5f7a3c', '#3a4f28'], 0.35, seed + 5)
    elif kind in ('road', 'earth'):
        c0, c1 = ('#a39068', '#927f5a') if kind == 'road' else ('#93805c', '#85714f')
        tex = mix(c0, c1, 0.5 + big * 0.25 * s)
        tex = tex * (1 + 0.035 * s * mid + 0.03 * s * fine + 0.10 * s * shade)[..., None]
        _dots(tex, int(700 * s), (1.2, 3.6), ['#b8a985', '#7c6b4c', '#c4b692', '#6d5e43'], 0.6, seed + 6)
    elif kind == 'hill':
        tex = mix('#877e62', '#7a7458', 0.5 + big * 0.25 * s)
        tex = tex * (1 + 0.04 * s * mid + 0.03 * s * fine + 0.11 * s * shade)[..., None]
        _dots(tex, int(1100 * s), (1.5, 5.0), ['#9c967f', '#6a6450', '#aaa48c'], 0.6, seed + 6)
        _strokes(tex, int(1500 * s), (3, 6), ['#8f9558', '#6e7646'], 0.3, seed + 5)
    elif kind == 'sand':
        tex = mix('#b9a87e', '#ab9a72', 0.5 + big * 0.2 * s)
        tex = tex * (1 + 0.02 * s * mid + 0.025 * s * fine + 0.05 * s * shade)[..., None]
    elif kind == 'water':
        wave = periodic(shape, 6, 60, seed + 3, squash=7.0)
        tex = mix('#3d6f85', '#356379', 0.5 + big * 0.25 * s)
        tex = tex * (1 + 0.030 * s * wave + 0.012 * s * fine)[..., None]
    else:
        raise ValueError(kind)
    return np.clip(tex, 0, 1).astype(np.float32)


_tex = {}


def tex(kind, style):
    if (kind, style) not in _tex:
        _tex[(kind, style)] = texture(kind, style, seed=11 + 7 * sorted(['grass', 'dry', 'forest', 'road', 'earth', 'hill', 'sand', 'water']).index(kind))
    return _tex[(kind, style)]


# ── El mapa de la maqueta ──

R = 24  # el mapa va de -R a R tiles


def world_map(city=True):
    """{(tx, ty): terreno} de la maqueta: un prado con un río, un bosque, una loma y un camino."""
    m = {}
    for ty in range(-R, R + 1):
        for tx in range(-R, R + 1):
            k = 'grass'
            if (tx + 9) ** 2 + (ty - 4) ** 2 * 1.4 < 17 or (tx + 6) ** 2 + (ty - 8) ** 2 < 6:
                k = 'forest'
            if (tx + 3) ** 2 * 0.8 + (ty + 10) ** 2 < 7:
                k = 'hill'
            if ty == -6 and tx < 7:
                k = 'road'
            edge = 8 + int(round(1.6 * np.sin(ty * 0.55) + 0.8 * np.sin(ty * 1.3 + 1)))
            if edge <= tx <= edge + 4:
                k = 'water'
            if (tx - 4) ** 2 + (ty - 9) ** 2 < 5:
                k = 'water'
            m[(tx, ty)] = k
    return m


def _blur(a, sigma):
    r = max(1, int(sigma * 3))
    k = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * sigma ** 2)).astype(np.float32)
    k /= k.sum()
    a = np.apply_along_axis(lambda v: np.convolve(v, k, mode='same'), 0, a)
    return np.apply_along_axis(lambda v: np.convolve(v, k, mode='same'), 1, a)


SUB = 8  # muestras por tile de la cobertura


def coverage(m, kind, sigma):
    """La cobertura suavizada de un terreno: 1 dentro, 0 fuera, 0,5 en el borde del tile."""
    g = np.zeros((2 * R + 1, 2 * R + 1), dtype=np.float32)
    for (tx, ty), k in m.items():
        if k == kind:
            g[ty + R, tx + R] = 1
    return _blur(g.repeat(SUB, 0).repeat(SUB, 1), sigma * SUB)


def sample(g, x, y):
    """Lee una cobertura en coordenadas del mundo, con interpolación bilineal."""
    u, v = (x + 0.5 + R) * SUB - 0.5, (y + 0.5 + R) * SUB - 0.5
    u, v = np.clip(u, 0, g.shape[1] - 1.001), np.clip(v, 0, g.shape[0] - 1.001)
    iu, iv = u.astype(int), v.astype(int)
    fu, fv = u - iu, v - iv
    return (g[iv, iu] * (1 - fu) + g[iv, iu + 1] * fu) * (1 - fv) + (g[iv + 1, iu] * (1 - fu) + g[iv + 1, iu + 1] * fu) * fv


def smooth(a, b, t):
    t = np.clip((t - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


# ── El suelo ──

class Ground:
    def __init__(self, w, h, cx, cy):
        self.w, self.h, self.cx, self.cy = w, h, cx, cy
        yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
        a, b = (xx + 0.5 - cx) / 64, -(yy + 0.5 - cy) / 32
        self.x, self.y = (a + b) / 2, (b - a) / 2
        self.px, self.py = xx.astype(int), yy.astype(int)

    def today(self, m, flat=False):
        """Como hoy: un tono por tile, de cuatro, y un grano fino; sin mirar al vecino. `flat`: el respaldo que se
        propone, con un solo tono por terreno y la variación en manchas de varios tiles."""
        tx, ty = np.floor(self.x + 0.5).astype(int), np.floor(self.y + 0.5).astype(int)
        rgb = np.zeros((self.h, self.w, 3), dtype=np.float32)
        v = (_hash(tx, ty, 5) * 4).astype(int) % 4
        if flat:
            v[:] = 0
        kinds = np.vectorize(lambda i, j: LAND.index(m[(i, j)]) if m.get((i, j), 'grass') in LAND else 4)(np.clip(tx, -R, R), np.clip(ty, -R, R))
        for i, kind in enumerate(LAND + ['water']):
            pal = np.stack([pack._rgb(c) for c in TODAY[kind]])
            on = kinds == i
            rgb[on] = pal[v[on]]
        grain = np.random.default_rng(3).random((self.h, self.w)).astype(np.float32)
        if flat:
            # La mancha se decide por tile (el dibujo por código no pinta por píxel), pero cambia despacio.
            rgb = rgb * (1 + 0.10 * (fbm(tx.astype(np.float32), ty.astype(np.float32), 7.0, 3) - 0.5))[..., None]
        return rgb * (0.96 + 0.08 * grain[..., None])

    def _t(self, kind, style):
        return tex(kind, style)[self.py % TEX, self.px % TEX]

    def paint(self, m, style='A', width='media', shore='arena', macro=True, earth=None):
        """El suelo propuesto. `width`: 'dura', 'estrecha', 'media' o 'ancha'. `shore`: 'nada', 'mojada' o 'arena'.
        `earth`: el lado del bloque de la ciudad que lleva tierra pisada, o None."""
        sigma, amp = {'dura': (0.02, 0.0), 'estrecha': (0.13, 0.16), 'media': (0.22, 0.30), 'ancha': (0.40, 0.50)}[width]
        x, y = self.x, self.y
        warp = fbm(x, y, 0.9, 40) - 0.5
        best, rgb, lum = None, None, None
        cols = {}
        for kind in LAND:
            c = self._t(kind, style)
            if kind == 'grass' and macro:
                # Manchas de pasto seco, de varios tiles: rompen la repetición de la textura.
                t = smooth(0.50, 0.72, fbm(x, y, 9.0, 7))[..., None] * 0.75
                c = c * (1 - t) + self._t('dry', style) * t
            cols[kind] = c
        scores = {}
        for kind in LAND:
            g = sample(coverage(m, kind, sigma), x, y)
            own = fbm(x, y, 0.45, 50 + LAND.index(kind)) - 0.5
            height = cols[kind].mean(axis=2) - cols[kind].mean()
            scores[kind] = g + BIAS[kind] + amp * (0.6 * warp + 0.4 * own) + (0.0 if width == 'dura' else 0.5 * height)
        top = np.max(np.stack([scores[k] for k in LAND]), axis=0)
        tau = 0.012 if width == 'dura' else 0.035
        wsum = 0.0
        rgb = np.zeros((self.h, self.w, 3), dtype=np.float32)
        for kind in LAND:
            wk = np.exp((scores[kind] - top) / tau)
            rgb += cols[kind] * wk[..., None]
            wsum = wsum + wk
        rgb /= wsum[..., None]
        if earth:
            half = earth / 2 + 0.35
            d = np.maximum(np.abs(x), np.abs(y)) - half
            t = smooth(0.30, -0.30, d + 0.55 * warp + 0.25 * (fbm(x, y, 0.3, 61) - 0.5))[..., None] * 0.92
            rgb = rgb * (1 - t) + self._t('earth', style) * t
        if macro:
            tone = fbm(x, y, 14.0, 3) - 0.5
            rgb = rgb * (1 + 0.16 * tone)[..., None]
        # El agua y su orilla.
        wsig = 0.02 if width == 'dura' else max(sigma, 0.16)
        cw = sample(coverage(m, 'water', wsig), x, y) + (0 if width == 'dura' else 0.22 * warp)
        deep = sample(coverage(m, 'water', 1.1), x, y)
        water = self._t('water', style)
        dark = pack._rgb('#2b5269')
        k = smooth(0.45, 0.95, deep)[..., None]
        water = water * (1 - k) + (water * 0.55 + dark * 0.45) * k
        if shore == 'arena':
            t = smooth(0.16, 0.40, cw)[..., None]
            rgb = rgb * (1 - t) + self._t('sand', style) * t
            wet = smooth(0.36, 0.50, cw)[..., None] * 0.30
            rgb = rgb * (1 - wet)
        elif shore == 'mojada':
            wet = smooth(0.26, 0.50, cw)[..., None]
            rgb = rgb * (1 - 0.34 * wet) + pack._rgb('#5c5338') * 0.10 * wet
        edge = 0.012 if width == 'dura' else 0.03
        k = smooth(0.5 - edge, 0.5 + edge, cw)[..., None]
        if shore != 'nada':
            # El agua de la orilla, clara y transparente, y una línea de espuma rota.
            shallow = (1 - smooth(0.5, 0.74, cw))[..., None]
            water = water * (1 - 0.45 * shallow) + (rgb * 0.5 + pack._rgb('#6f9a96') * 0.5) * 0.45 * shallow
            foam = np.exp(-((cw - 0.535) / 0.022) ** 2) * smooth(0.35, 0.6, fbm(x, y, 0.25, 77))
            water = water * (1 - 0.6 * foam[..., None]) + 0.6 * foam[..., None]
        return np.clip(rgb * (1 - k) + water * k, 0, 1)


# ── Lo que va encima: la ciudad publicada, los árboles y las unidades ──

TOWN = [('house', 2.5, 0.0), ('house', 0.0, 2.5), ('house', -2.5, -2.5), ('market', -2.5, 2.5), ('city', 0.0, 0.0),
        ('workshop', 2.5, -2.5), ('castle', 0.0, -2.5)]
WALLS = {'wallBack': 'wall-2', 'wallFront': 'wall-4'}
UNITS = [('villager', 'VILLAGER.s.idle.0', 2.2, -4.6), ('warrior', 'WARRIOR.s.idle.0', -1.5, -4.5), ('villager', 'VILLAGER.s.idle.0', -5.2, -6.0),
         ('warrior', 'WARRIOR.s.idle.0', 5.6, 2.0)]


def dress(sh, m, city=True, wall=True):
    def at(sprite, x, y, order):
        sh.put(sprite, x, y, -(x + y) - order * 1e-3)
    if city:
        if wall:
            at(SM.pilot(WALLS['wallBack'], 'img.building.wallBack.ok'), 0, 0, -100)
            at(SM.pilot(WALLS['wallFront'], 'img.building.wallFront.ok'), 0, 0, 100)
        for kind, x, y in TOWN:
            at(SM.pilot(kind, f'img.building.{kind}.ok'), x, y, -(x + y) + (3 if kind == 'city' else 2))
        for atlas, name, x, y in UNITS:
            sh.put(SM.pilot(atlas, 'img.unit.' + name), x, y)
    rng = np.random.default_rng(9)
    for (tx, ty), k in sorted(m.items()):
        if k == 'forest':
            for _ in range(2):
                sh.put(SM.pilot('decor', f'img.decor.tree.{rng.integers(0, 4)}'), tx + rng.uniform(-0.4, 0.4), ty + rng.uniform(-0.4, 0.4))


def scene(w, h, cx, cy, title, mode, city=True, wall=True, **kw):
    m = world_map()
    if city:
        for ty in range(-3, 4):
            for tx in range(-3, 4):
                m[(tx, ty)] = 'grass'
    g = Ground(w, h, cx, cy)
    sh = SM.Sheet(w, h, cx, cy)
    sh.rgb = g.today(m, flat=mode == 'respaldo') if mode in ('hoy', 'respaldo') else g.paint(m, **kw)
    dress(sh, m, city, wall)
    rgb = sh.finish(BLUE)
    sh.label(title, 18, 14, 26)
    return rgb


def join(parts, axis, gap=8):
    out = []
    for i, p in enumerate(parts):
        if i:
            shape = (p.shape[0], gap, 3) if axis == 1 else (gap, p.shape[1], 3)
            out.append(np.full(shape, 0.12, dtype=np.float32))
        out.append(p)
    return np.concatenate(out, axis=axis)


BIG = (1900, 1150, 900, 600)   # la escena con la ciudad
FIELD = (1500, 860, 1040, 470)  # el prado con el bosque, el camino y el río (centrado hacia la izquierda del río)


def compared():
    a = scene(*BIG, 'Hoy', 'hoy')
    b = scene(*BIG, 'Propuesta: textura A, transición media, orilla de arena, tierra pisada', 'nuevo', earth=7)
    SM.save('suelo-comparada', join([a, b], 0))


def fallback():
    a = scene(*BIG, 'Hoy: cuatro tonos por terreno, uno por tile', 'hoy')
    b = scene(*BIG, 'El respaldo por código que se propone: un tono por terreno y manchas de varios tiles', 'respaldo')
    SM.save('suelo-respaldo', join([a, b], 0))


def textures():
    f = (1500, 860, 560, 330)
    a = scene(*f, 'A · fina y apagada', 'nuevo', city=False, style='A')
    b = scene(*f, 'B · más marcada', 'nuevo', city=False, style='B')
    SM.save('suelo-textura', join([a, b], 0))


def transitions():
    f = (1300, 760, 1180, 560)
    parts = [scene(*f, t, 'nuevo', city=False, width=wd) for t, wd in
             (('1 · borde duro (por tile)', 'dura'), ('2 · estrecha', 'estrecha'), ('3 · media', 'media'), ('4 · ancha', 'ancha'))]
    SM.save('suelo-transicion', join([join(parts[:2], 1), join(parts[2:], 1)], 0))


def shores():
    f = (1300, 760, 60, 560)
    parts = [scene(*f, t, 'nuevo', city=False, shore=s) for t, s in
             (('1 · sin orilla: sólo la mezcla', 'nada'), ('2 · orilla mojada y espuma', 'mojada'), ('3 · playa de arena y espuma', 'arena'))]
    SM.save('suelo-orilla', join(parts, 0))


def cities():
    f = (1500, 1000, 750, 560)
    parts = [scene(*f, t, 'nuevo', wall=wl, earth=e) for t, wl, e in
             (('1 · la ciudad sobre la hierba', True, None), ('2 · tierra pisada bajo el bloque', True, 7),
              ('3 · sin muralla, sobre la hierba', False, None), ('4 · sin muralla, con tierra pisada', False, 7))]
    SM.save('suelo-ciudad', join([join(parts[:2], 1), join(parts[2:], 1)], 0))


def fields():
    """Un prado grande sin nada: para ver si la textura se repite, con y sin las manchas grandes."""
    w, h = 2400, 1300
    out = []
    for title, macro in (('Sin manchas grandes: sólo la textura repetida', False), ('Con manchas grandes de tono y de pasto seco', True)):
        g = Ground(w, h, w // 2, h // 2)
        sh = SM.Sheet(w, h, w // 2, h // 2)
        sh.rgb = g.paint({(tx, ty): 'grass' for tx in range(-R, R + 1) for ty in range(-R, R + 1)}, macro=macro, shore='nada')
        sh.label(title, 18, 14, 26)
        out.append(sh.rgb)
    SM.save('suelo-campo', join(out, 0))


def weights():
    """Lo que pesaría cada textura con la paleta de 256 colores, a densidad 2 y a densidad 1."""
    tmp = os.path.join(HERE, 'out', 'tmp')
    os.makedirs(tmp, exist_ok=True)
    total = {2: 0, 1: 0}
    for kind in ('grass', 'dry', 'forest', 'road', 'earth', 'hill', 'sand', 'water'):
        t = tex(kind, 'A')
        for density in (2, 1):
            a = t if density == 2 else t.reshape(TEX // 2, 2, TEX // 2, 2, 3).mean(axis=(1, 3))
            img = np.clip(np.rint(a * 255), 0, 255).astype(np.uint8)
            idx, pal = pack.quantize(np.dstack([img, np.full(img.shape[:2], 255, np.uint8)]))
            path = os.path.join(tmp, f'suelo-{kind}-{density}.png')
            pack.write_png_indexed(path, idx, pal)
            size = os.path.getsize(path)
            total[density] += size
            print(f'PESO {kind} densidad {density}: {a.shape[1]}x{a.shape[0]} px, {size / 1024:.0f} KiB')
            os.remove(path)
    print(f'PESO total de ocho texturas: {total[2] / 1048576:.2f} MiB a densidad 2, {total[1] / 1048576:.2f} MiB a densidad 1')
    # Con pérdida, escritas por Blender (el suelo no lleva transparencia): sólo para comparar; pediría un ADR.
    import bpy
    for fmt, ext, quality in (('JPEG', 'jpg', 85), ('WEBP', 'webp', 85)):
        for density in (2, 1):
            size = 0
            for kind in ('grass', 'dry', 'forest', 'road', 'earth', 'hill', 'sand', 'water'):
                t = tex(kind, 'A')
                a = t if density == 2 else t.reshape(TEX // 2, 2, TEX // 2, 2, 3).mean(axis=(1, 3))
                h, w = a.shape[:2]
                img = bpy.data.images.new('t', w, h, alpha=False)
                img.colorspace_settings.name = 'sRGB'
                lin = np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
                img.pixels.foreach_set(np.dstack([lin, np.ones((h, w, 1), np.float32)])[::-1].astype(np.float32).ravel())
                scene = bpy.context.scene
                scene.render.image_settings.file_format = fmt
                scene.render.image_settings.quality = quality
                scene.render.image_settings.color_mode = 'RGB'
                path = os.path.join(tmp, f'suelo-{kind}-{density}.{ext}')
                img.save_render(path, scene=scene)
                size += os.path.getsize(path)
                os.remove(path)
                bpy.data.images.remove(img)
            print(f'PESO {fmt} calidad {quality}, ocho texturas a densidad {density}: {size / 1048576:.2f} MiB')


def main():
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    names = {'comparada': compared, 'textura': textures, 'transicion': transitions, 'orilla': shores, 'ciudad': cities,
             'campo': fields, 'respaldo': fallback, 'pesos': weights}
    os.makedirs(OUT, exist_ok=True)
    for name in [a for a in args if a in names] or list(names):
        names[name]()
        print('HECHA', name)


main()
