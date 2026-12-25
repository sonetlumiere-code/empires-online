"""Las muestras de la familia (E49): las ocho unidades juntas, con el jinete de `figure.py` sobre las monturas de `mount.py`.

    blender -b -P tools/art/sample_units.py -- [familia jinetes] [--prop B|C] [--solo CATAPHRACT …] [--cache]

Escribe en tools/art/out/samples-e49/: `familia-B`, `familia-C` y `jinetes`. Los atlas del juego sólo se leen. Todo se
pinta con la luz de los edificios de E48.
"""
import argparse
import math
import os
import pickle
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy
import numpy as np
from mathutils import Vector

import pack
import samples
import scene as S
from models import engine, figure, mount
from models.figure import TAU, _bar, _join, _loft, _orb

OUT = os.path.join(HERE, 'out', 'samples-e49')
CACHE = os.path.join(HERE, 'out', 'tmp', 'e49u')
DIRS = ['s', 'sw', 'w', 'nw', 'n']
NOMBRE_DIR = {'s': 'sur', 'sw': 'suroeste', 'w': 'oeste', 'nw': 'noroeste', 'n': 'norte'}
NOMBRES = {'VILLAGER': 'Aldeano', 'WARRIOR': 'Guerrero', 'LEGIONARY': 'Legionario', 'BERSERKER': 'Berserker', 'CATAPHRACT': 'Catafracto',
           'HORSE_ARCHER': 'Arquero a caballo', 'RAM': 'Ariete', 'CARAVAN': 'Caravana'}
W, H, OX, OY = 480, 420, 240, 260
CRUZ = .606         # la cruz de la montura a escala 1
ALZADA = .87        # la cruz, en altos de hombre de pie


def escala(prop):
    """(ancho, largo, alto): el caballo crece con la figura, pero menos a lo ancho, para que el jinete lo abarque."""
    e = figure.PROPORTIONS[prop]['total'] * ALZADA / CRUZ
    return e * .90, e, e


# ── Los trajes de los jinetes ──

def lamelar(f, mat='iron'):
    """La coraza de laminillas: hileras al tresbolillo sobre un forro de cuero, con el ribete de latón."""
    b, T, x = f.b, f.trunk, f.sx
    f.add('forro', f._torso(1.05), 'leather', 'chest')
    vs, fs, ts = [], [], []
    filas, n = 6, 20
    for j in range(filas):
        z = -.02 + T * .92 * (j + 1) / filas
        k = min(1, max(0, z / T))
        rx, ry = (.100 + (x * .98 / b - .100) * min(1, k * 1.4)) * b + .012, (.084 + .012 * k) * b + .012
        if j == filas - 1:
            rx, ry = rx * .9, ry * .92
        alto = T * .92 / filas * 1.3
        for i in range(n):
            a0, a1 = (TAU * (i + q + .5 * (j % 2)) / n for q in (.03, .97))
            base = len(vs)
            for a, r, dz in ((a0, 0, 0), (a1, 0, 0), (a1, .006, -alto * .75), ((a0 + a1) / 2, .009, -alto), (a0, .006, -alto * .75)):
                vs.append((math.sin(a) * (rx + r), .004 - math.cos(a) * (ry + r), z + dz))
            fs.append(tuple(range(base, base + 5)))
            ts += [.35 + .6 * ((i * 7 + j * 3) % 5) / 4] * 5
    f.add('lamelas', (vs, fs, ts), mat, 'chest', False)
    f.add('gorjal', _loft([(T * .90, x * .80, .080 * b, .004), (T * .92, x * .84, .086 * b, .004), (T * .98, x * .74, .076 * b, .004), (T * 1.05, .05 * b, .052 * b, .004)], 20, tint=.7), 'brass', 'chest')
    for k in 'LR':      # las hombreras, de tres launas
        rs = []
        for i in range(3):
            z, r = (.034 - i * .034) * b, (.046 + .005 * i) * b
            rs += [(z, r, r * 1.05, 0, 0, .95), (z - .029 * b, r + .006, r * 1.05 + .006, 0, 0, .6), (z - .031 * b, r - .002, r, 0, 0, 0.0)]
        f.add('hombrera', _loft([(.048 * b, .02 * b, .02 * b, 0, 0, .9)] + rs, 16), mat, 'upper' + k)


def catafracto(f):
    """El jinete acorazado: coraza de laminillas sobre cota, casco con penacho, capa corta y lanza larga con gallardete."""
    f.leggings('mail')
    f.boots('boot', .30)
    f.greaves('iron')
    f.long_sleeves('mail')
    f.mail(True, 0.0)
    f.bracers('iron')
    f.skirt('team', .50, 'trim')
    f.add('faldar', f._mesh_tint(_loft([(.03 - (f.leg * .30 + .03) * i / 5, (.100 + .026 * i / 5) * f.b, (.089 + .023 * i / 5) * f.b) for i in range(6)], 32), 32), 'mail', 'pelvis', skin=True)
    lamelar(f)
    f.belt(pouch=False)
    f.beard()
    f.helm_conical()
    h, z = f.hh, f._hz
    # El penacho: un mechón que nace en la punta del casco y cae hacia atrás.
    pl = []
    for i in range(7):
        a = (i - 3) * .16
        p = [Vector((0, .01 * h, z(1.26))), Vector((math.sin(a) * .16 * h, .16 * h, z(1.55 - .03 * abs(i - 3)))), Vector((math.sin(a) * .45 * h, .52 * h, z(1.42 - .05 * abs(i - 3)))), Vector((math.sin(a) * .6 * h, .78 * h, z(1.10)))]
        r = (.05 * h, .085 * h, .075 * h, .015 * h)
        pl += [_bar(p[q], p[q + 1], r[q], r[q + 1], 6, .4 + .5 * (i % 2)) for q in range(3)]
    f.add('penacho', _join(pl), 'team', 'head')
    f.cape('team', .40)
    f.spear(down=.36, up=.66, r=.0135)
    # El gallardete: dos puntas, detrás de la moharra.
    u = .62
    vs = [(0, 0, u), (.012, .07, u - .01), (-.008, .17, u - .02), (0, .10, u - .06), (-.008, .16, u - .11), (.012, .07, u - .125), (0, 0, u - .13)]
    f.add('gallardete', (vs, [(0, 1, 5, 6), (1, 3, 5), (1, 2, 3), (3, 4, 5)], [.8] * 7), 'team', 'heldR', False)
    f.style = 'spear'


def arquero(f):
    """El arquero de la estepa: sin armadura; gorro de fieltro con vuelta de piel, túnica del dueño, arco y aljaba."""
    f.leggings('hide')
    f.boots('boot', .50)
    f.long_sleeves('linen')
    f.bracers('leather')
    f.tunic('team', .50, trim='trim')
    f.belt(pouch=True, knife=True)
    f.hair_cap()
    f.beard()
    h, z = f.hh, f._hz
    f.add('gorro', _loft([(z(.66), .42 * h, .45 * h, .02 * h, 0, .2), (z(.80), .45 * h, .48 * h, .02 * h), (z(1.0), .36 * h, .39 * h, .04 * h, 0, .8), (z(1.2), .19 * h, .20 * h, .09 * h, 0, .9), (z(1.34), .05 * h, .05 * h, .15 * h, 0, 1.0)], 18), 'leather', 'head')
    f.add('vuelta', _join([_orb(.115 * h, (math.sin(a) * .43 * h, .02 * h - math.cos(a) * .46 * h, z(.72)), (1, 1, 1.05), 7, 5, .35 + .6 * (i % 2)) for i, a in enumerate(TAU * q / 18 for q in range(18))]), 'fur', 'head')
    f.quiver()
    f.make_bow(.215)
    for o in f.bone['heldL'].children:      # madera oscura: la clara se pierde contra la crin
        if o.name.startswith('bow') and not o.name.startswith('bowgrip'):
            o.data.materials[0] = f.m('boot')
            o.scale = (1.35, 1, 1)
    f.style = 'bow'


# Las poses a caballo que hacían falta: `figure.POSES` admite más, y así no se toca `figure.py`.
def _ronda_lanza(f, t):
    """Al paso, con la lanza casi de pie y las riendas en la izquierda."""
    return dict(R=(-.34, -.34, -.52), aimR=((-.06, -.40, 1), (0, -1, -.4)), L=(-.24, -.74, -.52), lean=.0, blow=.10)


def _ronda_arco(f, t):
    """El arco por fuera, en la izquierda, y las riendas en la derecha."""
    return dict(L=(.34, -.80, -.16), aimL=((.12, -.22, 1), (.12, -1, -.2)), R=(.22, -.74, -.52), lean=.02, blow=.10)


def _carga(f, t):
    """El golpe de lanza: el de `attack`, con la lanza por fuera del cuello y el gallardete colgando."""
    p = figure.POSES['attack'](f, t)
    p.update(R=(-.34, *p['R'][1:]), aimR=((.03, -1, -.10), (0, 0, 1)))
    return p


figure.POSES.update(carga=_carga, ronda_lanza=_ronda_lanza, ronda_arco=_ronda_arco)


# ── Los modelos ──

def construir(unidad, prop):
    """Monta la escena de una unidad y devuelve (root, poner(acción))."""
    S.reset()
    S.setup(W, H, OX, OY, samples=48)
    sun = bpy.data.objects['sun'].data
    sun.energy, sun.color = 4.6, (1.0, 0.93, 0.8)
    bpy.data.objects['fill'].data.energy = 0.5
    if unidad == 'RAM':
        A = engine.Ariete()
        return A.root, lambda a: A.pose()
    if unidad == 'CARAVAN':
        V = engine.Caravana()
        return V.root, lambda a: V.pose()
    if unidad not in ('CATAPHRACT', 'HORSE_ARCHER'):
        f = figure.make(unidad, prop)
        return f.root, lambda a: f.pose('idle')
    lanza = unidad == 'CATAPHRACT'
    M = mount.Montura('guerra' if lanza else 'ligero', 'barda' if lanza else 'manta', escala(prop))
    f = figure.Figure(prop)
    (catafracto if lanza else arquero)(f)
    M.montar(f)

    def poner(a):
        M.pose(mount.reposo())
        if a == 'reposo':
            f.pose('ronda_lanza' if lanza else 'ronda_arco')
            M.riendas_a(f.bone['handL' if lanza else 'handR'].matrix_world.translation)
        elif lanza:
            f.pose('carga', 1.0)
            M.riendas_a(f.bone['handL'].matrix_world.translation)
        else:
            f.pose('shoot', 0.0)
            M.riendas_a()       # las dos manos, en el arco: las riendas, anudadas en la cruz
    return M.root, poner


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
