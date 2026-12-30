"""Entrada de la herramienta de arte (ADR-054). Se lanza con Blender sin interfaz:

    blender -b -P tools/art/render.py -- [--only decor] [--building castle wall …] [--unit villager warrior …]
                                              [--ground grass water …] [--calibrate]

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
# Los adornos (SPEC-FOREST-DECOR §4.1, §4.3 y §4.4), los mismos nombres que pide el cliente.
DECOR_NAMES = [f'img.decor.{group}.{v}' for group, n in (('tree', 6), ('stump', 2), ('meadow', 11), ('rock', 2), ('rubble', 2), ('peak', 2)) for v in range(n)]

# Las unidades (SPEC-UNIT-SPRITES): id del atlas → (módulo, tipo del protocolo). Cada módulo da
# `SOURCE` (su ruta en el repo) y `generate(unit_type, dirs=None, anims=None)`, que devuelve
# (fotogramas, filas de la hoja) como `villager.generate`, con los nombres
# `img.unit.<TIPO>.<dir>.<anim>.<i>` y las animaciones y fotogramas de UNIT_FRAMES.
UNITS = {
    'villager': ('models.unit_foot', 'VILLAGER'),
    'warrior': ('models.unit_foot', 'WARRIOR'),
    'legionary': ('models.unit_foot', 'LEGIONARY'),
    'berserker': ('models.unit_foot', 'BERSERKER'),
    'cataphract': ('models.unit_mounted', 'CATAPHRACT'),
    'horse_archer': ('models.unit_mounted', 'HORSE_ARCHER'),
    'ram': ('models.unit_engines', 'RAM'),
    'caravan': ('models.unit_engines', 'CARAVAN'),
}
UNIT_DIRS = ['s', 'sw', 'w', 'nw', 'n']
_FIGHTER = {'idle': 1, 'walk': 8, 'attack': 8, 'die': 6}
# Lo mismo que IMAGE_UNIT_FRAMES de apps/web/src/render/art/imageNames.ts (RN-LOOK-008): el
# test de los ficheros de public/art falla si un atlas no trae todos los nombres de su tipo.
UNIT_FRAMES = {
    'VILLAGER': {'idle': 1, 'walk': 8, 'carry': 8, 'carry_stone': 8, 'work': 8, 'work_pick': 8, 'die': 6},
    'WARRIOR': _FIGHTER, 'LEGIONARY': _FIGHTER, 'BERSERKER': _FIGHTER, 'CATAPHRACT': _FIGHTER, 'HORSE_ARCHER': _FIGHTER,
    'RAM': {'idle': 1, 'walk': 4, 'attack': 6, 'die': 4},
    # Sin caída: el servidor nunca manda DEAD para una caravana (llega, se captura o se pierde: REMOVED).
    'CARAVAN': {'idle': 1, 'walk': 8},
}
CONTACT_UNITS = os.path.join(HERE, 'out', 'contact-e49')

# Los edificios (SPEC-CITY-SCALE, SPEC-BUILDING-SPRITES): id del atlas → (módulo, su ruta en el
# repo). Cada módulo da `generate(atlas_id)`, que devuelve (fotogramas, lado de la huella en
# tiles) con los nombres de BUILDING_NAMES; un fotograma puede llevar `flag`, el punto de la enseña.
BUILDINGS = {
    'house': ('models.town', 'tools/art/models/town.py'),
    'house-variants': ('models.houses', 'tools/art/models/houses.py'),
    'market': ('models.town', 'tools/art/models/town.py'),
    'city': ('models.town', 'tools/art/models/town.py'),
    'castle': ('models.castle', 'tools/art/models/castle.py'),
    'workshop': ('models.workshop', 'tools/art/models/workshop.py'),
    'wall': ('models.wall', 'tools/art/models/wall.py'),
}
BUILDING_STATES = ['site', 'site2', 'site3', 'ok', 'worn', 'ruin']
# Lo mismo que pide el cliente (imageNames.ts): la muralla, sus dos mitades en cada estado.
BUILDING_NAMES = {
    **{k: [f'img.building.{k}.{s}' for s in BUILDING_STATES] for k in ('market', 'castle', 'workshop')},
    # La de siempre, también girada (Q2).
    'house': [f'img.building.house.{s}' for s in BUILDING_STATES] + [f'img.building.houseTurned.{s}' for s in ('ok', 'worn', 'ruin')],
    # En obras se ve la casa de siempre: las nuevas no traen esos estados (RN-LOOK-036).
    'house-variants': [f'img.building.{h}.{s}' for h in ('houseGallery', 'houseVine', 'houseDovecote') for s in ('ok', 'worn', 'ruin')],
    'city': ['img.building.city.ok'],
    'wall': [f'img.building.{half}.{s}' for half in ('wallBack', 'wallFront') for s in BUILDING_STATES],
}
CONTACT_BUILDINGS = os.path.join(HERE, 'out', 'contact-e50')
CONTACT_GROUND = os.path.join(HERE, 'out', 'contact-e51')


def provenance(source):
    return {
        'source': source,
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
        done[atlas_id] = provenance('tools/art/models/town.py')
        if sheets:
            samples.contact(os.path.join(HERE, 'out', 'atlas-e48', 'contact'), atlas_id, atlas, meta, f)
        kb = os.path.getsize(os.path.join(out, atlas_id + '.png')) / 1000
        print(f'ATLAS {atlas_id}: {len(frames)} fotogramas, {meta["width"]}x{meta["height"]}, {kb:.0f} KB, {time.time() - t:.0f} s')
        for n, e in meta['frames'].items():
            print(f'  {n}: {e["w"] / 2:.0f}x{e["h"] / 2:.0f} de escena, ancla ({e["ax"]}, {e["ay"]}) px')
    pack.write_index(out, done)


def units(ids, out, sheets, dirs, anims):
    """Los atlas de las unidades (SPEC-UNIT-SPRITES §4.6): uno por tipo, o varios si no cabe."""
    import importlib
    import json
    os.makedirs(out, exist_ok=True)
    os.makedirs(CONTACT_UNITS, exist_ok=True)
    partial = bool(dirs or anims)
    for atlas_id in ids:
        t = time.time()
        module, unit_type = UNITS[atlas_id]
        mod = importlib.import_module(module)
        frames, rows = mod.generate(unit_type, dirs=dirs, anims=anims)
        if not partial:
            want = {f'img.unit.{unit_type}.{d}.{a}.{i}' for d in UNIT_DIRS for a, n in UNIT_FRAMES[unit_type].items() for i in range(n)}
            got = {f.name for f in frames}
            if got != want:
                raise RuntimeError(f'{atlas_id}: sobran {sorted(got - want)[:5]} y faltan {sorted(want - got)[:5]}')
        parts = pack.pack_split(frames, atlas_id + ('-prueba' if partial else ''), lambda name: name.split('.')[3])
        total = 0
        for part_id, atlas, meta in parts:
            if not partial:
                # Con paleta de 256 colores: un tercio del peso, sin diferencia a la vista (Q5).
                pack.write_atlas(out, part_id, atlas, meta, palette=True)
                total += os.path.getsize(os.path.join(out, part_id + '.png'))
            if sheets:
                mine = [[c for c in r if (c[0] if isinstance(c, tuple) else c) in meta['frames']] for r in rows]
                mine = [r for r in mine if r]
                base = os.path.join(CONTACT_UNITS, part_id)
                pack.contact_sheet(base + '.png', atlas, meta, mine)
                for team, color in pack.TEAM.items():
                    pack.contact_sheet(f'{base}-mask-{team}.png', atlas, meta, mine, tint=color, scales=(1, 3), half=False)
        if not partial:
            ids_now = [p[0] for p in parts]
            # Las partes que el tipo tenía y ya no necesita se retiran del índice y del disco.
            index = os.path.join(out, 'index.json')
            stale = []
            if os.path.exists(index):
                with open(index) as f:
                    stale = [a['id'] for a in json.load(f).get('atlases', []) if a.get('unitType') == unit_type and a['id'] not in ids_now]
            for old_id in stale:
                for ext in ('.png', '.json'):
                    if os.path.exists(os.path.join(out, old_id + ext)):
                        os.remove(os.path.join(out, old_id + ext))
            pack.write_index(out, {i: provenance(mod.SOURCE) for i in ids_now}, extra={i: {'unitType': unit_type} for i in ids_now}, drop=stale)
        sizes = ', '.join(f'{m["width"]}x{m["height"]}' for _, _, m in parts)
        print(f'ATLAS {atlas_id}: {len(frames)} fotogramas en {len(parts)} atlas ({sizes}), {total / 1000:.0f} KB, {time.time() - t:.0f} s')


def buildings(ids, out, sheets):
    """Los atlas de los edificios: uno por edificio, o varios si no cabe, con paleta de 256 colores (Q6)."""
    import importlib
    import json
    import samples
    os.makedirs(out, exist_ok=True)
    for atlas_id in ids:
        t = time.time()
        module, source = BUILDINGS[atlas_id]
        frames, f = importlib.import_module(module).generate(atlas_id)
        got, want = {fr.name for fr in frames}, set(BUILDING_NAMES[atlas_id])
        if got != want:
            raise RuntimeError(f'{atlas_id}: sobran {sorted(got - want)[:5]} y faltan {sorted(want - got)[:5]}')
        parts = pack.pack_split(frames, atlas_id, lambda name: name)
        total = 0
        for part_id, atlas, meta in parts:
            pack.write_atlas(out, part_id, atlas, meta, palette=True)
            total += os.path.getsize(os.path.join(out, part_id + '.png'))
            if sheets:
                samples.contact(CONTACT_BUILDINGS, part_id, atlas, meta, f)
        ids_now = [p[0] for p in parts]
        # Las partes que el edificio tenía y ya no necesita se retiran del índice y del disco.
        index = os.path.join(out, 'index.json')
        stale = []
        if os.path.exists(index):
            with open(index) as fh:
                stale = [a['id'] for a in json.load(fh).get('atlases', [])
                         if a['id'].startswith(atlas_id + '-') and a['id'][len(atlas_id) + 1:].isdigit() and a['id'] not in ids_now]
        for old_id in stale:
            for ext in ('.png', '.json'):
                if os.path.exists(os.path.join(out, old_id + ext)):
                    os.remove(os.path.join(out, old_id + ext))
        pack.write_index(out, {i: provenance(source) for i in ids_now}, drop=stale)
        sizes = ', '.join(f'{m["width"]}x{m["height"]}' for _, _, m in parts)
        print(f'ATLAS {atlas_id}: {len(frames)} fotogramas en {len(parts)} atlas ({sizes}), {total / 1000:.0f} KB, {time.time() - t:.0f} s')
        for _, _, meta in parts:
            for n, e in meta['frames'].items():
                flag = f', enseña en ({e["fx"]}, {e["fy"]})' if 'fx' in e else ''
                print(f'  {n}: {e["w"] / 2:.0f}x{e["h"] / 2:.0f} de escena, ancla ({e["ax"]}, {e["ay"]}) px{flag}')


def ground_textures(kinds, out, sheets):
    """Las texturas del suelo (SPEC-GROUND §4.1): un WebP con pérdida por terreno y su fila en `ground` del índice."""
    import ground
    os.makedirs(out, exist_ok=True)
    done, total = {}, 0
    for kind in kinds:
        t = time.time()
        rgb = ground.texture(kind)
        path = os.path.join(out, f'ground-{kind}.webp')
        ground.write_webp(path, rgb)
        done[kind] = ground.read(path)
        m = ground.check(kind, rgb, done[kind])
        size = os.path.getsize(path)
        total += size
        print(f'SUELO {kind}: {ground.SIZE}x{ground.SIZE}, {size / 1000:.1f} KB, tono medio {m["mean"]}, contraste {m["contrast"]:.1f},'
              f' error {m["error"]:.1f} (medio {m["drift"]:.2f}), costura x {m["seam_x"]:.2f} y {m["seam_y"]:.2f}, {time.time() - t:.0f} s')
    pack.write_ground_index(out, {k: provenance(ground.SOURCE) for k in done}, ground.SIZE)
    if sheets:
        ground.sheets(CONTACT_GROUND, done)
    print(f'SUELO total: {len(done)} texturas, {total / 1000:.0f} KB, calidad {ground.QUALITY}')


def decor(out, sheets):
    """El atlas de los adornos (SPEC-FOREST-DECOR): árboles, tocones, prado, rocas, cascotes y peñascos, en una sola
    imagen y con paleta de 256 colores. Su procedencia nombra el módulo principal, el de los árboles."""
    from models import meadow, rocks, trees
    t = time.time()
    frames, rows = [], []
    for module in (trees, meadow, rocks):
        f, r = module.generate()
        frames += f
        rows += r
    got = [f.name for f in frames]
    if got != DECOR_NAMES:
        raise RuntimeError(f'decor: da {got} y debe dar {DECOR_NAMES}')
    atlas, meta = pack.pack(frames, 'decor.png')
    pack.write_atlas(out, 'decor', atlas, meta, palette=True)
    pack.write_index(out, {'decor': provenance(trees.SOURCE)})
    if sheets:
        pack.contact_sheet(os.path.join(CONTACT, 'decor.png'), atlas, meta, rows)
    size = os.path.getsize(os.path.join(out, 'decor.png'))
    print(f'ATLAS decor: {len(frames)} fotogramas, {meta["width"]}x{meta["height"]}, {size} bytes, {time.time() - t:.0f} s')
    for n, e in meta['frames'].items():
        print(f'  {n}: {e["w"]}x{e["h"]} px, ancla ({e["ax"]}, {e["ay"]}); sombra {e["shadow"]["w"]}x{e["shadow"]["h"]}')


def repalette(ids, out):
    """Pasa a paleta los PNG de atlas ya generados, sin volver a generarlos (los deja igual si ya la tienen)."""
    for atlas_id in ids:
        path = os.path.join(out, atlas_id + '.png')
        with open(path, 'rb') as f:
            if f.read(26)[25] == 3:
                print(f'PALETA {atlas_id}: ya la tiene')
                continue
        before = os.path.getsize(path)
        img = bpy.data.images.load(path, check_existing=False)
        img.colorspace_settings.name = 'Non-Color'
        w, h = img.size
        a = np.array(img.pixels[:], dtype=np.float32).reshape(h, w, 4)[::-1]
        bpy.data.images.remove(img)
        rgba = np.round(a * 255.0).astype(np.uint8)
        pack.write_png_indexed(path, *pack.quantize(rgba))
        print(f'PALETA {atlas_id}: {before / 1000:.0f} KB -> {os.path.getsize(path) / 1000:.0f} KB')


def main():
    argv = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', choices=['decor'], action='append')
    ap.add_argument('--building', nargs='*', choices=sorted(BUILDINGS), help='los atlas de los edificios, con paleta (todos, sin nada)')
    ap.add_argument('--unit', nargs='*', choices=sorted(UNITS), help='los atlas de las unidades (todas, sin nada)')
    ap.add_argument('--ground', nargs='*', help='las texturas del suelo, en WebP (todas, sin nada): grass, dry, forest, earth, hill, mountain, sand, water')
    ap.add_argument('--palette', nargs='+', help='pasa a paleta de 256 colores estos atlas ya generados (ids del índice)')
    ap.add_argument('--calibrate', action='store_true')
    ap.add_argument('--no-sheets', action='store_true')
    ap.add_argument('--dirs', help='sólo estas direcciones (prueba rápida de una unidad: no escribe el atlas), separadas por comas')
    ap.add_argument('--anims', help='sólo estas animaciones (prueba rápida de una unidad: no escribe el atlas)')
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
    if args.palette:
        repalette(args.palette, out)
        return
    if args.building is not None:
        buildings(args.building or list(BUILDINGS), out, not args.no_sheets)
        return
    if args.unit is not None:
        units(args.unit or list(UNITS), out, not args.no_sheets, args.dirs.split(',') if args.dirs else None,
              args.anims.split(',') if args.anims else None)
        return
    if args.ground is not None:
        import ground
        bad = sorted(set(args.ground) - set(ground.KINDS))
        if bad:
            ap.error(f'no hay textura del suelo {", ".join(bad)}')
        ground_textures(args.ground or list(ground.KINDS), out, not args.no_sheets)
        return
    os.makedirs(out, exist_ok=True)
    os.makedirs(CONTACT, exist_ok=True)
    # Los modelos del piloto ya no se generan: el aldeano (models/villager.py) lo sustituye `--unit villager`; la casa
    # (models/house.py), `--building house`; y los adornos (models/tree.py), models/trees.py.
    decor(out, not args.no_sheets)


if __name__ == '__main__':
    main()
