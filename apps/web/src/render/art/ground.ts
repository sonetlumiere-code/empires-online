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
  /** Un color que sustituye en parte al de la textura: rojo, verde, azul y cuánto, de 0 a 1. */
  readonly tint?: readonly [number, number, number, number];
  /** Si es una banda: sólo se ve hasta este peso por encima del umbral, y se apaga en `fade`. */
  readonly band?: number;
  readonly fade?: number;
  /** Si va rota: se ve sólo donde un segundo ruido pasa de esto. */
  readonly broken?: number;
}

/** La base: se ve entera. */
export const BASE_LOOK: LayerLook = { threshold: 0.5, noise: 0, soft: 0.01, grain: 0, opacity: 1 };
/** Las manchas de pasto seco: un fundido ancho, sin borde. */
export const DRY_LOOK: LayerLook = { threshold: 0.61, noise: 0.08, soft: 0.11, grain: 0.3, opacity: 0.75 };
/** La tierra de la ciudad: un borde irregular y casi nítido. */
export const EARTH_LOOK: LayerLook = { threshold: 0.58, noise: 0.5, soft: 0.07, grain: 0.6, opacity: 0.92 };

/**
 * La frontera entre dos terrenos (SPEC-GROUND §4.3, Q2): el de más prioridad entra en el vecino
 * algo menos de un tercio de tile de media, con el borde movido por el ruido.
 */
export const BORDER_LOOK: LayerLook = { threshold: 0.3, noise: 0.26, soft: 0.03, grain: 0.4, opacity: 1 };
/**
 * La hierba sobre el camino entra menos: un camino mide un tile de ancho y tiene que seguir
 * leyéndose como camino (Q2).
 */
export const GRASS_BORDER_LOOK: LayerLook = { threshold: 0.42, noise: 0.2, soft: 0.03, grain: 0.3, opacity: 1 };
/** La orilla (SPEC-GROUND §4.4, Q3), sobre la tierra que toca el agua: la arena… */
export const SAND_LOOK: LayerLook = { threshold: 0.22, noise: 0.14, soft: 0.05, grain: 0.2, opacity: 1 };
/** …el agua, que entra menos que la arena y deja ver la playa… */
export const WATER_EDGE_LOOK: LayerLook = { threshold: 0.44, noise: 0.2, soft: 0.02, grain: 0, opacity: 1 };
/** …el agua clara junto a la orilla, una banda que se apaga hacia dentro… */
export const SHALLOW_LOOK: LayerLook = { ...WATER_EDGE_LOOK, tint: [0.56, 0.72, 0.68, 0.55], band: 0.02, fade: 0.12, opacity: 0.8 };
/** …y la espuma: una línea fina y rota en el filo del agua. */
export const FOAM_LOOK: LayerLook = { ...WATER_EDGE_LOOK, threshold: 0.425, soft: 0.012, tint: [1, 1, 1, 0.92], band: 0.02, fade: 0.012, broken: 0.42, opacity: 0.85 };

/** Lo más lejos de su arista, en tiles, que una capa de borde llega a verse dentro del vecino (RN-LOOK-025). */
export const borderReach = (look: LayerLook): number => 0.5 - (look.threshold - look.soft - look.noise / 2 - GRAIN_REACH * look.grain);

/** La prioridad entre los terrenos de tierra, de menos a más: el de más se pinta sobre el vecino de menos. */
export const LAND_PRIORITY: readonly GroundKind[] = ['earth', 'grass', 'hill', 'forest', 'mountain'];

/** El suelo de un tile del mundo, o `undefined` si su chunk no ha llegado. */
export type GroundAt = (x: number, y: number) => GroundKind | undefined;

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

  /**
   * El rombo de un tile con un peso por punto y más detalle: sus esquinas, los medios de sus
   * lados y su centro. Es lo que pide un borde, que cae entre el lado y el centro.
   */
  ring(x: number, y: number, weightAt: (x: number, y: number) => number): void {
    const at = (px: number, py: number): number => this.vertex(px, py, weightAt(px, py));
    const o = at(x, y);
    const rim = [[-0.5, -0.5], [0, -0.5], [0.5, -0.5], [0.5, 0], [0.5, 0.5], [0, 0.5], [-0.5, 0.5], [-0.5, 0]].map(([dx, dy]) => at(x + (dx as number), y + (dy as number)));
    for (let k = 0; k < rim.length; k++) this.i.push(o, rim[k] as number, rim[(k + 1) % rim.length] as number);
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

/** Los tiles que tocan un punto del mundo: uno en un centro, dos en el medio de un lado, cuatro en una esquina. */
function touching(px: number, py: number): [number, number][] {
  const xs = Number.isInteger(px) ? [px] : [px - 0.5, px + 0.5];
  const ys = Number.isInteger(py) ? [py] : [py - 0.5, py + 0.5];
  return xs.flatMap((x) => ys.map((y): [number, number] => [x, y]));
}

/** Los ocho vecinos de un tile. */
const AROUND: readonly (readonly [number, number])[] = [[-1, -1], [0, -1], [1, -1], [1, 0], [1, 1], [0, 1], [-1, 1], [-1, 0]];

/**
 * El peso en un punto de «los tiles que cumplen `is`»: la parte de los que lo tocan. Un tile
 * cuyo chunk no ha llegado cuenta como el propio (`self`): ese borde se pinta sin mezcla hasta
 * que llega (ADR-056 §3).
 */
function share(px: number, py: number, at: GroundAt, self: GroundKind, is: (kind: GroundKind) => boolean): number {
  const tiles = touching(px, py);
  let n = 0;
  for (const [x, y] of tiles) if (is(at(x, y) ?? self)) n++;
  return n / tiles.length;
}

/**
 * Las fronteras de un chunk (SPEC-GROUND §4.3, RN-LOOK-025): por cada terreno, una malla sobre
 * los tiles vecinos de menor prioridad, con el peso de cuánto de ese terreno (o de uno mayor)
 * toca cada punto. En el centro de un tile el peso es cero: sigue siendo de su terreno
 * (RN-LOOK-027). Se pintan de menor a mayor prioridad, en el orden del mapa.
 */
export function borderLayers(chunk: ChunkTerrain, chunkSize: number, at: GroundAt): Map<GroundKind, GroundMesh> {
  const builders = new Map<GroundKind, LayerBuilder>();
  eachTile(chunk, chunkSize, (x, y, kind) => {
    const own = LAND_PRIORITY.indexOf(kind);
    if (own < 0) return;
    const above = new Set<number>();
    for (const [dx, dy] of AROUND) {
      const p = LAND_PRIORITY.indexOf(at(x + dx, y + dy) ?? kind);
      if (p > own) above.add(p);
    }
    for (const p of above) {
      const over = LAND_PRIORITY[p] as GroundKind;
      let b = builders.get(over);
      if (!b) {
        b = new LayerBuilder(chunk.cx * chunkSize, chunk.cy * chunkSize);
        builders.set(over, b);
      }
      b.ring(x, y, (px, py) => share(px, py, at, kind, (k) => LAND_PRIORITY.indexOf(k) >= p));
    }
  });
  return new Map(LAND_PRIORITY.flatMap((k) => (builders.has(k) ? [[k, (builders.get(k) as LayerBuilder).data] as const] : [])));
}

/**
 * La orilla de un chunk (SPEC-GROUND §4.4, RN-LOOK-026): una malla sobre los tiles de tierra que
 * tocan el agua, con el peso de cuánta agua toca cada punto. La usan la arena, el agua que
 * entra, el agua clara y la espuma, cada una con su aspecto. `null` si el chunk no tiene orilla.
 * El agua no cambia de tile: todo esto se pinta sobre la tierra.
 */
export function shoreLayer(chunk: ChunkTerrain, chunkSize: number, at: GroundAt): GroundMesh | null {
  const b = new LayerBuilder(chunk.cx * chunkSize, chunk.cy * chunkSize);
  eachTile(chunk, chunkSize, (x, y, kind) => {
    if (kind === 'water') return;
    if (!AROUND.some(([dx, dy]) => at(x + dx, y + dy) === 'water')) return;
    b.ring(x, y, (px, py) => share(px, py, at, kind, (k) => k === 'water'));
  });
  return b.empty ? null : b.data;
}

/** Qué vecinos de un chunk han llegado, como un número: si cambia, sus bordes se rehacen. */
export function neighboursKnown(cx: number, cy: number, has: (cx: number, cy: number) => boolean): number {
  let mask = 0;
  AROUND.forEach(([dx, dy], i) => {
    if (has(cx + dx, cy + dy)) mask |= 1 << i;
  });
  return mask;
}
