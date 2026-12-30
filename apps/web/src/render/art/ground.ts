/**
 * El suelo continuo (SPEC-GROUND, ADR-056): cada chunk pinta su suelo en capas de malla, una
 * por textura. Cada vértice lleva su posición, dónde cae en la textura repetida, un peso
 * (cuánto de esa capa hay ahí) y un tono (la variación grande). Puro: Pixi sólo recibe números.
 */
import { worldToIso } from '../iso';
import type { ChunkTerrain } from '../../state/world';
import { fbm } from './noise';

/** Las texturas del suelo. La tierra sirve al camino y a la ciudad. */
export const GROUND_KINDS = ['grass', 'dry', 'forest', 'earth', 'hill', 'mountain', 'sand', 'water'] as const;
export type GroundKind = (typeof GROUND_KINDS)[number];

/** Lo que cubre una textura antes de repetirse, en píxeles de escena: 8 tiles de ancho (RN-LOOK-024). */
export const GROUND_TEXTURE_PX = 512;

/** La textura de cada terreno. Índice = valor del byte de `TerrainType`. */
export const TERRAIN_GROUND: readonly GroundKind[] = ['grass', 'forest', 'hill', 'mountain', 'water', 'earth'];

export const groundOf = (terrain: number | undefined): GroundKind => TERRAIN_GROUND[terrain ?? -1] ?? 'grass';

export interface GroundMesh {
  readonly positions: Float32Array;
  readonly uvs: Float32Array;
  /** Por vértice: el peso de la capa y su tono. */
  readonly blend: Float32Array;
  readonly indices: Uint32Array;
}

/** Cómo decide el sombreador dónde se ve una capa a partir del peso de sus vértices. */
export interface LayerLook {
  /** El peso a partir del cual la capa se ve. */
  readonly threshold: number;
  /** Cuánto mueve el ruido ese borde, en unidades de peso. */
  readonly noise: number;
  /** Media anchura del paso de no verse a verse: pequeña, un borde nítido; grande, un fundido. */
  readonly soft: number;
  /** Cuánto asoma la capa por las partes claras de su textura. */
  readonly grain: number;
  /** Lo opaca que llega a ser. */
  readonly opacity: number;
}

/** La base: se ve entera. */
export const BASE_LOOK: LayerLook = { threshold: 0.5, noise: 0, soft: 0.01, grain: 0, opacity: 1 };
/** Las manchas de pasto seco: un fundido ancho, sin borde. */
export const DRY_LOOK: LayerLook = { threshold: 0.61, noise: 0.08, soft: 0.11, grain: 0.3, opacity: 0.75 };
/** La tierra de la ciudad: un borde irregular y casi nítido. */
export const EARTH_LOOK: LayerLook = { threshold: 0.58, noise: 0.5, soft: 0.07, grain: 0.6, opacity: 0.92 };

/** El tono de un punto del mundo: un cambio lento, de más de diez tiles (SPEC-GROUND §4.2). */
export const TONE_SCALE = 14;
export const TONE_RANGE = 0.16;
export const toneAt = (x: number, y: number): number => 1 + TONE_RANGE * (fbm(x, y, TONE_SCALE, 3) - 0.5);

/** Cuánto pasto seco hay en un punto, de 0 a 1: manchas de varios tiles. */
export const DRY_SCALE = 9;
export const dryAt = (x: number, y: number): number => fbm(x, y, DRY_SCALE, 7);

/** Lo más que se aparta el brillo de una textura del de su entorno: lo que puede mover un borde su grano. */
export const GRAIN_REACH = 0.15;

/** El peso de un tile entero. */
const FULL = 1;

class LayerBuilder {
  private readonly p: number[] = [];
  private readonly t: number[] = [];
  private readonly b: number[] = [];
  private readonly i: number[] = [];
  /** Un desplazamiento entero de la textura: no cambia lo que se ve y deja las coordenadas pequeñas. */
  private readonly u0: number;
  private readonly v0: number;

  constructor(originX: number, originY: number) {
    const o = worldToIso(originX, originY);
    this.u0 = Math.floor(o.x / GROUND_TEXTURE_PX);
    this.v0 = Math.floor(o.y / GROUND_TEXTURE_PX);
  }

  private vertex(x: number, y: number, weight: number): number {
    const at = worldToIso(x, y);
    this.p.push(at.x, at.y);
    this.t.push(at.x / GROUND_TEXTURE_PX - this.u0, at.y / GROUND_TEXTURE_PX - this.v0);
    this.b.push(weight, toneAt(x, y));
    return this.p.length / 2 - 1;
  }

  /** El rombo de un tile con el mismo peso en todo él: dos triángulos. */
  flat(x: number, y: number): void {
    const a = this.vertex(x - 0.5, y - 0.5, FULL);
    const b = this.vertex(x + 0.5, y - 0.5, FULL);
    const c = this.vertex(x + 0.5, y + 0.5, FULL);
    const d = this.vertex(x - 0.5, y + 0.5, FULL);
    this.i.push(a, b, c, a, c, d);
  }

  /** El rombo de un tile con un peso por punto: sus esquinas y su centro, en abanico. */
  fan(x: number, y: number, weightAt: (x: number, y: number) => number): void {
    const at = (px: number, py: number): number => this.vertex(px, py, weightAt(px, py));
    const o = at(x, y);
    const a = at(x - 0.5, y - 0.5);
    const b = at(x + 0.5, y - 0.5);
    const c = at(x + 0.5, y + 0.5);
    const d = at(x - 0.5, y + 0.5);
    this.i.push(o, a, b, o, b, c, o, c, d, o, d, a);
  }

  get empty(): boolean {
    return this.i.length === 0;
  }

  get data(): GroundMesh {
    return { positions: new Float32Array(this.p), uvs: new Float32Array(this.t), blend: new Float32Array(this.b), indices: new Uint32Array(this.i) };
  }
}

function eachTile(chunk: ChunkTerrain, chunkSize: number, visit: (x: number, y: number, kind: GroundKind) => void): void {
  for (let ly = 0; ly < chunk.size; ly++) {
    for (let lx = 0; lx < chunk.size; lx++) {
      visit(chunk.cx * chunkSize + lx, chunk.cy * chunkSize + ly, groundOf(chunk.tiles[ly * chunk.size + lx]));
    }
  }
}

/** La base de un chunk: cada tile con la textura de su terreno, una malla por textura presente. */
export function baseLayers(chunk: ChunkTerrain, chunkSize: number): Map<GroundKind, GroundMesh> {
  const builders = new Map<GroundKind, LayerBuilder>();
  eachTile(chunk, chunkSize, (x, y, kind) => {
    let b = builders.get(kind);
    if (!b) {
      b = new LayerBuilder(chunk.cx * chunkSize, chunk.cy * chunkSize);
      builders.set(kind, b);
    }
    b.flat(x, y);
  });
  return new Map([...builders].map(([k, b]) => [k, b.data]));
}

/**
 * El pasto seco de un chunk, sobre su hierba: `null` si no le toca ninguna mancha. El peso sale
 * de las coordenadas del mundo, así que la mancha cruza los tiles y los chunks sin costura.
 */
export function dryLayer(chunk: ChunkTerrain, chunkSize: number, look: LayerLook = DRY_LOOK): GroundMesh | null {
  const b = new LayerBuilder(chunk.cx * chunkSize, chunk.cy * chunkSize);
  // Por debajo de esto la capa no llega a verse en ningún punto del tile.
  // (El brillo de la textura mueve el borde muy poco: su grano es fino y de poco contraste.)
  const floor = look.threshold - look.soft - look.noise / 2 - GRAIN_REACH * look.grain;
  eachTile(chunk, chunkSize, (x, y, kind) => {
    if (kind !== 'grass') return;
    const reach = Math.max(dryAt(x, y), dryAt(x - 0.5, y - 0.5), dryAt(x + 0.5, y - 0.5), dryAt(x + 0.5, y + 0.5), dryAt(x - 0.5, y + 0.5));
    if (reach > floor) b.fan(x, y, dryAt);
  });
  return b.empty ? null : b.data;
}

/** Cuánto sale la tierra de una ciudad del borde de su bloque, en tiles, donde su peso llega a cero. */
export const EARTH_MARGIN = 1;

/** El peso de la tierra de una ciudad a `d` tiles (los del rey del ajedrez) de su centro. */
export const earthWeight = (d: number, half: number): number => Math.max(0, Math.min(1, (half + EARTH_MARGIN - d) / EARTH_MARGIN));

/**
 * La tierra pisada de una ciudad (SPEC-GROUND §4.5): su bloque y un tile más alrededor, donde
 * el peso cae a cero. `side`: el lado del bloque. `skip`: los tiles que no llevan (el agua).
 */
export function cityEarth(center: { readonly x: number; readonly y: number }, side: number, skip: (x: number, y: number) => boolean = () => false): GroundMesh {
  const half = side / 2;
  const reach = Math.floor(half) + EARTH_MARGIN;
  const b = new LayerBuilder(center.x, center.y);
  const weightAt = (x: number, y: number): number => earthWeight(Math.max(Math.abs(x - center.x), Math.abs(y - center.y)), half);
  for (let dy = -reach; dy <= reach; dy++) {
    for (let dx = -reach; dx <= reach; dx++) {
      if (!skip(center.x + dx, center.y + dy)) b.fan(center.x + dx, center.y + dy, weightAt);
    }
  }
  return b.data;
}
