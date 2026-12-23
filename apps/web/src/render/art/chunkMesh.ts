/**
 * Un chunk como malla (SPEC-WORLD-LOOK §4.3): cuatro vértices por tile de terreno y cuatro
 * por adorno, con las coordenadas de textura del atlas. Puro: Pixi sólo recibe los números.
 */
import { TILE_H, TILE_W, worldToIso } from '../iso';
import type { ChunkTerrain } from '../../state/world';
import type { Frame, Layout } from './atlas';
import { VARIANTS, decorName, terrainName, type DecorArt, type TerrainArt } from './catalog';
import { waveName } from './units';

export interface MeshData {
  readonly positions: Float32Array;
  readonly uvs: Float32Array;
  readonly indices: Uint32Array;
}

/** Índice = valor del byte de `TerrainType`. */
export const TERRAIN_ART: readonly TerrainArt[] = ['grass', 'forest', 'hill', 'mountain', 'water', 'road'];

/** Un entero estable del tile: la misma variación siempre y para todos (RN-LOOK-002). */
export function tileHash(x: number, y: number, salt = 0): number {
  let h = Math.imul(x + 0x9e37, 374761393) ^ Math.imul(y + 0x79b9, 668265263) ^ Math.imul(salt + 1, 2246822519);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return (h ^ (h >>> 16)) >>> 0;
}

/** Árboles de un tile lleno, y rocas de una colina llena. */
export const TREES_PER_TILE = 2;
export const ROCKS_PER_TILE = 2;
const CAPACITY = 100;

export interface Placed {
  readonly name: string;
  readonly x: number;
  readonly y: number;
}

/** El lado de un rodal, en tiles: dentro de él los árboles son de la misma clase. */
const GROVE = 7;

/** La variante de un adorno. Los árboles van por rodales, frondosos o pinos, con alguno suelto. */
function variantOf(kind: DecorArt, x: number, y: number, hash: number): number {
  if (kind !== 'tree') return hash % VARIANTS;
  // El borde del rodal no es una recta: cada tile mira un poco más allá.
  const gx = Math.floor((x + (tileHash(x, y, 91) % 3)) / GROVE);
  const gy = Math.floor((y + (tileHash(x, y, 92) % 3)) / GROVE);
  const pines = tileHash(gx, gy, 93) % 10 < 3;
  const odd = hash % 11 === 0;
  return (pines !== odd ? 2 : 0) + (hash % 2);
}

/** Cuántos quedan de `full`: los que tocan a lo que queda, y al menos uno mientras quede algo. */
export function standing(full: number, remaining: number): number {
  const r = Math.max(0, Math.min(CAPACITY, remaining));
  return r === 0 ? 0 : Math.max(1, Math.round((full * r) / CAPACITY));
}

const SPOTS: readonly (readonly [number, number])[] = [[-11, -2], [10, 4]];

/** Los adornos de un tile, de detrás a delante. */
export function decorOf(terrain: TerrainArt, x: number, y: number, remaining: number): Placed[] {
  const spec: Partial<Record<TerrainArt, { kind: DecorArt; gone: DecorArt | null; n: number }>> = {
    forest: { kind: 'tree', gone: 'stump', n: TREES_PER_TILE },
    hill: { kind: 'rock', gone: 'rubble', n: ROCKS_PER_TILE },
    mountain: { kind: 'peak', gone: null, n: 1 },
  };
  const s = spec[terrain];
  if (!s) return [];
  const at = worldToIso(x, y);
  const left = s.gone === null ? s.n : standing(s.n, remaining);
  const out: Placed[] = [];
  for (let i = 0; i < s.n; i++) {
    const kind = i < left ? s.kind : s.gone;
    if (kind === null) continue;
    const h = tileHash(x, y, i);
    const [sx, sy] = s.n === 1 ? [0, 0] : (SPOTS[i] as readonly [number, number]);
    out.push({
      name: decorName(kind, variantOf(kind, x, y, h)),
      // Sueltos: con poco juego, los de una diagonal caen en columna y el bosque sale a rayas.
      x: at.x + sx + ((h >>> 4) % 17) - 8,
      y: at.y + sy + ((h >>> 9) % 9) - 4,
    });
  }
  return out.sort((a, b) => a.y - b.y || a.x - b.x);
}

/**
 * Una hoja de la que salen recortes (el atlas por código o uno de imagen): su tamaño en sus
 * propias unidades, y cuántas de ellas caben en un píxel de escena (1 en el atlas por código,
 * cuyos recortes ya están en píxeles de escena; su `resolution` en uno de imagen).
 */
export interface Sheet {
  readonly width: number;
  readonly height: number;
  readonly scale: number;
}

class Builder {
  private readonly p: number[] = [];
  private readonly t: number[] = [];
  private readonly i: number[] = [];
  constructor(private readonly plan: Pick<Sheet, 'width' | 'height'>) {}

  quad(pts: readonly number[], uv: readonly number[]): void {
    const base = this.p.length / 2;
    this.p.push(...pts);
    for (let k = 0; k < uv.length; k += 2) this.t.push((uv[k] as number) / this.plan.width, (uv[k + 1] as number) / this.plan.height);
    this.i.push(base, base + 1, base + 2, base, base + 2, base + 3);
  }

  /** Un recorte con su ancla en (x, y) de la escena. */
  sprite(f: Frame, x: number, y: number, scale: number): void {
    const l = x - f.ax / scale;
    const t = y - f.ay / scale;
    const w = f.w / scale;
    const h = f.h / scale;
    this.quad([l, t, l + w, t, l + w, t + h, l, t + h], [f.x, f.y, f.x + f.w, f.y, f.x + f.w, f.y + f.h, f.x, f.y + f.h]);
  }

  get empty(): boolean {
    return this.i.length === 0;
  }

  get data(): MeshData {
    return { positions: new Float32Array(this.p), uvs: new Float32Array(this.t), indices: new Uint32Array(this.i) };
  }
}

/** El recorte de un nombre en el atlas por código; falla si no lo tiene. */
export const planFrame = (plan: Layout, name: string): Frame => {
  const f = plan.frames.get(name);
  if (!f) throw new Error(`dibujo sin sitio en el atlas: ${name}`);
  return f;
};

/** El suelo: el rombo de cada tile, con la textura de su rectángulo en el atlas. */
export function terrainMesh(chunk: ChunkTerrain, chunkSize: number, plan: Layout): MeshData {
  const b = new Builder(plan);
  for (let ly = 0; ly < chunk.size; ly++) {
    for (let lx = 0; lx < chunk.size; lx++) {
      const x = chunk.cx * chunkSize + lx;
      const y = chunk.cy * chunkSize + ly;
      const kind = TERRAIN_ART[chunk.tiles[ly * chunk.size + lx] ?? -1] ?? 'grass';
      const f = planFrame(plan, terrainName(kind, tileHash(x, y) % VARIANTS));
      const c = worldToIso(x, y);
      const w = TILE_W / 2;
      const h = TILE_H / 2;
      b.quad(
        [c.x, c.y - h, c.x + w, c.y, c.x, c.y + h, c.x - w, c.y],
        [f.x + w, f.y, f.x + f.w, f.y + h, f.x + w, f.y + f.h, f.x, f.y + h],
      );
    }
  }
  return b.data;
}

/** Un adorno resuelto: de qué hoja sale, su recorte y, si la tiene aparte, su sombra. */
export interface DecorPick {
  readonly sheet: string;
  readonly frame: Frame;
  readonly shadow: Frame | null;
}

/** Los adornos de un chunk repartidos por hoja (SPEC-WORLD-SPRITES §4.1): una malla por hoja y otra con sus sombras. */
export interface DecorMeshes {
  readonly bodies: ReadonlyMap<string, MeshData>;
  readonly shadows: ReadonlyMap<string, MeshData>;
}

/**
 * Los adornos de un chunk, de detrás a delante, con una malla por cada hoja de la que salen:
 * cada malla lleva una sola textura. Las sombras aparte van en la suya, por hoja.
 */
export function decorMeshes(
  chunk: ChunkTerrain,
  chunkSize: number,
  sheets: ReadonlyMap<string, Sheet>,
  pick: (name: string) => DecorPick,
  remainingAt: (x: number, y: number) => number,
  isClear: (x: number, y: number) => boolean = () => false,
): DecorMeshes {
  const bodies = new Map<string, Builder>();
  const shadows = new Map<string, Builder>();
  const builder = (to: Map<string, Builder>, key: string): Builder => {
    let b = to.get(key);
    if (!b) {
      const sheet = sheets.get(key);
      if (!sheet) throw new Error(`hoja desconocida: ${key}`);
      b = new Builder(sheet);
      to.set(key, b);
    }
    return b;
  };
  // Por diagonales: lo que está más al fondo (menor x+y) se pinta antes.
  for (let d = 0; d <= 2 * (chunk.size - 1); d++) {
    for (let lx = Math.max(0, d - chunk.size + 1); lx <= Math.min(d, chunk.size - 1); lx++) {
      const ly = d - lx;
      const x = chunk.cx * chunkSize + lx;
      const y = chunk.cy * chunkSize + ly;
      const kind = TERRAIN_ART[chunk.tiles[ly * chunk.size + lx] ?? -1] ?? 'grass';
      if (isClear(x, y)) continue;
      for (const p of decorOf(kind, x, y, remainingAt(x, y))) {
        const got = pick(p.name);
        const scale = (sheets.get(got.sheet) as Sheet | undefined)?.scale ?? 1;
        builder(bodies, got.sheet).sprite(got.frame, p.x, p.y, scale);
        if (got.shadow) builder(shadows, got.sheet).sprite(got.shadow, p.x, p.y, scale);
      }
    }
  }
  const done = (from: Map<string, Builder>): Map<string, MeshData> =>
    new Map([...from].filter(([, b]) => !b.empty).map(([k, b]) => [k, b.data]));
  return { bodies: done(bodies), shadows: done(shadows) };
}

/** La hoja del atlas por código en `decorMeshes`. */
export const CODE_SHEET = 'code';

/** Los adornos de un chunk con el atlas por código, de detrás a delante; `null` si no tiene ninguno. */
export function decorMesh(
  chunk: ChunkTerrain,
  chunkSize: number,
  plan: Layout,
  remainingAt: (x: number, y: number) => number,
  /** Los tiles despejados: la zona urbana de una ciudad no lleva árboles ni rocas. */
  isClear: (x: number, y: number) => boolean = () => false,
): MeshData | null {
  const sheets = new Map([[CODE_SHEET, { width: plan.width, height: plan.height, scale: 1 }]]);
  const m = decorMeshes(chunk, chunkSize, sheets, (name) => ({ sheet: CODE_SHEET, frame: planFrame(plan, name), shadow: null }), remainingAt, isClear);
  return m.bodies.get(CODE_SHEET) ?? null;
}

/** Una ola cada tantos tiles de agua. */
const WAVE_EVERY = 3;

/** Las olas de un chunk en un fotograma; `null` si no tiene agua que mover. */
export function waveMesh(chunk: ChunkTerrain, chunkSize: number, plan: Layout, frame: number): MeshData | null {
  const b = new Builder(plan);
  const f = planFrame(plan, waveName(frame));
  let any = false;
  for (let ly = 0; ly < chunk.size; ly++) {
    for (let lx = 0; lx < chunk.size; lx++) {
      if (TERRAIN_ART[chunk.tiles[ly * chunk.size + lx] ?? -1] !== 'water') continue;
      const x = chunk.cx * chunkSize + lx;
      const y = chunk.cy * chunkSize + ly;
      const h = tileHash(x, y, 7);
      if (h % WAVE_EVERY !== 0) continue;
      any = true;
      const c = worldToIso(x, y);
      const l = c.x - f.ax + ((h >>> 4) % 9) - 4;
      const t = c.y - f.ay + ((h >>> 8) % 5) - 2;
      b.quad([l, t, l + f.w, t, l + f.w, t + f.h, l, t + f.h], [f.x, f.y, f.x + f.w, f.y, f.x + f.w, f.y + f.h, f.x, f.y + f.h]);
    }
  }
  return any ? b.data : null;
}
