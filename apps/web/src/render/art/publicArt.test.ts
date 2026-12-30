/**
 * Los atlas de imagen que hay en el repo (`apps/web/public/art/`, SPEC-WORLD-SPRITES §4.3, §9):
 * se leen tal cual de disco. Con el índice vacío pasa; cada atlas que se añada tiene que validar,
 * estar completo y llevar su procedencia (RN-LOOK-013).
 */
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

import { GROUND_KINDS, GROUND_TEXTURE_PX } from './ground';
import { parseAtlas, parseIndex, type ImageAtlas, type IndexEntry } from './imageAtlas';
import { IMAGE_HOUSES, IMAGE_KINDS, TURNED_HOUSE, buildingKind, kindOfImage, unitKind } from './imageNames';
import { buildingAt } from '../../state/economy';
import { screenToTile, worldToIso, worldToScreen, type Camera } from '../iso';
import { ZOOM_STEPS } from '../zoom';
import { v1 } from '@empires-online/protocol';

const DIR = fileURLToPath(new URL('../../../public/art/', import.meta.url));
const REPO = fileURLToPath(new URL('../../../../../', import.meta.url));
/** Los topes de peso (SPEC-UNIT-SPRITES Q5): todo lo que hay en el directorio… */
const MAX_REPO_BYTES = 12 * 1024 * 1024;
/** …y lo que se descarga con una ciudad propia en pantalla (SPEC-BUILDING-VARIANTS Q7; antes, 4 MB). */
const MAX_DOWNLOAD_BYTES = 5 * 1024 * 1024;
/** Las unidades propias de cada civilización: de las cuatro, una ciudad entrena una. */
const CIVILIZATION_UNITS = ['LEGIONARY', 'CATAPHRACT', 'HORSE_ARCHER', 'BERSERKER'];

const read = (file: string): unknown => JSON.parse(readFileSync(DIR + file, 'utf8'));

/** El ancho y el alto de un PNG, de su cabecera IHDR. */
function pngSize(file: string): { width: number; height: number } {
  const b = readFileSync(DIR + file);
  expect(b.subarray(0, 8).toString('hex'), `${file} no es un PNG`).toBe('89504e470d0a1a0a');
  expect(b.subarray(12, 16).toString('ascii')).toBe('IHDR');
  return { width: b.readUInt32BE(16), height: b.readUInt32BE(20) };
}

/** El ancho y el alto de un WebP y si su imagen va con pérdida (un trozo `VP8 `), recorriendo sus trozos. */
function webpSize(file: string): { width: number; height: number; lossy: boolean } {
  const b = readFileSync(DIR + file);
  expect(b.subarray(0, 4).toString('ascii') + b.subarray(8, 12).toString('ascii'), `${file} no es un WebP`).toBe('RIFFWEBP');
  let width = 0;
  let height = 0;
  let lossy = false;
  for (let at = 12; at + 8 <= b.length; ) {
    const kind = b.subarray(at, at + 4).toString('ascii');
    const size = b.readUInt32LE(at + 4);
    if (kind === 'VP8X') {
      // El lienzo de la cabecera extendida: tres bytes por lado, menos uno.
      width = b.readUIntLE(at + 12, 3) + 1;
      height = b.readUIntLE(at + 15, 3) + 1;
    } else if (kind === 'VP8 ') {
      lossy = true;
      width = b.readUInt16LE(at + 14) & 0x3fff;
      height = b.readUInt16LE(at + 16) & 0x3fff;
    }
    at += 8 + size + (size % 2);
  }
  return { width, height, lossy };
}

describe('los atlas de imagen del repo (RN-LOOK-013)', () => {
  const index = parseIndex(read('index.json'));

  it('el índice valida, y cada atlas lleva su procedencia completa', () => {
    expect(index.ok ? [] : index.errors).toEqual([]);
    if (!index.ok) return;
    for (const a of index.value.atlases) {
      // La fuente es un fichero del repo: la procedencia se puede seguir.
      expect(existsSync(REPO + a.provenance.source), `${a.id}: ${a.provenance.source} no está en el repo`).toBe(true);
      expect(a.provenance.tool, a.id).toMatch(/\d/); // con su versión
    }
  });

  it('cada atlas valida, su imagen existe y mide lo que dice, y sus tipos están completos (RN-LOOK-008)', () => {
    if (!index.ok) return;
    const common: string[] = [];
    for (const a of index.value.atlases) {
      const p = parseAtlas(read(a.json));
      expect(p.ok ? [] : p.errors, a.id).toEqual([]);
      if (!p.ok) continue;
      const atlas: ImageAtlas = p.value;
      expect(atlas.image, a.id).toBe(a.image);
      expect(pngSize(a.image), a.id).toEqual({ width: atlas.width, height: atlas.height });
      const kinds = new Set([...atlas.frames.keys()].map(kindOfImage));
      if (a.unitType !== undefined) {
        // Un atlas de unidad lleva sólo la suya; si está entera se mira abajo, con todos los suyos.
        expect([...kinds], a.id).toEqual([unitKind(a.unitType)]);
        continue;
      }
      for (const kind of kinds) {
        // Sin `unitType` se descargaría al encender, esté o no a la vista (RN-LOOK-019).
        expect(kind?.startsWith('unit.'), `${a.id}: un atlas de unidad sin su unitType`).toBe(false);
      }
      common.push(...atlas.frames.keys());
    }
    // Un edificio puede venir en varios atlas (la muralla): entre todos, enteros y sin repetir.
    for (const kind of new Set(common.map(kindOfImage))) {
      expect(common.filter((n) => kindOfImage(n) === kind).sort(), `a ${kind} le faltan o le sobran nombres`).toEqual([...(IMAGE_KINDS.get(kind ?? '') ?? [])].sort());
    }
  });

  it('el punto de la enseña de cada edificio que lo trae cae dentro de su recorte (SPEC-BUILDING-SPRITES §4.4)', () => {
    if (!index.ok) return;
    for (const a of index.value.atlases) {
      const raw = (read(a.json) as { frames: Record<string, { w: number; h: number; fx?: number; fy?: number }> }).frames;
      const p = parseAtlas(read(a.json));
      if (!p.ok) continue; // ya lo dice el test de arriba
      for (const [name, { w, h, fx, fy }] of Object.entries(raw)) {
        const flag = p.value.frames.get(name)?.flag ?? null;
        if (fx === undefined && fy === undefined) {
          expect(flag, name).toBeNull();
          continue;
        }
        expect(flag, name).toEqual({ x: fx, y: fy });
        expect(name.startsWith('img.building.') && fx! >= 0 && fx! < w && fy! >= 0 && fy! < h, name).toBe(true);
      }
    }
  });

  it('la muralla, cuando está: la enseña, sólo en la mitad del frente, y ninguna torre por encima del centro urbano (SPEC-BUILDING-SPRITES §4.3)', () => {
    if (!index.ok) return;
    const frames = index.value.atlases.filter((a) => a.unitType === undefined).flatMap((a) => {
      const p = parseAtlas(read(a.json));
      return p.ok ? [...p.value.frames].map(([name, f]) => ({ name, flag: f.flag, top: f.ay / p.value.resolution })) : [];
    });
    const city = frames.find((f) => kindOfImage(f.name) === buildingKind('city'));
    // El nombre y la cuenta atrás van sobre el centro urbano: la muralla no llega a ellos.
    for (const f of frames.filter((x) => kindOfImage(x.name) === buildingKind('wall'))) {
      expect(f.flag !== null, f.name).toBe(f.name.startsWith('img.building.wallFront.'));
      expect(f.top, f.name).toBeLessThan(city?.top ?? 0);
    }
  });

  it('RN-LOOK-035: cada casa cabe en su hueco, lleva el color de su dueño, no supera al centro urbano y las nuevas dicen dónde va su enseña', () => {
    if (!index.ok) return;
    const frames = new Map(index.value.atlases.filter((a) => a.unitType === undefined).flatMap((a) => {
      const p = parseAtlas(read(a.json));
      return p.ok ? [...p.value.frames].map(([name, f]) => [name, { f, k: p.value.resolution }] as const) : [];
    }));
    const { f: city, k } = frames.get('img.building.city.ok')!;
    for (const house of ['house', TURNED_HOUSE, ...IMAGE_HOUSES]) {
      for (const name of IMAGE_KINDS.get(buildingKind(house))!) {
        const { f, k: resolution } = frames.get(name)!;
        // En obras no hay más color del dueño que su enseña.
        expect(f.mask !== null, `${name}: máscara`).toBe(!name.includes('.site'));
        expect(f.ay / resolution, `${name}: más alta que el centro urbano`).toBeLessThan(city.ay / k);
        // El hueco de 2 × 2 es un rombo de 128 × 64 píxeles de escena alrededor del ancla: el pie no
        // baja de él. A los lados, el alero vuela unos píxeles por encima.
        expect((f.h - f.ay) / resolution, `${name}: el pie se sale por delante`).toBeLessThanOrEqual(33);
        expect(Math.max(f.ax, f.w - f.ax) / resolution, `${name}: se sale por los lados`).toBeLessThanOrEqual(68);
        // La de siempre, girada o no, lleva el asta del cliente.
        expect(f.flag !== null, `${name}: punto de enseña`).toBe((IMAGE_HOUSES as readonly string[]).includes(house));
      }
    }
  });

  it('cada unidad del índice trae todos sus nombres entre sus atlas, sin repetir (RN-LOOK-008, RN-LOOK-015)', () => {
    if (!index.ok) return;
    const types = new Set(index.value.atlases.flatMap((a) => a.unitType ?? []));
    for (const type of types) {
      const names = index.value.atlases.filter((a) => a.unitType === type).flatMap((a) => {
        const p = parseAtlas(read(a.json));
        return p.ok ? [...p.value.frames.keys()] : [];
      });
      expect(names.sort(), type).toEqual([...(IMAGE_KINDS.get(unitKind(type)) ?? [])].sort());
    }
  });

  it('RN-LOOK-029, RN-LOOK-031: un árbol es más alto que una unidad y no más que el centro urbano; un adorno del prado no pasa de media unidad', () => {
    const top = (file: string, name: string): number => {
      const p = parseAtlas(read(file));
      const f = p.ok ? p.value.frames.get(name) : undefined;
      if (!p.ok || !f) throw new Error(`falta ${name} en ${file}`);
      return f.ay / p.value.resolution;
    };
    const unit = top('villager.json', 'img.unit.VILLAGER.s.idle.0');
    const city = top('city.json', 'img.building.city.ok');
    for (const name of IMAGE_KINDS.get('decor.tree') ?? []) {
      expect(top('decor.json', name), name).toBeGreaterThan(unit);
      expect(top('decor.json', name), name).toBeLessThan(city);
    }
    for (const name of IMAGE_KINDS.get('decor.meadow') ?? []) expect(top('decor.json', name), name).toBeLessThanOrEqual(unit / 2);
    for (const name of IMAGE_KINDS.get('decor.peak') ?? []) expect(top('decor.json', name), name).toBeGreaterThan(unit);
    for (const kind of ['decor.rock', 'decor.rubble']) for (const name of IMAGE_KINDS.get(kind) ?? []) expect(top('decor.json', name), name).toBeLessThan(unit);
  });

  it('RN-LOOK-024, ADR-056 §4: las ocho texturas del suelo, cada una en su WebP con pérdida de 512 × 512 y con su procedencia', () => {
    if (!index.ok) return;
    expect(index.value.ground.map((g) => g.kind).sort()).toEqual([...GROUND_KINDS].sort());
    for (const g of index.value.ground) {
      expect(existsSync(DIR + g.image), g.image).toBe(true);
      expect(g.size, g.id).toBe(GROUND_TEXTURE_PX);
      expect(webpSize(g.image), g.image).toEqual({ width: g.size, height: g.size, lossy: true });
      expect(g.provenance.thirdParty, g.id).toEqual([]);
      expect(existsSync(REPO + g.provenance.source), g.provenance.source).toBe(true);
    }
  });

  it('todo PNG, WebP y JSON del directorio está en el índice, y no pasa de 12 MB (SPEC-UNIT-SPRITES Q5)', () => {
    if (!index.ok) return;
    const listed = new Set([...index.value.atlases.flatMap((a) => [a.json, a.image]), ...index.value.ground.map((g) => g.image)]);
    const files = readdirSync(DIR).filter((f) => /\.(png|webp|json)$/.test(f) && f !== 'index.json');
    expect(files.filter((f) => !listed.has(f))).toEqual([]);
    expect(readdirSync(DIR).reduce((sum, f) => sum + statSync(DIR + f).size, 0)).toBeLessThanOrEqual(MAX_REPO_BYTES);
  });

  it('con una ciudad propia en pantalla no se descargan más de 5 MB (SPEC-BUILDING-VARIANTS Q7)', () => {
    if (!index.ok) return;
    const atlases = index.value.atlases;
    const weigh = (of: (a: IndexEntry) => boolean): number =>
      atlases.filter(of).reduce((sum, a) => sum + statSync(DIR + a.json).size + statSync(DIR + a.image).size, 0);
    const unit = (type: string): number => weigh((a) => a.unitType === type);
    // El suelo se pide entero al encender: siempre está a la vista (SPEC-GROUND §4.6).
    const ground = index.value.ground.reduce((sum, g) => sum + statSync(DIR + g.image).size, 0);
    // Lo que se pide al encender, el aldeano, el guerrero y la unidad propia que más pese.
    const bytes = statSync(`${DIR}index.json`).size + ground + weigh((a) => a.unitType === undefined)
      + unit('VILLAGER') + unit('WARRIOR') + Math.max(...CIVILIZATION_UNITS.map(unit));
    expect(bytes).toBeLessThanOrEqual(MAX_DOWNLOAD_BYTES);
  });
});

describe('el clic con edificios altos (RN-LOOK-005, SPEC-CITY-SCALE §4.8)', () => {
  const city = { id: 10, centerX: 100, centerY: 200 };
  const slots = v1.CITY_LAYOUT.slots;
  const buildings = new Map(slots.map((s, i) => [i + 1, {
    id: i + 1, cityId: 10, type: 'HOUSE', x: 100 + s.anchor.dx, y: 200 + s.anchor.dy, status: 'COMPLETE', completesAtMs: 1,
  }] as const));
  const camera = (zoom: number): Camera => {
    const c = worldToIso(city.centerX, city.centerY);
    return { x: c.x, y: c.y, zoom, viewportWidth: 1280, viewportHeight: 800 };
  };
  /** Lo que hay bajo un punto de la pantalla, como lo mira la página. */
  const under = (x: number, y: number, cam: Camera) => buildingAt(buildings, [city], screenToTile(x, y, cam))?.id;

  it('el centro urbano tapa el hueco del fondo, y aun así cada tile de cada hueco da su edificio', () => {
    const p = parseAtlas(read('city.json'));
    const f = p.ok ? p.value.frames.get('img.building.city.ok') : undefined;
    if (!p.ok || !f) throw new Error('falta el centro urbano');
    const box = { left: -f.ax / 2, right: (f.w - f.ax) / 2, top: -f.ay / 2 };
    let covered = 0;
    for (const zoom of ZOOM_STEPS) {
      const cam = camera(zoom);
      for (const [id, b] of buildings) {
        for (const t of v1.buildingFootprint({ x: 100, y: 200 }, b)!) {
          const at = worldToScreen(t.x, t.y, cam);
          const dx = (at.x - 640) / zoom;
          const dy = (at.y - 400) / zoom;
          if (dy < 0 && dy > box.top && dx > box.left && dx < box.right) covered++;
          expect(under(at.x, at.y, cam), `${t.x},${t.y} a ${zoom}`).toBe(id);
        }
      }
      // Lo alto de la torre cae sobre el suelo de detrás de la ciudad, no sobre ella.
      const top = screenToTile(640, 400 + (box.top + 5) * zoom, cam);
      expect(v1.inUrbanBlock(top.x - 100, top.y - 200)).toBe(false);
    }
    expect(covered, 'la torre se cruza en pantalla con huecos del fondo').toBeGreaterThan(0);
  });
});
