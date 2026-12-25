"""Las muestras de las monturas y las máquinas (E49): caballo, catafracto, arquero a caballo, ariete y caravana.

    blender -b -P tools/art/sample_mounts.py -- [monturas maquinas escala] [--solo catafracto ariete] [--dirs s w]

Va todo a tools/art/out/samples-e49/. Cada recorte se guarda en out/tmp/e49/; con `--cache` se reutilizan los que no se
piden en `--solo`. Con `--solo` o `--dirs` y sin hoja, sólo una tira de prueba (`prueba-monturas.png`).
"""
import argparse
import os
import pickle
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy
import numpy as np

import pack
import samples
import scene as S
from models import engine, mount

OUT = os.path.join(HERE, 'out', 'samples-e49')
CACHE = os.path.join(HERE, 'out', 'tmp', 'e49')
DIRS = ['s', 'sw', 'w', 'nw', 'n']
NOMBRE_DIR = {'s': 'sur', 'sw': 'suroeste', 'w': 'oeste', 'nw': 'noroeste', 'n': 'norte'}
MODELOS = {
    'caballo': ('Caballo con silla', 'andar'), 'catafracto': ('Catafracto', 'andar'), 'arquero': ('Arquero a caballo', 'andar'),
    'ariete': ('Ariete', 'golpe'), 'caravana': ('Caravana', 'andar'),
}
W, H, OX, OY = 320, 290, 140, 180
FASE = .88      # el fotograma del paso que se enseña


def construir(modelo):
    """Monta la escena de un modelo y devuelve (root, poner_pose)."""
    S.reset()
    S.setup(W, H, OX, OY, samples=48)
    # La misma luz que los edificios de E48 (`town.sprite`).
    sun = bpy.data.objects['sun'].data
    sun.energy, sun.color = 4.6, (1.0, 0.93, 0.8)
    bpy.data.objects['fill'].data.energy = 0.5
    if modelo == 'ariete':
        A = engine.Ariete()
        return A.root, lambda a: A.pose(1.0 if a == 'golpe' else 0.0)
    if modelo == 'caravana':
        V = engine.Caravana()
        return V.root, lambda a: V.pose(FASE if a == 'andar' else None)
    tipo, arreo, arma = {'caballo': ('ligero', 'silla', None), 'catafracto': ('guerra', 'barda', 'lanza'), 'arquero': ('ligero', 'manta', 'arco')}[modelo]
    M = mount.Montura(tipo, arreo)
    if arma:
        mount.maniqui(M, arma)
    return M.root, lambda a: M.pose(mount.paso(FASE) if a == 'andar' else mount.reposo())


SPR = {}


def generar(modelo, dirs, usar=False):
    todo = [(modelo, a, d) for a in ('reposo', MODELOS[modelo][1]) for d in dirs]
    if usar and all(os.path.exists(os.path.join(CACHE, '.'.join(k))) for k in todo):
        for k in todo:
            with open(os.path.join(CACHE, '.'.join(k)), 'rb') as f:
                SPR[k] = pickle.load(f)
        return
    t0 = time.time()
    root, poner = construir(modelo)
    t1, ult = time.time(), None
    for k in todo:
        _, a, d = k
        if a != ult:
            poner(a)
            ult = a
        S.face(root, d)
        color = S.render_color()
        sombra = S.render_shadow()
        SPR[k] = (samples._cut(sombra, (OX, OY)), samples._cut(color, (OX, OY)), samples._cut(S.render_mask(color), (OX, OY)))
        for c in (color, sombra):
            e = c[..., 3]
            if e[0].any() or e[-1].any() or e[:, 0].any() or e[:, -1].any():
                print('AVISO: recorte cortado', k)
        with open(os.path.join(CACHE, '.'.join(k)), 'wb') as f:
            pickle.dump(SPR[k], f)
        dx, dy, c = SPR[k][1]
        h, w = c.shape[:2]
        print(f'MEDIDA {".".join(k)}: {w}x{h} px; sale del tile izq {max(0, -dx - 64)} der {max(0, dx + w - 64)} abajo {max(0, dy + h - 32)}; máscara {100 * SPR[k][2][2][..., 3].sum() / c[..., 3].sum():.0f} %')
    print(f'TIEMPO {modelo}: montar {t1 - t0:.1f} s, {(time.time() - t1) / len(todo):.2f} s por fotograma (tres pases)')


_txt = {}


def rotulo(rgb, texto, x, y, size):
    if (texto, size) not in _txt:
        _txt[texto, size] = samples.text_image(texto, size)
    a = _txt[texto, size]
    h, w = a.shape
    rgb[y:y + h + 10, x:x + w + 16] *= .32
    r = rgb[y + 5:y + 5 + h, x + 8:x + 8 + w]
    k = a[:r.shape[0], :r.shape[1], None]
    r[:] = r * (1 - k) + k


def celda(k, equipo, w, h, cy, texto):
    sh = samples.Sheet(w, h, w // 2, cy)
    sh.grid(True)
    sh.outline(-.5, .5, -.5, .5, alpha=.8)
    sh.put(SPR[k], 0, 0)
    rgb = sh.finish(pack.TEAM[equipo])
    for i, t in enumerate(texto.split('|')):
        rotulo(rgb, t, 6, 6 + 28 * i, 15)
    return rgb


def guardar(nombre, rgb, x3=True):
    samples.OUT = OUT
    samples.save(nombre, rgb)
    if x3:
        a = np.clip(np.rint(rgb * 255), 0, 255).astype(np.uint8).repeat(3, 0).repeat(3, 1)
        pack.write_png(os.path.join(OUT, nombre + '.x3.png'), np.dstack([a, np.full(a.shape[:2], 255, np.uint8)]))


def hoja(nombre, modelos, rojos, w, h, cy):
    """Una fila por modelo: cinco direcciones en reposo y las cinco del movimiento. La última fila, en rojo."""
    filas = []
    for m in modelos:
        tit, mov = MODELOS[m]
        filas.append(np.concatenate([celda((m, a, d), 'blue', w, h, cy, (f'{tit} · ' + {'reposo': 'reposo', 'andar': 'al paso', 'golpe': 'golpe'}[a] + '|' if d == 's' else '') + NOMBRE_DIR[d])
                                     for a in ('reposo', mov) for d in DIRS], axis=1))
    filas.append(np.concatenate([celda((m, a, d), 'red', w, h, cy, (f'{MODELOS[m][0]} · en rojo|' if d == 's' else '') + NOMBRE_DIR[d]) for m, a in rojos for d in DIRS], axis=1))
    guardar(nombre, np.concatenate(filas, axis=0))


def escala():
    """La casa de E48, el aldeano del piloto y las cinco figuras, como las compone el cliente."""
    sh = samples.Sheet(1180, 720, 540, 370)
    sh.grid(True)
    v = 'img.unit.VILLAGER.'
    sh.put(samples.pilot('house', 'img.building.house.ok'), 1.5, 1.5)
    pon = [(('catafracto', 'reposo', 'sw'), -1, 1), (('arquero', 'andar', 's'), -2, -1), (('ariete', 'reposo', 'sw'), 1, -2), (('caravana', 'andar', 'w'), -4, 1),
           (('catafracto', 'andar', 'w'), -1, 4), (('arquero', 'reposo', 'nw'), 3, -3), (('caballo', 'reposo', 's'), -3, -3), (('ariete', 'reposo', 'n'), 4, -1)]
    for k, x, y in pon:
        sh.outline(x - .5, x + .5, y - .5, y + .5, alpha=.7)
        sh.put(SPR[k], x, y)
    for n, x, y in (('s.idle.0', 0, -1), ('sw.walk.2', -2, 0), ('s.idle.0', -3, -1), ('w.idle.0', 0, -2)):
        sh.outline(x - .5, x + .5, y - .5, y + .5, alpha=.35)
        sh.put(samples.pilot('villager', v + n), x, y)
    rgb = sh.finish()
    rotulo(rgb, 'Escala: casa de E48, aldeano del piloto y las monturas y máquinas (cada una, en su tile)', 14, 12, 22)
    guardar('escala-monturas', rgb, x3=False)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('hojas', nargs='*')
    ap.add_argument('--solo', nargs='*', default=[])
    ap.add_argument('--dirs', nargs='*', default=DIRS)
    ap.add_argument('--cache', action='store_true')
    a = ap.parse_args(sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else [])
    os.makedirs(OUT, exist_ok=True)
    os.makedirs(CACHE, exist_ok=True)
    prueba = a.solo and not a.hojas
    for m in a.solo if prueba else MODELOS:
        generar(m, a.dirs if prueba else DIRS, a.cache and m not in a.solo)
    if prueba:
        lado = 230 if {'ariete', 'caravana'} & set(a.solo) else 176
        filas = [np.concatenate([celda((m, x, d), 'blue', lado, lado, lado * 7 // 10, d) for d in a.dirs], axis=1) for m in a.solo for x in ('reposo', MODELOS[m][1])]
        rgb = np.concatenate(filas, axis=0)
        samples.OUT = OUT
        guardar('prueba-monturas', rgb, x3=False)
        n = 5 if len(a.dirs) < 3 else 2
        b = np.clip(np.rint(rgb * 255), 0, 255).astype(np.uint8).repeat(n, 0).repeat(n, 1)
        pack.write_png(os.path.join(OUT, 'prueba-monturas.x2.png'), np.dstack([b, np.full(b.shape[:2], 255, np.uint8)]))
        return
    hojas = a.hojas or ['monturas', 'maquinas', 'escala']
    if 'monturas' in hojas:
        hoja('monturas', ['caballo', 'catafracto', 'arquero'], [('catafracto', 'reposo'), ('arquero', 'reposo')], 230, 236, 158)
    if 'maquinas' in hojas:
        hoja('maquinas', ['ariete', 'caravana'], [('ariete', 'reposo'), ('caravana', 'reposo')], 260, 230, 146)
    if 'escala' in hojas:
        escala()


main()
