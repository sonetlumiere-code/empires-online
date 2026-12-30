/**
 * Un chunk como malla (SPEC-WORLD-LOOK §4.3): cuatro vértices por tile de terreno y cuatro
 * por adorno, con las coordenadas de textura del atlas. Puro: Pixi sólo recibe los números.
 */
import { TILE_H, TILE_W, worldToIso } from '../iso';
import type { ChunkTerrain } from '../../state/world';
import type { Frame, Layout } from './atlas';
import { VARIANTS, decorName, terrainName, type DecorArt, type TerrainArt } from './catalog';
import { imageDecorName } from './imageNames';
import { fbm, valueNoise } from './noise';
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

/** Árboles de un tile lleno (SPEC-FOREST-DECOR Q3), y las rocas que como mucho lleva una colina llena. */
export const TREES_PER_TILE = 1;
export const ROCKS_PER_TILE = 2;
const CAPACITY = 100;
/** Por debajo de esto, un tile de bosque enseña además un tocón: se está talando (SPEC-FOREST-DECOR §4.2). */
export const FELLING_BELOW = 50;
/** Los tocones de un tile agotado. */
export const STUMPS_WHEN_GONE = 2;

/**
 * Las especies con imagen (SPEC-FOREST-DECOR Q2): roble, encina, haya, pino piñonero, abeto y
 * ciprés. Las tres primeras son frondosas. Sin imágenes, cada una se pinta con el árbol por
 * código que más se le parece (`CODE_TREE`).
 */
export const TREE_SPECIES = 6;
const LEAFY_SPECIES = 3;
const CODE_TREE: readonly number[] = [0, 1, 0, 2, 3, 2];
export const isConifer = (species: number): boolean => species >= LEAFY_SPECIES;

export interface Placed {
  /** El nombre del dibujo por código; `null` si sólo existe con imagen (los adornos del prado). */
  readonly name: string | null;
  /** El nombre de su imagen, si su clase tiene: con ella se pinta si ha llegado (RN-LOOK-007). */
  readonly img: string | null;
  readonly x: number;
  readonly y: number;
}

/** El lado de un rodal, en tiles: dentro de él domina una especie. */
const GROVE = 7;

/** La especie del árbol de un tile: la de su rodal, con alguno suelto de las demás. */
export function speciesOf(x: number, y: number): number {
  // El borde del rodal no es una recta: cada tile mira un poco más allá.
  const gx = Math.floor((x + (tileHash(x, y, 91) % 3)) / GROVE);
  const gy = Math.floor((y + (tileHash(x, y, 92) % 3)) / GROVE);
  const dominant = tileHash(gx, gy, 93) % TREE_SPECIES;
  const h = tileHash(x, y, 94);
  return h % 7 === 0 ? (dominant + 1 + ((h >>> 8) % (TREE_SPECIES - 1))) % TREE_SPECIES : dominant;
}

/** Cuántos quedan de `full`: los que tocan a lo que queda, y al menos uno mientras quede algo. */
export function standing(full: number, remaining: number): number {
  const r = Math.max(0, Math.min(CAPACITY, remaining));
  return r === 0 ? 0 : Math.max(1, Math.round((full * r) / CAPACITY));
}

const SPOTS: readonly (readonly [number, number])[] = [[-11, -2], [10, 4]];

/**
 * El bosque de un tile (SPEC-FOREST-DECOR §4.2, RN-LOOK-030): un árbol mientras queda madera; por
 * debajo de la mitad, además un tocón a su lado; agotado, sólo tocones.
 */
function forestOf(x: number, y: number, remaining: number): Placed[] {
  const at = worldToIso(x, y);
  const species = speciesOf(x, y);
  const stump = isConifer(species) ? 1 : 0;
  const h = tileHash(x, y, 0);
  const out: Placed[] = [];
  const jitter = (k: number): readonly [number, number] => [((tileHash(x, y, k) >>> 4) % 15) - 7, ((tileHash(x, y, k) >>> 9) % 7) - 3];
  const stumpAt = (spot: number): void => {
    const [sx, sy] = SPOTS[spot] as readonly [number, number];
    const [jx, jy] = jitter(10 + spot);
    out.push({ name: decorName('stump', stump * 2), img: imageDecorName('stump', stump), x: at.x + sx + jx / 2, y: at.y + sy + jy / 2 });
  };
  const left = Math.max(0, Math.min(CAPACITY, remaining));
  if (left > 0) {
    // Suelto: con poco juego, los de una diagonal caen en columna y el bosque sale a rayas.
    out.push({ name: decorName('tree', CODE_TREE[species] as number), img: imageDecorName('tree', species), x: at.x + ((h >>> 4) % 21) - 10, y: at.y + ((h >>> 9) % 9) - 4 });
    if (left < FELLING_BELOW) stumpAt(h % 2);
  } else {
    for (let k = 0; k < STUMPS_WHEN_GONE; k++) stumpAt(k);
  }
  return out.sort((a, b) => a.y - b.y || a.x - b.x);
}

/** Los adornos del prado (SPEC-FOREST-DECOR Q4), por lo que son: hierbas, flores, arbustos y piedras. */
const MEADOW_SETS: readonly (readonly number[])[] = [
  [0, 1, 3, 4, 5, 0, 1], // un corro de flores entre matas
  [7, 8, 6, 0, 2], // matorral: lentisco, jara y lavanda
  [9, 10, 2, 1], // un pedregal con hierba seca
];
/** El lado de un corro, en tiles, y cuánta parte del prado ocupan. */
export const MEADOW_PATCH = 5;
const MEADOW_PATCH_ABOVE = 0.63;
/** Dentro de un corro, la parte de los tiles que lleva algo; fuera, casi ninguno. */
const MEADOW_IN = 0.6;
const MEADOW_OUT = 0.025;

/**
 * Los adornos del prado en un tile (RN-LOOK-031): salen de sus coordenadas, van en corros con
 * claros y cada corro es de una clase. No tienen dibujo por código: sin su imagen no se pintan.
 */
function meadowOf(x: number, y: number): Placed[] {
  const inPatch = fbm(x, y, MEADOW_PATCH, 41, 2) > MEADOW_PATCH_ABOVE;
  const h = tileHash(x, y, 40);
  if ((h % 1000) / 1000 >= (inPatch ? MEADOW_IN : MEADOW_OUT)) return [];
  // La clase del corro cambia despacio: los vecinos comparten la suya.
  const set = MEADOW_SETS[Math.floor(valueNoise(x, y, MEADOW_PATCH * 2, 43) * MEADOW_SETS.length) % MEADOW_SETS.length] as readonly number[];
  const at = worldToIso(x, y);
  const n = inPatch && (h >>> 10) % 3 === 0 ? 2 : 1;
  const out: Placed[] = [];
  for (let i = 0; i < n; i++) {
    const k = tileHash(x, y, 44 + i);
    // Repartidos por el rombo del tile, sin salirse: dentro de su mitad en cada eje.
    const u = ((k >>> 4) % 100) / 100 - 0.5;
    const v = ((k >>> 12) % 100) / 100 - 0.5;
    out.push({ name: null, img: imageDecorName('meadow', set[k % set.length] as number), x: at.x + (u - v) * 28, y: at.y + (u + v) * 14 });
  }
  return out.sort((a, b) => a.y - b.y || a.x - b.x);
}

/** Los adornos de un tile, de detrás a delante. */
export function decorOf(terrain: TerrainArt, x: number, y: number, remaining: number): Placed[] {
  if (terrain === 'forest') return forestOf(x, y, remaining);
  if (terrain === 'grass') return meadowOf(x, y);
  // Menos piezas y mayores (SPEC-FOREST-DECOR Q5): una o dos rocas por tile de colina, y un peñasco por tile de montaña.
  const spec: Partial<Record<TerrainArt, { kind: 'rock' | 'peak'; gone: 'rubble' | null; n: number }>> = {
    // Casi siempre una: dos en cada tile hacen de la colina un pedregal que tapa su suelo.
    hill: { kind: 'rock', gone: 'rubble', n: tileHash(x, y, 30) % 4 === 0 ? ROCKS_PER_TILE : 1 },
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
    out.push({ name: decorName(kind, h % VARIANTS), img: imageDecorName(kind, h % 2), x: at.x + sx + ((h >>> 4) % 17) - 8, y: at.y + sy + ((h >>> 9) % 9) - 4 });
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
 * Los adornos de un chunk por filas (SPEC-FOREST-DECOR §4.5, RN-LOOK-032): una fila por
 * diagonal del mundo (`x + y`), que es el orden de dibujo de todo lo que se levanta del suelo.
 * Cada fila, una malla por hoja; las sombras van en el suelo y no se ordenan: una por hoja.
 */
export interface DecorRows {
  /** Las filas, por su `x + y` del mundo, de la más lejana a la más cercana. */
  readonly rows: ReadonlyMap<number, ReadonlyMap<string, MeshData>>;
  readonly shadows: ReadonlyMap<string, MeshData>;
}

/** El orden de dibujo de la fila de adornos de una diagonal: detrás de la unidad de su mismo tile. */
export const decorDepth = (diagonal: number): number => diagonal + 0.25;

/** De dónde sale un adorno; `null` si no hay con qué pintarlo (uno del prado sin su imagen). */
type DecorPicker = (p: Placed) => DecorPick | null;

function buildDecor(
  chunk: ChunkTerrain,
  chunkSize: number,
  sheets: ReadonlyMap<string, Sheet>,
  pick: DecorPicker,
  remainingAt: (x: number, y: number) => number,
  isClear: (x: number, y: number) => boolean,
  rowOf: (x: number, y: number) => number,
): { rows: Map<number, Map<string, Builder>>; shadows: Map<string, Builder> } {
  const rows = new Map<number, Map<string, Builder>>();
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
        const got = pick(p);
        if (!got) continue;
        const scale = (sheets.get(got.sheet) as Sheet | undefined)?.scale ?? 1;
        const key = rowOf(x, y);
        let row = rows.get(key);
        if (!row) {
          row = new Map();
          rows.set(key, row);
        }
        builder(row, got.sheet).sprite(got.frame, p.x, p.y, scale);
        if (got.shadow) builder(shadows, got.sheet).sprite(got.shadow, p.x, p.y, scale);
      }
    }
  }
  return { rows, shadows };
}

const done = (from: Map<string, Builder>): Map<string, MeshData> =>
  new Map([...from].filter(([, b]) => !b.empty).map(([k, b]) => [k, b.data]));

/** Los adornos de un chunk, fila a fila, con una malla por cada hoja de la que salen. */
export function decorRows(
  chunk: ChunkTerrain,
  chunkSize: number,
  sheets: ReadonlyMap<string, Sheet>,
  pick: DecorPicker,
  remainingAt: (x: number, y: number) => number,
  isClear: (x: number, y: number) => boolean = () => false,
): DecorRows {
  const built = buildDecor(chunk, chunkSize, sheets, pick, remainingAt, isClear, (x, y) => x + y);
  return { rows: new Map([...built.rows].map(([d, row]) => [d, done(row)])), shadows: done(built.shadows) };
}

/**
 * Los adornos de un chunk en una sola tanda, de detrás a delante, con una malla por cada hoja
 * de la que salen: cada malla lleva una sola textura. Las sombras aparte van en la suya, por hoja.
 */
export function decorMeshes(
  chunk: ChunkTerrain,
  chunkSize: number,
  sheets: ReadonlyMap<string, Sheet>,
  pick: DecorPicker,
  remainingAt: (x: number, y: number) => number,
  isClear: (x: number, y: number) => boolean = () => false,
): DecorMeshes {
  const built = buildDecor(chunk, chunkSize, sheets, pick, remainingAt, isClear, () => 0);
  return { bodies: done(built.rows.get(0) ?? new Map()), shadows: done(built.shadows) };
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
  const m = decorMeshes(chunk, chunkSize, sheets, (p) => (p.name === null ? null : { sheet: CODE_SHEET, frame: planFrame(plan, p.name), shadow: null }), remainingAt, isClear);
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
