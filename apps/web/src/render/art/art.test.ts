import { describe, expect, it } from 'vitest';
import { v1 } from '@empires-online/protocol';

import { worldToIso } from '../iso';
import { ATLAS_PAD, ATLAS_WIDTH, layout, paintAtlas, type AtlasCtx } from './atlas';
import { BUILDING_ART, buildingArt, cityArt, stateOf } from './buildingArt';
import { BUILDINGS, CATALOG, DECOR, OWNERS, STATES, TERRAINS, VARIANTS, buildingName, decorName, paint, terrainName } from './catalog';
import { ROCKS_PER_TILE, TERRAIN_ART, TREES_PER_TILE, decorMesh, decorOf, standing, terrainMesh, tileHash } from './chunkMesh';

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
          const art = buildingArt({ type, status, hpRatio, isOwn });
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
      decorOf(t, 5, 9, r).map((d) => d.name.split('.')[1]).sort();
    expect(kinds('forest', 100)).toEqual(new Array(TREES_PER_TILE).fill('tree'));
    expect(kinds('forest', 34)).toEqual(['stump', 'tree']);
    expect(kinds('forest', 0)).toEqual(new Array(TREES_PER_TILE).fill('stump'));
    expect(kinds('hill', 100)).toEqual(new Array(ROCKS_PER_TILE).fill('rock'));
    expect(kinds('hill', 0)).toEqual(new Array(ROCKS_PER_TILE).fill('rubble'));
    expect(kinds('mountain', 0)).toEqual(['peak']);
    for (const t of ['grass', 'water', 'road'] as const) expect(kinds(t, 100)).toEqual([]);
  });

  it('RN-LOOK-002: el mismo tile, los mismos adornos en el mismo sitio; talar no mueve a los que quedan', () => {
    expect(decorOf('forest', 5, 9, 100)).toEqual(decorOf('forest', 5, 9, 100));
    const full = decorOf('forest', 5, 9, 100).map((d) => `${d.x},${d.y}`).sort();
    expect(decorOf('forest', 5, 9, 34).map((d) => `${d.x},${d.y}`).sort()).toEqual(full);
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
    const f = plan.frames.get(d.name)!;
    expect([...m.positions.slice(0, 8)]).toEqual([d.x - f.ax, d.y - f.ay, d.x - f.ax + f.w, d.y - f.ay, d.x - f.ax + f.w, d.y - f.ay + f.h, d.x - f.ax, d.y - f.ay + f.h]);
    const last = decorOf('forest', 3, 3, 100)[TREES_PER_TILE - 1]!;
    const g = plan.frames.get(last.name)!;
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

  it('los árboles van por rodales: casi todos los vecinos son de la misma clase, y hay de las dos', () => {
    const pine = (x: number, y: number) => Number(decorOf('forest', x, y, 100)[0]!.name.split('.')[2]) >= 2;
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
    expect(stateOf({ status: 'UNDER_CONSTRUCTION', hpRatio: 0.1 })).toBe('site');
    expect([1, 0.67, 0.66, 0.34, 0.33, 0].map((hpRatio) => stateOf({ status: 'COMPLETE', hpRatio }))).toEqual(['ok', 'ok', 'worn', 'worn', 'ruin', 'ruin']);
  });

  it('sólo la muralla lleva una parte por delante, del mismo dueño y estado', () => {
    for (const type of v1.BuildingType.options) {
      const art = buildingArt({ type, status: 'COMPLETE', hpRatio: 0.5, isOwn: false });
      expect(art?.front).toBe(type === 'WALL' ? 'building.wallFront.other.worn' : null);
    }
  });

  it('RN-LOOK-001: un tipo sin dibujo lo dice, para que la escena pinte la silueta', () => {
    expect(buildingArt({ type: 'LIGHTHOUSE', status: 'COMPLETE', hpRatio: 1, isOwn: true })).toBeNull();
  });
});
