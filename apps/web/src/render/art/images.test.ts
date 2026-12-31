import { describe, expect, it, vi } from 'vitest';

import type { ActiveMovement } from '../../state/interpolation';
import { worldToIso } from '../iso';
import type { SceneUnit } from '../sceneData';
import { layout } from './atlas';
import { CITY_IMAGE, buildingFrontImage, buildingImage, buildingImageKinds } from './buildingArt';
import { CODE_SHEET, decorDepth, decorMesh, decorMeshes, decorOf, decorRows, planFrame, type Sheet } from './chunkMesh';
import { unitDepth } from '../unitPlace';
import { PALETTE } from './draw';
import { BUILD_MS } from './frames';
import { houseKindOf } from './houseVariant';
import { ImageCatalog, MAX_ATLAS_SIZE, parseAtlas, parseIndex, type ImageAtlas } from './imageAtlas';
import {
  CORPSE_FADE_MS,
  Corpses,
  DEFAULT_DIR8,
  FALL_MS,
  attackCycleMs,
  corpseLook,
  dir8Of,
  facing8Of,
  imageAnimOf,
  imageFrameMs,
  imageFrameOf,
  leavesCorpse,
  loadApart,
  ownerTint,
  unitImage,
} from './imageFrames';
import { IMAGES_BY_DEFAULT, ImageArtLoader, imagesEnabled, startImageArt, type ImageLoadDeps } from './imageLoad';
import {
  DIRS8,
  IMAGE_ANIMS,
  IMAGE_DIRS,
  IMAGE_HOUSES,
  IMAGE_KINDS,
  IMAGE_UNIT_FRAMES,
  TURNED_HOUSE,
  completeKinds,
  imageDirOf,
  kindOfImage,
  unitKind,
} from './imageNames';
import { UNIT_TYPES } from './units';

const T = 1_757_376_000_000;

/** Los nombres que necesita un tipo, de la lista única. */
const namesOf = (kind: string): readonly string[] => IMAGE_KINDS.get(kind) ?? [];

/**
 * Un JSON de atlas en memoria: cada nombre en su celda de una rejilla, con su máscara y su
 * sombra en celdas propias. Sin solapes y dentro de la imagen.
 */
function atlasJson(names: readonly string[], opts: { mask?: boolean; shadow?: boolean; image?: string } = {}) {
  const cell = 32;
  const perRow = Math.floor(MAX_ATLAS_SIZE / cell);
  let k = 0;
  const next = () => {
    const at = { x: (k % perRow) * cell, y: Math.floor(k / perRow) * cell };
    k++;
    return at;
  };
  const frames: Record<string, unknown> = {};
  for (const name of names) {
    const f: Record<string, unknown> = { ...next(), w: 20, h: 30, ax: 10, ay: 26 };
    if (opts.mask) f.mask = next();
    if (opts.shadow) f.shadow = { ...next(), w: 24, h: 10, ax: 4, ay: 6 };
    frames[name] = f;
  }
  return { version: 1, image: opts.image ?? 'fixture.png', width: MAX_ATLAS_SIZE, height: Math.max(cell, Math.ceil(k / perRow) * cell), resolution: 2, frames };
}

const parsed = (raw: unknown): ImageAtlas => {
  const p = parseAtlas(raw);
  if (!p.ok) throw new Error(p.errors.join('\n'));
  return p.value;
};

const VILLAGER = unitKind('VILLAGER');

describe('los nombres de las imágenes (SPEC-WORLD-SPRITES §4.6, §4.7, §4.9)', () => {
  it('RN-LOOK-015: las ocho unidades tienen imágenes, cada una con sus fotogramas por dirección (SPEC-UNIT-SPRITES §4.3)', () => {
    const perDir: Record<string, Record<string, number>> = {
      VILLAGER: { idle: 1, walk: 8, carry: 8, carry_stone: 8, work: 8, work_pick: 8, die: 6 },
      WARRIOR: { idle: 1, walk: 8, attack: 8, die: 6 },
      LEGIONARY: { idle: 1, walk: 8, attack: 8, die: 6 },
      BERSERKER: { idle: 1, walk: 8, attack: 8, die: 6 },
      CATAPHRACT: { idle: 1, walk: 8, attack: 8, die: 6 },
      HORSE_ARCHER: { idle: 1, walk: 8, attack: 8, die: 6 },
      RAM: { idle: 1, walk: 4, attack: 6, die: 4 },
      CARAVAN: { idle: 1, walk: 8 },
    };
    expect(Object.keys(perDir).sort()).toEqual([...UNIT_TYPES].sort());
    for (const type of UNIT_TYPES) {
      const want = IMAGE_DIRS.flatMap((d) =>
        Object.entries(perDir[type]!).flatMap(([a, n]) => Array.from({ length: n }, (_, i) => `img.unit.${type}.${d}.${a}.${i}`)));
      expect([...namesOf(unitKind(type))].sort(), type).toEqual(want.sort());
      // Sin uno solo de sus nombres, el tipo no está completo (RN-LOOK-008).
      expect(completeKinds(new Set(want))).toEqual(new Set([unitKind(type)]));
      expect(completeKinds(new Set(want.slice(1))).size).toBe(0);
    }
  });

  it('cada tipo con su lista entera: la casa, 6 estados; el árbol, 6 especies; el tocón, 2 (SPEC-FOREST-DECOR Q2)', () => {
    expect([...IMAGE_KINDS.keys()].filter((k) => !k.startsWith('unit.')).sort()).toEqual(['building.castle', 'building.city', 'building.house', 'building.houseDovecote', 'building.houseGallery', 'building.houseTurned', 'building.houseVine', 'building.market', 'building.wall', 'building.workshop', 'decor.meadow', 'decor.peak', 'decor.rock', 'decor.rubble', 'decor.stump', 'decor.tree']);
    expect(namesOf('decor.meadow')).toHaveLength(11);
    for (const d of ['rock', 'rubble', 'peak']) expect(namesOf(`decor.${d}`)).toEqual([0, 1].map((v) => `img.decor.${d}.${v}`));
    expect(namesOf(VILLAGER)).toHaveLength(5 * 47);
    expect(namesOf(VILLAGER)).toContain('img.unit.VILLAGER.nw.die.5');
    for (const b of ['house', 'market', 'castle', 'workshop']) { // RN-LOOK-020
      expect(namesOf(`building.${b}`)).toEqual(['site', 'site2', 'site3', 'ok', 'worn', 'ruin'].map((s) => `img.building.${b}.${s}`));
    }
    for (const b of [...IMAGE_HOUSES, TURNED_HOUSE]) { // en obras se ve la de siempre (RN-LOOK-036)
      expect(namesOf(`building.${b}`)).toEqual(['ok', 'worn', 'ruin'].map((s) => `img.building.${b}.${s}`));
    }
    expect(namesOf('building.city'), 'el centro urbano no se construye ni se daña').toEqual(['img.building.city.ok']);
    expect(namesOf('decor.tree')).toEqual([0, 1, 2, 3, 4, 5].map((v) => `img.decor.tree.${v}`));
    expect(namesOf('decor.stump')).toEqual([0, 1].map((v) => `img.decor.stump.${v}`));
    const all = [...IMAGE_KINDS.values()].flat();
    expect(new Set(all).size).toBe(all.length);
    for (const [kind, names] of IMAGE_KINDS) for (const n of names) expect(kindOfImage(n)).toBe(kind);
    expect(kindOfImage('img.unit.VILLAGER.se.walk.0')).toBeNull(); // las de espejo no se generan
    expect(kindOfImage('img.unit.CARAVAN.s.attack.0')).toBeNull(); // no golpea
    expect(kindOfImage('img.unit.CARAVAN.s.die.0')).toBeNull(); // ni muere
  });

  it('cinco direcciones generadas y tres en espejo', () => {
    expect(IMAGE_DIRS).toEqual(['s', 'sw', 'w', 'nw', 'n']);
    expect(IMAGE_ANIMS).toEqual(['idle', 'walk', 'carry', 'carry_stone', 'work', 'work_pick', 'attack', 'die']);
    expect(DIRS8.map((d) => imageDirOf(d))).toEqual([
      { dir: 's', mirror: false }, { dir: 'sw', mirror: false }, { dir: 'w', mirror: false }, { dir: 'nw', mirror: false },
      { dir: 'n', mirror: false }, { dir: 'nw', mirror: true }, { dir: 'w', mirror: true }, { dir: 'sw', mirror: true },
    ]);
  });
});

describe('el catálogo con dos fuentes (RN-LOOK-007, RN-LOOK-008)', () => {
  it('sin atlas, todo por código', () => {
    const c = new ImageCatalog();
    for (const kind of IMAGE_KINDS.keys()) expect(c.uses(kind)).toBe(false);
    expect(c.pick('img.unit.VILLAGER.s.idle.0')).toBeNull();
  });

  it('un atlas completo pasa su tipo a imágenes, y sólo el suyo', () => {
    const c = new ImageCatalog();
    expect(c.add('villager', parsed(atlasJson(namesOf(VILLAGER))))).toEqual([VILLAGER]);
    expect(c.uses(VILLAGER)).toBe(true);
    expect(c.uses(unitKind('WARRIOR'))).toBe(false);
    expect(c.uses('building.house')).toBe(false);
    expect(c.pick('img.unit.VILLAGER.w.work.3')?.atlas).toBe('villager');
    expect(c.pick('img.building.house.ok')).toBeNull();
    // Un segundo atlas que no completa nada no cambia nada.
    expect(c.add('otro', parsed(atlasJson(namesOf('decor.tree').slice(0, 2))))).toEqual([]);
  });

  it('RN-LOOK-008: un tipo al que le falta un nombre no usa ninguno', () => {
    const c = new ImageCatalog();
    const missing = namesOf(VILLAGER).filter((n) => n !== 'img.unit.VILLAGER.n.carry.7');
    expect(c.add('villager', parsed(atlasJson(missing)))).toEqual([]);
    expect(c.uses(VILLAGER)).toBe(false);
    expect(c.pick('img.unit.VILLAGER.s.idle.0')).toBeNull();
    expect(completeKinds(new Set(missing)).has(VILLAGER)).toBe(false);
    // Con el que faltaba, desde otro atlas, el tipo se completa.
    expect(c.add('resto', parsed(atlasJson(['img.unit.VILLAGER.n.carry.7'])))).toEqual([VILLAGER]);
    expect(c.pick('img.unit.VILLAGER.s.idle.0')?.atlas).toBe('villager');
    expect(c.pick('img.unit.VILLAGER.n.carry.7')?.atlas).toBe('resto');
  });

  it('SPEC-CITY-SCALE Q6: sin el atlas del mercado o el del centro urbano, ése va por código y los demás con imagen', () => {
    const market = { type: 'MARKET', status: 'COMPLETE', hpRatio: 1, completesAtMs: T };
    for (const missing of ['market', 'city']) {
      const c = new ImageCatalog();
      for (const b of ['house', 'market', 'city'].filter((x) => x !== missing)) c.add(b, parsed(atlasJson(namesOf(`building.${b}`))));
      expect(c.pick(CITY_IMAGE) === null).toBe(missing === 'city');
      expect(c.pick(buildingImage(market, T)!) === null).toBe(missing === 'market');
      expect(c.uses('building.house')).toBe(true);
    }
    // Un mercado a medias tampoco: al que le falta la ruina no se le ve ni el entero (RN-LOOK-008).
    const c = new ImageCatalog();
    c.add('market', parsed(atlasJson(namesOf('building.market').filter((n) => !n.endsWith('.ruin')))));
    expect(c.pick(buildingImage(market, T)!)).toBeNull();
  });

  it('RN-LOOK-020: cada tramo de obra y cada vida de la casa, el mercado, el castillo y el taller pide un nombre de su tipo', () => {
    for (const [type, kind] of [['HOUSE', 'house'], ['MARKET', 'market'], ['CASTLE', 'castle'], ['WORKSHOP', 'workshop']] as const) {
      const at = (status: string, hpRatio: number, left = 0) => buildingImage({ type, status, hpRatio, completesAtMs: T + left }, T);
      const got = [at('UNDER_CONSTRUCTION', 1, BUILD_MS[type]!), at('UNDER_CONSTRUCTION', 1, BUILD_MS[type]! / 2), at('UNDER_CONSTRUCTION', 1), at('COMPLETE', 1), at('COMPLETE', 0.5), at('COMPLETE', 0.1)];
      expect(buildingImageKinds(type)[0]).toBe(`building.${kind}`);
      expect(buildingImageKinds(type), 'sólo la casa puede ser de varios tipos').toHaveLength(type === 'HOUSE' ? 5 : 1);
      expect(got).toEqual(['site', 'site2', 'site3', 'ok', 'worn', 'ruin'].map((s) => `img.building.${kind}.${s}`));
    }
    expect(buildingImageKinds('LIGHTHOUSE')).toEqual([]);
    for (const type of ['LIGHTHOUSE', 'CASTLE']) expect(buildingFrontImage({ type, status: 'COMPLETE', hpRatio: 1, completesAtMs: T }, T)).toBeNull();
    expect(buildingImage({ type: 'LIGHTHOUSE', status: 'COMPLETE', hpRatio: 1, completesAtMs: T }, T)).toBeNull();
  });

  it('RN-LOOK-020: la muralla son doce nombres de un solo tipo, y sus dos mitades van siempre en el mismo estado', () => {
    const states = ['site', 'site2', 'site3', 'ok', 'worn', 'ruin'];
    const kind = buildingImageKinds('WALL')[0]!;
    expect(namesOf(kind)).toEqual(['wallBack', 'wallFront'].flatMap((half) => states.map((s) => `img.building.${half}.${s}`)));
    const at = (status: string, hpRatio: number, left = 0) => ({ type: 'WALL', status, hpRatio, completesAtMs: T + left });
    const all = [at('UNDER_CONSTRUCTION', 1, BUILD_MS.WALL!), at('UNDER_CONSTRUCTION', 1, BUILD_MS.WALL! / 2), at('UNDER_CONSTRUCTION', 1), at('COMPLETE', 1), at('COMPLETE', 0.5), at('COMPLETE', 0.1)];
    expect(all.map((b) => buildingImage(b, T))).toEqual(states.map((s) => `img.building.wallBack.${s}`));
    expect(all.map((b) => buildingFrontImage(b, T))).toEqual(states.map((s) => `img.building.wallFront.${s}`));
  });

  it('RN-LOOK-008: una muralla con una sola mitad, o a la que le falta un estado, no usa imágenes', () => {
    const names = namesOf('building.wall');
    const wall = { type: 'WALL', status: 'COMPLETE', hpRatio: 1, completesAtMs: T };
    const uses = (c: ImageCatalog) => [c.pick(buildingImage(wall, T)!), c.pick(buildingFrontImage(wall, T)!)].map((x) => x !== null);
    for (const some of [names.slice(0, 6), names.slice(6), names.slice(1), names.slice(0, -1)]) {
      const c = new ImageCatalog();
      expect(c.add('wall', parsed(atlasJson(some)))).toEqual([]);
      expect(uses(c)).toEqual([false, false]);
    }
    // Repartida en dos atlas, se completa con el segundo.
    const c = new ImageCatalog();
    c.add('wall', parsed(atlasJson(names.slice(0, 6))));
    expect(c.add('wall-2', parsed(atlasJson(names.slice(6))))).toEqual(['building.wall']);
    expect(uses(c)).toEqual([true, true]);
  });

  it('RN-LOOK-036: una casa cuya variante no ha llegado entera es la de siempre en todos sus estados; y en obras lo es siempre', () => {
    const slots = [[2, 0], [2, 2], [0, 2], [-2, 2]].map(([dx, dy]) => ({ cityId: 10, dx: dx!, dy: dy! }));
    const slot = slots.find((s) => houseKindOf(s) === 'houseVine')!;
    const at = (c: ImageCatalog, status: string, hpRatio: number) => c.pick(buildingImage({ type: 'HOUSE', status, hpRatio, completesAtMs: T, slot }, T, (k) => c.uses(k))!)?.atlas ?? null;
    const c = new ImageCatalog();
    c.add('house', parsed(atlasJson(namesOf('building.house'))));
    const lives = [1, 0.5, 0.1];
    expect(lives.map((hp) => at(c, 'COMPLETE', hp))).toEqual(['house', 'house', 'house']);
    // A medias, ni el estado que sí llegó.
    c.add('medias', parsed(atlasJson(['img.building.houseVine.ok', 'img.building.houseVine.worn'])));
    expect(lives.map((hp) => at(c, 'COMPLETE', hp))).toEqual(['house', 'house', 'house']);
    c.add('entera', parsed(atlasJson(namesOf('building.houseVine'))));
    expect(lives.map((hp) => at(c, 'COMPLETE', hp))).toEqual(['entera', 'entera', 'entera']);
    expect(at(c, 'UNDER_CONSTRUCTION', 1)).toBe('house');
    // La girada, igual: sin ella, la de siempre sin girar.
    const turned = { cityId: 10, dx: 2, dy: 2 };
    const id = Array.from({ length: 50 }, (_, i) => i + 1).find((n) => houseKindOf({ ...turned, cityId: n }) === TURNED_HOUSE)!;
    const name = (uses: boolean) => buildingImage({ type: 'HOUSE', status: 'COMPLETE', hpRatio: 0.5, completesAtMs: T, slot: { ...turned, cityId: id } }, T, () => uses);
    expect([name(true), name(false)]).toEqual(['img.building.houseTurned.worn', 'img.building.house.worn']);
    // Y al revés: la variante no espera a la de siempre, pero la obra sí.
    const alone = new ImageCatalog();
    alone.add('entera', parsed(atlasJson(namesOf('building.houseVine'))));
    expect([at(alone, 'COMPLETE', 1), at(alone, 'UNDER_CONSTRUCTION', 1)]).toEqual(['entera', null]);
  });

  it('el árbol puede ir con imagen y la roca o el tocón incompleto, por código', () => {
    const c = new ImageCatalog();
    c.add('decor', parsed(atlasJson([...namesOf('decor.tree'), 'img.decor.stump.0'])));
    expect(c.uses('decor.tree')).toBe(true);
    expect(c.uses('decor.stump')).toBe(false);
  });
});

describe('la validación de un atlas', () => {
  const one = (frame: Record<string, unknown>, extra: Record<string, unknown> = {}) =>
    parseAtlas({ version: 1, image: 'a.png', width: 256, height: 256, resolution: 2, frames: { 'img.decor.tree.0': frame }, ...extra });
  const errorsOf = (p: ReturnType<typeof parseAtlas>) => (p.ok ? [] : p.errors);
  const ok = { x: 0, y: 0, w: 40, h: 60, ax: 20, ay: 56 };

  it('un atlas bien hecho valida, con la máscara del tamaño y el ancla del fotograma', () => {
    const p = one({ ...ok, mask: { x: 50, y: 0 }, shadow: { x: 0, y: 70, w: 50, h: 20, ax: 8, ay: 14 } });
    expect(p.ok).toBe(true);
    const f = p.ok ? p.value.frames.get('img.decor.tree.0') : undefined;
    expect(f?.mask).toEqual({ x: 50, y: 0, w: 40, h: 60, ax: 20, ay: 56 });
    expect(f?.shadow).toEqual({ x: 0, y: 70, w: 50, h: 20, ax: 8, ay: 14 });
    expect(f?.shadowFlip).toBeNull();
    expect(parseAtlas(atlasJson(namesOf(VILLAGER), { mask: true, shadow: true })).ok).toBe(true);
  });

  it('rechaza recortes fuera de la imagen, solapados (también máscara y sombra) y anclas lejos de su caja', () => {
    expect(errorsOf(one({ ...ok, x: 230 }))).toContain('img.decor.tree.0: recorte fuera de la imagen');
    expect(errorsOf(one({ ...ok, mask: { x: 20, y: 0 } }))).toContain('img.decor.tree.0 y img.decor.tree.0 (máscara) se solapan');
    expect(errorsOf(one({ ...ok, shadow: { x: 39, y: 59, w: 10, h: 10, ax: 0, ay: 0 } })).join()).toContain('se solapan');
    expect(errorsOf(one({ ...ok, ax: 101 }))).toContain('img.decor.tree.0: ancla lejos de su caja');
    expect(errorsOf(one({ ...ok, ay: -61 }))).toContain('img.decor.tree.0: ancla lejos de su caja');
    // Los pies de un cuerpo que cae pueden quedar un poco fuera de su recorte.
    expect(one({ ...ok, ay: 62 }).ok).toBe(true);
    expect(errorsOf(one({ ...ok, shadow: { x: 0, y: 200, w: 300, h: 10, ax: 0, ay: 0 } })).join()).toContain('(sombra): recorte fuera');
    // Dos fotogramas que se tocan sin solaparse valen.
    const two = { version: 1, image: 'a.png', width: 256, height: 256, resolution: 2, frames: { 'img.decor.tree.0': ok, 'img.decor.tree.1': { ...ok, x: 40 } } };
    expect(parseAtlas(two).ok).toBe(true);
    expect(errorsOf(parseAtlas({ ...two, frames: { ...two.frames, 'img.decor.tree.1': { ...ok, x: 39 } } }))).toEqual(['img.decor.tree.0 y img.decor.tree.1 se solapan']);
  });

  it('el punto de la enseña: los dos campos o ninguno, enteros, dentro del recorte y sólo en un edificio', () => {
    const house = (extra: Record<string, unknown>, name = 'img.building.castle.ok') =>
      parseAtlas({ version: 1, image: 'a.png', width: 256, height: 256, resolution: 2, frames: { [name]: { ...ok, ...extra } } });
    const flag = (p: ReturnType<typeof house>) => (p.ok ? p.value.frames.get('img.building.castle.ok')!.flag : p.errors);
    expect(flag(house({}))).toBeNull();
    expect(flag(house({ fx: 12, fy: 0 }))).toEqual({ x: 12, y: 0 });
    expect(flag(house({ fx: 39, fy: 59 }))).toEqual({ x: 39, y: 59 });
    for (const bad of [{ fx: 12 }, { fy: 3 }, { fx: 1.5, fy: 3 }, { fx: 12, fy: null }]) {
      expect(errorsOf(house(bad)), JSON.stringify(bad)).toEqual(['img.building.castle.ok: punto de enseña incompleto o que no es entero']);
    }
    for (const bad of [{ fx: 40, fy: 3 }, { fx: 12, fy: 60 }, { fx: -1, fy: 3 }, { fx: 12, fy: -1 }]) {
      expect(errorsOf(house(bad)), JSON.stringify(bad)).toEqual(['img.building.castle.ok: punto de enseña fuera de su recorte']);
    }
    expect(errorsOf(house({ fx: 12, fy: 3 }, 'img.decor.tree.0'))).toEqual(['img.decor.tree.0: punto de enseña fuera de un edificio']);
  });

  it('rechaza lo que no es del contrato: tamaño, versión, nombres, enteros, rutas, sombra en espejo fuera de una unidad', () => {
    expect(errorsOf(one(ok, { width: 4096 })).join()).toContain('más de 2048');
    expect(errorsOf(one(ok, { version: 2 })).join()).toContain('versión');
    expect(errorsOf(one(ok, { image: '../x.png' }))).toContain('image no válida');
    expect(errorsOf(one(ok, { resolution: 0 }))).toContain('resolución no válida');
    expect(errorsOf(one({ ...ok, w: 40.5 })).join()).toContain('no son enteros');
    expect(errorsOf(parseAtlas({ ...atlasJson([]), frames: { 'decor.tree.0': ok } })).join()).toContain('no es de ningún tipo');
    expect(errorsOf(one({ ...ok, shadowFlip: { x: 0, y: 100, w: 10, h: 10, ax: 0, ay: 0 } })).join()).toContain('sombra en espejo fuera');
    expect(parseAtlas(null).ok).toBe(false);
    expect(parseAtlas({ ...atlasJson([]), frames: undefined }).ok).toBe(false);
  });
});

describe('el índice y su procedencia (RN-LOOK-013)', () => {
  const provenance = { source: 'tools/art/models/villager.py', tool: 'Blender 5.3.1', generatedAt: '2026-12-23', license: 'Propio (Empires Online)', thirdParty: [] };
  const entry = { id: 'villager', json: 'villager.json', image: 'villager.png', provenance };

  it('vale vacío y con atlas bien registrados', () => {
    expect(parseIndex({ version: 1, atlases: [] })).toEqual({ ok: true, value: { version: 1, atlases: [], ground: [] } });
    const p = parseIndex({ version: 1, atlases: [entry] });
    expect(p.ok && p.value.atlases[0]).toEqual(entry);
    expect(p.ok && 'unitType' in p.value.atlases[0]!).toBe(false);
  });

  it('una fila puede decir de qué unidad es, varias del mismo tipo, y sólo de una con imágenes', () => {
    const rows = [{ ...entry, unitType: 'VILLAGER' }, { ...entry, id: 'villager-2', unitType: 'VILLAGER' }];
    const p = parseIndex({ version: 1, atlases: rows });
    expect(p.ok && p.value.atlases.map((a) => a.unitType)).toEqual(['VILLAGER', 'VILLAGER']);
    for (const unitType of ['DRAGON', 'toString', '', null, 7]) {
      expect(parseIndex({ version: 1, atlases: [{ ...entry, unitType }] }).ok, String(unitType)).toBe(false);
    }
  });

  it('un atlas sin su procedencia completa no vale', () => {
    for (const k of ['source', 'tool', 'generatedAt', 'license', 'thirdParty'] as const) {
      const { [k]: _gone, ...rest } = provenance;
      expect(parseIndex({ version: 1, atlases: [{ ...entry, provenance: rest }] }).ok, k).toBe(false);
    }
    expect(parseIndex({ version: 1, atlases: [{ ...entry, provenance: undefined }] }).ok).toBe(false);
    expect(parseIndex({ version: 1, atlases: [{ ...entry, provenance: { ...provenance, generatedAt: 'ayer' } }] }).ok).toBe(false);
  });

  it('sólo nombres de fichero del directorio, sin rutas, e ids sin repetir', () => {
    for (const bad of [{ json: '../x.json' }, { json: 'sub/x.json' }, { image: 'http://x/y.png' }, { image: 'villager.json' }, { id: 'Mal id' }]) {
      expect(parseIndex({ version: 1, atlases: [{ ...entry, ...bad }] }).ok, JSON.stringify(bad)).toBe(false);
    }
    expect(parseIndex({ version: 1, atlases: [entry, entry] }).ok).toBe(false);
    expect(parseIndex({ version: 3, atlases: [] }).ok).toBe(false);
  });
});

describe('el interruptor y la carga (RN-LOOK-014, RN-LOOK-007)', () => {
  const provenance = { source: 's', tool: 'Blender 5.3.1', generatedAt: '2026-12-23', license: 'Propio', thirdParty: [] };
  const index = (...ids: string[]) => ({ version: 1, atlases: ids.map((id) => ({ id, json: `${id}.json`, image: `${id}.png`, provenance })) });

  /** Una red falsa: lo que hay en cada URL; lo demás, 404. */
  function deps(files: Record<string, unknown>, sizes: Record<string, [number, number]> = {}) {
    const fetched: string[] = [];
    const warn = vi.fn();
    const d: ImageLoadDeps<string> = {
      async fetchJson(url) {
        fetched.push(url);
        if (!(url in files)) throw new Error(`404 ${url}`);
        return files[url];
      },
      async loadImage(url) {
        fetched.push(url);
        if (!(url in sizes)) throw new Error(`404 ${url}`);
        const [width, height] = sizes[url] as [number, number];
        return { image: url, width, height };
      },
      warn,
    };
    return { d, fetched, warn };
  }

  it('RN-LOOK-023: `?arte=imagen` enciende y `?arte=codigo` apaga, sea cual sea el valor por defecto; sin parámetro, manda él', () => {
    for (const byDefault of [false, true]) {
      expect(imagesEnabled('?arte=imagen', byDefault)).toBe(true);
      expect(imagesEnabled('?arte=codigo', byDefault)).toBe(false);
      for (const none of ['', '?x=1', '?arte', '?arte=otra']) expect(imagesEnabled(none, byDefault), none).toBe(byDefault);
    }
  });

  it('RN-LOOK-023: encendidas para todos sin pedirlas; `?arte=codigo` vuelve al dibujo por código', () => {
    expect(IMAGES_BY_DEFAULT).toBe(true);
    expect(imagesEnabled('')).toBe(true);
    expect(imagesEnabled('?arte')).toBe(true);
    expect(imagesEnabled('?arte=imagen')).toBe(true);
    expect(imagesEnabled('?arte=codigo')).toBe(false);
    expect(imagesEnabled('?x=1&arte=codigo')).toBe(false);
  });

  it('RN-LOOK-014: apagado no pide nada, ni el índice', () => {
    const { d, fetched, warn } = deps({ '/art/index.json': index() });
    const onAtlas = vi.fn();
    expect(startImageArt(false, d, onAtlas)).toBeNull();
    expect(fetched).toEqual([]);
    expect(onAtlas).not.toHaveBeenCalled();
    expect(warn).not.toHaveBeenCalled();
  });

  it('encendido pide el índice y cada atlas, y entrega el que llega y valida', async () => {
    const json = atlasJson(namesOf('decor.tree'), { image: 'decor.png' });
    const { d, fetched, warn } = deps({ '/art/index.json': index('decor'), '/art/decor.json': json }, { '/art/decor.png': [json.width, json.height] });
    const onAtlas = vi.fn();
    expect(await startImageArt(true, d, onAtlas)!.started).toBe(1);
    expect(fetched.sort()).toEqual(['/art/decor.json', '/art/decor.png', '/art/index.json']);
    expect(onAtlas).toHaveBeenCalledTimes(1);
    expect(onAtlas.mock.calls[0]![0].entry.id).toBe('decor');
    expect(onAtlas.mock.calls[0]![0].image).toBe('/art/decor.png');
    expect(warn).not.toHaveBeenCalled();
  });

  it('con el índice vacío de hoy no pasa nada, ni avisa', async () => {
    const { d, warn } = deps({ '/art/index.json': index() });
    expect(await new ImageArtLoader(d, vi.fn()).started).toBe(0);
    expect(warn).not.toHaveBeenCalled();
  });

  it('sin índice, o con uno que no valida, se avisa una vez y todo sigue por código', async () => {
    for (const files of [{}, { '/art/index.json': { version: 1 } }]) {
      const { d, warn, fetched } = deps(files);
      const onAtlas = vi.fn();
      expect(await new ImageArtLoader(d, onAtlas).started).toBe(0);
      expect(warn).toHaveBeenCalledTimes(1);
      expect(onAtlas).not.toHaveBeenCalled();
      expect(fetched).toEqual(['/art/index.json']);
    }
  });

  it('el atlas que falla (no llega, no valida, otra imagen u otro tamaño) se avisa una vez, y los demás llegan', async () => {
    const good = atlasJson(namesOf('decor.tree'), { image: 'good.png' });
    const bad = { ...good, frames: { 'img.decor.tree.0': { x: -1, y: 0, w: 2, h: 2, ax: 0, ay: 0 } }, image: 'bad.png' };
    const files = {
      '/art/index.json': index('good', 'gone', 'bad', 'other', 'size'),
      '/art/good.json': good,
      '/art/bad.json': bad,
      '/art/other.json': { ...good, image: 'good.png' },
      '/art/size.json': { ...good, image: 'size.png' },
    };
    const sizes: Record<string, [number, number]> = {
      '/art/good.png': [good.width, good.height],
      '/art/gone.png': [good.width, good.height],
      '/art/bad.png': [good.width, good.height],
      '/art/other.png': [good.width, good.height],
      '/art/size.png': [good.width / 2, good.height],
    };
    const { d, warn } = deps(files, sizes);
    const onAtlas = vi.fn();
    expect(await new ImageArtLoader(d, onAtlas).started).toBe(1);
    expect(onAtlas.mock.calls.map((c) => c[0].entry.id)).toEqual(['good']);
    expect(warn).toHaveBeenCalledTimes(4);
    for (const id of ['gone', 'bad', 'other', 'size']) expect(warn.mock.calls.some((c) => String(c[0]).includes(`atlas ${id} `))).toBe(true);
  });

  /** Un índice con un adorno, el aldeano en dos atlas y el guerrero en uno. */
  function withUnits() {
    const names = namesOf(VILLAGER);
    const atlases = {
      decor: atlasJson(namesOf('decor.tree'), { image: 'decor.png' }),
      villager: atlasJson(names.slice(0, 100), { image: 'villager.png' }),
      'villager-2': atlasJson(names.slice(100), { image: 'villager-2.png' }),
      warrior: atlasJson(namesOf(unitKind('WARRIOR')), { image: 'warrior.png' }),
    };
    const types: Record<string, string> = { villager: 'VILLAGER', 'villager-2': 'VILLAGER', warrior: 'WARRIOR' };
    const raw = index(...Object.keys(atlases));
    const files: Record<string, unknown> = {
      '/art/index.json': { ...raw, atlases: raw.atlases.map((a) => (types[a.id] ? { ...a, unitType: types[a.id] } : a)) },
    };
    const sizes: Record<string, [number, number]> = {};
    for (const [id, json] of Object.entries(atlases)) {
      files[`/art/${id}.json`] = json;
      sizes[`/art/${id}.png`] = [json.width, json.height];
    }
    return { files, sizes };
  }

  it('RN-LOOK-019: al encender no se piden los atlas de unidades; los de un tipo, la primera vez que hace falta y una sola', async () => {
    const { files, sizes } = withUnits();
    const { d, fetched, warn } = deps(files, sizes);
    const catalog = new ImageCatalog();
    const got: string[] = [];
    const loader = startImageArt(true, d, (a) => {
      got.push(a.entry.id);
      catalog.add(a.entry.id, a.atlas);
    })!;
    expect(await loader.started).toBe(1);
    expect([...fetched].sort()).toEqual(['/art/decor.json', '/art/decor.png', '/art/index.json']);
    expect(catalog.uses(VILLAGER)).toBe(false);

    const first = loader.needUnit('VILLAGER');
    expect(catalog.uses(VILLAGER), 'mientras no llega, por código').toBe(false);
    expect(await Promise.all([first, loader.needUnit('VILLAGER')])).toEqual([true, true]);
    await loader.needUnit('VILLAGER');
    expect(fetched.slice(3).sort()).toEqual(['/art/villager-2.json', '/art/villager-2.png', '/art/villager.json', '/art/villager.png']);
    expect(catalog.uses(VILLAGER), 'completo con sus dos atlas').toBe(true);
    expect(catalog.uses(unitKind('WARRIOR')), 'del guerrero no hay ninguno a la vista').toBe(false);
    expect(got).toEqual(['decor', 'villager', 'villager-2']);
    expect(warn).not.toHaveBeenCalled();
  });

  it('RN-LOOK-019: un tipo que entra antes de que llegue el índice se pide al llegar; uno que el índice no trae, nunca', async () => {
    const { files, sizes } = withUnits();
    const { d, fetched, warn } = deps(files, sizes);
    const loader = new ImageArtLoader(d, vi.fn());
    expect(await Promise.all([loader.needUnit('WARRIOR'), loader.needUnit('RAM')])).toEqual([true, false]);
    await loader.started;
    expect(fetched).toContain('/art/warrior.png');
    expect(fetched.some((u) => u.includes('villager') || u.includes('ram'))).toBe(false);
    expect(warn).not.toHaveBeenCalled();
  });

  it('RN-LOOK-007, RN-LOOK-019: si falla uno de los atlas de un tipo, va por código, se avisa una vez y no se vuelve a pedir', async () => {
    const { files, sizes } = withUnits();
    delete sizes['/art/villager-2.png'];
    const { d, fetched, warn } = deps(files, sizes);
    const onAtlas = vi.fn();
    const loader = new ImageArtLoader(d, onAtlas);
    await loader.started;
    expect(await loader.needUnit('VILLAGER')).toBe(false);
    const asked = fetched.length;
    expect(await loader.needUnit('VILLAGER')).toBe(false);
    expect(fetched).toHaveLength(asked);
    expect(onAtlas.mock.calls.map((c) => c[0].entry.id), 'ninguno de los suyos').toEqual(['decor']);
    expect(warn).toHaveBeenCalledTimes(1);
    expect(String(warn.mock.calls[0]![0])).toContain('VILLAGER');
    // Los demás tipos siguen su camino.
    expect(await loader.needUnit('WARRIOR')).toBe(true);
  });
});

describe('la máscara del dueño (RN-LOOK-009)', () => {
  it('el tinte es el color de siempre de cada dueño, y son distintos', () => {
    expect(ownerTint(true)).toBe(Number.parseInt(PALETTE.own.slice(1), 16));
    expect(ownerTint(false)).toBe(Number.parseInt(PALETTE.other.slice(1), 16));
    expect(ownerTint(true)).not.toBe(ownerTint(false));
  });

  it('la imagen es la misma para los dos dueños: el color sale sólo de la máscara', () => {
    for (const n of namesOf(VILLAGER)) expect(n).not.toMatch(/\.(own|other)\./);
    expect(unitImage('VILLAGER', 's', 'idle', 0)).toEqual({ name: 'img.unit.VILLAGER.s.idle.0', mirror: false });
  });
});

describe('ocho direcciones (RN-LOOK-010)', () => {
  const move = (...tiles: [number, number][]): ActiveMovement => ({
    movementId: 1,
    path: tiles.map(([x, y], i) => ({ x, y, tMs: i * 600 })),
    startTimeMs: T,
    arrivalTimeMs: T + (tiles.length - 1) * 600,
    target: { x: tiles[tiles.length - 1]![0], y: tiles[tiles.length - 1]![1] },
  });

  it('cada paso del mundo es una dirección de pantalla', () => {
    const steps: [number, number][] = [[1, 1], [0, 1], [-1, 1], [-1, 0], [-1, -1], [0, -1], [1, -1], [1, 0]];
    expect(steps.map(([dx, dy]) => dir8Of(dx, dy))).toEqual(['s', 'sw', 'w', 'nw', 'n', 'ne', 'e', 'se']);
    // Coinciden con la pantalla: s abajo, n arriba, w a la izquierda.
    for (const [dx, dy] of steps) {
      const d = worldToIso(dx, dy);
      const dir = dir8Of(dx, dy)!;
      expect(dir.includes('s') ? d.y > 0 : dir.includes('n') ? d.y < 0 : d.y === 0, dir).toBe(true);
      expect(dir.includes('w') ? d.x < 0 : dir.includes('e') ? d.x > 0 : d.x === 0, dir).toBe(true);
    }
    expect(dir8Of(0, 0)).toBeNull();
  });

  it('mira al paso en curso, y parada conserva la última', () => {
    const m = move([5, 5], [6, 6], [6, 7], [5, 7]);
    expect(facing8Of(m, T + 100, DEFAULT_DIR8)).toBe('s');
    expect(facing8Of(m, T + 700, DEFAULT_DIR8)).toBe('sw');
    expect(facing8Of(m, T + 1_300, DEFAULT_DIR8)).toBe('nw');
    expect(facing8Of(m, T + 1_800, 'ne')).toBe('ne'); // ya llegó
    expect(facing8Of(null, T, 'e')).toBe('e');
    expect(facing8Of(move([5, 5], [5, 5]), T + 100, 'nw')).toBe('nw');
    expect(facing8Of(m, T - 1, 'n')).toBe('n'); // aún no salió
  });

  it('las tres de espejo usan la imagen de su gemela, espejada', () => {
    expect(unitImage('VILLAGER', 'se', 'walk', 3)).toEqual({ name: 'img.unit.VILLAGER.sw.walk.3', mirror: true });
    expect(unitImage('VILLAGER', 'e', 'work', 0)).toEqual({ name: 'img.unit.VILLAGER.w.work.0', mirror: true });
    expect(unitImage('VILLAGER', 'ne', 'idle', 0)).toEqual({ name: 'img.unit.VILLAGER.nw.idle.0', mirror: true });
  });
});

describe('la animación con imágenes (§4.7)', () => {
  const m: ActiveMovement = { movementId: 1, path: [{ x: 0, y: 0, tMs: 0 }, { x: 1, y: 0, tMs: 600 }], startTimeMs: T, arrivalTimeMs: T + 600, target: { x: 1, y: 0 } };

  const unit = (unitType: string, over: Partial<SceneUnit> = {}) => ({
    unitType, movement: null, working: false, workResource: null, attacking: false, carrying: 0, carryingResource: null, ...over,
  });

  it('andar, andar con carga, trabajar y el reposo', () => {
    expect(imageAnimOf(unit('VILLAGER', { movement: m, working: true }), T + 10)).toBe('walk');
    expect(imageAnimOf(unit('VILLAGER', { movement: m, carrying: 5 }), T + 10)).toBe('carry');
    expect(imageAnimOf(unit('VILLAGER', { movement: m, carrying: 5, working: true }), T + 600)).toBe('work');
    expect(imageAnimOf(unit('VILLAGER', { carrying: 5 }), T)).toBe('idle');
  });

  it('RN-LOOK-017: el tronco y el hacha, o el capazo y el pico si es piedra; si el servidor no lo dice, tronco y hacha', () => {
    const load = (carryingResource: string | null) => imageAnimOf(unit('VILLAGER', { movement: m, carrying: 5, carryingResource }), T + 10);
    expect([load('WOOD'), load('STONE'), load(null), load('SILK')]).toEqual(['carry', 'carry_stone', 'carry', 'carry']);
    const tool = (workResource: SceneUnit['workResource']) => imageAnimOf(unit('VILLAGER', { working: true, workResource }), T);
    expect([tool('WOOD'), tool('STONE'), tool(null)]).toEqual(['work', 'work_pick', 'work']);
    // La piedra del viaje anterior no pone el pico en el bosque ni carga a quien va de vacío.
    expect(imageAnimOf(unit('VILLAGER', { working: true, workResource: 'WOOD', carryingResource: 'STONE' }), T)).toBe('work');
    expect(imageAnimOf(unit('VILLAGER', { movement: m, carryingResource: 'STONE' }), T + 10)).toBe('walk');
  });

  it('una animación que el tipo no tiene no se pide: el botín de un guerrero va aparte', () => {
    const loaded = unit('WARRIOR', { movement: m, carrying: 20, carryingResource: 'STONE' });
    expect(imageAnimOf(loaded, T + 10)).toBe('walk');
    expect(loadApart(loaded)).toBe(true);
    expect(loadApart(unit('WARRIOR'))).toBe(false);
    expect(loadApart(unit('VILLAGER', { carrying: 5 })), 'el aldeano la lleva en su imagen').toBe(false);
    expect(imageAnimOf(unit('WARRIOR', { working: true }), T)).toBe('idle');
    expect(imageAnimOf(unit('VILLAGER', { attacking: true }), T)).toBe('idle');
    expect(imageAnimOf(unit('CARAVAN', { attacking: true }), T)).toBe('idle');
  });

  it('RN-LOOK-016: se golpea sólo con `ATTACKING`, y andar manda', () => {
    for (const type of UNIT_TYPES.filter((t) => t !== 'VILLAGER' && t !== 'CARAVAN')) {
      expect(imageAnimOf(unit(type, { attacking: true }), T), type).toBe('attack');
      expect(imageAnimOf(unit(type), T), type).toBe('idle');
      expect(imageAnimOf(unit(type, { attacking: true, movement: m }), T + 10), type).toBe('walk');
      expect(imageAnimOf(unit(type, { attacking: true, movement: m }), T + 600), 'ya llegó').toBe('attack');
    }
  });

  it('RN-LOOK-016: un golpe por ciclo del ataque del servidor, y el resto del ciclo en guardia', () => {
    // Los intervalos del servidor: `AttackIntervalMs`, y el `SiegeIntervalMs` del ariete.
    const fighters = UNIT_TYPES.filter((t) => IMAGE_UNIT_FRAMES[t]!.attack > 0);
    expect(fighters.map((t) => [t, attackCycleMs(t)]).filter(([, ms]) => ms !== 1_500)).toEqual([['RAM', 3_000]]);
    for (const type of fighters) {
      const n = IMAGE_UNIT_FRAMES[type]!.attack;
      const period = attackCycleMs(type);
      const start = Math.ceil(T / period) * period;
      const at = (t: number, id = 0) => imageFrameOf(type, 'attack', start + t, id, false);
      const ms = imageFrameMs(type, 'attack');
      expect(ms * n, 'cabe holgado').toBeLessThan(period / 2 + 1);
      for (const cycle of [0, period, 7 * period]) {
        expect(Array.from({ length: n }, (_, k) => at(cycle + k * ms))).toEqual(Array.from({ length: n }, (_, k) => k));
        for (const t of [n * ms, 1_000, period / 2, period - 1]) expect(at(cycle + t), `${type} a ${t}`).toBe(0);
      }
      // Cada una a su paso, y con un reloj anterior a la época tampoco se sale.
      expect(at(ms, 3)).toBe(at(ms + 3 * 37));
      expect(imageFrameOf(type, 'attack', -1, 0, false)).toBe(0);
    }
  });

  it('RN-LOOK-006: con menos movimiento, el golpe se queda en el impacto', () => {
    const still = (type: string, anim: 'attack' | 'work' | 'work_pick' | 'walk') =>
      new Set(Array.from({ length: 40 }, (_, k) => imageFrameOf(type, anim, T + k * 50, 3, true)));
    for (const type of ['WARRIOR', 'LEGIONARY', 'BERSERKER', 'CATAPHRACT', 'HORSE_ARCHER']) expect(still(type, 'attack'), type).toEqual(new Set([5]));
    expect(still('RAM', 'attack')).toEqual(new Set([3]));
    expect(still('VILLAGER', 'work')).toEqual(new Set([2]));
    expect(still('VILLAGER', 'work_pick')).toEqual(new Set([2]));
    expect(still('RAM', 'walk')).toEqual(new Set([0]));
  });

  it('andar es un ciclo por tile, con los fotogramas y a la velocidad de cada tipo', () => {
    const tileMs: Record<string, number> = {
      VILLAGER: 600, WARRIOR: 600, LEGIONARY: 600, BERSERKER: 600, CATAPHRACT: 450, HORSE_ARCHER: 540, RAM: 1_800, CARAVAN: 1_200,
    };
    for (const type of UNIT_TYPES) {
      const n = IMAGE_UNIT_FRAMES[type]!.walk;
      const ms = tileMs[type]! / n;
      expect(imageFrameMs(type, 'walk'), type).toBe(ms);
      const start = Math.ceil(T / tileMs[type]!) * tileMs[type]!;
      expect(Array.from({ length: n + 1 }, (_, k) => imageFrameOf(type, 'walk', start + (k + 0.5) * ms, 0, false)), type)
        .toEqual([...Array.from({ length: n }, (_, k) => k), 0]);
    }
    for (const anim of ['carry', 'carry_stone'] as const) expect(imageFrameMs('VILLAGER', anim)).toBe(75);
  });

  it('el fotograma de cualquier animación de cualquier tipo es uno de los suyos', () => {
    for (const type of UNIT_TYPES) {
      for (const anim of IMAGE_ANIMS) {
        for (const t of [-5_000, 0, T, T + 333]) {
          const k = imageFrameOf(type, anim, t, 9, false);
          expect(k).toBeGreaterThanOrEqual(0);
          expect(k).toBeLessThan(Math.max(1, IMAGE_UNIT_FRAMES[type]![anim]));
        }
      }
    }
    expect(imageFrameOf('DESCONOCIDA', 'walk', T, 0, false)).toBe(0);
  });
});

describe('la muerte y el cadáver (RN-LOOK-011)', () => {
  it('cae en seis fotogramas en 600 ms, queda en el último y se desvanece en 10 s', () => {
    expect(FALL_MS).toBe(600);
    expect(CORPSE_FADE_MS).toBe(10_000);
    expect([0, 99, 100, 250, 599].map((t) => corpseLook('VILLAGER', t).frame)).toEqual([0, 0, 1, 2, 5]);
    expect(corpseLook('VILLAGER', 300).alpha).toBe(1);
    expect(corpseLook('VILLAGER', 600)).toEqual({ frame: 5, alpha: 1, done: false });
    expect(corpseLook('VILLAGER', 5_600)).toEqual({ frame: 5, alpha: 0.5, done: false });
    expect(corpseLook('VILLAGER', 10_600)).toEqual({ frame: 5, alpha: 0, done: true });
  });

  it('SPEC-UNIT-SPRITES §4.5: cada tipo que muere recorre su caída entera en 600 ms y queda en su último fotograma', () => {
    for (const type of UNIT_TYPES.filter(leavesCorpse)) {
      const n = IMAGE_UNIT_FRAMES[type]!.die;
      expect(Array.from({ length: n }, (_, k) => corpseLook(type, ((k + 0.5) * FALL_MS) / n).frame), type).toEqual(Array.from({ length: n }, (_, k) => k));
      expect(corpseLook(type, FALL_MS), type).toEqual({ frame: n - 1, alpha: 1, done: false });
    }
    const corpses = new Corpses<string>();
    corpses.add('ariete', 'RAM');
    const frames: number[] = [];
    for (let k = 0; k < 6; k++) corpses.step(150, (_, frame) => frames.push(frame));
    expect(frames).toEqual([1, 2, 3, 3, 3, 3]);
  });

  it('todos dejan cadáver menos la caravana, que no tiene caída, y los que no tienen imágenes', () => {
    expect(UNIT_TYPES.filter((t) => !leavesCorpse(t))).toEqual(['CARAVAN']);
    expect(leavesCorpse('DESCONOCIDA')).toBe(false);
  });

  it('con un reloj falso: avanza con el dt, se va solo, y sale si deja de verse o se destruye la escena', () => {
    const corpses = new Corpses<string>();
    corpses.add('a', 'VILLAGER');
    const looks: [string, number, number][] = [];
    const tick = (dt: number) => corpses.step(dt, (c, frame, alpha) => looks.push([c, frame, alpha]));
    expect(tick(16)).toEqual([]);
    expect(looks.at(-1)).toEqual(['a', 0, 1]);
    expect(tick(584)).toEqual([]);
    expect(looks.at(-1)).toEqual(['a', 5, 1]);
    corpses.add('b', 'VILLAGER');
    expect(tick(5_000)).toEqual([]);
    expect(looks.at(-1)).toEqual(['a', 5, 0.5]);
    expect(looks.at(-2)?.slice(0, 2)).toEqual(['b', 5]); // b ya cayó y empieza a irse
    expect(looks.at(-2)?.[2]).toBeCloseTo(0.56, 5);
    expect(tick(5_000)).toEqual(['a']);
    expect(corpses.size).toBe(1);
    expect(corpses.drop((c) => c === 'b')).toEqual(['b']);
    expect(corpses.size).toBe(0);
    corpses.add('c', 'VILLAGER');
    expect(corpses.clear()).toEqual(['c']);
    expect(tick(20_000)).toEqual([]);
  });
});

describe('los adornos por hoja (SPEC-WORLD-SPRITES §4.1)', () => {
  const plan = layout();
  const size = 4;
  const forest = { cx: 0, cy: 0, size, tiles: Uint8Array.from(new Array(size * size).fill(1)) } as never;
  const hill = { cx: 0, cy: 0, size, tiles: Uint8Array.from([1, 2, ...new Array(size * size - 2).fill(0)]) } as never;
  const img: Sheet = { width: 512, height: 256, scale: 2 };
  const frame = { x: 100, y: 40, w: 60, h: 120, ax: 30, ay: 110 };
  const shadow = { x: 200, y: 40, w: 80, h: 30, ax: 10, ay: 20 };
  const sheets = new Map<string, Sheet>([[CODE_SHEET, { width: plan.width, height: plan.height, scale: 1 }], ['decor', img]]);
  const pick = (p: { name: string | null; img: string | null }) =>
    p.img?.startsWith('img.decor.tree.') ? { sheet: 'decor', frame, shadow } : p.name === null ? null : { sheet: CODE_SHEET, frame: planFrame(plan, p.name), shadow: null };

  it('una malla por hoja: los árboles de imagen en la suya, a escala de su densidad, y sus sombras aparte', () => {
    const m = decorMeshes(forest, size, sheets, pick, () => 100);
    expect([...m.bodies.keys()]).toEqual(['decor']);
    expect([...m.shadows.keys()]).toEqual(['decor']);
    const body = m.bodies.get('decor')!;
    const first = decorOf('forest', 0, 0, 100)[0]!;
    const l = first.x - 15;
    const t = first.y - 55;
    expect([...body.positions.slice(0, 8)]).toEqual([l, t, l + 30, t, l + 30, t + 60, l, t + 60]);
    expect([...body.uvs.slice(0, 8)]).toEqual([100 / 512, 40 / 256, 160 / 512, 40 / 256, 160 / 512, 160 / 256, 100 / 512, 160 / 256]);
    const sh = m.shadows.get('decor')!;
    expect([...sh.positions.slice(0, 2)]).toEqual([first.x - 5, first.y - 10]);
    expect(sh.indices.length).toBe(body.indices.length);
  });

  it('con árboles de imagen y rocas por código, dos mallas; con todo por código, la de siempre', () => {
    const m = decorMeshes(hill, size, sheets, pick, () => 100);
    expect([...m.bodies.keys()].sort()).toEqual([CODE_SHEET, 'decor']);
    expect(m.shadows.has(CODE_SHEET)).toBe(false);
    const code = decorMeshes(forest, size, sheets, (p) => (p.name === null ? null : { sheet: CODE_SHEET, frame: planFrame(plan, p.name), shadow: null }), () => 100);
    const before = decorMesh(forest, size, plan, () => 100)!;
    expect([...code.bodies.get(CODE_SHEET)!.positions]).toEqual([...before.positions]);
    expect([...code.bodies.get(CODE_SHEET)!.uvs]).toEqual([...before.uvs]);
    expect(code.shadows.size).toBe(0);
  });

  it('RN-LOOK-032: por filas, una por diagonal del mundo, con lo mismo que en una sola tanda y las sombras aparte', () => {
    const far = { cx: 2, cy: 1, size, tiles: Uint8Array.from(new Array(size * size).fill(1)) } as never;
    const rows = decorRows(far, size, sheets, pick, () => 100);
    // El chunk (2, 1) de 4 tiles: del mundo (8, 4) al (11, 7), siete diagonales.
    expect([...rows.rows.keys()]).toEqual([12, 13, 14, 15, 16, 17, 18]);
    const whole = decorMeshes(far, size, sheets, pick, () => 100);
    const quads = [...rows.rows.values()].reduce((n, row) => n + row.get('decor')!.indices.length, 0);
    expect(quads).toBe(whole.bodies.get('decor')!.indices.length);
    expect(rows.rows.get(12)!.get('decor')!.indices.length).toBe(6);
    expect(rows.rows.get(15)!.get('decor')!.indices.length).toBe(4 * 6);
    expect([...rows.shadows.get('decor')!.positions]).toEqual([...whole.shadows.get('decor')!.positions]);
    // Cada fila lleva sólo los árboles de su diagonal: el primero de la 12 es el del tile (8, 4).
    const first = decorOf('forest', 8, 4, 100)[0]!;
    expect(rows.rows.get(12)!.get('decor')!.positions[0]).toBe(first.x - 15);
    // Una fila se pinta detrás de la unidad de su mismo tile y delante de la del tile anterior.
    expect(decorDepth(12)).toBeLessThan(unitDepth({ x: 8, y: 4 }));
    expect(decorDepth(12)).toBeGreaterThan(unitDepth({ x: 7, y: 4 }));
    expect(decorRows(far, size, sheets, pick, () => 100, () => true).rows.size).toBe(0);
  });
});
