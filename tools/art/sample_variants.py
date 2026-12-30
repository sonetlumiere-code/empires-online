"""Las hojas de «las casas distintas y el repaso de la ciudad» (SPEC-BUILDING-VARIANTS), con los atlas publicados.

    blender -b -P tools/art/sample_variants.py -- [casas] [ciudad]

Sin nombres de hoja, las dos. Escribe en tools/art/out/samples-e53/, a densidad 2 y a la mitad (`.half`, lo que ve una
pantalla normal a zoom 1). `casas`: las cinco vistas, enteras, dañadas y en ruinas. `ciudad`: la ciudad amurallada con
los ocho huecos llenos, entera, y dañada y ajena. Las muestras con las que se decidió la spec se hicieron con bocetos
que ya no existen: los modelos son los de `models/houses.py`, `models/town.py` y `models/patina.py`.
"""
import os
import sys
import types

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import pack  # noqa: E402
import samples as SM  # noqa: E402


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
SM.OUT = os.path.join(HERE, 'out', 'samples-e53')  # sample_decor lo deja en su carpeta
ALPHA = 0.45  # SHADOW_ALPHA de apps/web/src/render/scene.ts
VIEWS = (('house', 'La de siempre'), ('houseTurned', 'La de siempre, girada'), ('houseGallery', 'De corredor'), ('houseVine', 'De la parra'), ('houseDovecote', 'Del palomar'))
ATLAS = {'houseTurned': 'house', 'houseGallery': 'house-variants', 'houseVine': 'house-variants', 'houseDovecote': 'house-variants',
         'wallBack': 'wall-2', 'wallFront': 'wall-4'}


def image(kind, state='ok'):
    return SM.pilot(ATLAS.get(kind, kind), f'img.building.{kind}.{state}')


def scene(w, h, cx, cy, earth=None):
    return SD.Scene(w, h, cx, cy, SD.land(lambda x, y: None), earth)


def houses():
    step, rows = 400, []
    for state, h, foot in (('ok', 380, 280), ('worn', 380, 280), ('ruin', 340, 240)):
        w = step * len(VIEWS)
        sc = scene(w, h, w // 2, foot)
        for i, (kind, _) in enumerate(VIEWS):
            off = (i * step + step / 2 - 20 - sc.cx) / 64
            sc.put(image(kind, state), off / 2, -off / 2)
            sc.unit(SD.unit('villager'), off / 2 - 1.35, -off / 2 + 0.85)
        rgb = sc.render(alpha=ALPHA)
        for i, (_, text) in enumerate(VIEWS):
            SD.write(rgb, text, i * step + 12, 10, 22)
        rows.append(rgb)
    SM.save('casas', SD.join(rows, 0))


# Los ocho huecos, con los ejes del modelo (-X y -Y, hacia el espectador).
SLOTS = [('house', 2.5, 2.5), ('houseVine', 2.5, 0.0), ('houseGallery', 0.0, 2.5), ('houseDovecote', -2.5, 0.0), ('houseTurned', -2.5, -2.5),
         ('market', -2.5, 2.5), ('workshop', 2.5, -2.5), ('castle', 0.0, -2.5)]


def city():
    out = []
    for title, state, team in (('Entera, propia', 'ok', 'blue'), ('Dañada, ajena', 'worn', 'red')):
        color = pack.TEAM[team]
        sc = scene(1240, 820, 610, 480, earth=7)
        sc.put(image('wallBack', state), 0, 0, 0.1, color)
        sc.put(image('wallFront', state), 0, 0, -0.1, color)
        sc.put(image('city'), 0, 0, 0, color)
        for kind, x, y in SLOTS:
            sc.put(image(kind, state), x, y, (x + y) * 0.01, color)
        sc.render(alpha=ALPHA)
        sc.label(title)
        out.append(np.asarray(sc.rgb))
    SM.save('ciudad', SD.join(out, 1))


SHEETS = {'casas': houses, 'ciudad': city}


def main():
    args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    wrong = [a for a in args if a not in SHEETS]
    if wrong:
        raise SystemExit(f'Hojas desconocidas: {wrong}; las hay: {list(SHEETS)}')
    os.makedirs(SM.OUT, exist_ok=True)
    for name in args or list(SHEETS):
        SHEETS[name]()
        print('HECHA', name)


main()
