"""Las muestras de la familia (E49): las ocho unidades juntas, con el jinete de `figure.py` sobre las monturas de `mount.py`.

    blender -b -P tools/art/sample_units.py -- [familia jinetes] [--prop B|C] [--solo CATAPHRACT …] [--cache]

Escribe en tools/art/out/samples-e49/: `familia-B`, `familia-C` y `jinetes`. Los atlas del juego sólo se leen. Todo se
pinta con la luz de los edificios de E48.
"""
import argparse
import os
import pickle
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import numpy as np

import pack
import samples
import scene as S
from models import engine, figure
from models.unit_mounted import Jinete, escala

OUT = os.path.join(HERE, 'out', 'samples-e49')
CACHE = os.path.join(HERE, 'out', 'tmp', 'e49u')
DIRS = ['s', 'sw', 'w', 'nw', 'n']
NOMBRE_DIR = {'s': 'sur', 'sw': 'suroeste', 'w': 'oeste', 'nw': 'noroeste', 'n': 'norte'}
NOMBRES = {'VILLAGER': 'Aldeano', 'WARRIOR': 'Guerrero', 'LEGIONARY': 'Legionario', 'BERSERKER': 'Berserker', 'CATAPHRACT': 'Catafracto',
           'HORSE_ARCHER': 'Arquero a caballo', 'RAM': 'Ariete', 'CARAVAN': 'Caravana'}
W, H, OX, OY = 480, 420, 240, 260

# ── Los modelos ──

def construir(unidad, prop):
    """Monta la escena de una unidad y devuelve (root, poner(acción))."""
    figure.stage(W, H, OX, OY)
    if unidad == 'RAM':
        A = engine.Ariete()
        return A.root, lambda a: A.pose()
    if unidad == 'CARAVAN':
        V = engine.Caravana()
        return V.root, lambda a: V.pose()
    if unidad not in ('CATAPHRACT', 'HORSE_ARCHER'):
        f = figure.make(unidad, prop)
        return f.root, lambda a: f.pose('idle')
    J = Jinete(unidad, prop)
    return J.root, lambda a: J.poner('idle' if a == 'reposo' else 'attack', 0 if a == 'reposo' else 5 if unidad == 'CATAPHRACT' else 3)


SPR = {}


def generar(unidad, prop, quiero, cache=False):
    """`quiero`: [(acción, dirección)]."""
    ruta = {k: os.path.join(CACHE, '.'.join((unidad, prop, *k))) for k in quiero}
    falta = [k for k in quiero if (unidad, prop, *k) not in SPR]
    if cache:
        for k in list(falta):
            if os.path.exists(ruta[k]):
                with open(ruta[k], 'rb') as fh:
                    SPR[(unidad, prop, *k)] = pickle.load(fh)
                falta.remove(k)
    if not falta:
        return
    root, poner = construir(unidad, prop)
    t, ult = time.time(), None
    for a, d in falta:
        if a != ult:
            poner(a)
            ult = a
        S.face(root, d)
        color = S.render_color()
        sombra = S.render_shadow()
        mascara = S.render_mask(color)
        for c in (color, sombra):
            e = c[..., 3]
            if e[0].any() or e[-1].any() or e[:, 0].any() or e[:, -1].any():
                print('AVISO: recorte cortado', unidad, prop, a, d)
        o = (OX, OY)
        s = SPR[(unidad, prop, a, d)] = (samples._cut(sombra, o), samples._cut(color, o), samples._cut(mascara, o))
        with open(ruta[(a, d)], 'wb') as fh:
            pickle.dump(s, fh)
        dx, dy, c = s[1]
        h, w = c.shape[:2]
        print(f'MEDIDA {unidad} {prop} {a} {d}: {w}x{h}; fuera del rombo izq {max(0, -dx - 64)} der {max(0, dx + w - 64)} abajo {max(0, dy + h - 32)}; dueño {100 * s[2][2][..., 3].sum() / c[..., 3].sum():.0f} %')
    print(f'TIEMPO {unidad} {prop}: {(time.time() - t) / len(falta):.2f} s por fotograma')


# ── Las hojas ──

_txt = {}


def rotulo(rgb, texto, x, y, size, centrado=False):
    if (texto, size) not in _txt:
        _txt[texto, size] = samples.text_image(texto, size)
    a = _txt[texto, size]
    h, w = a.shape
    if centrado:
        x -= w // 2 + 8
    rgb[y:y + h + 10, x:x + w + 16] *= .32
    r = rgb[y + 5:y + 5 + h, x + 8:x + 8 + w]
    k = a[:r.shape[0], :r.shape[1], None]
    r[:] = r * (1 - k) + k


def guardar(nombre, rgb, grande):
    os.makedirs(OUT, exist_ok=True)
    samples.OUT = OUT
    samples.save(nombre, rgb)
    a = np.clip(np.rint(rgb * 255), 0, 255).astype(np.uint8).repeat(grande, 0).repeat(grande, 1)
    pack.write_png(os.path.join(OUT, f'{nombre}.x{grande}.png'), np.dstack([a, np.full(a.shape[:2], 255, np.uint8)]))


# (unidad, dirección, x, y): casillas enteras; la fila es x + y y el puesto, x - y.
AZULES = [('VILLAGER', 'sw', -4, -1), ('WARRIOR', 'sw', -3, -2), ('LEGIONARY', 'sw', -2, -3), ('BERSERKER', 'sw', -1, -4),
          ('CATAPHRACT', 'w', -8, -3), ('HORSE_ARCHER', 'w', -6, -5), ('RAM', 'sw', -4, -7), ('CARAVAN', 'w', -2, -9)]
ROJOS = [('WARRIOR', 'sw', 1, -6), ('CATAPHRACT', 'sw', 2, -7), ('HORSE_ARCHER', 'sw', 4, -8)]


def familia(prop):
    sh = samples.Sheet(1330, 890, 440, 415)
    sh.grid(True)
    sh.put(samples.pilot('city', 'img.building.city.ok'), 0, 0)
    sh.put(samples.pilot('house', 'img.building.house.ok'), 3.5, -1.5)
    for u, d, x, y in AZULES + ROJOS:
        sh.outline(x - .5, x + .5, y - .5, y + .5, alpha=.45)
    # El cliente pinta por orden de fondo; el color va por entidad: primero los azules y luego, aparte, los rojos.
    for u, d, x, y in AZULES:
        sh.put(SPR[(u, prop, 'reposo', d)], x, y)
    base = sh
    rojo = samples.Sheet.__new__(samples.Sheet)
    rojo.__dict__.update(base.__dict__)
    rojo.rgb = base.finish()
    rojo.items = []
    for u, d, x, y in ROJOS:
        rojo.put(SPR[(u, prop, 'reposo', d)], x, y)
    rgb = rojo.finish(pack.TEAM['red'])
    for u, d, x, y in AZULES + ROJOS:
        px, py = sh.at(x, y)
        rotulo(rgb, NOMBRES[u], int(px), int(py) + 36, 15, True)
    rotulo(rgb, 'Proporción ' + {'B': 'B · robusta', 'C': 'C · esbelta'}[prop] + ': las ocho unidades (azul, propias; rojo, enemigas)', 14, 850, 22)
    guardar(f'familia-{prop}', rgb, 2)


def celda(k, texto, w, h, cx, cy):
    sh = samples.Sheet(w, h, cx, cy)
    sh.grid(True)
    sh.outline(-.5, .5, -.5, .5, alpha=.8)
    sh.put(SPR[k], 0, 0)
    rgb = sh.finish()
    for i, t in enumerate(texto.split('|')):
        rotulo(rgb, t, 6, 6 + 28 * i, 15)
    return rgb


def jinetes(prop='C', solo=('CATAPHRACT', 'HORSE_ARCHER'), nombre='jinetes', dirs=DIRS):
    filas = []
    for u in solo:
        for a, t in (('reposo', 'reposo'), ('ataque', 'ataque' if u == 'CATAPHRACT' else 'tirando')):
            filas.append(np.concatenate([celda((u, prop, a, d), (f'{NOMBRES[u]} · {t}|' if i == 0 else '') + NOMBRE_DIR[d], 270, 270, 150, 190) for i, d in enumerate(dirs)], axis=1))
    guardar(nombre, np.concatenate(filas, axis=0), 3)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('hojas', nargs='*')
    ap.add_argument('--prop', nargs='*', default=['B', 'C'])
    ap.add_argument('--solo', nargs='*', help='sólo estas unidades, en una hoja de prueba')
    ap.add_argument('--dirs', nargs='*', default=DIRS)
    ap.add_argument('--cache', action='store_true')
    a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    os.makedirs(CACHE, exist_ok=True)
    print('MEDIDA escalas', {p: [round(q, 3) for q in escala(p)] for p in 'BC'})
    if a.solo:
        for u in a.solo:
            generar(u, a.prop[0], [(x, d) for x in ('reposo', 'ataque') for d in a.dirs], a.cache)
        return jinetes(a.prop[0], a.solo, 'prueba-jinetes', a.dirs)
    hojas = a.hojas or ['jinetes', 'familia']
    if 'jinetes' in hojas:
        for u in ('CATAPHRACT', 'HORSE_ARCHER'):
            generar(u, 'C', [(x, d) for x in ('reposo', 'ataque') for d in DIRS], a.cache)
        jinetes()
    if 'familia' in hojas:
        for p in a.prop:
            for u in NOMBRES:
                generar(u, p, sorted({('reposo', d) for v, d, _, _ in AZULES + ROJOS if v == u}), a.cache)
            familia(p)


main()
