import { describe, expect, it } from 'vitest';
import { v1 } from '@empires-online/protocol';

import { worldToIso } from '../iso';
import { ATLAS_PAD, ATLAS_WIDTH, layout, paintAtlas, type AtlasCtx } from './atlas';
import { BUILDING_ART, CODE_SCALE, buildingArt, cityArt, stateOf } from './buildingArt';
import { BUILDINGS, CATALOG, DECOR, OWNERS, STATES, TERRAINS, VARIANTS, buildingName, decorName, paint, terrainName } from './catalog';
import { PALETTE } from './draw';
import {
  FELLING_BELOW, ROCKS_PER_TILE, STUMPS_WHEN_GONE, TERRAIN_ART, TREES_PER_TILE, TREE_SPECIES, decorMesh, decorOf, isConifer, speciesOf, standing,
  terrainMesh, tileHash, waveMesh,
} from './chunkMesh';
import { ANIMS, DIRS, LOAD_NAME, TONES, UNIT_TYPES, animsOf, standardName, unitName, waveName } from './units';

/** Un contexto falso: apunta las órdenes y la caja que ocupan, con sus traslaciones. */
function fakeCtx() {
  const calls: string[] = [];
  const moves: [number, number][] = [];
  const box = { minX: Infinity, minY: Infinity, maxX: -Infinity, maxY: -Infinity };
  const stack: [number, number][] = [];
  let ox = 0;
  let oy = 0;
  const at = (x: number, y: number) => {
    box.minX = Math.min(box.minX, ox + x);
    box.maxX = Math.max(box.maxX, ox + x);
    box.minY = Math.min(box.minY, oy + y);
    box.maxY = Math.max(box.maxY, oy + y);
  };
  const log = (name: string, ...args: unknown[]) => void calls.push(`${name}(${args.map((a) => (typeof a === 'number' ? a.toFixed(3) : String(a))).join(',')})`);
  const g = {
    fillStyle: '', strokeStyle: '', lineWidth: 1, lineJoin: 'miter',
    beginPath: () => log('beginPath'),
    closePath: () => log('closePath'),
    moveTo: (x: number, y: number) => { at(x, y); log('moveTo', x, y); },
    lineTo: (x: number, y: number) => { at(x, y); log('lineTo', x, y); },
    ellipse: (x: number, y: number, rx: number, ry: number) => { at(x - rx, y - ry); at(x + rx, y + ry); log('ellipse', x, y, rx, ry); },
    fill: () => log('fill', g.fillStyle),
    stroke: () => log('stroke', g.strokeStyle, g.lineWidth),
    fillRect: (x: number, y: number, w: number, h: number) => { at(x, y); at(x + w, y + h); log('fillRect', x, y, w, h); },
    rect: (x: number, y: number, w: number, h: number) => log('rect', x, y, w, h),
    clip: () => log('clip'),
    save: () => void stack.push([ox, oy]),
    restore: () => { [ox, oy] = stack.pop() ?? [0, 0]; },
    translate: (x: number, y: number) => { moves.push([x, y]); ox += x; oy += y; },
    scale: () => undefined,
  };
  return { g: g as unknown as AtlasCtx, calls, moves, box, depth: () => stack.length };
}

const NOW = 1_757_376_000_000;
const size = 4;
const chunk = (tiles: number[], cx = 0, cy = 0) => ({ cx, cy, size, tiles: Uint8Array.from(tiles) }) as never;
const flat = (t: number) => new Array<number>(size * size).fill(t);
const plan = layout();

describe('el catálogo (SPEC-WORLD-LOOK §4.1, §9)', () => {
  it('tiene cada terreno y cada adorno con sus variantes', () => {
    for (let v = 0; v < VARIANTS; v++) {
      for (const t of TERRAINS) expect(CATALOG.has(terrainName(t, v))).toBe(true);
      for (const d of DECOR) expect(CATALOG.has(decorName(d, v))).toBe(true);
    }
  });

  it('cubre todos los terrenos y edificios del protocolo, en cada estado y para cada dueño', () => {
    expect(TERRAIN_ART.map((t) => t === 'grass' ? 'GRASSLAND' : t.toUpperCase())).toEqual([...v1.TerrainType.options]);
    expect(Object.keys(BUILDING_ART).sort()).toEqual([...v1.BuildingType.options].sort());
    for (const type of v1.BuildingType.options) {
      for (const isOwn of [true, false]) {
        for (const [status, hpRatio] of [['UNDER_CONSTRUCTION', 1], ['COMPLETE', 1], ['COMPLETE', 0.5], ['COMPLETE', 0.1]] as const) {
          const art = buildingArt({ type, status, hpRatio, isOwn, completesAtMs: NOW }, NOW);
          expect(art && CATALOG.has(art.name), `${type} ${status} ${hpRatio}`).toBe(true);
          expect(art?.front === null || CATALOG.has(art?.front ?? '')).toBe(true);
        }
      }
    }
    for (const isOwn of [true, false]) expect(CATALOG.has(cityArt({ isOwn }))).toBe(true);
  });

  it('ningún dibujo se sale de su caja', () => {
    for (const [name, art] of CATALOG) {
      if (name.startsWith('terrain.')) continue; // sangra a propósito en el margen
      const f = fakeCtx();
      expect(paint(f.g, name)).toBe(true);
      expect(f.box.minX, `${name} por la izquierda`).toBeGreaterThanOrEqual(-art.ax);
      expect(f.box.maxX, `${name} por la derecha`).toBeLessThanOrEqual(art.w - art.ax);
      expect(f.box.minY, `${name} por arriba`).toBeGreaterThanOrEqual(-art.ay);
      expect(f.box.maxY, `${name} por abajo`).toBeLessThanOrEqual(art.h - art.ay);
      expect(f.depth(), `${name} no deja el contexto movido`).toBe(0);
    }
  });

  it('el terreno llena su rectángulo y el margen: sin huecos entre tiles', () => {
    for (const t of TERRAINS) {
      const f = fakeCtx();
      paint(f.g, terrainName(t, 0));
      expect(f.calls.slice(1, 5)).toEqual(['moveTo(-34.000,-18.000)', 'lineTo(34.000,-18.000)', 'lineTo(34.000,18.000)', 'lineTo(-34.000,18.000)']);
    }
  });

  it('RN-LOOK-002: el mismo nombre se pinta siempre igual, y las variantes no se repiten', () => {
    const calls = (name: string) => {
      const f = fakeCtx();
      paint(f.g, name);
      return f.calls.join('\n');
    };
    for (const name of CATALOG.keys()) expect(calls(name)).toBe(calls(name));
    for (const d of ['tree', 'stump', 'rock', 'rubble', 'peak'] as const) {
      expect(new Set([0, 1, 2, 3].map((v) => calls(decorName(d, v)))).size).toBe(VARIANTS);
    }
  });

  it('las dos clases de árbol tienen dos tamaños cada una, no sólo otro grano', () => {
    const height = (v: number) => {
      const f = fakeCtx();
      paint(f.g, decorName('tree', v));
      return -f.box.minY;
    };
    expect(height(0) - height(1)).toBeGreaterThan(3);
    expect(height(2) - height(3)).toBeGreaterThan(3);
  });

  it('RN-LOOK-001: un nombre sin dibujo no pinta nada y lo dice', () => {
    const f = fakeCtx();
    expect(paint(f.g, 'building.faro.own.ok')).toBe(false);
    expect(f.calls).toEqual([]);
  });

  it('RN-LOOK-004: el dueño se distingue por el color y por la forma de la enseña', () => {
    const shape = (name: string) => {
      const f = fakeCtx();
      paint(f.g, name);
      return f.calls.filter((c) => !c.startsWith('fill') && !c.startsWith('stroke')).join('\n');
    };
    for (const b of BUILDINGS.filter((x) => x !== 'wallFront')) {
      expect(shape(buildingName(b, 'own', 'ok')), b).not.toBe(shape(buildingName(b, 'other', 'ok')));
    }
  });

  it('cada estado de un edificio es otro dibujo', () => {
    for (const b of BUILDINGS) {
      const all = STATES.map((s) => {
        const f = fakeCtx();
        paint(f.g, buildingName(b, 'own', s));
        return f.calls.join('\n');
      });
      expect(new Set(all).size, b).toBe(STATES.length);
    }
    expect(OWNERS).toEqual(['own', 'other']);
  });
});

describe('el atlas', () => {
  it('tiene sitio para todos, dentro del lienzo y sin solaparse (con su margen)', () => {
    expect([...plan.frames.keys()].sort()).toEqual([...CATALOG.keys()].sort());
    const fs = [...plan.frames.entries()];
    for (const [name, f] of fs) {
      expect(f.x - ATLAS_PAD, name).toBeGreaterThanOrEqual(0);
      expect(f.y - ATLAS_PAD, name).toBeGreaterThanOrEqual(0);
      expect(f.x + f.w + ATLAS_PAD, name).toBeLessThanOrEqual(plan.width);
      expect(f.y + f.h + ATLAS_PAD, name).toBeLessThanOrEqual(plan.height);
    }
    for (let i = 0; i < fs.length; i++) {
      for (let j = i + 1; j < fs.length; j++) {
        const [a, b] = [fs[i]![1], fs[j]![1]];
        const apart =
          a.x + a.w + ATLAS_PAD * 2 <= b.x || b.x + b.w + ATLAS_PAD * 2 <= a.x ||
          a.y + a.h + ATLAS_PAD * 2 <= b.y || b.y + b.h + ATLAS_PAD * 2 <= a.y;
        expect(apart, `${fs[i]![0]} y ${fs[j]![0]}`).toBe(true);
      }
    }
  });

  it('cabe a densidad 2 en una textura de 4096, el mínimo que garantiza WebGL2 de sobra', () => {
    expect(plan.width).toBe(ATLAS_WIDTH);
    expect(plan.width * 2).toBeLessThanOrEqual(4096);
    expect(plan.height * 2).toBeLessThanOrEqual(4096);
  });

  it('el mismo catálogo da siempre el mismo reparto', () => {
    expect([...layout().frames]).toEqual([...plan.frames]);
    const reversed = new Map([...CATALOG].reverse());
    expect(layout(reversed).frames.get('decor.tree.0')).toEqual(plan.frames.get('decor.tree.0'));
  });

  it('pinta cada dibujo recortado a su hueco y con el ancla en su sitio', () => {
    const f = fakeCtx();
    paintAtlas(f.g, plan);
    const n = CATALOG.size;
    expect(f.calls.filter((c) => c === 'clip()')).toHaveLength(n);
    expect(f.depth()).toBe(0);
    const first = [...plan.frames.values()][0]!;
    const p = ATLAS_PAD;
    expect(f.calls[1]).toBe(`rect(${[first.x - p, first.y - p, first.w + 2 * p, first.h + 2 * p].map((v) => v.toFixed(3)).join(',')})`);
    // El ancla de cada dibujo cae en su sitio del atlas.
    for (const a of plan.frames.values()) expect(f.moves).toContainEqual([a.x + a.ax, a.y + a.ay]);
    expect(f.box.maxX).toBeLessThanOrEqual(plan.width + p);
  });
});

describe('qué queda en un tile', () => {
  it('lleno, todos; a medias, los que tocan; con algo, al menos uno; agotado, ninguno', () => {
    expect([100, 67, 50, 34, 10, 1, 0].map((r) => standing(3, r))).toEqual([3, 2, 2, 1, 1, 1, 0]);
    expect(standing(3, 250)).toBe(3);
    expect(standing(3, -5)).toBe(0);
  });

  it('el bosque tiene árboles y, al talarlo, tocones; la colina, rocas y cascotes; el monte, su pico', () => {
    const kinds = (t: 'forest' | 'hill' | 'mountain' | 'grass' | 'water' | 'road', r: number) =>
      decorOf(t, 5, 9, r).map((d) => (d.name ?? d.img ?? '').replace('img.', '').split('.')[1]).sort();
    expect(kinds('forest', 100)).toEqual(new Array(TREES_PER_TILE).fill('tree'));
    // RN-LOOK-030: un árbol mientras queda madera; por debajo de la mitad, además un tocón; agotado, sólo tocones.
    expect(TREES_PER_TILE).toBe(1);
    expect(kinds('forest', FELLING_BELOW)).toEqual(['tree']);
    expect(kinds('forest', FELLING_BELOW - 1)).toEqual(['stump', 'tree']);
    expect(kinds('forest', 1)).toEqual(['stump', 'tree']);
    expect(kinds('forest', 0)).toEqual(new Array(STUMPS_WHEN_GONE).fill('stump'));
    // SPEC-FOREST-DECOR Q5: una o dos rocas por tile de colina; agotada, sus cascotes.
    const rocks = kinds('hill', 100);
    expect(rocks.length).toBeGreaterThanOrEqual(1);
    expect(rocks.length).toBeLessThanOrEqual(ROCKS_PER_TILE);
    expect(new Set(rocks)).toEqual(new Set(['rock']));
    expect(kinds('hill', 0)).toEqual(new Array(rocks.length).fill('rubble'));
    expect(kinds('mountain', 0)).toEqual(['peak']);
    for (const t of ['water', 'road'] as const) expect(kinds(t, 100)).toEqual([]);
  });

  it('RN-LOOK-002: el mismo tile, los mismos adornos en el mismo sitio; talar no mueve a los que quedan', () => {
    expect(decorOf('forest', 5, 9, 100)).toEqual(decorOf('forest', 5, 9, 100));
    const tree = (r: number) => decorOf('forest', 5, 9, r).filter((d) => d.name?.startsWith('decor.tree.')).map((d) => `${d.name}@${d.x},${d.y}`);
    expect(tree(34)).toEqual(tree(100));
    const all = new Set<number>();
    for (let x = 0; x < 20; x++) for (let y = 0; y < 20; y++) all.add(tileHash(x, y) % VARIANTS);
    expect([...all].sort()).toEqual([0, 1, 2, 3]);
  });

  it('los adornos van de detrás a delante y no se alejan de su tile', () => {
    for (let x = 0; x < 12; x++) {
      for (let y = 0; y < 12; y++) {
        const c = worldToIso(x, y);
        const ds = decorOf('forest', x, y, 100);
        for (let i = 1; i < ds.length; i++) expect(ds[i]!.y).toBeGreaterThanOrEqual(ds[i - 1]!.y);
        for (const d of ds) expect(Math.abs(d.x - c.x) / 32 + Math.abs(d.y - c.y) / 16).toBeLessThan(1.2);
      }
    }
  });
});

describe('la malla de un chunk', () => {
  it('cuatro vértices y dos triángulos por tile, en el rombo del tile', () => {
    const m = terrainMesh(chunk(flat(0)), size, plan);
    expect(m.positions).toHaveLength(size * size * 8);
    expect(m.uvs).toHaveLength(size * size * 8);
    expect(m.indices).toHaveLength(size * size * 6);
    expect([...m.positions.slice(0, 8)]).toEqual([0, -16, 32, 0, 0, 16, -32, 0]);
    expect([...m.indices.slice(0, 12)]).toEqual([0, 1, 2, 0, 2, 3, 4, 5, 6, 4, 6, 7]);
  });

  it('cada tile lleva la textura de su terreno, y las coordenadas caen en su hueco', () => {
    for (let t = 0; t < TERRAIN_ART.length; t++) {
      const m = terrainMesh(chunk(flat(t), 2, 3), size, plan);
      const f = plan.frames.get(terrainName(TERRAIN_ART[t]!, tileHash(8, 12) % VARIANTS))!;
      const uv = [...m.uvs.slice(0, 8)].map((v, i) => v * (i % 2 ? plan.height : plan.width));
      const want = [f.x + 32, f.y, f.x + 64, f.y + 16, f.x + 32, f.y + 32, f.x, f.y + 16];
      uv.forEach((v, i) => expect(v).toBeCloseTo(want[i]!, 1));
      const c = worldToIso(8, 12);
      expect([...m.positions.slice(0, 2)]).toEqual([c.x, c.y - 16]);
    }
  });

  it('un byte de terreno desconocido se pinta de hierba, no se deja en blanco', () => {
    expect([...terrainMesh(chunk(flat(9)), size, plan).uvs]).toEqual([...terrainMesh(chunk(flat(0)), size, plan).uvs]);
  });

  it('los adornos: un rectángulo por cada uno, con su ancla, de atrás a delante', () => {
    const tiles = flat(0);
    tiles[0] = 1;
    tiles[15] = 1;
    const m = decorMesh(chunk(tiles), size, plan, () => 100)!;
    expect(m.indices).toHaveLength(2 * TREES_PER_TILE * 6);
    const d = decorOf('forest', 0, 0, 100)[0]!;
    const f = plan.frames.get(d.name!)!;
    expect([...m.positions.slice(0, 8)]).toEqual([d.x - f.ax, d.y - f.ay, d.x - f.ax + f.w, d.y - f.ay, d.x - f.ax + f.w, d.y - f.ay + f.h, d.x - f.ax, d.y - f.ay + f.h]);
    const last = decorOf('forest', 3, 3, 100)[TREES_PER_TILE - 1]!;
    const g = plan.frames.get(last.name!)!;
    expect(m.positions[m.positions.length - 1]).toBe(last.y - g.ay + g.h);
  });

  it('las diagonales van en orden: el tile de detrás se pinta antes que el de delante', () => {
    const order: number[] = [];
    decorMesh(chunk(flat(1)), size, plan, (x, y) => (order.push(x + y), 100));
    expect(order).toHaveLength(size * size);
    expect([...order].sort((a, b) => a - b)).toEqual(order);
  });

  it('la zona urbana no lleva adornos', () => {
    const all = decorMesh(chunk(flat(1)), size, plan, () => 100)!;
    const clear = decorMesh(chunk(flat(1)), size, plan, () => 100, (x, y) => x === 1 && y === 2)!;
    expect(all.indices.length - clear.indices.length).toBe(TREES_PER_TILE * 6);
    expect(decorMesh(chunk(flat(1)), size, plan, () => 100, () => true)).toBeNull();
  });

  it('SPEC-FOREST-DECOR Q2: seis especies, tres frondosas y tres coníferas, cada una con su imagen, su tocón y su dibujo por código', () => {
    const seen = new Set<number>();
    for (let x = 0; x < 80; x++) {
      for (let y = 0; y < 80; y++) {
        const species = speciesOf(x, y);
        seen.add(species);
        const [tree] = decorOf('forest', x, y, 100);
        expect(tree!.img).toBe(`img.decor.tree.${species}`);
        // Sin imágenes, una frondosa se pinta con un frondoso por código y una conífera con un pino.
        expect(Number(tree!.name!.split('.')[2]) >= 2).toBe(isConifer(species));
        expect(CATALOG.has(tree!.name!)).toBe(true);
        const stump = decorOf('forest', x, y, 0)[0]!;
        expect(stump.img).toBe(`img.decor.stump.${isConifer(species) ? 1 : 0}`);
        expect(CATALOG.has(stump.name!)).toBe(true);
      }
    }
    expect([...seen].sort()).toEqual([0, 1, 2, 3, 4, 5]);
    expect(TREE_SPECIES).toBe(6);
    expect([0, 1, 2, 3, 4, 5].map(isConifer)).toEqual([false, false, false, true, true, true]);
    // Las rocas y los picos siguen sin imagen.
    // Las rocas, los cascotes y el peñasco tienen su imagen y su dibujo por código (Q5).
    for (let x = 0; x < 30; x++) {
      for (let y = 0; y < 30; y++) {
        for (const d of decorOf('hill', x, y, 100)) expect(d.img).toMatch(/^img\.decor\.rock\.[01]$/);
        for (const d of decorOf('hill', x, y, 0)) expect(d.img).toMatch(/^img\.decor\.rubble\.[01]$/);
        const peaks = decorOf('mountain', x, y, 100);
        expect(peaks).toHaveLength(1);
        expect(peaks[0]!.img).toMatch(/^img\.decor\.peak\.[01]$/);
        for (const d of [...decorOf('hill', x, y, 100), ...decorOf('hill', x, y, 0), ...peaks]) expect(CATALOG.has(d.name!)).toBe(true);
      }
    }
  });

  it('RN-LOOK-031: los adornos del prado salen de las coordenadas, van en corros con claros y sólo existen con imagen', () => {
    const n = 120;
    let pieces = 0;
    let tiles = 0;
    let alone = 0;
    const used = new Set<string>();
    for (let x = 0; x < n; x++) {
      for (let y = 0; y < n; y++) {
        const ds = decorOf('grass', x, y, 100);
        expect(ds).toEqual(decorOf('grass', x, y, 0)); // no dependen de lo que queda: el prado no es un recurso
        if (ds.length === 0) continue;
        tiles++;
        pieces += ds.length;
        const c = worldToIso(x, y);
        for (const d of ds) {
          expect(d.name).toBeNull();
          expect(d.img).toMatch(/^img\.decor\.meadow\.(\d|10)$/);
          used.add(d.img!);
          // Dentro del rombo de su tile.
          expect(Math.abs(d.x - c.x) / 32 + Math.abs(d.y - c.y) / 16).toBeLessThanOrEqual(1);
        }
        const neighbours = [[1, 0], [-1, 0], [0, 1], [0, -1]].filter(([dx, dy]) => decorOf('grass', x + dx!, y + dy!, 100).length > 0).length;
        if (neighbours === 0) alone++;
      }
    }
    // Escasos: de media, entre una pieza cada diez tiles y una cada dos.
    expect(pieces / (n * n)).toBeGreaterThan(0.1);
    expect(pieces / (n * n)).toBeLessThan(0.5);
    // En corros: la mayoría de los tiles con adorno tiene otro al lado, y la mayor parte del prado va vacía.
    expect(alone / tiles).toBeLessThan(0.4);
    expect(tiles / (n * n)).toBeLessThan(0.4);
    expect(used.size).toBe(11);
    // Sólo en la hierba: ni en el camino ni en el agua.
    expect(decorOf('road', 3, 3, 100)).toEqual([]);
    expect(decorOf('water', 3, 3, 100)).toEqual([]);
  });

  it('sin su imagen, un adorno del prado no se pinta: la malla por código no lo lleva, y la zona urbana tampoco', () => {
    expect(decorMesh(chunk(flat(0)), size, plan, () => 100)).toBeNull();
  });

  it('cada rodal tiene una especie dominante: casi todos los vecinos son de la misma, con alguno suelto', () => {
    let same = 0;
    const n = 60;
    for (let x = 0; x < n; x++) for (let y = 0; y < n; y++) if (speciesOf(x, y) === speciesOf(x + 1, y)) same++;
    expect(same / (n * n)).toBeGreaterThan(0.5);
    expect(same / (n * n)).toBeLessThan(0.95);
    expect(speciesOf(17, 23)).toBe(speciesOf(17, 23));
  });

  it('los árboles van por rodales: casi todos los vecinos son de la misma clase, y hay de las dos', () => {
    const pine = (x: number, y: number) => Number(decorOf('forest', x, y, 100)[0]!.name!.split('.')[2]) >= 2;
    let same = 0;
    let pines = 0;
    const n = 60;
    for (let x = 0; x < n; x++) {
      for (let y = 0; y < n; y++) {
        if (pine(x, y)) pines++;
        if (pine(x, y) === pine(x + 1, y)) same++;
      }
    }
    expect(same / n / n).toBeGreaterThan(0.7);
    expect(pines / n / n).toBeGreaterThan(0.15);
    expect(pines / n / n).toBeLessThan(0.55);
  });

  it('pregunta lo que queda por tile del mundo, y sin adornos no hay malla', () => {
    const asked: string[] = [];
    const tiles = flat(0);
    tiles[6] = 1; // (2, 1) del chunk
    decorMesh(chunk(tiles, 1, 2), size, plan, (x, y) => (asked.push(`${x},${y}`), 100));
    expect(asked).toContain('6,9');
    expect(decorMesh(chunk(flat(0)), size, plan, () => 100)).toBeNull();
  });
});

describe('los edificios', () => {
  it('en obras, el andamio sea cual sea su vida; completo, según el daño', () => {
    const at = (status: string, hpRatio: number) => stateOf({ type: 'HOUSE', status, hpRatio, completesAtMs: NOW + 15_000 }, NOW);
    expect(at('UNDER_CONSTRUCTION', 0.1)).toBe('site');
    expect([1, 0.67, 0.66, 0.34, 0.33, 0].map((hpRatio) => at('COMPLETE', hpRatio))).toEqual(['ok', 'ok', 'worn', 'worn', 'ruin', 'ruin']);
  });

  it('en obras pide el tramo que toca a lo que falta', () => {
    const at = (left: number) => buildingArt({ type: 'CASTLE', status: 'UNDER_CONSTRUCTION', hpRatio: 1, isOwn: true, completesAtMs: NOW + left }, NOW)?.name;
    expect([170_000, 100_000, 10_000].map(at)).toEqual(['building.castle.own.site', 'building.castle.own.site2', 'building.castle.own.site3']);
  });

  it('sólo la muralla lleva una parte por delante, del mismo dueño y estado', () => {
    for (const type of v1.BuildingType.options) {
      const art = buildingArt({ type, status: 'COMPLETE', hpRatio: 0.5, isOwn: false, completesAtMs: NOW }, NOW);
      expect(art?.front).toBe(type === 'WALL' ? 'building.wallFront.other.worn' : null);
    }
  });

  it('RN-LOOK-001: un tipo sin dibujo lo dice, para que la escena pinte la silueta', () => {
    expect(buildingArt({ type: 'LIGHTHOUSE', status: 'COMPLETE', hpRatio: 1, isOwn: true, completesAtMs: NOW }, NOW)).toBeNull();
  });
});

describe('el dibujo por código ampliado a su hueco (SPEC-CITY-SCALE §4.8)', () => {
  // Por la izquierda: a la derecha va la sombra, que sí se sale.
  const left = (b: (typeof BUILDINGS)[number]) => {
    const f = fakeCtx();
    paint(f.g, buildingName(b, 'own', 'ok'));
    return -f.box.minX * CODE_SCALE[b];
  };

  it('los edificios llenan 2 × 2 tiles y el centro urbano 3 × 3, sin salirse', () => {
    for (const [b, tiles] of [['house', 2], ['workshop', 2], ['market', 2], ['castle', 2], ['city', 3]] as const) {
      expect(left(b), b).toBeLessThanOrEqual(tiles * 32);
      expect(left(b), b).toBeGreaterThan(tiles * 32 * 0.85);
    }
  });

  it('la muralla rodea el bloque de 7 × 7: su esquina, en el borde', () => {
    // La torre de la esquina es el centro de su trazo: 4,5 unidades por cada eje.
    for (const b of ['wallBack', 'wallFront'] as const) {
      const half = 7 * 32;
      expect(left(b), b).toBeGreaterThanOrEqual(half);
      expect(left(b), b).toBeLessThan(half + 32);
    }
  });
});

describe('las unidades (SPEC-WORLD-LOOK §4.4, §4.5)', () => {
  const drawn = (name: string) => {
    const f = fakeCtx();
    expect(paint(f.g, name), name).toBe(true);
    return f.calls.join('\n');
  };

  it('cubre todos los tipos del protocolo, con cada animación, dirección y dueño', () => {
    expect([...UNIT_TYPES].sort()).toEqual([...v1.UnitType.options].sort());
    for (const type of UNIT_TYPES) {
      for (const o of OWNERS) {
        for (const d of DIRS) {
          for (const a of ANIMS) for (let k = 0; k < animsOf(type)[a]; k++) expect(CATALOG.has(unitName(type, o, d, a, k))).toBe(true);
          expect(CATALOG.has(unitName(type, o, d, 'idle', 0))).toBe(true);
        }
      }
    }
  });

  it('los fotogramas son los de §4.5: andar 4, trabajar 4 sólo el aldeano, golpear 3 quien golpea', () => {
    expect(UNIT_TYPES.map((t) => [t, animsOf(t).walk, animsOf(t).work, animsOf(t).attack])).toEqual([
      ['VILLAGER', 4, 4, 0], ['WARRIOR', 4, 0, 3], ['CARAVAN', 4, 0, 0], ['LEGIONARY', 4, 0, 3],
      ['CATAPHRACT', 4, 0, 3], ['HORSE_ARCHER', 4, 0, 3], ['BERSERKER', 4, 0, 3], ['RAM', 4, 0, 3],
    ]);
    expect(animsOf('LIGHTHOUSE')).toEqual({ idle: 0, walk: 0, work: 0, attack: 0 });
  });

  it('cada animación se mueve: sus fotogramas no son todos iguales, y las dos direcciones tampoco', () => {
    for (const type of UNIT_TYPES) {
      for (const a of ['walk', 'work', 'attack'] as const) {
        const n = animsOf(type)[a];
        if (n === 0) continue;
        const all = new Set(Array.from({ length: n }, (_, k) => drawn(unitName(type, 'own', 'front', a, k))));
        // Andar pasa dos veces por el reposo.
        expect(all.size, `${type} ${a}`).toBe(a === 'walk' ? 3 : n);
      }
      expect(drawn(unitName(type, 'own', 'front', 'idle', 0)), type).not.toBe(drawn(unitName(type, 'own', 'back', 'idle', 0)));
    }
  });

  it('ningún tipo se confunde con otro', () => {
    expect(new Set(UNIT_TYPES.map((t) => drawn(unitName(t, 'own', 'front', 'idle', 0)))).size).toBe(UNIT_TYPES.length);
  });

  it('RN-LOOK-004: el dueño se distingue por el color y por la forma de la peana', () => {
    for (const type of UNIT_TYPES) {
      for (const dir of DIRS) {
        const calls = (o: 'own' | 'other') => {
          const f = fakeCtx();
          paint(f.g, unitName(type, o, dir, 'idle', 0));
          return f.calls;
        };
        const shape = (o: 'own' | 'other') => calls(o).filter((c) => !c.startsWith('fill') && !c.startsWith('stroke')).join('\n');
        const fills = (o: 'own' | 'other') => calls(o).filter((c) => c.startsWith('fill')).join('\n');
        expect(shape('own'), type).not.toBe(shape('other'));
        expect(fills('own'), type).not.toBe(fills('other'));
      }
    }
  });

  it('el color del dueño va en la ropa o las armas, no sólo en la peana', () => {
    for (const type of UNIT_TYPES) {
      const own = drawn(unitName(type, 'own', 'front', 'idle', 0));
      const other = drawn(unitName(type, 'other', 'front', 'idle', 0));
      expect(own, type).toContain(`fill(${PALETTE.own})`);
      expect(own, type).not.toContain(`fill(${PALETTE.other})`);
      expect(other, type).toContain(`fill(${PALETTE.other})`);
      expect(other, type).not.toContain(`fill(${PALETTE.own})`);
    }
  });

  it('la carga, el estandarte en sus tres tonos y las olas tienen dibujo, y ondean', () => {
    drawn(LOAD_NAME);
    for (const tone of TONES) expect(new Set([0, 1, 2].map((k) => drawn(standardName(tone, k)))).size).toBe(3);
    expect(new Set([0, 1, 2].map((k) => drawn(waveName(k)))).size).toBe(3);
    expect(new Set(TONES.map((t) => drawn(standardName(t, 0)))).size).toBe(3);
  });

  it('la obra sube por tramos en todos los edificios', () => {
    for (const b of BUILDINGS) {
      const stages = ['site', 'site2', 'site3'].map((s) => drawn(buildingName(b, 'own', s as 'site')));
      expect(new Set(stages).size, b).toBe(3);
      // En la muralla sube el lienzo, no sólo el andamio de las esquinas: es lo primero que pinta.
      if (b.startsWith('wall')) expect(new Set(stages.map((c) => c.split('\n').slice(0, 5).join())).size, b).toBe(3);
    }
  });
});

describe('las olas', () => {
  it('sólo en el agua, en el mismo sitio en los tres fotogramas', () => {
    expect(waveMesh(chunk(flat(0)), size, plan, 0)).toBeNull();
    const big = { cx: 1, cy: 2, size: 16, tiles: Uint8Array.from(new Array(256).fill(4)) } as never;
    const [a, b, c] = [0, 1, 2].map((k) => waveMesh(big, 16, plan, k)!);
    expect(a!.indices.length).toBeGreaterThan(0);
    expect(a!.indices.length / 6).toBeLessThan(256 / 2);
    expect([...a!.positions]).toEqual([...b!.positions]);
    expect([...b!.positions]).toEqual([...c!.positions]);
    expect([...a!.uvs]).not.toEqual([...b!.uvs]);
    // En su chunk: el primer tile es (16, 32).
    const o = worldToIso(16 + 7.5, 32 + 7.5);
    for (let i = 0; i < a!.positions.length; i += 2) expect(Math.abs(a!.positions[i]! - o.x)).toBeLessThan(16 * 32 + 40);
    for (let i = 1; i < a!.positions.length; i += 2) expect(Math.abs(a!.positions[i]! - o.y)).toBeLessThan(16 * 16 + 40);
  });
});
