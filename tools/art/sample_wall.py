"""Las muestras de la muralla y de las enseñas (SPEC de «el resto de los edificios con imágenes»).

    blender -b -P tools/art/sample_wall.py -- [variantes] [estados] [ensenas] [pesos] [completa] [publicada] [--solo A] [--rapida ok] [--rehacer]

Sin nombres de hoja, todas. Escribe en tools/art/out/samples-e50/. `--solo`: una variante; `--rapida`: una
ciudad con la variante y el estado dados, en `prueba.png`; los recortes quedan en una caché (out/tmp), que se
tira sola al cambiar los modelos y a mano con `--rehacer`. Se compone como el cliente: sombras juntas al 35 %, la mitad de
detrás de la muralla, los edificios de atrás adelante, la mitad de delante y las unidades de fuera.
"""
import hashlib
import json
import math
import os
import pickle
import sys

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pack  # noqa: E402
import samples as SM  # noqa: E402
import scene as S  # noqa: E402
from models import castle, town, wall, workshop  # noqa: E402

OUT = os.path.join(HERE, 'out', 'samples-e50')
SM.OUT = OUT
BLUE, RED = pack.TEAM['blue'], pack.TEAM['red']
RECOMMENDED = 'C'
FRESH = False


# ── Recortes, con su caché ──

def _cached(key, files, fn):
    h = hashlib.sha1()
    for f in files:
        with open(os.path.join(HERE, f), 'rb') as fh:
            h.update(fh.read())
    path = os.path.join(S.TMP, f'e50-{key}-{h.hexdigest()[:10]}.pkl')
    if os.path.exists(path) and not FRESH:
        with open(path, 'rb') as fh:
            return pickle.load(fh)
    value = fn()
    os.makedirs(S.TMP, exist_ok=True)
    with open(path, 'wb') as fh:
        pickle.dump(value, fh)
    return value


def _cuts(color, mask, shadow, origin):
    for name, a in (('color', color), ('sombra', shadow)):
        e = a[..., 3]
        if e[0].any() or e[-1].any() or e[:, 0].any() or e[:, -1].any():
            print('AVISO: recorte cortado en', name)
    return SM._cut(shadow, origin), SM._cut(color, origin), SM._cut(mask, origin)


def ring(variant, state='ok'):
    """Las dos mitades: {'back'|'front': (sombra, color, máscara)}, cada capa recortada a su caja."""
    def make():
        return {h: _cuts(*v) for h, v in wall.sprites(variant, state).items()}
    out = _cached(f'wall-{variant}-{state}', ('models/wall.py', 'models/kit.py'), make)
    for h, v in out.items():
        print(f'MURALLA {variant} {state} {h}: {v[1][2].shape[1]}x{v[1][2].shape[0]} px')
    return out


def bare(kind):
    """El centro o el mercado con su mástil desnudo, y la punta del mástil respecto al ancla (píxeles de imagen)."""
    def make():
        k, f, _ = town.ATLASES[kind]
        color, mask, shadow, o = town.sprite(k, f, flags=False)
        cut = _cuts(color, mask, shadow, o)
        # Lo más alto del recorte es el pomo del mástil.
        dx, dy, a = cut[1]
        xs = np.nonzero(a[0, :, 3])[0]
        return cut, (dx + float(xs.mean()) + 0.5, float(dy))
    return _cached(f'bare-{kind}', ('models/town.py', 'models/kit.py'), make)


# ── La ciudad ──

# Los edificios de la maqueta: (atlas, x, y), el centro de su hueco.
TOWN = [('house', 2.5, 0.0), ('house', -2.5, 2.5), ('city', 0.0, 0.0), ('market', 0.0, -2.5), ('house', -2.5, -2.5)]
# Las unidades: dos delante, una tras el lado del fondo y otra a la izquierda, todas en el anillo.
UNITS = [('villager', 'VILLAGER.sw.walk.2', -4.3, 1.9, True), ('warrior', 'WARRIOR.s.idle.0', -4.35, -2.0, False),
         ('villager', 'VILLAGER.s.idle.0', 1.4, -4.4, False), ('warrior', 'WARRIOR.s.idle.0', 4.2, 1.6, False)]


def _put_town(sh, walls, city=True, units=True, ox=0.0, oy=0.0):
    """El orden del cliente: todo lo de la ciudad va a la profundidad de su centro, a pasitos."""
    def at(sprite, x, y, order):
        sh.put(sprite, x + ox, y + oy, -(x + y) - order * 1e-3)
    if walls:
        at(walls['back'], 0, 0, -100)
        at(walls['front'], 0, 0, 100)
    if city:
        for kind, x, y in TOWN:
            half = 1.5 if kind == 'city' else 1.0
            at(SM.pilot(kind, f'img.building.{kind}.ok'), x, y, -(x + y) + 2 * half)
    if units:
        for atlas, name, x, y, flip in UNITS:
            sh.put(SM.pilot(atlas, 'img.unit.' + name, flip), x + ox, y + oy)


def _sheet(w, h, cx, cy):
    sh = SM.Sheet(w, h, cx, cy)
    sh.grid(True)
    return sh


def _x2(name, rgb):
    big = np.clip(np.rint(rgb * 255), 0, 255).astype(np.uint8).repeat(2, 0).repeat(2, 1)
    pack.write_png(os.path.join(OUT, name + '.x2.png'), np.dstack([big, np.full(big.shape[:2], 255, np.uint8)]))


def _join(parts, axis, gap=8):
    out = []
    for p in parts:
        shape = list(p.shape)
        shape[axis] = gap
        out += [p, np.full(shape, 0.12, dtype=np.float32)]
    return np.concatenate(out[:-1], axis=axis)


CITY_W, CITY_H, CITY_CX, CITY_CY = 1130, 860, 545, 510


def one_city(variant, state, team=BLUE, city=True, title=None, units=True):
    walls = ring(variant, state) if variant else None
    sh = _sheet(CITY_W, CITY_H, CITY_CX, CITY_CY)
    _put_town(sh, walls, city, units)
    rgb = sh.finish(team)
    if title:
        sh.label(title, 18, 14, 26)
    return rgb


def _hidden(variant):
    """Cuánto tapa la mitad de delante de cada edificio, y cuánto la de detrás de las unidades del fondo."""
    walls = ring(variant)

    def canvas(layer, x, y):
        a = np.zeros((1400, 1600), dtype=bool)
        dx, dy, img = layer
        px, py = int(round(800 + (x - y) * 64)) + dx, int(round(800 - (x + y) * 32)) + dy
        a[py:py + img.shape[0], px:px + img.shape[1]] = img[..., 3] > 0.5
        return a
    front, back = canvas(walls['front'][1], 0, 0), canvas(walls['back'][1], 0, 0)
    for kind, x, y in TOWN:
        b = canvas(SM.pilot(kind, f'img.building.{kind}.ok')[1], x, y)
        print(f'TAPA {variant}: {kind} en ({x}, {y}): {100 * (b & front).sum() / b.sum():.0f} %')
    for x, y in ((4.0, 1.6), (4.0, 0.9)):
        u = canvas(SM.pilot('warrior', 'img.unit.WARRIOR.s.idle.0')[1], x, y)
        print(f'TAPA {variant}: guerrero tras el fondo en ({x}, {y}): {100 * (u & back).sum() / u.sum():.0f} %')


def variants(only=None):
    names = {'A': 'A · baja: pretil de 0,55 tiles por los cuatro lados', 'B': 'B · media: 1,04 tiles, con adarve',
             'C': 'C · alta detrás (1,18) y baja delante (0,55)'}
    parts = []
    for v, title in names.items():
        if only and v != only:
            continue
        parts.append(one_city(v, 'ok', title=title))
        _hidden(v)
    rgb = _join(parts, 1)
    name = 'muralla-variantes' + (f'-{only}' if only else '')
    SM.save(name, rgb)
    _x2(name, rgb)


def states(variant):
    names = {'site': 'En obras, 1', 'site2': 'En obras, 2', 'site3': 'En obras, 3', 'ok': 'Entera', 'worn': 'Dañada', 'ruin': 'En ruinas (ya no protege)'}
    rows = []
    for some in (('site', 'site2'), ('site3', 'ok'), ('worn', 'ruin')):
        row = []
        for s in some:
            row += [one_city(variant, s, city=city, title=names[s] if not city else None, units=city) for city in (False, True)]
        rows.append(_join(row, 1))
    row = [one_city(variant, 'ok', RED, city, 'Entera, ajena' if not city else None, units=city) for city in (False, True)]
    SM.save('muralla-estados', _join(rows, 0))
    SM.save('muralla-ajena', _join(row, 1))


def weights(variant):
    """El tamaño y el peso de cada mitad en `ok` y en los seis estados (color, máscara y sombra), en color completo y con paleta."""
    ws = wall.frames(variant, wall.STATES)
    tmp = os.path.join(S.TMP, 'peso.png')

    def weigh(atlas):
        pack.write_png(tmp, atlas)
        full = os.path.getsize(tmp) / 1024
        pack.write_png_indexed(tmp, *pack.quantize(atlas))
        return full, os.path.getsize(tmp) / 1024
    for half, fr in ws.items():
        for tag, some in (('ok', [f for f in fr if f.name.endswith('.ok')]), ('los 6 estados', fr)):
            # Si no cabe en 2048 × 2048, se reparte en varios atlas, sin partir un estado.
            for part, atlas, meta in pack.pack_split(some, f'wall-{half}', lambda n: n):
                full, pal = weigh(atlas)
                e = next(iter(meta['frames'].values()))
                print(f'PESO {variant} {half} {tag} ({part}): dibujo {e["w"]}x{e["h"]}, atlas {meta["width"]}x{meta["height"]}, {full:.0f} KB en color, {pal:.0f} KB con paleta')


# ── Las enseñas ──

def _poly(rgb, pts, color, alpha=1.0):
    """Un polígono cualquiera sobre el lienzo, con 4 × 4 muestras por píxel."""
    pts = np.array(pts, dtype=np.float64)
    x0, y0 = np.floor(pts.min(0)).astype(int) - 1
    x1, y1 = np.ceil(pts.max(0)).astype(int) + 1
    s = 4
    yy, xx = np.mgrid[0:(y1 - y0) * s, 0:(x1 - x0) * s]
    px, py = x0 + (xx + 0.5) / s, y0 + (yy + 0.5) / s
    inside = np.zeros(px.shape, dtype=bool)
    for (ax, ay), (bx, by) in zip(pts, np.roll(pts, -1, axis=0)):
        if ay == by:
            continue
        hit = ((ay > py) != (by > py)) & (px < (bx - ax) * (py - ay) / (by - ay) + ax)
        inside ^= hit
    cov = inside.reshape(y1 - y0, s, x1 - x0, s).mean(axis=(1, 3))[..., None] * alpha
    r = rgb[y0:y1, x0:x1]
    r[:] = r * (1 - cov) + pack._rgb(color) * cov


def _stroke(rgb, a, b, w, color, alpha=1.0):
    a, b = np.array(a, float), np.array(b, float)
    d = (b - a) / np.linalg.norm(b - a)
    n = np.array((-d[1], d[0])) * w / 2
    _poly(rgb, [a + n, b + n, b - n, a - n], color, alpha)


def pennant(rgb, x, foot, own, tint, scale=1.0, pole=True):
    """La enseña de `paintPennant` (scene.ts): 9 px de alto y 8 de vuelo, en píxeles de escena (dos de imagen).
    `foot`: el pie de su asta."""
    k = 2 * scale
    t = foot - 9 * k
    if pole:
        _stroke(rgb, (x, foot), (x, t), k, '#4d3826')
    pts = [(0, 0), (8, 0), (5.6, 2.4), (8, 4.8), (0, 4.8)] if own else [(0, 0), (8, 2.4), (0, 4.8)]
    pts = [(x + a * k, t + b * k) for a, b in pts]
    _poly(rgb, pts, tint)
    for a, b in zip(pts, pts[1:] + pts[:1]):
        _stroke(rgb, a, b, 0.6 * k, '#000000', 0.5)


def ensigns():
    rows = []
    titles = ['1 · hoy: la del modelo y la enseña', '2 · sólo la enseña, en el mástil', '3 · sólo la del modelo (color)']
    tips = {}
    for own in (True, False):
        team = BLUE if own else RED
        cells = []
        for opt in (1, 2, 3):
            sh = _sheet(840, 660, 250, 520)
            at = [('city', 0.0, 0.0), ('market', 2.9, -2.9)]
            for kind, x, y in at:
                if opt == 2:
                    sprite, tip = bare(kind)
                    tips[kind] = tip
                else:
                    sprite = SM.pilot(kind, f'img.building.{kind}.ok')
                sh.put(sprite, x, y)
            sh.put(SM.pilot('warrior', 'img.unit.WARRIOR.s.idle.0'), 0.4, -2.6)
            rgb = sh.finish(team)
            for kind, x, y in at:
                px, py = sh.at(x, y)
                if opt == 1:
                    top = SM.pilot(kind, f'img.building.{kind}.ok')[1][1]
                    pennant(rgb, px, py + top + 2, own, team)
                elif opt == 2:
                    # La enseña crece hasta el paño que quita: 1,7 veces la de hoy, colgada bajo el pomo.
                    tx, ty = tips[kind]
                    pennant(rgb, px + tx, py + ty + 5 + 9 * 2 * 1.7, own, team, 1.7, pole=False)
            sh.label(titles[opt - 1] + (' · propio' if own else ' · ajeno'), 14, 12, 22)
            cells.append(rgb)
        rows.append(_join(cells, 1))
    for kind, tip in tips.items():
        print(f'MASTIL {kind}: la punta, a ({tip[0]:.1f}, {tip[1]:.1f}) px de imagen del ancla')
    rgb = _join(rows, 0)
    SM.save('ensenas', rgb)
    _x2('ensenas', rgb)


# ── La ciudad completa ──

def model(module, variant):
    """El castillo o el taller entero: (sombra, color, máscara)."""
    name = module.__name__.split('.')[-1]
    return _cached(f'{name}-{variant}-ok', (f'models/{name}.py', 'models/kit_extra.py', 'models/town.py', 'models/kit.py'),
                   lambda: _cuts(*module.sprite(variant, 'ok')))


def full_city(keep, team=BLUE, title=None):
    """Los ocho huecos menos uno, con la muralla C: el castillo `keep` (0 = A, 1 = B), en el lado derecho del frente,
    detrás del cubo de en medio, y el taller en la esquina de la derecha, junto a su torre."""
    walls = ring('C')
    sh = _sheet(CITY_W, CITY_H, CITY_CX, CITY_CY)

    def at(sprite, x, y, order):
        sh.put(sprite, x, y, -(x + y) - order * 1e-3)
    at(walls['back'], 0, 0, -100)
    at(walls['front'], 0, 0, 100)
    house = SM.pilot('house', 'img.building.house.ok')
    placed = [(house, 2.5, 0.0), (house, 0.0, 2.5), (house, -2.5, -2.5), (SM.pilot('market', 'img.building.market.ok'), -2.5, 2.5),
              (SM.pilot('city', 'img.building.city.ok'), 0.0, 0.0), (model(workshop, 0), 2.5, -2.5), (model(castle, keep), 0.0, -2.5)]
    for sprite, x, y in placed:
        at(sprite, x, y, -(x + y) + (3 if (x, y) == (0, 0) else 2))
    for atlas, name, x, y, flip in (('villager', 'VILLAGER.sw.walk.2', -4.3, 1.9, True), ('warrior', 'WARRIOR.s.idle.0', -4.35, -2.0, False),
                                    ('villager', 'VILLAGER.s.idle.0', 2.2, -4.4, False), ('warrior', 'WARRIOR.s.idle.0', -1.5, -4.4, False)):
        sh.put(SM.pilot(atlas, 'img.unit.' + name, flip), x, y)
    rgb = sh.finish(team)
    if title:
        sh.label(title, 18, 14, 26)
    return rgb


def complete(best=0):
    rgb = _join([full_city(0, title='Castillo A'), full_city(1, title='Castillo B')], 1)
    SM.save('ciudad-completa', rgb)
    _x2('ciudad-completa', rgb)
    SM.save('ciudad-completa-ajena', full_city(best, RED, f'Castillo {"AB"[best]} · ajena'))


# ── Lo publicado ──

def _published():
    """{fotograma: (atlas, entrada)} de los atlas de edificios del juego, ya con paleta."""
    out = {}
    for name in sorted(os.listdir(SM.ART)):
        if name.endswith('.json') and name != 'index.json':
            with open(os.path.join(SM.ART, name)) as fh:
                out.update({n: (name[:-5], e) for n, e in json.load(fh)['frames'].items() if n.startswith('img.building.')})
    return out


def published():
    """La ciudad en sus seis estados, compuesta desde los PNG publicados y con la enseña en su punto; y un trozo a x3."""
    index = _published()
    rows, zooms = [], []
    states_ = wall.STATES
    for own in (True, False):
        team, row = (BLUE if own else RED), []
        for state in states_:
            sh = _sheet(CITY_W, CITY_H, CITY_CX, CITY_CY)
            flags = []

            def at(name, x, y, order):
                atlas, e = index[name]
                sh.put(SM.pilot(atlas, name), x, y, -(x + y) - order * 1e-3)
                if 'fx' in e:
                    px, py = sh.at(x, y)
                    flags.append((px + e['fx'] - e['ax'], py + e['fy'] - e['ay']))
            at(f'img.building.wallBack.{state}', 0, 0, -100)
            at(f'img.building.wallFront.{state}', 0, 0, 100)
            for kind, x, y in TOWN:
                at(f'img.building.{kind}.{"ok" if kind == "city" else state}', x, y, -(x + y) + (3 if kind == 'city' else 2))
            rgb = sh.finish(team)
            for x, y in flags:
                pennant(rgb, x, y + 5 + 9 * 2 * 1.7, own, team, 1.7, pole=False)
            sh.label(state, 18, 14, 26)
            row.append(rgb)
            if own and state in ('ok', 'ruin'):
                zooms.append(np.concatenate([rgb[470:790, 180:560], rgb[470:790, 720:1100]], axis=1).repeat(3, 0).repeat(3, 1))
        rows += [_join(row[:3], 1), _join(row[3:], 1)]
    SM.save('publicada', _join(rows[:2], 0))
    SM.save('publicada-ajena', _join(rows[2:], 0))
    for name, z in zip(('entera', 'ruina'), zooms):
        SM.save(f'publicada-x3-{name}', z)


def main():
    global FRESH
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []

    def opt(name):
        return args[args.index(name) + 1] if name in args else None
    FRESH = '--rehacer' in args
    only, quick = opt('--solo'), opt('--rapida')
    os.makedirs(OUT, exist_ok=True)
    if quick:
        SM.save('prueba', one_city(only or RECOMMENDED, quick, city='--sola' not in args))
        return
    which = [a for a in args if a in ('variantes', 'estados', 'ensenas', 'pesos', 'completa', 'publicada')] or ['variantes', 'estados', 'ensenas', 'pesos', 'completa']
    if 'variantes' in which:
        variants(only)
    if 'estados' in which:
        states(only or RECOMMENDED)
    if 'ensenas' in which:
        ensigns()
    if 'completa' in which:
        complete()
    if 'publicada' in which:
        published()
    if 'pesos' in which:
        weights(only or RECOMMENDED)


main()
