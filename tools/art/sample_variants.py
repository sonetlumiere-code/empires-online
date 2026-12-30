"""Las muestras de «las casas distintas y el repaso de la ciudad»: maquetas para decidir la spec, no los atlas.

    blender -b -P tools/art/sample_variants.py -- [casa-variantes] [casa-giro] [ciudad-casas] [teja] [desgaste] [dano]
        [comparada] [medidas] [pesos] [pesos-desgaste] [--rapida corredor:ok:suave:1:1 …] [--rehacer]

Sin nombres de hoja, todas. Escribe en tools/art/out/samples-e53/, a densidad 2 y a la mitad (`.half`, lo que ve una
pantalla normal a zoom 1). «Hoy» se lee de los atlas publicados; lo propuesto sale de `models/town_draft.py`, que no
cambia ningún modelo del juego. `--rapida` pinta los modelos dados en `prueba.png` (modelo:estado:teja:desgaste:giro).
El suelo y la escena son los de `sample_decor.py`: tierra pisada bajo el bloque y sombra al 45 %, como el cliente.
Los recortes quedan en una caché (out/tmp) que se tira sola al cambiar los modelos, y a mano con `--rehacer`.
"""
import hashlib
import os
import pickle
import sys
import time
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pack  # noqa: E402
import samples as SM  # noqa: E402
import scene as S  # noqa: E402
from models import castle, town, wall, workshop  # noqa: E402
from models import town_draft as D  # noqa: E402


def _library(name):
    """Un `sample_*.py` sin su última línea, que lanza sus hojas."""
    path = os.path.join(HERE, name + '.py')
    with open(path) as fh:
        body, tail = fh.read().rsplit('\nmain()\n', 1)
    assert not tail.strip()
    mod = types.ModuleType(name + '_lib')
    mod.__file__ = path
    exec(compile(body, path, 'exec'), mod.__dict__)
    return mod


SD = _library('sample_decor')
OUT = os.path.join(HERE, 'out', 'samples-e53')
SM.OUT = OUT  # sample_decor lo deja en su carpeta
BLUE = pack.TEAM['blue']
ALPHA = 0.45  # SHADOW_ALPHA de apps/web/src/render/scene.ts desde E52
WEAR = 1.0
FRESH = False
NAMES = {'hoy': 'la de hoy', 'corredor': 'de corredor', 'parra': 'de la parra', 'palomar': 'del palomar'}
# La teja de cada edificio en la opción (c): cada modelo, la suya.
OWN_TILE = {'hoy': 'suave', 'corredor': 'rosada', 'parra': 'parda', 'palomar': 'vieja', 'city': 'suave'}


# ── Los recortes ──

def _key():
    h = hashlib.sha1()
    for f in ('models/town_draft.py', 'models/town.py', 'models/kit.py', 'models/kit_extra.py', 'models/castle.py', 'models/workshop.py', 'models/wall.py', 'scene.py'):
        with open(os.path.join(HERE, f), 'rb') as fh:
            h.update(fh.read())
    return h.hexdigest()[:10]


KEY = _key()
_made = {}


def raw(kind, state='ok', tile=None, weather=0.0, swap=False):
    """Los pases enteros de un modelo, con caché: {'passes': (color, máscara, sombra, origen), 'secs', 'ground', 'top'}.
    `kind`: los de `town_draft.sprite`, 'castle', 'workshop', 'wallBack' o 'wallFront'."""
    k = (kind, state, tile, float(weather), bool(swap))
    if k in _made:
        return _made[k]
    path = os.path.join(S.TMP, 'e53-' + '-'.join(str(q) for q in k) + f'-{KEY}.pkl')
    if os.path.exists(path) and not FRESH:
        with open(path, 'rb') as fh:
            _made[k] = pickle.load(fh)
        return _made[k]
    t = time.time()
    out = {}
    if kind.startswith('wall'):
        with D.look(tile, weather, swap):
            both = wall.sprites('C', state)
        out = {('wallBack' if h == 'back' else 'wallFront',) + k[1:]: v for h, v in both.items()}
    elif kind in ('castle', 'workshop'):
        with D.look(tile, weather, swap):
            out[k] = {'castle': castle, 'workshop': workshop}[kind].sprite(0, state)
    else:
        out[k] = D.sprite(kind, state, tile, weather, swap)
    secs = time.time() - t
    os.makedirs(S.TMP, exist_ok=True)
    for q, passes in out.items():
        for tag, a in (('color', passes[0]), ('sombra', passes[2])):
            e = a[..., 3]
            if e[0].any() or e[-1].any() or e[:, 0].any() or e[:, -1].any():
                print('AVISO: recorte cortado', q, tag)
        _made[q] = {'passes': passes, 'secs': secs, **D.MEASURE}
        with open(os.path.join(S.TMP, 'e53-' + '-'.join(str(i) for i in q) + f'-{KEY}.pkl'), 'wb') as fh:
            pickle.dump(_made[q], fh)
    print(f'HECHO {k}: {secs:.1f} s')
    return _made[k]


def cut(kind, *a, **kw):
    color, mask, shadow, o = raw(kind, *a, **kw)['passes']
    return SM._cut(shadow, o), SM._cut(color, o), SM._cut(mask, o)


def today(kind, state='ok'):
    """Lo publicado."""
    atlas = {'wallBack': 'wall-2', 'wallFront': 'wall-4'}.get(kind, kind)
    return SM.pilot(atlas, f'img.building.{kind}.{state}')


def flipped(sprite):
    """La imagen espejada tal cual, con su sombra: lo que haría el cliente con una escala de -1."""
    return tuple(None if p is None else (-p[0] - p[2].shape[1], p[1], p[2][:, ::-1]) for p in sprite)


# ── Las hojas ──

def scene(w, h, cx, cy, earth=None):
    return SD.Scene(w, h, cx, cy, SD.land(lambda x, y: None), earth)


def join(parts, axis):
    """Pega las piezas; las más cortas se completan con el gris de la separación."""
    other = 1 - axis
    most = max(p.shape[other] for p in parts)
    full = []
    for p in parts:
        shape = list(p.shape)
        shape[other] = most - p.shape[other]
        full.append(np.concatenate([p, np.full(shape, 0.12, np.float32)], axis=other))
    return SD.join(full, axis)


def zoom(rgb, k=2):
    return rgb.repeat(k, 0).repeat(k, 1)


def row(items, step=440, h=400, foot=290, man=True, size=24):
    """Una fila de edificios sueltos sobre la hierba, cada uno con su rótulo y un aldeano al lado."""
    w = step * len(items)
    sc = scene(w, h, w // 2, foot)
    for i, (sprite, _) in enumerate(items):
        off = (i * step + step / 2 - 20 - sc.cx) / 64
        sc.put(sprite, off / 2, -off / 2)
        if man:
            sc.unit(SD.unit('villager'), off / 2 - 1.35, -off / 2 + 0.85)
    rgb = sc.render(alpha=ALPHA)
    for i, (_, text) in enumerate(items):
        if text:
            SD.write(rgb, text, i * step + 12, 10, size)
    return rgb


def quick(specs):
    items = []
    for s in specs:
        kind, state, tile, weather, swap = (s.split(':') + ['', '', '', ''])[:5]
        items.append((cut(kind, state or 'ok', tile or None, float(weather or 0), bool(swap)), s))
    a = row(items)
    SM.save('prueba', a)
    pack_x2('prueba.x2', a)


def pack_x2(name, rgb):
    img = np.clip(np.rint(zoom(rgb) * 255), 0, 255).astype(np.uint8)
    pack.write_png(os.path.join(OUT, name + '.png'), np.dstack([img, np.full(img.shape[:2], 255, np.uint8)]))


def variants():
    items = [(today('house'), 'Hoy'), (cut('corredor'), '1 · De corredor: dos plantas'), (cut('parra'), '2 · De la parra: baja y larga'), (cut('palomar'), '3 · Del palomar: torrecilla y corral')]
    a = row(items, 460)
    b = [zoom(row([(s, '')], 460, 330, 235)[:, 10:450]) for s, _ in items]
    for rgb, (_, text) in zip(b, items):
        SD.write(rgb, text + ' · ×2', 12, 10, 24)
    SM.save('casa-variantes', join([a, join([join(b[:2], 1), join(b[2:], 1)], 0)], 0))


def turn():
    out = []
    for kind in ('hoy', 'corredor'):
        base = today('house') if kind == 'hoy' else cut(kind)
        items = [(base, 'a · como hoy'), (cut(kind, swap=True), 'b · girada: vuelta a iluminar'), (flipped(base), 'c · espejada: la luz, al revés')]
        out.append(row(items, 520))
    # Las tres juntas a (b) y a (c), como vecinas: es donde se nota.
    pair = []
    for title, other in (('Hoy y girada (b), vecinas', cut('hoy', swap=True)), ('Hoy y espejada (c), vecinas', flipped(today('house')))):
        sc = scene(780, 460, 390, 290)
        sc.put(today('house'), -0.4, 1.4)
        sc.put(other, 0.4, -1.4)
        sc.unit(SD.unit('warrior'), -1.6, -0.9)
        sc.render(alpha=ALPHA)
        sc.label(title, 12, 10, 24)
        pair.append(sc.rgb)
    SM.save('casa-giro', join(out + [join(pair, 1)], 0))


# Los ocho huecos llenos: cinco casas, el mercado, el taller y el castillo. (casa en la mezcla, x, y, girada)
HOUSES = [('corredor', 2.5, 2.5, False), ('hoy', 2.5, 0.0, True), ('palomar', 0.0, 2.5, False), ('parra', -2.5, 0.0, False), ('hoy', -2.5, -2.5, True)]
OTHERS = [('city', 0.0, 0.0), ('market', -2.5, 2.5), ('workshop', 2.5, -2.5), ('castle', 0.0, -2.5)]
W, H, CX, CY = 1240, 820, 610, 480


def city(title, house, other, team=BLUE, size=(W, H, CX, CY), walk=True):
    """La ciudad amurallada. `house(casa, girada)` y `other(edificio)` dan los recortes."""
    sc = scene(*size, earth=7)
    sc.put(other('wallBack'), 0, 0, 0.1, team)
    sc.put(other('wallFront'), 0, 0, -0.1, team)
    for kind, x, y, sw in HOUSES:
        sc.put(house(kind, sw), x, y, (x + y) * 0.01, team)
    for kind, x, y in OTHERS:
        sc.put(other(kind), x, y, (x + y) * 0.01, team)
    if walk:
        for kind, x, y in (('villager', -2.6, -5.2), ('warrior', 0.6, -5.0), ('warrior', -5.2, -1.6), ('villager', 4.9, -3.2)):
            sc.unit(SD.unit(kind), x, y, team)
    sc.render(alpha=ALPHA)
    sc.label(title)
    return sc.rgb


def mixed(tile=None, weather=0.0, turned=False):
    """`tile`: None, un tono para todas o 'propia' (cada modelo, la suya)."""
    def tone(kind):
        return OWN_TILE.get(kind) if tile == 'propia' else tile

    def house(kind, sw):
        sw = sw and turned
        return today('house') if kind == 'hoy' and not (tile or weather or sw) else cut(kind, 'ok', tone(kind), weather, sw)

    def other(kind):
        t = tone(kind) if kind == 'city' else None
        return cut(kind, 'ok', t, weather) if t or weather else today(kind)
    return house, other


def cities():
    out = [city('1 · hoy: cinco casas iguales', lambda k, s: today('house'), today),
           city('2 · cuatro casas mezcladas', *mixed()), city('3 · mezcladas y giradas según el hueco', *mixed(turned=True))]
    SM.save('ciudad-casas', join(out, 0))


def tiles():
    out = [city('a · la teja de hoy', *mixed()), city('b · menos saturada, la misma en todas', *mixed('suave')),
           city('c · menos saturada y cada modelo con su tono', *mixed('propia'))]
    SM.save('teja', join(out, 0))


def wear():
    """Cuatro edificios como hoy y con desgaste, a tamaño real; y dos, al doble."""
    a = [(today('castle'), 'a · castillo, hoy'), (today('house'), 'a · casa, hoy'), (cut('castle', weather=WEAR), 'b · castillo, con desgaste'), (cut('hoy', weather=WEAR), 'b · casa, con desgaste')]
    top = row(a, 460, 440, 330)
    big = []
    for s, text in (a[0], a[2], a[1], a[3]):
        big.append(zoom(row([(s, '')], 460, 360, 260, man=False)[:, 10:450]))
        SD.write(big[-1], text + ' · ×2', 12, 10, 24)
    detail = join([join(big[:2], 1), join(big[2:], 1)], 0)
    walls = []
    for title, get in (('a · la muralla, hoy', today), ('b · con desgaste', lambda k: cut(k, weather=WEAR))):
        sc = scene(900, 420, 330, 60)
        for half, d in (('wallBack', 0.1), ('wallFront', -0.1)):
            sc.put(get(half), 0, 0, d)
        sc.render(alpha=ALPHA)
        sc.label(title, 12, 10, 24)
        walls.append(sc.rgb)
    SM.save('desgaste', join([top, detail, join(walls, 1)], 0))


def damage():
    a = row([(today('house'), 'Casa entera'), (today('house', 'worn'), 'Dañada, hoy'), (cut('hoy', 'worn2'), 'Dañada, propuesta'), (today('house', 'ruin'), 'En ruinas')], 460)
    b = row([(today('market'), 'Mercado entero'), (today('market', 'worn'), 'Dañado'), (today('market', 'ruin'), 'En ruinas, hoy'), (cut('market', 'ruin2'), 'En ruinas, propuesta')], 460, 440, 330)
    big = []
    for s, text in ((today('house', 'worn'), 'Casa dañada, hoy'), (cut('hoy', 'worn2'), 'Casa dañada, propuesta'), (today('market', 'ruin'), 'Mercado en ruinas, hoy'), (cut('market', 'ruin2'), 'Mercado en ruinas, propuesta')):
        big.append(zoom(row([(s, '')], 460, 370, 270, man=False)[:, 10:450]))
        SD.write(big[-1], text + ' · ×2', 12, 10, 24)
    SM.save('dano', join([a, b, join([join(big[:2], 1), join(big[2:], 1)], 0)], 0))


def compared():
    size = (1500, 900, 740, 530)
    out = [city('Hoy', lambda k, s: today('house'), today, size=size),
           city('Propuesta: cuatro casas, giradas según el hueco, teja apagada con tono propio y desgaste', *mixed('propia', WEAR, True), size=size)]
    SM.save('comparada', join(out, 0))


# ── Las medidas ──

def measures():
    """Tamaño, alto y huella de cada casa nueva, frente a la de hoy y al centro urbano."""
    full = raw('city')['top']
    for kind in D.HOUSES + ('city',):
        for swap in (False, True) if kind != 'city' else (False,):
            v = raw(kind, 'ok', None, 0.0, swap)
            x0, y0, x1, y1 = pack.bbox(v['passes'][0][..., 3])
            half = 1.5 if kind == 'city' else 1.0
            print(f'MEDIDA {kind}{" girada" if swap else ""}: {x1 - x0}x{y1 - y0} px, alto {v["top"]:.2f} tiles (centro {full:.2f}), a ras de suelo {v["ground"]:.3f} de {half}'
                  f'{"" if v["ground"] <= half else " SE SALE"}, {v["secs"]:.1f} s')


def _frames(kind, states, tile=None, weather=0.0, swap=False, name=None):
    out = []
    for s in states:
        color, mask, shadow, o = raw(kind, s, tile, weather, swap)['passes']
        out.append(pack.Frame(f'img.building.{name or kind}{"T" if swap else ""}.{s}', o, color, mask, shadow))
    return out


def _weigh(frames, tag):
    """El peso con la paleta de 256; si no cabe en 2048 × 2048, repartido en varios atlas."""
    path = os.path.join(S.TMP, 'e53-peso.png')
    total, dims = 0, []
    for _, atlas, meta in pack.pack_split(frames, 'x', lambda n: n):
        pack.write_png_indexed(path, *pack.quantize(atlas))
        total += os.path.getsize(path)
        dims.append(f'{meta["width"]}x{meta["height"]}')
        os.remove(path)
    print(f'PESO {tag}: {total} bytes, {len(frames)} fotogramas, {" + ".join(dims)}')
    return total


def weights():
    six, few = town.STATES, ('ok', 'worn', 'ruin')
    new = D.HOUSES[1:]
    print('PESO publicado: house.png', os.path.getsize(os.path.join(SM.ART, 'house.png')))
    for tag, tile, w in (('teja y piedra de hoy', None, 0.0), ('teja propia y desgaste', 'propia', WEAR)):
        def t(k):
            return OWN_TILE[k] if tile else None

        def many(states_new, swaps, states_old=six):
            out = []
            for sw in swaps:
                out += _frames('hoy', states_old, t('hoy'), w, sw)
                for k in new:
                    out += _frames(k, states_new, t(k), w, sw)
            return out
        one, two = (False,), (False, True)
        _weigh(_frames('hoy', six, t('hoy'), w), f'[{tag}] sólo la de hoy')
        _weigh(many(six, one), f'[{tag}] (i) 4 × 6')
        _weigh(many(few, one), f'[{tag}] (ii) 6 la de hoy, 3 las nuevas')
        _weigh(many(six, two), f'[{tag}] (iii) 4 × 6 × 2 giros')
        _weigh(many(few, two), f'[{tag}] (iv) la (ii) × 2 giros')
        _weigh(many(('ok', 'worn'), one), f'[{tag}] (v) ok y worn en las nuevas; obras y ruina, comunes')
        _weigh(many(('ok', 'worn'), one) + [f for k in D.HOUSES for f in _frames(k, ('ok',), t(k), w, True)], f'[{tag}] (vi) la (v) y el giro sólo de ok')
        _weigh(_frames('hoy', six, t('hoy'), w) + _frames('corredor', ('ok', 'worn'), t('corredor'), w) + _frames('parra', ('ok', 'worn'), t('parra'), w), f'[{tag}] (vii) la (v) con sólo dos casas nuevas')

        # La recomendada: la (v), la casa de hoy también girada (ok y dañada) y su daño rehecho.
        old = ('site', 'site2', 'site3', 'ok', 'worn2', 'ruin')
        _weigh(many(('ok', 'worn'), one, old) + _frames('hoy', ('ok', 'worn2'), t('hoy'), w, True), f'[{tag}] (viii) la (v), con la de hoy también girada (ok y worn)')
        _weigh(_frames('market', ('site', 'site2', 'site3', 'ok', 'worn', 'ruin2'), None, w), f'[{tag}] mercado con la ruina propuesta')


def wear_weights():
    """Lo que engorda cada atlas si la piedra lleva desgaste: todos los estados, sin y con él, hechos igual."""
    for kind, states in (('city', ('ok',)), ('market', town.STATES), ('castle', town.STATES), ('workshop', town.STATES)):
        a, b = (_weigh(_frames(kind, states, 'suave' if w and kind == 'city' else None, w), f'{kind} desgaste {w}') for w in (0.0, WEAR))
        print(f'PESO {kind}: {b - a:+d} bytes con desgaste')
    a, b = (sum(_weigh(_frames(k, ('ok', 'worn', 'ruin'), None, w), f'{k} (3 estados) desgaste {w}') for k in ('wallBack', 'wallFront')) for w in (0.0, WEAR))
    print(f'PESO muralla, 3 de 6 estados: {b - a:+d} bytes con desgaste')


SHEETS = {'casa-variantes': variants, 'casa-giro': turn, 'ciudad-casas': cities, 'teja': tiles, 'desgaste': wear, 'dano': damage, 'comparada': compared,
          'medidas': measures, 'pesos': weights, 'pesos-desgaste': wear_weights}


def main():
    global FRESH
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    FRESH = '--rehacer' in args
    os.makedirs(OUT, exist_ok=True)
    if '--rapida' in args:
        quick(args[args.index('--rapida') + 1:])
        return
    wrong = [a for a in args if a not in SHEETS and a != '--rehacer']
    if wrong:
        raise SystemExit(f'Hojas desconocidas: {wrong}; las hay: {list(SHEETS)}')
    for name in [a for a in args if a in SHEETS] or list(SHEETS):
        SHEETS[name]()
        print('HECHA', name)


main()
