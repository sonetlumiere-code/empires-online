"""Las muestras de los edificios v2: maquetas de la ciudad a cinco tamaños y una hoja de detalle.

Se componen como lo hace el cliente: suelo, sombras juntas al 35 %, y encima cada imagen con su
máscara teñida, de atrás adelante. Los aldeanos salen de los atlas del juego y los árboles, de los
del piloto (`pilot/`), que sólo se leen. Todo va a tools/art/out/samples/.
"""
import json
import math
import os
import random

import bpy
import numpy as np

import pack
import scene as S
from models import town

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, 'out', 'samples')
ART = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'apps', 'web', 'public', 'art')
PILOT = os.path.join(HERE, 'pilot')  # los adornos de E47, con los que se decidieron las muestras hasta E52
BLUE = pack.TEAM['blue']
GRASSES = ['#70884a', '#6d8548', '#72894b', '#6b8347']  # PALETTE.grass, con menos contraste

OPTIONS = [
    ('A', 'A · hoy: cada hueco 1 tile (bloque 3×3)'),
    ('A2', 'A2 · hueco de 1 tile, dibujo ×1,5 (bloque 3×3)'),
    ('B', 'B · cada hueco 2×2 tiles (bloque 6×6)'),
    ('D', 'D · centro 3×3 y edificios de 2×2 (bloque 7×7)'),
    ('C', 'C · cada hueco 3×3 tiles (bloque 9×9)'),
]


def _load(path):
    img = bpy.data.images.load(path, check_existing=False)
    img.colorspace_settings.name = 'Non-Color'
    w, h = img.size
    a = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1].copy()
    bpy.data.images.remove(img)
    return a


def _cut(a, origin):
    """Recorta una pasada a su caja: (dx, dy, imagen) respecto al ancla."""
    if a is None:
        return None
    if a.dtype == np.uint8:
        a = a.astype(np.float32) / 255
    x0, y0, x1, y1 = pack.bbox(a[..., 3])
    return x0 - origin[0], y0 - origin[1], a[y0:y1, x0:x1]


_cache = {}


def building(kind, f, zoom=1.0, variant=0):
    key = (kind, f, zoom, variant)
    if key not in _cache:
        color, mask, shadow, o = town.sprite(kind, f, zoom, variant)
        _cache[key] = (_cut(shadow, o), _cut(color, o), _cut(mask, o))
        # Un borde tocado delataría un lienzo de render corto.
        for a in (color, shadow):
            e = a[..., 3]
            if e[0].any() or e[-1].any() or e[:, 0].any() or e[:, -1].any():
                print('AVISO: recorte cortado', key)
        dx, dy, a = _cache[key][1]
        print(f'MUESTRA {kind} huella {f} x{zoom} v{variant}: {a.shape[1]}x{a.shape[0]} px de imagen = {a.shape[1] / 2:.0f}x{a.shape[0] / 2:.0f} de escena')
    return _cache[key]


_atlases = {}


def pilot(atlas, name, mirror=False):
    """Un fotograma de los atlas publicados; los adornos (`decor`), de los del piloto."""
    if atlas not in _atlases:
        folder = PILOT if atlas == 'decor' else ART
        with open(os.path.join(folder, atlas + '.json')) as fh:
            _atlases[atlas] = (_load(os.path.join(folder, atlas + '.png')), json.load(fh)['frames'])
    a, frames = _atlases[atlas]
    e = frames[name]

    def cut(r, w, h, ax, ay, flip):
        c = a[r['y']:r['y'] + h, r['x']:r['x'] + w]
        return (ax - w, -ay, c[:, ::-1]) if flip else (-ax, -ay, c)
    s = e['shadowFlip'] if mirror and 'shadowFlip' in e else e['shadow']
    body = (e['w'], e['h'], e['ax'], e['ay'], mirror)
    return (cut(s, s['w'], s['h'], s['ax'], s['ay'], False), cut(e, *body), cut(e['mask'], *body) if 'mask' in e else None)


class Sheet:
    def __init__(self, w, h, cx, cy):
        self.w, self.h, self.cx, self.cy = w, h, cx, cy
        self.items = []
        self.rgb = self._grass()

    def at(self, x, y):
        """Un punto del suelo (en tiles) a píxeles: +X, arriba a la derecha; +Y, arriba a la izquierda."""
        return self.cx + (x - y) * 64, self.cy - (x + y) * 32

    def _grass(self):
        yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        a, b = (xx + 0.5 - self.cx) / 64, -(yy + 0.5 - self.cy) / 32
        tx, ty = np.floor((a + b) / 2 + 0.5).astype(int), np.floor((b - a) / 2 + 0.5).astype(int)
        pal = np.stack([pack._rgb(c) for c in GRASSES])
        rgb = pal[(tx * 7 + ty * 13 + (tx * ty) % 5) % 4]
        noise = np.random.default_rng(3).random((self.h // 2 + 1, self.w // 2 + 1)).repeat(2, 0).repeat(2, 1)[:self.h, :self.w]
        return rgb * (0.95 + 0.1 * noise[..., None]).astype(np.float32)

    def grid(self, odd):
        """La rejilla de tiles, fina. `odd`: el centro del bloque cae en el centro de un tile."""
        yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        a, b = (xx + 0.5 - self.cx) / 64, -(yy + 0.5 - self.cy) / 32
        for q in ((a + b) / 2, (b - a) / 2):
            q = q + (0.5 if odd else 0.0)
            near = np.abs(q - np.round(q)) < 0.011
            self.rgb[near] *= 0.8

    def outline(self, x0, x1, y0, y1, color=(0.98, 0.95, 0.8), alpha=0.55):
        """El contorno de un hueco."""
        yy, xx = np.mgrid[0:self.h, 0:self.w].astype(np.float32)
        a, b = (xx + 0.5 - self.cx) / 64, -(yy + 0.5 - self.cy) / 32
        x, y = (a + b) / 2, (b - a) / 2
        inside = (x > x0) & (x < x1) & (y > y0) & (y < y1)
        t = 0.018
        edge = inside & ~((x > x0 + t) & (x < x1 - t) & (y > y0 + t) & (y < y1 - t))
        self.rgb[edge] = self.rgb[edge] * (1 - alpha) + np.array(color) * alpha

    def put(self, sprite, x, y, depth=0.0):
        self.items.append((x + y + depth, len(self.items), sprite, x, y))

    def _blit(self, dst, px, py, layer, fn):
        dx, dy, a = layer
        x, y = int(round(px)) + dx, int(round(py)) + dy
        h, w = a.shape[:2]
        x0, y0, x1, y1 = max(0, x), max(0, y), min(self.w, x + w), min(self.h, y + h)
        if x0 < x1 and y0 < y1:
            fn(dst[y0:y1, x0:x1], a[y0 - y:y1 - y, x0 - x:x1 - x])

    def finish(self, team=BLUE):
        cover = np.zeros((self.h, self.w), dtype=np.float32)

        def darker(d, a):
            np.maximum(d, a[..., 3], out=d)

        def over(tint):
            def fn(d, a):
                k = a[..., 3:4]
                d[:] = d * (1 - k) + a[..., :3] * tint * k
            return fn
        for _, _, s, x, y in self.items:
            self._blit(cover, *self.at(x, y), s[0], darker)
        self.rgb *= (1 - pack.SHADOW_ALPHA * cover)[..., None]
        for _, _, s, x, y in sorted(self.items, key=lambda i: (-i[0], i[1])):
            self._blit(self.rgb, *self.at(x, y), s[1], over(np.ones(3, dtype=np.float32)))
            if s[2] is not None:
                self._blit(self.rgb, *self.at(x, y), s[2], over(pack._rgb(team)))
        return self.rgb

    def label(self, text, x=24, y=20, size=34):
        """Un rótulo sobre una banda oscura."""
        a = text_image(text, size)
        h, w = a.shape
        y1, x1 = min(self.h, y + h + 16), min(self.w, x + w + 28)
        self.rgb[y:y1, x:x1] *= 0.32
        r = self.rgb[y + 8:y + 8 + h, x + 14:x + 14 + w]
        k = a[:r.shape[0], :r.shape[1], None]
        r[:] = r * (1 - k) + k


def text_image(text, size):
    """El texto dibujado con la fuente que trae Blender: la cobertura, de 0 a 1."""
    S.reset()
    W, H = int(len(text) * size * 0.75) + 40, int(size * 1.6)
    scene = S.setup(W, H, W // 2, H // 2, samples=16)
    cam = scene.camera
    cam.data.shift_x = cam.data.shift_y = 0
    cam.rotation_euler = (0, 0, 0)
    cam.location = (W / 200, H / 200, 10)
    cam.data.ortho_scale = max(W, H) / 100
    cu = bpy.data.curves.new('t', 'FONT')
    cu.body = text
    cu.size = size / 100 * 1.15
    cu.offset = 0.002
    o = bpy.data.objects.new('t', cu)
    o.location = (0.1, H / 200 - size / 300, 0)
    scene.collection.objects.link(o)
    _, white = S._special_materials()
    cu.materials.append(white)
    a = S.render_color()[..., 3].astype(np.float32) / 255
    x0, y0, x1, y1 = pack.bbox(a > 0.05)
    return a[y0:y1, x0:x1]


def save(name, rgb):
    """Guarda a densidad 2 y a la mitad (zoom 1 en una pantalla normal)."""
    h, w = (rgb.shape[0] // 2) * 2, (rgb.shape[1] // 2) * 2
    rgb = rgb[:h, :w]
    half = rgb.reshape(h // 2, 2, w // 2, 2, 3).mean(axis=(1, 3))
    for suffix, a in (('', rgb), ('.half', half)):
        img = np.clip(np.rint(a * 255), 0, 255).astype(np.uint8)
        pack.write_png(os.path.join(OUT, name + suffix + '.png'), np.dstack([img, np.full(img.shape[:2], 255, np.uint8)]))


def slots(option):
    """Los huecos de cada opción: [(tipo, variante, huella, zoom, x0, x1, y0, y1)], el lado del bloque."""
    # De las ocho casillas de alrededor: el mercado, cinco casas y dos libres.
    plan = {(0, 0): ('center', 0), (-1, 0): ('market', 0), (1, 1): ('house', 0), (0, 1): ('house', 1), (-1, 1): ('house', 0),
            (1, -1): ('house', 1), (0, -1): ('house', 0), (1, 0): None, (-1, -1): None}
    out = []
    if option == 'D':
        span = {-1: (-3.5, -1.5), 0: (-1.5, 1.5), 1: (1.5, 3.5)}
        side = 7
    else:
        t = {'A': 1, 'A2': 1, 'B': 2, 'C': 3}[option]
        span = {q: ((q - 0.5) * t, (q + 0.5) * t) for q in (-1, 0, 1)}
        side = 3 * t
    for (i, j), what in plan.items():
        x, y = span[i], span[j]
        f = 3 if option == 'D' and (i, j) == (0, 0) else min(2, side // 3) if option == 'D' else side // 3
        out.append((what, f, 1.5 if option == 'A2' else 1.0, x, y))
    return out, side


def city(option, title, w=1440, h=1000):
    """La maqueta de una ciudad. El mismo encuadre para todas las opciones."""
    sh = Sheet(w, h, w // 2, h // 2 + 60)
    places, side = slots(option)
    sh.grid(side % 2 == 1)
    e = side / 2
    for what, f, zoom, (x0, x1), (y0, y1) in places:
        sh.outline(x0, x1, y0, y1, alpha=0.5 if what else 0.9)
        if what:
            sh.put(building(what[0], f, zoom, what[1]), (x0 + x1) / 2, (y0 + y1) / 2)
    # Los aldeanos: junto a la ciudad, en los huecos libres y por los caminos.
    v = 'img.unit.VILLAGER.'
    walk = [(-e - 0.6, 0.3, 'sw.walk.2', False), (-e - 0.7, -0.9, 'nw.carry.1', False), (0.2, -e - 0.6, 'sw.walk.6', True),
            (-e - 0.5, -e - 0.4, 's.idle.0', False), (-e - 0.1, -e - 0.9, 'w.idle.0', True), (e + 0.7, -e + 0.2, 'nw.walk.2', True),
            (-e + 0.5, -e + 0.35, 's.idle.0', False), (-e - 0.5, e + 0.6, 'w.walk.2', False)]
    for x, y, n, flip in walk:
        sh.put(pilot('villager', v + n, flip), x, y)
    # El bosque, por fuera del bloque.
    rnd = random.Random(5)
    for x in range(-14, 15):
        for y in range(-14, 15):
            r = max(abs(x), abs(y))
            far = math.hypot((x - y) * 64 / (w / 2), (x + y) * 32 / (h / 2))
            if r < e + 1.6 or far < 0.86 or rnd.random() > 0.75:
                continue
            for _ in range(2):
                sh.put(pilot('decor', f'img.decor.tree.{rnd.randrange(4)}'), x + rnd.uniform(-.35, .35), y + rnd.uniform(-.35, .35))
    for x, y, t in ((-e - 1.9, e - 1.0, 0), (e - 0.4, -e - 1.2, 2), (e + 1.0, e - 0.6, 1), (e - 0.2, e + 0.9, 3)):
        sh.put(pilot('decor', f'img.decor.tree.{t}'), x, y)
    rgb = sh.finish()
    sh.label(title)
    return rgb


def detail():
    """Los tres edificios a huella 2 y 3, teñidos, con el aldeano al lado."""
    rows = []
    for f in (2, 3):
        cw, h = 128 * f + 230, 170 * f + 190
        sh = Sheet(cw * 4, h, 64 * f + 90, h - 32 * f - 60)
        for i, (kind, var) in enumerate((('house', 0), ('house', 1), ('center', 0), ('market', 0))):
            # Desplazar `off` tiles en horizontal es sumar la mitad a x y restarla a y.
            off = i * cw / 64
            for sp, x, y in ((building(kind, f, 1.0, var), 0, 0), (pilot('villager', 'img.unit.VILLAGER.s.idle.0'), -f / 2 - 0.3, f / 2 - 0.5),
                             (pilot('villager', 'img.unit.VILLAGER.w.walk.2', True), f / 2 - 0.3, -f / 2 - 0.3)):
                sh.put(sp, x + off / 2, y - off / 2)
        rgb = sh.finish()
        sh.label(f'Huella {f}: casa (teja), casa (paja), centro urbano y mercado', size=26)
        rows.append(rgb)
    w = max(r.shape[1] for r in rows)
    full = np.full((sum(r.shape[0] for r in rows), w, 3), 0.18, dtype=np.float32)
    y = 0
    for r in rows:
        full[y:y + r.shape[0], :r.shape[1]] = r
        y += r.shape[0]
    return full


def contact(folder, atlas_id, atlas, meta, f, cols=3):
    """La hoja de contactos de un atlas, compuesta desde sus recortes: rejilla, huella, ancla y aldeano."""
    os.makedirs(folder, exist_ok=True)
    a = atlas.astype(np.float32) / 255
    names = list(meta['frames'])
    cut = {}
    for n in names:
        e = meta['frames'][n]

        def piece(r, w, h, ax, ay):
            return -ax, -ay, a[r['y']:r['y'] + h, r['x']:r['x'] + w]
        s = e['shadow']
        body = (e['w'], e['h'], e['ax'], e['ay'])
        cut[n] = (piece(s, s['w'], s['h'], s['ax'], s['ay']), piece(e, *body), piece(e['mask'], *body) if 'mask' in e else None)
    up = max(e['ay'] for e in meta['frames'].values()) + 50
    cw, ch = 128 * f + 260, up + 32 * f + 40
    cols = min(cols, len(names))
    for team, color in pack.TEAM.items():
        rows = []
        for r in range(0, len(names), cols):
            cells = []
            for n in names[r:r + cols]:
                sh = Sheet(cw, ch, 64 * f + 60, up)
                sh.grid(f % 2 == 1)
                sh.outline(-f / 2, f / 2, -f / 2, f / 2, alpha=0.8)
                sh.put(cut[n], 0, 0)
                sh.put(pilot('villager', 'img.unit.VILLAGER.s.idle.0'), -f / 2 - 0.3, f / 2 - 0.5)
                rgb = sh.finish(color)
                rgb[up - 1:up + 1, sh.cx - 1:sh.cx + 1] = (1, 0, 1)
                sh.label(n.split('.')[-1], 10, 8, 20)
                cells.append(rgb)
            rows.append(np.concatenate(cells, axis=1))
        full = np.concatenate(rows, axis=0)
        img = np.clip(np.rint(full * 255), 0, 255).astype(np.uint8)
        img = np.dstack([img, np.full(img.shape[:2], 255, np.uint8)])
        base = os.path.join(folder, f'{atlas_id}-{team}')
        pack.write_png(base + '.png', img)
        pack.write_png(base + '.x2.png', img.repeat(2, 0).repeat(2, 1))
        h, w = img.shape[0] // 2 * 2, img.shape[1] // 2 * 2
        half = full[:h, :w].reshape(h // 2, 2, w // 2, 2, 3).mean(axis=(1, 3))
        half = np.clip(np.rint(half * 255), 0, 255).astype(np.uint8)
        pack.write_png(base + '.half.png', np.dstack([half, np.full(half.shape[:2], 255, np.uint8)]))


def run(only=None):
    """`only`: nombres de opción, o `detail`; sin nada, todo."""
    os.makedirs(OUT, exist_ok=True)
    if not only or 'detail' in only:
        d = detail()
        save('detalle', d)
        big = np.clip(np.rint(d * 255), 0, 255).astype(np.uint8).repeat(2, 0).repeat(2, 1)
        pack.write_png(os.path.join(OUT, 'detalle.x2.png'), np.dstack([big, np.full(big.shape[:2], 255, np.uint8)]))
    strip = []
    for key, title in OPTIONS:
        if only and key not in only:
            continue
        strip.append(city(key, title))
        save(f'ciudad-{key}', strip[-1])
    if len(strip) == len(OPTIONS):
        gap = np.full((strip[0].shape[0], 12, 3), 0.12, dtype=np.float32)
        parts = [strip[0]]
        for s in strip[1:]:
            parts += [gap, s]
        save('ciudad-tira', np.concatenate(parts, axis=1))
