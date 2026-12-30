/**
 * El suelo continuo (SPEC-GROUND, ADR-056): las capas de malla de un chunk, la variación grande,
 * la tierra de la ciudad, las texturas por código de respaldo y la carga de las de imagen.
 */
import { describe, expect, it, vi } from 'vitest';

import { TILE_W, worldToIso } from '../iso';
import {
  BASE_LOOK, BORDER_LOOK, GRASS_BORDER_LOOK, DRY_LOOK, DRY_SCALE, EARTH_LOOK, EARTH_MARGIN, FOAM_LOOK, GROUND_KINDS, GROUND_TEXTURE_PX, LAND_PRIORITY, SAND_LOOK,
  SHALLOW_LOOK, TERRAIN_GROUND, TONE_RANGE, TONE_SCALE, WATER_EDGE_LOOK,
  baseLayers, borderLayers, borderReach, cityEarth, dryAt, dryLayer, earthWeight, groundOf, neighboursKnown, shoreLayer, toneAt,
  type GroundAt, type GroundKind, type GroundMesh,
} from './ground';
import { GROUND_TONE, NOISE_PX, noisePixels, paintGround } from './groundPaint';
import { PALETTE } from './draw';
import { parseIndex } from './imageAtlas';
import { startImageArt, type ImageLoadDeps } from './imageLoad';
import { fbm, latticeHash, valueNoise } from './noise';

const size = 4;
const chunk = (tiles: number[], cx = 0, cy = 0) => ({ cx, cy, size, tiles: Uint8Array.from(tiles) }) as never;
const flat = (t: number) => new Array<number>(size * size).fill(t);
const GRASS = 0;
const FOREST = 1;
const WATER = 4;
const ROAD = 5;

/** Los vértices de una malla: posición, coordenada de textura, peso y tono. */
const vertices = (m: GroundMesh) =>
  Array.from({ length: m.positions.length / 2 }, (_, i) => ({
    x: m.positions[i * 2] as number, y: m.positions[i * 2 + 1] as number,
    u: m.uvs[i * 2] as number, v: m.uvs[i * 2 + 1] as number,
    weight: m.blend[i * 2] as number, tone: m.blend[i * 2 + 1] as number,
  }));

/** Un chunk de hierba en el que cae una mancha de pasto seco. */
function dryChunk(): { cx: number; cy: number } {
  for (let cy = 0; cy < 40; cy++) {
    for (let cx = 0; cx < 40; cx++) {
      const dry = dryLayer(chunk(flat(GRASS), cx, cy), size);
      if (dry && vertices(dry).some((v) => v.weight > DRY_LOOK.threshold)) return { cx, cy };
    }
  }
  throw new Error('ningún chunk con pasto seco');
}

describe('el ruido por coordenadas (RN-LOOK-002)', () => {
  it('el mismo punto da siempre lo mismo, entre 0 y 1, también en negativo', () => {
    for (const [x, y] of [[0, 0], [3.25, -7.5], [-120.1, 44.9], [511, 511]] as const) {
      for (const f of [() => latticeHash(Math.floor(x), Math.floor(y), 5), () => valueNoise(x, y, 6, 5), () => fbm(x, y, 9, 7)]) {
        expect(f()).toBe(f());
        expect(f()).toBeGreaterThanOrEqual(0);
        expect(f()).toBeLessThanOrEqual(1);
      }
    }
  });

  it('cambia despacio: dos puntos vecinos se parecen, y otra semilla da otra cosa', () => {
    let far = 0;
    for (let i = 0; i < 200; i++) {
      const x = i * 1.7;
      const y = i * 0.9;
      expect(Math.abs(valueNoise(x, y, 10, 1) - valueNoise(x + 0.1, y, 10, 1))).toBeLessThan(0.05);
      far += Math.abs(valueNoise(x, y, 10, 1) - valueNoise(x, y, 10, 2));
    }
    expect(far / 200).toBeGreaterThan(0.1);
  });
});

describe('la base de un chunk (RN-LOOK-024)', () => {
  it('la textura cubre al menos 8 tiles antes de repetirse', () => {
    expect(GROUND_TEXTURE_PX / TILE_W).toBeGreaterThanOrEqual(8);
  });

  it('cada terreno tiene su textura; el camino usa la tierra, y un byte desconocido, la hierba', () => {
    expect(TERRAIN_GROUND).toEqual(['grass', 'forest', 'hill', 'mountain', 'water', 'earth']);
    expect(groundOf(ROAD)).toBe('earth');
    expect(groundOf(99)).toBe('grass');
    expect(groundOf(undefined)).toBe('grass');
    for (const k of TERRAIN_GROUND) expect(GROUND_KINDS).toContain(k);
  });

  it('una malla por textura presente, con el rombo de cada tile una vez y entero', () => {
    const tiles = flat(GRASS);
    tiles[5] = WATER;
    tiles[6] = ROAD;
    tiles[7] = ROAD;
    const layers = baseLayers(chunk(tiles, 2, 3), size);
    expect([...layers.keys()].sort()).toEqual(['earth', 'grass', 'water']);
    expect((layers.get('grass') as GroundMesh).indices.length / 6).toBe(13);
    expect((layers.get('earth') as GroundMesh).indices.length / 6).toBe(2);
    const water = vertices(layers.get('water') as GroundMesh);
    // El tile (1, 1) del chunk (2, 3): el mundo (9, 13).
    const c = worldToIso(9, 13);
    expect(water.map((v) => [v.x - c.x, v.y - c.y])).toEqual([[0, -16], [32, 0], [0, 16], [-32, 0]]);
    for (const v of water) expect(v.weight).toBeGreaterThan(BASE_LOOK.threshold + BASE_LOOK.soft);
  });

  it('la textura se coloca por la posición en la escena, no por tile: un desplazamiento entero y nada más', () => {
    for (const [cx, cy] of [[0, 0], [7, 2], [100, 90]] as const) {
      const all = [...baseLayers(chunk(flat(GRASS), cx, cy), size).values()].flatMap(vertices);
      const du = (all[0]!.x / GROUND_TEXTURE_PX) - all[0]!.u;
      const dv = (all[0]!.y / GROUND_TEXTURE_PX) - all[0]!.v;
      expect(Number.isInteger(du) && Number.isInteger(dv), `${cx},${cy}`).toBe(true);
      for (const v of all) {
        expect(v.x / GROUND_TEXTURE_PX - v.u).toBeCloseTo(du, 5);
        expect(v.y / GROUND_TEXTURE_PX - v.v).toBeCloseTo(dv, 5);
        // Coordenadas pequeñas, lejos del origen del mundo también: no pierden precisión.
        expect(Math.abs(v.u)).toBeLessThan(4);
        expect(Math.abs(v.v)).toBeLessThan(4);
      }
    }
  });
});

describe('la variación grande (SPEC-GROUND §4.2, RN-LOOK-002)', () => {
  it('el tono sale de las coordenadas del mundo, se mueve poco y despacio', () => {
    expect(TONE_SCALE).toBeGreaterThan(10);
    for (let i = 0; i < 300; i++) {
      const x = i * 3.1;
      const y = i * 1.3;
      expect(toneAt(x, y)).toBe(toneAt(x, y));
      expect(Math.abs(toneAt(x, y) - 1)).toBeLessThanOrEqual(TONE_RANGE / 2);
      expect(Math.abs(toneAt(x, y) - toneAt(x + 1, y))).toBeLessThan(0.03);
    }
  });

  it('dos tiles vecinos, y dos chunks vecinos, llevan el mismo tono en la esquina que comparten', () => {
    const tones = new Map<string, number>();
    for (const [cx, cy] of [[3, 3], [4, 3], [3, 4]] as const) {
      for (const v of [...baseLayers(chunk(flat(GRASS), cx, cy), size).values()].flatMap(vertices)) {
        const key = `${v.x},${v.y}`;
        if (tones.has(key)) expect(v.tone).toBe(tones.get(key));
        tones.set(key, v.tone);
      }
    }
    // 3 chunks de 16 tiles con 4 esquinas cada uno, muchas compartidas.
    expect(tones.size).toBeLessThan(3 * 16 * 4);
  });

  it('el pasto seco va sólo sobre la hierba, en manchas de varios tiles, con el peso de las coordenadas', () => {
    expect(DRY_SCALE).toBeGreaterThan(4);
    expect(dryLayer(chunk(flat(FOREST)), size)).toBeNull();
    expect(dryLayer(chunk(flat(WATER)), size)).toBeNull();
    const { cx, cy } = dryChunk();
    const dry = dryLayer(chunk(flat(GRASS), cx, cy), size) as GroundMesh;
    // Un abanico por tile: el centro y las cuatro esquinas.
    expect(dry.positions.length / 2 / 5).toBe(dry.indices.length / 12);
    let seen = 0;
    for (const v of vertices(dry)) {
      const wx = (v.x / 32 + v.y / 16) / 2;
      const wy = (v.y / 16 - v.x / 32) / 2;
      expect(v.weight).toBeCloseTo(dryAt(wx, wy), 5);
      if (v.weight > DRY_LOOK.threshold) seen++;
    }
    expect(seen).toBeGreaterThan(0);
  });

  it('no hay pasto seco en todas partes: hay chunks de hierba sin ninguna mancha', () => {
    let none = 0;
    let some = 0;
    for (let cy = 0; cy < 12; cy++) for (let cx = 0; cx < 12; cx++) (dryLayer(chunk(flat(GRASS), cx, cy), size) ? some++ : none++);
    expect(none).toBeGreaterThan(5);
    expect(some).toBeGreaterThan(5);
  });
});

describe('la tierra de la ciudad (SPEC-GROUND §4.5)', () => {
  const center = { x: 40, y: 60 };
  const side = 7;

  it('entera bajo el bloque, y cae a cero un tile más allá', () => {
    expect(earthWeight(0, 3.5)).toBe(1);
    expect(earthWeight(3.5, 3.5)).toBe(1);
    expect(earthWeight(4, 3.5)).toBeCloseTo(0.5);
    expect(earthWeight(3.5 + EARTH_MARGIN, 3.5)).toBe(0);
    expect(earthWeight(9, 3.5)).toBe(0);
    // El borde cae fuera del bloque, y lo que lo mueve el ruido no llega a dos tiles de él.
    const edge = 3.5 + EARTH_MARGIN * (1 - EARTH_LOOK.threshold);
    expect(edge).toBeGreaterThan(3.5);
    expect(edge + EARTH_MARGIN * (EARTH_LOOK.noise / 2 + EARTH_LOOK.soft)).toBeLessThan(3.5 + 2 * EARTH_MARGIN);
  });

  it('cubre el bloque y un anillo de un tile, con el peso por la distancia al centro', () => {
    const m = cityEarth(center, side);
    expect(m.indices.length / 12).toBe(9 * 9);
    for (const v of vertices(m)) {
      const wx = (v.x / 32 + v.y / 16) / 2 - center.x;
      const wy = (v.y / 16 - v.x / 32) / 2 - center.y;
      expect(v.weight).toBeCloseTo(earthWeight(Math.max(Math.abs(wx), Math.abs(wy)), 3.5), 5);
    }
    const at = worldToIso(center.x, center.y);
    expect(vertices(m).find((v) => v.x === at.x && v.y === at.y)?.weight).toBe(1);
  });

  it('no pinta tierra sobre el agua', () => {
    const wet = (x: number, y: number): boolean => x === center.x + 4;
    expect(cityEarth(center, side, wet).indices.length / 12).toBe(9 * 9 - 9);
  });
});

/** Un mundo de chunks de 4 × 4 en memoria: su `GroundAt` y sus chunks, por coordenadas. */
function world(chunks: Record<string, number[]>) {
  const at: GroundAt = (x, y) => {
    const tiles = chunks[`${Math.floor(x / size)},${Math.floor(y / size)}`];
    return tiles ? groundOf(tiles[(((y % size) + size) % size) * size + (((x % size) + size) % size)]) : undefined;
  };
  const get = (cx: number, cy: number) => chunk(chunks[`${cx},${cy}`] as number[], cx, cy);
  return { at, get };
}

/** El peso de una capa en un punto del mundo, si la capa lo tiene entre sus vértices. */
function weightAt(m: GroundMesh | undefined | null, x: number, y: number): number | undefined {
  if (!m) return undefined;
  const p = worldToIso(x, y);
  return vertices(m).find((v) => Math.abs(v.x - p.x) < 1e-3 && Math.abs(v.y - p.y) < 1e-3)?.weight;
}

const HILL = 2;
const MOUNTAIN = 3;

describe('la frontera entre terrenos (RN-LOOK-025, RN-LOOK-027, SPEC-GROUND §4.3)', () => {
  // Una columna de bosque (x = 2) en un prado.
  const column = flat(GRASS).map((t, i) => (i % size === 2 ? FOREST : t));

  it('la prioridad es fija: camino, hierba, colina, bosque, montaña; el agua va aparte', () => {
    expect(LAND_PRIORITY).toEqual(['earth', 'grass', 'hill', 'forest', 'mountain']);
    expect(LAND_PRIORITY).not.toContain('water');
  });

  it('el de más prioridad se pinta sobre el vecino de menos, nunca al revés', () => {
    const w = world({ '0,0': column });
    const layers = borderLayers(w.get(0, 0), size, w.at);
    expect([...layers.keys()]).toEqual(['forest']);
    const forest = layers.get('forest') as GroundMesh;
    // Los tiles de hierba que tocan la columna: los de x = 1 y x = 3. Ninguno de bosque.
    expect(forest.indices.length / 24).toBe(8);
    expect(weightAt(forest, 2, 1)).toBeUndefined();
    // Una hierba sin bosque al lado no lleva nada.
    expect(weightAt(forest, 0, 1)).toBeUndefined();
  });

  it('el peso es la parte de los tiles que tocan el punto: medio en la arista, cero en el centro del vecino', () => {
    const w = world({ '0,0': column });
    const forest = borderLayers(w.get(0, 0), size, w.at).get('forest') as GroundMesh;
    expect(weightAt(forest, 1, 1)).toBe(0);
    expect(weightAt(forest, 1.5, 1)).toBe(0.5);
    expect(weightAt(forest, 1.5, 1.5)).toBe(0.5);
    expect(weightAt(forest, 0.5, 1)).toBe(0);
    expect(weightAt(forest, 0.5, 1.5)).toBe(0);
    for (const v of vertices(forest)) expect(v.weight).toBeLessThanOrEqual(0.5);
  });

  it('un vecino sólo en diagonal toca una esquina: un cuarto, por debajo del umbral, y la esquina se redondea', () => {
    const tiles = flat(GRASS);
    tiles[2 * size + 2] = FOREST;
    const w = world({ '0,0': tiles });
    const forest = borderLayers(w.get(0, 0), size, w.at).get('forest') as GroundMesh;
    expect(forest.indices.length / 24).toBe(8);
    expect(weightAt(forest, 1.5, 1.5)).toBe(0.25);
    expect(weightAt(forest, 1, 1)).toBe(0);
    expect(0.25).toBeLessThan(BORDER_LOOK.threshold);
    // En el lado que comparten, medio.
    expect(weightAt(forest, 1.5, 2)).toBe(0.5);
  });

  it('con tres terrenos, cada capa cuenta el suyo y los de más prioridad: no queda un hueco del de menos entre los dos', () => {
    // Un camino (x = 1) entre un prado (x = 0) y un bosque (x = 2..3).
    const tiles = flat(GRASS).map((_, i) => (i % size === 1 ? ROAD : i % size >= 2 ? FOREST : GRASS));
    const w = world({ '0,0': tiles });
    const layers = borderLayers(w.get(0, 0), size, w.at);
    expect([...layers.keys()]).toEqual(['grass', 'forest']);
    // En el camino: la hierba entra por un lado y el bosque por el otro, y la capa de hierba cuenta también el bosque.
    expect(weightAt(layers.get('grass'), 0.5, 1)).toBe(0.5);
    expect(weightAt(layers.get('grass'), 1.5, 1)).toBe(0.5);
    expect(weightAt(layers.get('forest'), 1.5, 1)).toBe(0.5);
    expect(weightAt(layers.get('forest'), 0.5, 1)).toBe(0);
    expect(weightAt(layers.get('grass'), 1, 1)).toBe(0);
    // La hierba no recibe al camino, ni el bosque a nadie.
    expect(weightAt(layers.get('grass'), 0, 1)).toBeUndefined();
    expect(weightAt(layers.get('forest'), 2, 1)).toBeUndefined();
  });

  it('RN-LOOK-027: ninguna capa de borde llega al centro del tile vecino, ni pasa de medio tile', () => {
    for (const look of [BORDER_LOOK, GRASS_BORDER_LOOK, SAND_LOOK, WATER_EDGE_LOOK, SHALLOW_LOOK, FOAM_LOOK]) {
      expect(borderReach(look)).toBeLessThan(0.5);
      expect(borderReach(look)).toBeGreaterThan(0);
    }
    // De media, la frontera entra en torno a un tercio de tile o menos (Q2), y la arena más que el agua (Q3).
    expect(0.5 - BORDER_LOOK.threshold).toBeGreaterThan(0.1);
    expect(0.5 - BORDER_LOOK.threshold).toBeLessThanOrEqual(1 / 3);
    // La hierba entra en el camino menos que los demás: el camino de un tile sigue siendo camino.
    expect(GRASS_BORDER_LOOK.threshold).toBeGreaterThan(BORDER_LOOK.threshold);
    expect(2 * borderReach(GRASS_BORDER_LOOK)).toBeLessThan(0.7);
    expect(SAND_LOOK.threshold).toBeLessThan(WATER_EDGE_LOOK.threshold);
    expect(FOAM_LOOK.threshold).toBeLessThan(WATER_EDGE_LOOK.threshold);
  });

  it('entre chunks: sin el vecino el borde va sin mezcla; con él, la misma frontera a los dos lados', () => {
    const left = flat(GRASS);
    const right = flat(MOUNTAIN);
    const alone = world({ '0,0': left });
    expect(borderLayers(alone.get(0, 0), size, alone.at).size).toBe(0);
    const both = world({ '0,0': left, '1,0': right });
    const mine = borderLayers(both.get(0, 0), size, both.at).get('mountain') as GroundMesh;
    // La columna de hierba pegada al borde del chunk recibe la montaña del chunk de al lado.
    expect(mine.indices.length / 24).toBe(4);
    expect(weightAt(mine, 3.5, 1)).toBe(0.5);
    expect(weightAt(mine, 3, 1)).toBe(0);
    // El chunk de la montaña no recibe nada de la hierba.
    expect(borderLayers(both.get(1, 0), size, both.at).size).toBe(0);
    // Y en la esquina de cuatro chunks, cada uno ve lo mismo en el punto que comparten.
    const four = world({ '0,0': flat(GRASS), '1,0': flat(GRASS), '0,1': flat(GRASS), '1,1': flat(HILL) });
    const seen = [[0, 0], [1, 0], [0, 1]].map(([cx, cy]) => weightAt(borderLayers(four.get(cx as number, cy as number), size, four.at).get('hill'), 3.5, 3.5));
    expect(seen).toEqual([0.25, 0.25, 0.25]);
  });

  it('qué vecinos han llegado es un número que cambia cuando llega uno: entonces se rehace el borde', () => {
    const has = (known: string[]) => (cx: number, cy: number) => known.includes(`${cx},${cy}`);
    const none = neighboursKnown(5, 5, has([]));
    const east = neighboursKnown(5, 5, has(['6,5']));
    expect(none).toBe(0);
    expect(east).not.toBe(none);
    expect(neighboursKnown(5, 5, has(['6,5', '4,4']))).not.toBe(east);
    // El propio chunk no cuenta, ni uno que no es vecino.
    expect(neighboursKnown(5, 5, has(['5,5', '7,5']))).toBe(none);
    expect(neighboursKnown(5, 5, () => true)).toBe(255);
  });
});

describe('la orilla (RN-LOOK-026, SPEC-GROUND §4.4)', () => {
  // Agua en la columna x = 3.
  const tiles = flat(GRASS).map((t, i) => (i % size === 3 ? WATER : t));

  it('va sólo sobre la tierra que toca el agua, con el peso de cuánta agua toca cada punto', () => {
    const w = world({ '0,0': tiles });
    const shore = shoreLayer(w.get(0, 0), size, w.at) as GroundMesh;
    expect(shore.indices.length / 24).toBe(4);
    expect(weightAt(shore, 2.5, 1)).toBe(0.5);
    expect(weightAt(shore, 2, 1)).toBe(0);
    // Ni el agua ni la hierba de más allá llevan orilla: el tile de agua sigue siendo agua entera.
    expect(weightAt(shore, 3, 1)).toBeUndefined();
    expect(weightAt(shore, 1, 1)).toBeUndefined();
  });

  it('sin agua no hay orilla, y el agua no entra en la mezcla de terrenos', () => {
    const dry = world({ '0,0': flat(GRASS) });
    expect(shoreLayer(dry.get(0, 0), size, dry.at)).toBeNull();
    const w = world({ '0,0': tiles });
    expect(borderLayers(w.get(0, 0), size, w.at).size).toBe(0);
    const lake = world({ '0,0': flat(WATER) });
    expect(shoreLayer(lake.get(0, 0), size, lake.at)).toBeNull();
  });

  it('la orilla cruza el borde de un chunk cuando llega el vecino', () => {
    const alone = world({ '0,0': flat(GRASS) });
    expect(shoreLayer(alone.get(0, 0), size, alone.at)).toBeNull();
    const both = world({ '0,0': flat(GRASS), '1,0': flat(WATER) });
    expect(weightAt(shoreLayer(both.get(0, 0), size, both.at), 3.5, 2)).toBe(0.5);
  });

  it('la arena, el agua que entra, el agua clara y la espuma: la arena llega más lejos, y la espuma es una banda rota en el filo', () => {
    const kinds: GroundKind[] = ['sand', 'water'];
    for (const k of kinds) expect(GROUND_KINDS).toContain(k);
    expect(FOAM_LOOK.band).toBeGreaterThan(0);
    expect(FOAM_LOOK.broken).toBeGreaterThan(0);
    expect(FOAM_LOOK.tint?.slice(0, 3)).toEqual([1, 1, 1]);
    expect(SHALLOW_LOOK.band).toBeGreaterThan(0);
    expect(SHALLOW_LOOK.fade).toBeGreaterThan(FOAM_LOOK.fade as number);
    expect(WATER_EDGE_LOOK.band).toBeUndefined();
    expect(BASE_LOOK.band).toBeUndefined();
  });
});

/** Un contexto que sólo apunta los rectángulos. */
function rects() {
  const out: { x: number; y: number; w: number; h: number; fill: string }[] = [];
  const g = { fillStyle: '', fillRect: (x: number, y: number, w: number, h: number) => void out.push({ x, y, w, h, fill: g.fillStyle }) };
  return { g, out };
}

describe('las texturas por código (RN-LOOK-028, SPEC-GROUND Q8)', () => {
  it('un solo tono por terreno, el primero de su paleta, que llena el cuadrado', () => {
    expect(GROUND_TONE.grass).toBe(PALETTE.grass[0]);
    expect(GROUND_TONE.earth).toBe(PALETTE.road[0]);
    expect(GROUND_TONE.water).toBe(PALETTE.water[0]);
    for (const kind of GROUND_KINDS) {
      const { g, out } = rects();
      paintGround(g, kind, 128);
      expect(out[0]).toEqual({ x: 0, y: 0, w: 128, h: 128, fill: GROUND_TONE[kind] });
    }
  });

  it('casa consigo misma: lo que se sale por la derecha o por abajo entra por el otro lado', () => {
    for (const kind of GROUND_KINDS) {
      const { g, out } = rects();
      paintGround(g, kind, 128);
      const marks = out.slice(1);
      let wrapped = 0;
      for (const m of marks) {
        expect(m.x + m.w).toBeGreaterThan(0);
        expect(m.y + m.h).toBeGreaterThan(0);
        if (m.x + m.w <= 128 && m.y + m.h <= 128) continue;
        wrapped++;
        const twin = marks.some((o) => o.w === m.w && o.h === m.h && o.fill === m.fill
          && o.x === (m.x + m.w > 128 ? m.x - 128 : m.x) && o.y === (m.y + m.h > 128 ? m.y - 128 : m.y) && o !== m);
        expect(twin, `${kind}: un trazo cortado en el borde`).toBe(true);
      }
      expect(wrapped, kind).toBeGreaterThan(0);
    }
  });

  it('sale igual en cada arranque, y cada terreno es distinto', () => {
    const paint = (kind: (typeof GROUND_KINDS)[number]) => {
      const { g, out } = rects();
      paintGround(g, kind, 64);
      return JSON.stringify(out);
    };
    expect(paint('grass')).toBe(paint('grass'));
    expect(new Set(GROUND_KINDS.map(paint)).size).toBe(GROUND_KINDS.length);
  });

  it('el ruido del sombreador: dos canales distintos, opaco, fijo, y cerrado sobre sí mismo', () => {
    const n = noisePixels();
    expect(n.length).toBe(NOISE_PX * NOISE_PX * 4);
    expect(Array.from(noisePixels())).toEqual(Array.from(n));
    const at = (x: number, y: number, c: number): number => n[(y * NOISE_PX + x) * 4 + c] as number;
    let differ = 0;
    let min = 255;
    let max = 0;
    for (let i = 0; i < NOISE_PX; i++) {
      // El último píxel de una fila o columna sigue con el primero, sin salto.
      for (const c of [0, 1]) {
        expect(Math.abs(at(NOISE_PX - 1, i, c) - at(0, i, c))).toBeLessThan(24);
        expect(Math.abs(at(i, NOISE_PX - 1, c) - at(i, 0, c))).toBeLessThan(24);
      }
      if (at(i, i, 0) !== at(i, i, 1)) differ++;
      min = Math.min(min, at(i, i, 0));
      max = Math.max(max, at(i, i, 0));
      expect(at(i, i, 3)).toBe(255);
    }
    expect(differ).toBeGreaterThan(NOISE_PX / 2);
    expect(max - min).toBeGreaterThan(80);
  });
});

describe('las texturas del suelo en el índice (RN-LOOK-013, ADR-056 §4)', () => {
  const provenance = { source: 'tools/art/ground.py', tool: 'Blender 5.3.1', generatedAt: '2026-12-29', license: 'Propio (Empires Online)', thirdParty: [] };
  const row = { id: 'ground-grass', kind: 'grass', image: 'ground-grass.webp', size: 512, provenance };
  const index = (...ground: unknown[]) => parseIndex({ version: 1, atlases: [], ground });

  it('un índice sin la lista vale y no trae ninguna; con ella, cada fila entera', () => {
    const none = parseIndex({ version: 1, atlases: [] });
    expect(none.ok && none.value.ground).toEqual([]);
    const p = index(row, { ...row, id: 'ground-water', kind: 'water', image: 'ground-water.webp' });
    expect(p.ok && p.value.ground).toEqual([row, { ...row, id: 'ground-water', kind: 'water', image: 'ground-water.webp' }]);
  });

  it('rechaza lo que no es del contrato: clase, formato, rutas, tamaño, repetidos y procedencia', () => {
    for (const bad of [
      { kind: 'lava' }, { kind: 'toString' }, { image: 'ground-grass.png' }, { image: '../x.webp' }, { image: 'http://x/y.webp' },
      { size: 0 }, { size: 512.5 }, { size: '512' }, { id: 'Mal id' }, { provenance: undefined }, { provenance: { ...provenance, tool: '' } },
    ]) {
      expect(index({ ...row, ...bad }).ok, JSON.stringify(bad)).toBe(false);
    }
    expect(index(row, row).ok).toBe(false);
    expect(index(row, { ...row, id: 'ground-grass-2' }).ok, 'la misma clase dos veces').toBe(false);
    expect(parseIndex({ version: 1, atlases: [], ground: {} }).ok).toBe(false);
    // Un id no puede ser a la vez un atlas y una textura.
    const atlas = { id: 'ground-grass', json: 'x.json', image: 'x.png', provenance };
    expect(parseIndex({ version: 1, atlases: [atlas], ground: [row] }).ok).toBe(false);
  });
});

describe('la carga de las texturas del suelo (RN-LOOK-028, RN-LOOK-014)', () => {
  const provenance = { source: 's', tool: 'Blender 5.3.1', generatedAt: '2026-12-29', license: 'Propio', thirdParty: [] };
  const ground = (...kinds: string[]) => kinds.map((kind) => ({ id: `ground-${kind}`, kind, image: `ground-${kind}.webp`, size: 512, provenance }));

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

  it('encendido pide cada textura al arrancar y entrega la que llega con su tamaño', async () => {
    const { d, fetched, warn } = deps(
      { '/art/index.json': { version: 1, atlases: [], ground: ground('grass', 'water') } },
      { '/art/ground-grass.webp': [512, 512], '/art/ground-water.webp': [512, 512] },
    );
    const onGround = vi.fn();
    const loader = startImageArt(true, d, vi.fn(), onGround)!;
    expect(await loader.ground).toBe(2);
    expect(await loader.started).toBe(0);
    expect(fetched.sort()).toEqual(['/art/ground-grass.webp', '/art/ground-water.webp', '/art/index.json']);
    expect(onGround.mock.calls.map((c) => [c[0].entry.kind, c[0].image]).sort()).toEqual([['grass', '/art/ground-grass.webp'], ['water', '/art/ground-water.webp']]);
    expect(warn).not.toHaveBeenCalled();
  });

  it('la que no llega o no mide lo que dice el índice se avisa una vez, y las demás llegan', async () => {
    const { d, warn } = deps(
      { '/art/index.json': { version: 1, atlases: [], ground: ground('grass', 'water', 'sand') } },
      { '/art/ground-grass.webp': [512, 512], '/art/ground-sand.webp': [256, 512] },
    );
    const onGround = vi.fn();
    expect(await startImageArt(true, d, vi.fn(), onGround)!.ground).toBe(1);
    expect(onGround.mock.calls.map((c) => c[0].entry.kind)).toEqual(['grass']);
    expect(warn).toHaveBeenCalledTimes(2);
    expect(warn.mock.calls.map((c) => String(c[0])).sort()[0]).toContain('ground-sand');
  });

  it('apagado no pide nada; sin índice, ninguna; y quien no escucha el suelo no falla', async () => {
    const off = deps({});
    expect(startImageArt(false, off.d, vi.fn(), vi.fn())).toBeNull();
    expect(off.fetched).toEqual([]);
    const lost = deps({});
    expect(await startImageArt(true, lost.d, vi.fn(), vi.fn())!.ground).toBe(0);
    const deaf = deps({ '/art/index.json': { version: 1, atlases: [], ground: ground('grass') } }, { '/art/ground-grass.webp': [512, 512] });
    expect(await startImageArt(true, deaf.d, vi.fn())!.ground).toBe(1);
  });
});
