"""Las muestras de E50: el castillo y el taller con imágenes, dos variantes de cada uno.

    blender -b -P tools/art/sample_buildings.py -- [castillo] [taller] [ciudad] [muralla] [publicado] [--cache]
    blender -b -P tools/art/sample_buildings.py -- --solo castle:0:ok workshop:1:ok   # hoja de prueba

Sin nombres, todas las hojas. `--cache` reutiliza los recortes ya hechos (tools/art/out/tmp/e50);
sin él se rehacen los que use la hoja. Se componen como lo hace el cliente (`samples.Sheet`) y van a
tools/art/out/samples-e50/: `<hoja>.png` (densidad 2), `.half.png` (densidad 1) y `.x2.png`.
Los atlas de apps/web/public/art sólo se leen.
"""
import argparse
import os
import pickle
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

import pack  # noqa: E402
import samples  # noqa: E402
from models import castle, workshop  # noqa: E402

OUT = os.path.join(HERE, 'out', 'samples-e50')
CACHE = os.path.join(HERE, 'out', 'tmp', 'e50')
MODELS = {'castle': castle, 'workshop': workshop}
RECOMMENDED = {'castle': 0, 'workshop': 0}
TITLES = {('castle', 0): 'Castillo A · torre del homenaje y recinto', ('castle', 1): 'Castillo B · fuerte de cuatro torres',
          ('workshop', 0): 'Taller A · nave con fragua y cobertizo', ('workshop', 1): 'Taller B · patio de artesanos y horno'}
STATE = {'site': 'replanteo (site)', 'site3': 'casi terminado (site3)', 'site2': 'a medio hacer (site2)', 'ok': 'entero (ok)', 'worn': 'con daño (worn)', 'ruin': 'en ruinas (ruin)'}
BLUE, RED = pack.TEAM['blue'], pack.TEAM['red']

_done = {}
use_cache = False


def sprite(kind, variant, state='ok'):
    """Los recortes (sombra, color, máscara) de un edificio, de la caché o recién hechos."""
    key = f'{kind}-{variant}-{state}'
    if key in _done:
        return _done[key]
    path = os.path.join(CACHE, key + '.npz')
    if not (use_cache and os.path.exists(path)):
        color, mask, shadow, o = MODELS[kind].sprite(variant, state)
        for a in (color, shadow):
            e = a[..., 3]
            if e[0].any() or e[-1].any() or e[:, 0].any() or e[:, -1].any():
                print('AVISO: recorte cortado', key)
        data = {}
        for name, a in (('shadow', shadow), ('color', color), ('mask', mask)):
            if a is not None and a[..., 3].any():
                x0, y0, x1, y1 = pack.bbox(a[..., 3])
                data[name], data[name + '_at'] = pack.clean(a[y0:y1, x0:x1]), np.array([x0 - o[0], y0 - o[1]])
        np.savez_compressed(path, **data)
    with np.load(path) as z:
        out = [(int(z[n + '_at'][0]), int(z[n + '_at'][1]), z[n].astype(np.float32) / 255) if n in z else None for n in ('shadow', 'color', 'mask')]
    dx, dy, a = out[1]
    print(f'MUESTRA {key}: {a.shape[1]}x{a.shape[0]} px; sube {-dy} px sobre el ancla; punto más alto en x = {dx + int(np.nonzero(a[0, :, 3])[0].mean())}')
    _done[key] = tuple(out)
    return _done[key]


_texts = {}


def label(rgb, text, x, y, size=22):
    if (text, size) not in _texts:
        path = os.path.join(CACHE, f'texto-{size}-' + ''.join(c if c.isalnum() else '_' for c in text) + '.npy')
        if not os.path.exists(path):
            np.save(path, samples.text_image(text, size))
        _texts[(text, size)] = np.load(path)
    a = _texts[(text, size)]
    h, w = a.shape
    y1, x1 = min(rgb.shape[0], y + h + 12), min(rgb.shape[1], x + w + 20)
    rgb[y:y1, x:x1] *= 0.32
    r = rgb[y + 6:y + 6 + h, x + 10:x + 10 + w]
    k = a[:r.shape[0], :r.shape[1], None]
    r[:] = r * (1 - k) + k


def save(name, rgb, big=2):
    samples.OUT = OUT
    samples.save(name, rgb)
    if big:
        img = np.clip(np.rint(rgb * 255), 0, 255).astype(np.uint8).repeat(big, 0).repeat(big, 1)
        pack.write_png(os.path.join(OUT, f'{name}.x{big}.png'), np.dstack([img, np.full(img.shape[:2], 255, np.uint8)]))
    print('HOJA', os.path.join(OUT, name + '.png'))


def cell(kind, variant, state, team, text, w=460, h=470):
    sh = samples.Sheet(w, h, 190, h - 95)
    sh.grid(False)
    sh.outline(-1, 1, -1, 1, alpha=0.8)
    sh.put(sprite(kind, variant, state), 0, 0)
    sh.put(samples.pilot('warrior', 'img.unit.WARRIOR.s.idle.0'), -1.45, 0.75)
    rgb = sh.finish(team)
    label(rgb, text, 8, 8, 17)
    return rgb


def building_sheet(kind, name):
    """Arriba, las dos variantes enteras en los dos colores; debajo, los estados de la elegida y los de la otra."""
    rec, letter = RECOMMENDED[kind], 'AB'
    rows = [[cell(kind, v, 'ok', t, TITLES[(kind, v)] + (' (azul)' if t == BLUE else ' (rojo)')) for v in (0, 1) for t in (BLUE, RED)]]
    for v in (rec, 1 - rec):
        states = MODELS[kind].STATES[v]
        for i in range(0, len(states), 4):
            if len(states) > 1:
                rows.append([cell(kind, v, s, BLUE, f'{letter[v]} · {STATE[s]}') for s in states[i:i + 4]])
    blank = np.full_like(rows[0][0], 0.18)
    save(name, np.concatenate([np.concatenate(r + [blank] * (4 - len(r)), axis=1) for r in rows], axis=0))


def spot(dx, dy):
    """El centro del hueco del ancla (dx, dy) y la profundidad de su esquina delantera, en los ejes
    de la hoja. En el mundo, +x va abajo a la derecha y +y abajo a la izquierda."""
    c = [2.5 if d > 0 else -2.5 if d < 0 else 0.0 for d in (dx, dy)]
    half = [1.5 if d == 0 else 1.0 for d in (dx, dy)]
    return -c[1], -c[0], -(half[0] + half[1])


def city_panel(title, slots, units, w=1180, h=900):
    sh = samples.Sheet(w, h, w // 2, h // 2 + 90)
    sh.grid(True)
    sh.outline(-3.5, 3.5, -3.5, 3.5, alpha=0.35)
    for anchor, sp in [((0, 0), samples.pilot('city', 'img.building.city.ok'))] + slots:
        x, y, d = spot(*anchor)
        sh.put(sp, x, y, d)
    for (atlas, name, flip), x, y in units:
        sh.put(samples.pilot(atlas, name, flip), x, y)
    rgb = sh.finish()
    label(rgb, title, 14, 12, 22)
    return rgb


def city(variant=None):
    variant = RECOMMENDED['castle'] if variant is None else variant
    house, market = samples.pilot('house', 'img.building.house.ok'), samples.pilot('market', 'img.building.market.ok')
    fort, shop = sprite('castle', variant), sprite('workshop', RECOMMENDED['workshop'])
    base = [((-2, 2), house), ((2, -2), market), ((0, 2), shop), ((2, 0), house)]
    v, g = 'img.unit.VILLAGER.', 'img.unit.WARRIOR.'
    units = [(('villager', v + 'sw.walk.2', False), -4.1, -1.2), (('warrior', g + 's.idle.0', False), -4.2, -3.1), (('warrior', g + 's.idle.0', False), -2.9, -4.2),
             (('villager', v + 'sw.walk.6', True), 0.2, -4.1)]
    a = city_panel('El castillo en el hueco de delante', base + [((2, 2), fort)], units)
    b = city_panel('El castillo en el hueco del fondo', base + [((-2, -2), fort)], units)
    label(a, f'Castillo {"AB"[variant]} y taller A', 14, 54, 18)
    save('ciudad-e50' if variant == RECOMMENDED['castle'] else 'ciudad-e50-alternativa', np.concatenate([a, np.full((a.shape[0], 10, 3), 0.12, np.float32), b], axis=1), 0)


def walled():
    """La ciudad entera dentro de la muralla del juego, para ver si el castillo se separa de ella."""
    from models import wall
    path = os.path.join(CACHE, 'muralla.pkl')
    if not (use_cache and os.path.exists(path)):
        cuts = {h: tuple(samples._cut(a, o) for a in (shadow, color, mask)) for h, (color, mask, shadow, o) in wall.sprites('C', 'ok').items()}
        with open(path, 'wb') as fh:
            pickle.dump(cuts, fh)
    with open(path, 'rb') as fh:
        ring = pickle.load(fh)
    p = {k: samples.pilot(k, f'img.building.{k}.ok') for k in ('house', 'market', 'city')}
    fort, shop = sprite('castle', RECOMMENDED['castle']), sprite('workshop', RECOMMENDED['workshop'])
    panels = []
    for title, slots in (('El castillo, en el lado derecho del frente', {(2, 0): fort, (2, -2): shop, (2, 2): p['house'], (0, 2): p['house'], (-2, 2): p['market'], (0, -2): p['house']}),
                         ('El castillo, en el lado derecho del fondo', {(0, -2): fort, (0, 2): shop, (2, 2): p['house'], (2, 0): p['house'], (-2, 2): p['market'], (2, -2): p['house']})):
        sh = samples.Sheet(1140, 860, 570, 470)
        sh.grid(True)
        sh.put(ring['back'], 0, 0, 100)
        sh.put(ring['front'], 0, 0, -100)
        sh.put(p['city'], 0, 0, -3)
        for anchor, sp in slots.items():
            x, y, d = spot(*anchor)
            sh.put(sp, x, y, d)
        sh.put(samples.pilot('warrior', 'img.unit.WARRIOR.s.idle.0'), -1.5, -4.4, -200)
        sh.put(samples.pilot('villager', 'img.unit.VILLAGER.s.idle.0'), -4.4, 1.2, -200)
        rgb = sh.finish()
        label(rgb, title, 14, 12, 22)
        panels.append(rgb)
    save('ciudad-e50-muralla', np.concatenate([panels[0], np.full((860, 10, 3), 0.12, np.float32), panels[1]], axis=1), 0)


def published(kind='castle', name='img.building.castle.ok'):
    """El recorte del atlas publicado, ya con paleta, junto al render sin ella: a ×3."""
    full = sprite(kind, RECOMMENDED[kind])[1][2]
    atlas = samples.pilot(kind, name)[1][2]
    cells = []
    for text, a in (('Render, color completo', full), ('Atlas publicado, con paleta', atlas)):
        big = a.repeat(3, 0).repeat(3, 1)
        c = np.empty((big.shape[0] + 90, big.shape[1] + 60, 3), np.float32)
        c[:] = pack._rgb(pack.GRASS)
        pack._over(c, 30, 60, big[..., :3], big[..., 3])
        label(c, text, 12, 10, 26)
        cells.append(c)
    save('paleta-' + kind, np.concatenate(cells, axis=1), 0)


def palette():
    kind = 'castle'
    sp = sprite(kind, RECOMMENDED[kind])
    color = np.rint(sp[1][2] * 255).astype(np.uint8)
    idx, pal = pack.quantize(color)
    size = {}
    for k, fn in (('completo', lambda p: pack.write_png(p, color)), ('paleta', lambda p: pack.write_png_indexed(p, idx, pal))):
        path = os.path.join(CACHE, f'peso-{k}.png')
        fn(path)
        size[k] = os.path.getsize(path) / 1024
    cells = []
    for text, a in ((f'Color completo · {size["completo"]:.0f} KB', color), (f'Paleta de 256 · {size["paleta"]:.0f} KB', pal[idx])):
        a = a.astype(np.float32) / 255
        big = a.repeat(3, 0).repeat(3, 1)
        c = np.empty((big.shape[0] + 90, big.shape[1] + 60, 3), np.float32)
        c[:] = pack._rgb(pack.GRASS)
        pack._over(c, 30, 60, big[..., :3], big[..., 3])
        label(c, text, 12, 10, 26)
        cells.append(c)
    d = np.abs(color[..., :3].astype(int) - pal[idx][..., :3].astype(int))[color[..., 3] > 200]
    print(f'PALETA {kind}: {size}; error medio por canal {d.mean():.2f}, p99 {np.percentile(d, 99):.0f}, máximo {d.max()}')
    save('paleta-edificios', np.concatenate(cells, axis=1), 0)


def weights():
    """El peso de cada edificio entero en `ok`: su recorte de color, y el atlas con máscara y sombra."""
    for kind in MODELS:
        for v in (0, 1):
            sp = sprite(kind, v)
            H = W = 1200
            passes = []
            for layer in (sp[1], sp[2], sp[0]):
                a = np.zeros((H, W, 4), np.uint8)
                dx, dy, img = layer
                a[700 + dy:700 + dy + img.shape[0], 400 + dx:400 + dx + img.shape[1]] = np.rint(img * 255).astype(np.uint8)
                passes.append(a)
            atlas, _ = pack.pack([pack.Frame('ok', (400, 700), *passes)], 'x.png')
            out = []
            for img in (np.rint(sp[1][2] * 255).astype(np.uint8), atlas):
                p = os.path.join(CACHE, 'peso.png')
                pack.write_png(p, img)
                out.append(os.path.getsize(p) / 1024)
                pack.write_png_indexed(p, *pack.quantize(img))
                out.append(os.path.getsize(p) / 1024)
            print(f'PESO {kind}-{"AB"[v]}: recorte {out[0]:.0f} KB, con paleta {out[1]:.0f}; con máscara y sombra {out[2]:.0f} KB, con paleta {out[3]:.0f}')


def main():
    global use_cache
    ap = argparse.ArgumentParser()
    ap.add_argument('hojas', nargs='*', help='castillo, taller, ciudad, ciudad-alternativa, muralla, publicado, paleta, pesos')
    ap.add_argument('--solo', nargs='*', help='tipo:variante:estado, a una hoja de prueba')
    ap.add_argument('--cache', action='store_true')
    a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    use_cache = a.cache
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(CACHE, exist_ok=True)
    if a.solo:
        cells = []
        for q in a.solo:
            kind, v, state = q.split(':')
            cells.append(cell(kind, int(v), state, BLUE, q))
        return save('prueba', np.concatenate(cells, axis=1), 2)
    sheets = {'castillo': lambda: building_sheet('castle', 'castillo'), 'taller': lambda: building_sheet('workshop', 'taller'), 'ciudad': city, 'ciudad-alternativa': lambda: city(1 - RECOMMENDED['castle']),
              'muralla': walled, 'publicado': published, 'paleta': palette, 'pesos': weights}
    for name in a.hojas or sheets:
        sheets[name]()


main()
