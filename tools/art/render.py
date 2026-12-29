"""Entrada de la herramienta de arte (ADR-054). Se lanza con Blender sin interfaz:

    blender -b -P tools/art/render.py -- [--only villager|house|decor] [--calibrate] [--no-sheets]

Genera los atlas en apps/web/public/art/ (con su fila de procedencia en index.json) y las hojas
de contactos en tools/art/out/contact/.
"""
import argparse
import datetime
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import bpy  # noqa: E402
import numpy as np  # noqa: E402

import pack  # noqa: E402
import scene  # noqa: E402

REPO = os.path.dirname(os.path.dirname(HERE))
OUT = os.path.join(REPO, 'apps', 'web', 'public', 'art')
CONTACT = os.path.join(HERE, 'out', 'contact')
SOURCES = {'villager': 'tools/art/models/villager.py', 'house': 'tools/art/models/house.py', 'decor': 'tools/art/models/tree.py'}


def provenance(atlas_id, source=None):
    return {
        'source': source or SOURCES[atlas_id],
        'tool': 'Blender ' + '.'.join(str(n) for n in bpy.app.version),
        'generatedAt': datetime.date.today().isoformat(),
        'license': 'Propio (Empires Online)',
        'thirdParty': [],
    }


def calibrate():
    """Un tile de 1 × 1 y un poste de 1 de alto en su centro: el rombo debe medir 128 × 64."""
    scene.reset()
    scene.setup(256, 256, 128, 160, samples=8)
    bpy.ops.mesh.primitive_plane_add(size=1)
    tile = bpy.context.active_object
    scene.assign(tile, scene.material('tile', '#ffffff'))
    a = scene.render_color()
    x0, y0, x1, y1 = pack.bbox(a[..., 3] > 0)
    area = a[..., 3].astype(np.float64).sum() / 255
    print(f'CALIBRACION rombo: {x1 - x0} x {y1 - y0} px con alfa > 0 (esperado 128 x 64); área {area:.0f} px² (esperado 4096);'
          f' centro en ({(x0 + x1) / 2}, {(y0 + y1) / 2}) (esperado 128, 160)')
    tile.hide_render = True
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.5))
    pole = bpy.context.active_object
    pole.scale = (0.02, 0.02, 1)
    scene.assign(pole, scene.material('pole', '#ffffff'))
    a = scene.render_color()
    x0, y0, x1, y1 = pack.bbox(a[..., 3] > 127)
    print(f'CALIBRACION poste de 1 unidad: alto {y1 - y0} px (esperado ~78 + el grosor); pie en y={y1} (esperado ~160)')
    # La sombra del poste: debe caer a la derecha.
    s = scene.render_shadow()
    sx0, sy0, sx1, sy1 = pack.bbox(s[..., 3] > 60)
    print(f'CALIBRACION sombra del poste: x {sx0}..{sx1}, y {sy0}..{sy1} (el pie en x=128: debe ir hacia la derecha)')
    os.makedirs(CONTACT, exist_ok=True)
    tile.hide_render = False
    full = scene.render_color()
    pack.write_png(os.path.join(CONTACT, 'calibration.png'), full)


def e48(only, out, sheets):
    """Los atlas de la ciudad a escala (SPEC-CITY-SCALE §4.8): casa, mercado y centro urbano."""
    import samples
    from models import town
    os.makedirs(out, exist_ok=True)
    done = {}
    for atlas_id in only or list(town.ATLASES):
        t = time.time()
        frames, f = town.generate(atlas_id)
        atlas, meta = pack.pack(frames, f'{atlas_id}.png')
        pack.write_atlas(out, atlas_id, atlas, meta)
        done[atlas_id] = provenance(atlas_id, 'tools/art/models/town.py')
        if sheets:
            samples.contact(os.path.join(HERE, 'out', 'atlas-e48', 'contact'), atlas_id, atlas, meta, f)
        kb = os.path.getsize(os.path.join(out, atlas_id + '.png')) / 1000
        print(f'ATLAS {atlas_id}: {len(frames)} fotogramas, {meta["width"]}x{meta["height"]}, {kb:.0f} KB, {time.time() - t:.0f} s')
        for n, e in meta['frames'].items():
            print(f'  {n}: {e["w"] / 2:.0f}x{e["h"] / 2:.0f} de escena, ancla ({e["ax"]}, {e["ay"]}) px')
    pack.write_index(out, done)


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', choices=['villager', 'house', 'decor'], action='append')
    ap.add_argument('--calibrate', action='store_true')
    ap.add_argument('--no-sheets', action='store_true')
    ap.add_argument('--dirs', help='sólo estas direcciones (prueba rápida del aldeano), separadas por comas')
    ap.add_argument('--anims', help='sólo estas animaciones (prueba rápida del aldeano)')
    ap.add_argument('--samples', nargs='*', help='las muestras de los edificios v2, en out/samples/ (detail, A, A2, B, D, C)')
    ap.add_argument('--e48', nargs='*', help='los atlas de la ciudad a escala: house, market, city (todos, sin nada)')
    ap.add_argument('--out', help='carpeta de los atlas (por defecto, la del juego; con --e48, tools/art/out/atlas-e48)')
    args = ap.parse_args(argv)
    if args.samples is not None:
        import samples
        samples.run(args.samples)
        return
    if args.calibrate:
        calibrate()
        return
    if args.e48 is not None:
        e48(args.e48, os.path.abspath(args.out) if args.out else os.path.join(HERE, 'out', 'atlas-e48'), not args.no_sheets)
        return
    out = os.path.abspath(args.out) if args.out else OUT
    os.makedirs(out, exist_ok=True)
    os.makedirs(CONTACT, exist_ok=True)
    todo = args.only or ['house', 'decor', 'villager']
    done = {}
    for atlas_id in todo:
        t = time.time()
        if atlas_id == 'house':
            from models import house as mod
        elif atlas_id == 'decor':
            from models import tree as mod
        else:
            from models import villager as mod
        kw = {}
        if atlas_id == 'villager' and (args.dirs or args.anims):
            kw = {'dirs': args.dirs.split(',') if args.dirs else None, 'anims': args.anims.split(',') if args.anims else None}
        frames, rows = mod.generate(**kw)
        atlas, meta = pack.pack(frames, f'{atlas_id}.png')
        partial = bool(kw)
        if not partial:
            pack.write_atlas(out, atlas_id, atlas, meta)
            done[atlas_id] = provenance(atlas_id)
        if not args.no_sheets:
            base = os.path.join(CONTACT, atlas_id + ('-prueba' if partial else ''))
            pack.contact_sheet(base + '.png', atlas, meta, rows)
            if any('mask' in e for e in meta['frames'].values()):
                for team, color in pack.TEAM.items():
                    pack.contact_sheet(f'{base}-mask-{team}.png', atlas, meta, rows, tint=color, scales=(1, 3), half=False)
        print(f'ATLAS {atlas_id}: {len(meta["frames"])} fotogramas, {meta["width"]}x{meta["height"]}, {time.time() - t:.0f} s')
    if done:
        pack.write_index(out, done)


if __name__ == '__main__':
    main()
