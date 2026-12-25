"""Las muestras de las figuras a pie (E49): el aldeano en tres variantes, la infantería y la escala junto a los edificios.

    blender -b -P tools/art/sample_figures.py -- [--sheet aldeano|infanteria|escala|piezas]… [--prop B|C] [--unit WARRIOR]… [--cache]

Escribe en tools/art/out/samples-e49/, fuera de git. No toca los atlas: los del juego sólo se leen. `--cache` reutiliza
los fotogramas de la última tanda (tools/art/out/tmp/e49/); `--prop` y `--unit` recortan la hoja de infantería.
"""
import argparse
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np  # noqa: E402

import pack  # noqa: E402
import samples  # noqa: E402
import scene as S  # noqa: E402
from models import common as C  # noqa: E402
from models import figure  # noqa: E402

OUT = os.path.join(HERE, 'out', 'samples-e49')
CACHE = os.path.join(HERE, 'out', 'tmp', 'e49')
W, H, OX, OY = 360, 260, 160, 184
DIRS = ['s', 'sw', 'w', 'nw', 'n']
BLUE, RED = pack.TEAM['blue'], pack.TEAM['red']
NAMES = {'WARRIOR': 'Guerrero', 'LEGIONARY': 'Legionario', 'BERSERKER': 'Berserker'}

_sprites = {}
_times = []


def _render(root, direction):
    S.face(root, direction)
    t = time.time()
    color = S.render_color()
    mask = S.render_mask(color)
    shadow = S.render_shadow()
    _times.append(time.time() - t)
    for a in (color, shadow):
        e = a[..., 3]
        if e[0].any() or e[-1].any() or e[:, 0].any() or e[:, -1].any():
            print('AVISO: recorte cortado')
    o = (OX, OY)
    return samples._cut(shadow, o), samples._cut(color, o), samples._cut(mask, o)


def shoot(model, wanted, cache):
    """`wanted`: [(dirección, pose, momento)]. Un modelo es (unidad, proporción[, opciones]). Devuelve los recortes."""
    missing = [w for w in wanted if (model, w) not in _sprites]
    if cache:
        for w in list(missing):
            path = _path(model, w)
            if os.path.exists(path):
                z = np.load(path)
                _sprites[(model, w)] = tuple((int(z[f'o{i}'][0]), int(z[f'o{i}'][1]), z[f'a{i}']) for i in range(3))
                missing.remove(w)
    if missing:
        S.reset()
        S.setup(W, H, OX, OY)
        unit, prop, *opts = model
        opts = dict(opts)
        style, mounted = opts.pop('style', None), opts.pop('mounted', False)
        extra = opts.pop('extra', ())
        f = figure.make(unit, prop, **opts)
        for name in extra:
            getattr(f, name)()
        f.style = style or f.style
        root = f.root
        if mounted:
            root = _dummy(f)
        for d, pose, t in missing:
            if unit == 'VILLAGER' and not style:
                f.show('heldR', pose == 'work')
            f.pose(pose, t)
            sp = _render(root, d)
            _sprites[(model, (d, pose, t))] = sp
            np.savez(_path(model, (d, pose, t)), **{f'o{i}': np.array(p[:2]) for i, p in enumerate(sp)}, **{f'a{i}': p[2] for i, p in enumerate(sp)})
            x0, y0, a = sp[1]
            print(f'FIGURA {model} {d} {pose} {t}: {a.shape[1]}x{a.shape[0]} px de imagen, pies a {y0 + a.shape[0]} px del ancla, {_times[-1]:.2f} s')
    return [_sprites[(model, w)] for w in wanted]


def _path(model, w):
    return os.path.join(CACHE, '-'.join(str(q).replace(' ', '').replace("'", '') for q in (*model, *w)) + '.npz')


def _dummy(f):
    """Un barril con patas: basta para ver si la figura se sienta bien. El caballo de verdad es de mount.py."""
    root = C.empty('potro')
    m = S.material('potro', '#8d7355')
    C.ball('barrel', 0.14, (0, 0, 0.40), (0.95, 2.0, 0.95), m, root)
    for x in (-0.08, 0.08):
        for y in (-0.2, 0.2):
            C.segment('leg', (x, y, 0.4), (x, y, 0), 0.03, mat=m, parent=root)
    f.mount(root, (0, 0, 0.40 + 0.133 + 0.045), girth=0.133)
    return root


# ── Composición ──

def cell(sprite, team, w=150, h=156, ox=62, oy=120):
    sh = samples.Sheet(w, h, ox, oy)
    sh.outline(-0.5, 0.5, -0.5, 0.5, alpha=0.35)
    if sprite is not None:
        sh.put(sprite, 0, 0)
    return sh.finish(team)


def tag(rgb, text, x=5, y=5, size=13):
    a = samples.text_image(text, size)
    h, w = a.shape
    k = a[:rgb.shape[0] - y, :rgb.shape[1] - x, None]
    band = rgb[max(0, y - 3):y + h + 3, max(0, x - 4):x + w + 5]
    band *= 0.4
    r = rgb[y:y + h, x:x + w]
    r[:] = r * (1 - k) + k


def title(text, w, h=40, size=22):
    band = np.full((h, w, 3), 0.13, dtype=np.float32)
    a = samples.text_image(text, size)
    if a.shape[1] > w - 20:
        print('AVISO: rótulo largo', text)
        a = a[:, :w - 20]
    y = (h - a.shape[0]) // 2
    band[y:y + a.shape[0], 12:12 + a.shape[1]] += a[..., None] * 0.85
    return band


def grid(rows):
    return np.concatenate([np.concatenate(r, axis=1) for r in rows], axis=0)


def beside(parts, gap=10):
    h = max(p.shape[0] for p in parts)
    out = []
    for p in parts:
        if out:
            out.append(np.full((h, gap, 3), 0.13, dtype=np.float32))
        out.append(p)
    return np.concatenate(out, axis=1)


def save(name, rgb, big=3):
    os.makedirs(OUT, exist_ok=True)
    samples.OUT = OUT
    samples.save(name, rgb)
    if big:
        img = np.clip(np.rint(rgb * 255), 0, 255).astype(np.uint8).repeat(big, 0).repeat(big, 1)
        pack.write_png(os.path.join(OUT, f'{name}.x{big}.png'), np.dstack([img, np.full(img.shape[:2], 255, np.uint8)]))
    print('HOJA', name, rgb.shape[1], 'x', rgb.shape[0])


# ── Las hojas ──

WALK = 0.02  # el momento del paso con las piernas más abiertas


def villager_sheet(cache):
    want = [(d, 'idle', 0) for d in DIRS] + [('sw', 'walk', WALK), ('w', 'work', 0.0), ('w', 'work', 1.0)]
    v = 'img.unit.VILLAGER.'
    pilot = [samples.pilot('villager', v + n) for n in [d + '.idle.0' for d in DIRS] + ['sw.walk.2', 'w.work.4', 'w.work.0']]
    sets = [('A · el piloto de hoy', pilot)]
    for prop, text in (('B', 'B · robusto con detalle (4 cabezas)'), ('C', 'C · esbelto (5,6 cabezas)')):
        sets.append((text, shoot(('VILLAGER', prop), want, cache)))
    blocks = []
    for text, sp in sets:
        rows = [[(0, 's', BLUE), (1, 'sw', BLUE), (2, 'w', BLUE)], [(3, 'nw', BLUE), (4, 'n', BLUE), (5, 'andando', BLUE)],
                [(6, 'talando: arriba', BLUE), (7, 'talando: golpe', BLUE), None], [(0, 'rojo, s', RED), (2, 'rojo, w', RED), (4, 'rojo, n', RED)]]
        out = []
        for r in rows:
            line = []
            for c in r:
                rgb = cell(sp[c[0]] if c else None, c[2] if c else BLUE)
                if c:
                    tag(rgb, c[1])
                line.append(rgb)
            out.append(line)
        g = grid(out)
        blocks.append(np.concatenate([title(text, g.shape[1]), g], axis=0))
    save('aldeano-variantes', beside(blocks))


def infantry_sheet(cache, props, units):
    want = [(d, 'idle', 0) for d in DIRS] + [('sw', 'attack', 1.0), ('w', 'attack', 1.0)]
    out = []
    for prop, text in (('B', 'Proporción B · robusta'), ('C', 'Proporción C · esbelta')):
        if props and prop not in props:
            continue
        rows = []
        for u in units or list(NAMES):
            sp = shoot((u, prop), want, cache)
            line = []
            for i, what in [(0, 's'), (1, 'sw'), (2, 'w'), (3, 'nw'), (4, 'n'), (5, 'ataque, sw'), (6, 'ataque, w')]:
                rgb = cell(sp[i], BLUE, 170, 160, 82, 122)
                tag(rgb, f'{NAMES[u]} · {what}' if i == 0 else what)
                line.append(rgb)
            for i, what in [(0, 'rojo, s'), (2, 'rojo, w'), (4, 'rojo, n')]:
                rgb = cell(sp[i], RED, 170, 160, 82, 122)
                tag(rgb, what)
                line.append(rgb)
            rows.append(line)
        g = grid(rows)
        out += [title(text, g.shape[1]), g]
    save('infanteria', np.concatenate(out, axis=0))


def pieces_sheet(cache):
    """Lo que las otras hojas no enseñan: la capucha, el pico, el arco, la capa y la figura montada."""
    V = 'VILLAGER'
    want = [
        ((V, 'B', ('hood', True), ('tool', 'pick')), [('s', 'idle', 0), ('w', 'work', 0.0)], ['capucha', 'pico']),
        ((V, 'B', ('hood', True), ('tool', None), ('extra', ('make_bow', 'quiver')), ('style', 'bow')), [('sw', 'shoot', 0.0), ('n', 'idle', 0)], ['arco, tirando', 'aljaba']),
        (('LEGIONARY', 'B', ('extra', ('cape',))), [('nw', 'idle', 0)], ['capa']),
        (('WARRIOR', 'B', ('mounted', True)), [('s', 'ride', 0), ('w', 'ride', 0), ('w', 'attack', 1.0)], ['montado, s', 'montado, w', 'montado, ataque']),
        ((V, 'C', ('hood', True), ('tool', None), ('extra', ('make_bow', 'quiver')), ('style', 'bow'), ('mounted', True)), [('w', 'shoot', 0.0), ('nw', 'ride', 0)], ['C montado, arco', 'C montado, nw']),
    ]
    sp = [(s, t) for model, w, tags in want for s, t in zip(shoot(model, w, cache), tags)]
    line = []
    for s, t in sp:
        rgb = cell(s, BLUE, 170, 180, 82, 142)
        tag(rgb, t)
        line.append(rgb)
    g = grid([line[:5], line[5:]])
    save('piezas', np.concatenate([title('Otras piezas y la pose montada (el potro es de prueba)', g.shape[1]), g], axis=0))


def scale_sheet(cache):
    sh = samples.Sheet(1500, 860, 560, 430)
    sh.grid(True)
    sh.put(samples.pilot('city', 'img.building.city.ok'), 0, 0)
    # La casa, a la derecha: `off` tiles en horizontal son la mitad en x y la mitad, restada, en y.
    sh.outline(-1.5, 1.5, -1.5, 1.5, alpha=0.4)
    hx, hy = 2.5, -2.5
    sh.outline(hx - 1, hx + 1, hy - 1, hy + 1, alpha=0.4)
    sh.put(samples.pilot('house', 'img.building.house.ok'), hx, hy)
    idle = [('s', 'idle', 0)]
    items = [('A', samples.pilot('villager', 'img.unit.VILLAGER.s.idle.0'))]
    items += [(p, shoot(('VILLAGER', p), idle, cache)[0]) for p in 'BC']
    items += [(f'{n} {p}', shoot((u, p), idle, cache)[0]) for p in 'BC' for u, n in NAMES.items()]
    marks = []
    for i, (text, sp) in enumerate(items):
        x = 150 + i * 150
        y = 760
        a, b = (x - sh.cx) / 64, -(y - sh.cy) / 32
        sh.put(sp, (a + b) / 2, (b - a) / 2)
        marks.append((text if i > 2 else 'Aldeano ' + text, x, y))
    # Y unas cuantas en faena, junto a las puertas, para verlas en su sitio.
    walk = [(('VILLAGER', 'B'), ('sw', 'walk', WALK), 660, 610), (('VILLAGER', 'C'), ('sw', 'walk', WALK), 800, 610), (('LEGIONARY', 'B'), ('w', 'idle', 0), 1080, 610), (('LEGIONARY', 'C'), ('w', 'idle', 0), 1200, 610)]
    for model, w, x, y in walk:
        a, b = (x - sh.cx) / 64, -(y - sh.cy) / 32
        sh.put(shoot(model, [w], cache)[0], (a + b) / 2, (b - a) / 2)
        marks.append((model[1], x, y))
    rgb = sh.finish(BLUE)
    for text, x, y in marks:
        a = samples.text_image(text, 17)
        tag(rgb, text, int(x - a.shape[1] / 2), y + 26, 17)
    sh.label('Escala: centro urbano, casa y figuras (A, el piloto; B, robusta; C, esbelta)', 16, 814, 24)
    save('escala', rgb, big=2)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--sheet', choices=['aldeano', 'infanteria', 'escala', 'piezas'], action='append')
    ap.add_argument('--prop', choices=['B', 'C'], action='append')
    ap.add_argument('--unit', choices=list(NAMES), action='append')
    ap.add_argument('--cache', action='store_true')
    args = ap.parse_args(argv)
    os.makedirs(CACHE, exist_ok=True)
    todo = args.sheet or ['aldeano', 'infanteria', 'escala', 'piezas']
    if 'aldeano' in todo:
        villager_sheet(args.cache)
    if 'infanteria' in todo:
        infantry_sheet(args.cache, args.prop, args.unit)
    if 'escala' in todo:
        scale_sheet(args.cache)
    if 'piezas' in todo:
        pieces_sheet(args.cache)
    if _times:
        print(f'TIEMPO: {len(_times)} fotogramas, {sum(_times) / len(_times):.2f} s cada uno (color, máscara y sombra)')


if __name__ == '__main__':
    main()
