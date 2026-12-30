/**
 * Los atlas de imagen (SPEC-WORLD-SPRITES §4.1, §4.3): el índice de `public/art/`, el JSON de
 * cada atlas y su validación, y el catálogo de lo que ha llegado. Puro: sin Pixi ni DOM, para
 * que los tests lo prueben con objetos en memoria y con los ficheros reales.
 */
import { GROUND_KINDS, type GroundKind } from './ground';
import { IMAGE_UNIT_FRAMES, completeKinds, kindOfImage, type ImageKind } from './imageNames';

/** El tope de una textura de atlas (§4.10). */
export const MAX_ATLAS_SIZE = 2048;

export interface Provenance {
  readonly source: string;
  readonly tool: string;
  readonly generatedAt: string;
  readonly license: string;
  readonly thirdParty: readonly unknown[];
}

export interface IndexEntry {
  readonly id: string;
  readonly json: string;
  readonly image: string;
  /**
   * El tipo de unidad de un atlas de unidad: se pide cuando hace falta (RN-LOOK-019). Un tipo
   * puede venir en varios; sin él (edificios y adornos), se pide al encender.
   */
  readonly unitType?: string;
  readonly provenance: Provenance;
}

/** Una textura del suelo (SPEC-GROUND, ADR-056): una imagen cuadrada que se repite, sin recortes. */
export interface GroundEntry {
  readonly id: string;
  readonly kind: GroundKind;
  readonly image: string;
  /** Su lado, en píxeles. */
  readonly size: number;
  readonly provenance: Provenance;
}

export interface ArtIndex {
  readonly version: 1;
  readonly atlases: readonly IndexEntry[];
  /** Las texturas del suelo; vacía en un índice que no las trae. */
  readonly ground: readonly GroundEntry[];
}

/** Un recorte, en píxeles de la imagen. */
export interface Crop {
  readonly x: number;
  readonly y: number;
  readonly w: number;
  readonly h: number;
  /** El punto que se apoya en el suelo, dentro del recorte o no (una sombra puede caer de lado). */
  readonly ax: number;
  readonly ay: number;
}

export interface ImageFrame extends Crop {
  /** La máscara del color del dueño: misma caja y ancla, en otra esquina. */
  readonly mask: Crop | null;
  readonly shadow: Crop | null;
  /** La sombra del fotograma en espejo, que se pinta sin espejar. */
  readonly shadowFlip: Crop | null;
  /**
   * Dónde va la enseña de un edificio (`fx`, `fy` en el JSON): la punta de su mástil, en
   * píxeles del recorte, como el ancla; `null` si su modelo no lo dice (SPEC-BUILDING-SPRITES §4.4).
   */
  readonly flag: { readonly x: number; readonly y: number } | null;
}

export interface ImageAtlas {
  readonly version: 1;
  readonly image: string;
  readonly width: number;
  readonly height: number;
  /** Píxeles de imagen por píxel de escena. */
  readonly resolution: number;
  readonly frames: ReadonlyMap<string, ImageFrame>;
}

/** Un resultado de validación: el valor, o la lista de lo que falla. */
export type Parsed<T> = { readonly ok: true; readonly value: T } | { readonly ok: false; readonly errors: readonly string[] };

/** Un nombre de fichero del directorio, sin rutas: el índice no puede hacer pedir otra cosa. */
const FILE = /^[a-z0-9][a-z0-9._-]*$/;
const ID = /^[a-z0-9][a-z0-9_-]*$/;

const isObj = (v: unknown): v is Record<string, unknown> => typeof v === 'object' && v !== null && !Array.isArray(v);
const isInt = (v: unknown): v is number => typeof v === 'number' && Number.isInteger(v);
const isText = (v: unknown): v is string => typeof v === 'string' && v.trim() !== '';

/** RN-LOOK-013: la procedencia completa, o `null` tras apuntar lo que le falta. */
function provenanceOf(p: unknown, id: string, errors: string[]): Provenance | null {
  if (!isObj(p)) {
    errors.push(`${id}: sin procedencia`);
    return null;
  }
  for (const k of ['source', 'tool', 'generatedAt', 'license'] as const) if (!isText(p[k])) errors.push(`${id}: procedencia sin ${k}`);
  if (isText(p.generatedAt) && !/^\d{4}-\d{2}-\d{2}/.test(p.generatedAt)) errors.push(`${id}: procedencia con fecha no válida`);
  if (!Array.isArray(p.thirdParty)) errors.push(`${id}: procedencia sin thirdParty`);
  return {
    source: String(p.source),
    tool: String(p.tool),
    generatedAt: String(p.generatedAt),
    license: String(p.license),
    thirdParty: Array.isArray(p.thirdParty) ? p.thirdParty : [],
  };
}

/** Las texturas del suelo del índice: cada clase una vez como mucho, en WebP y cuadrada. */
function parseGround(raw: unknown, ids: Set<string>, errors: string[]): GroundEntry[] {
  if (raw === undefined) return [];
  if (!Array.isArray(raw)) {
    errors.push('la lista del suelo no es una lista');
    return [];
  }
  const out: GroundEntry[] = [];
  const kinds = new Set<string>();
  raw.forEach((g: unknown, i) => {
    const at = `suelo ${i}`;
    if (!isObj(g)) return void errors.push(`${at}: no es un objeto`);
    const { id, kind, image, size } = g;
    if (typeof id !== 'string' || !ID.test(id)) return void errors.push(`${at}: id no válido`);
    if (ids.has(id)) errors.push(`${id}: id repetido`);
    ids.add(id);
    const known = typeof kind === 'string' && (GROUND_KINDS as readonly string[]).includes(kind);
    if (!known) return void errors.push(`${id}: kind que no es una textura del suelo`);
    if (kinds.has(kind as string)) errors.push(`${id}: textura repetida: ${String(kind)}`);
    kinds.add(kind as string);
    if (typeof image !== 'string' || !FILE.test(image) || !image.endsWith('.webp')) errors.push(`${id}: image no válida`);
    if (!isInt(size) || size <= 0) errors.push(`${id}: size no válido`);
    const provenance = provenanceOf(g.provenance, id, errors);
    if (provenance) out.push({ id, kind: kind as GroundKind, image: String(image), size: isInt(size) ? size : 0, provenance });
  });
  return out;
}

export function parseIndex(raw: unknown): Parsed<ArtIndex> {
  const errors: string[] = [];
  if (!isObj(raw)) return { ok: false, errors: ['el índice no es un objeto'] };
  if (raw.version !== 1) errors.push(`versión del índice desconocida: ${String(raw.version)}`);
  if (!Array.isArray(raw.atlases)) return { ok: false, errors: [...errors, 'el índice no tiene la lista de atlas'] };
  const atlases: IndexEntry[] = [];
  const ids = new Set<string>();
  raw.atlases.forEach((a: unknown, i) => {
    const at = `atlas ${i}`;
    if (!isObj(a)) return void errors.push(`${at}: no es un objeto`);
    const { id, json, image, unitType, provenance: p } = a;
    if (typeof id !== 'string' || !ID.test(id)) return void errors.push(`${at}: id no válido`);
    if (ids.has(id)) errors.push(`${id}: id repetido`);
    ids.add(id);
    if (typeof json !== 'string' || !FILE.test(json) || !json.endsWith('.json')) errors.push(`${id}: json no válido`);
    if (typeof image !== 'string' || !FILE.test(image) || !image.endsWith('.png')) errors.push(`${id}: image no válida`);
    const isUnit = typeof unitType === 'string' && Object.hasOwn(IMAGE_UNIT_FRAMES, unitType);
    if (unitType !== undefined && !isUnit) errors.push(`${id}: unitType que no es de una unidad con imágenes`);
    // RN-LOOK-013: sin procedencia completa, el atlas no vale.
    const provenance = provenanceOf(p, id, errors);
    if (!provenance) return;
    atlases.push({ id, json: String(json), image: String(image), ...(isUnit ? { unitType } : {}), provenance });
  });
  const ground = parseGround(raw.ground, ids, errors);
  return errors.length > 0 ? { ok: false, errors } : { ok: true, value: { version: 1, atlases, ground } };
}

function crop(raw: unknown, at: string, errors: string[], size?: { w: number; h: number }): Crop | null {
  if (!isObj(raw)) {
    errors.push(`${at}: no es un objeto`);
    return null;
  }
  const { x, y } = raw;
  const w = size ? size.w : raw.w;
  const h = size ? size.h : raw.h;
  // La máscara toma la caja y el ancla del fotograma: sólo trae su esquina.
  const ax = size ? 0 : raw.ax;
  const ay = size ? 0 : raw.ay;
  if (![x, y, w, h, ax, ay].every(isInt)) {
    errors.push(`${at}: coordenadas que no son enteros`);
    return null;
  }
  return { x: x as number, y: y as number, w: w as number, h: h as number, ax: ax as number, ay: ay as number };
}

/** El punto de la enseña: los dos campos o ninguno, dentro del recorte y sólo en un edificio. */
function flagOf(raw: Record<string, unknown>, box: Crop, name: string, errors: string[]): ImageFrame['flag'] {
  const { fx, fy } = raw;
  if (fx === undefined && fy === undefined) return null;
  if (!name.startsWith('img.building.')) errors.push(`${name}: punto de enseña fuera de un edificio`);
  if (!isInt(fx) || !isInt(fy)) {
    errors.push(`${name}: punto de enseña incompleto o que no es entero`);
    return null;
  }
  if (fx < 0 || fy < 0 || fx >= box.w || fy >= box.h) errors.push(`${name}: punto de enseña fuera de su recorte`);
  return { x: fx, y: fy };
}

/** Los rectángulos de un fotograma (él, su máscara, sus sombras), con su nombre para los errores. */
function rectsOf(name: string, f: ImageFrame): [string, Crop][] {
  const out: [string, Crop][] = [[name, f]];
  if (f.mask) out.push([`${name} (máscara)`, f.mask]);
  if (f.shadow) out.push([`${name} (sombra)`, f.shadow]);
  if (f.shadowFlip) out.push([`${name} (sombra en espejo)`, f.shadowFlip]);
  return out;
}

/**
 * Valida el JSON de un atlas: el esquema, los recortes dentro de la imagen y sin solaparse
 * (máscaras y sombras incluidas), las anclas del fotograma junto a su caja y que cada
 * nombre sea de un tipo con imágenes.
 */
export function parseAtlas(raw: unknown): Parsed<ImageAtlas> {
  const errors: string[] = [];
  if (!isObj(raw)) return { ok: false, errors: ['el atlas no es un objeto'] };
  if (raw.version !== 1) errors.push(`versión del atlas desconocida: ${String(raw.version)}`);
  const { image, width, height, resolution } = raw;
  if (typeof image !== 'string' || !FILE.test(image) || !image.endsWith('.png')) errors.push('image no válida');
  if (!isInt(width) || !isInt(height) || width <= 0 || height <= 0) return { ok: false, errors: [...errors, 'tamaño no válido'] };
  if (width > MAX_ATLAS_SIZE || height > MAX_ATLAS_SIZE) errors.push(`más de ${MAX_ATLAS_SIZE} px: ${width} × ${height}`);
  if (typeof resolution !== 'number' || !(resolution > 0) || !Number.isFinite(resolution)) errors.push('resolución no válida');
  if (!isObj(raw.frames)) return { ok: false, errors: [...errors, 'sin fotogramas'] };
  const frames = new Map<string, ImageFrame>();
  for (const [name, f] of Object.entries(raw.frames)) {
    if (kindOfImage(name) === null) errors.push(`${name}: nombre que no es de ningún tipo con imágenes`);
    const base = crop(f, name, errors);
    if (!base || !isObj(f)) continue;
    if (base.w <= 0 || base.h <= 0) errors.push(`${name}: caja vacía`);
    // El ancla es el punto del suelo: suele caer dentro del recorte, pero un cuerpo que cae o
    // salta puede dejar los pies un poco fuera. Más allá de una caja de distancia es un error.
    if (Math.abs(base.ax - base.w / 2) > base.w * 1.5 || Math.abs(base.ay - base.h / 2) > base.h * 1.5) errors.push(`${name}: ancla lejos de su caja`);
    const mask = f.mask === undefined ? null : crop(f.mask, `${name} (máscara)`, errors, base);
    const shadow = f.shadow === undefined ? null : crop(f.shadow, `${name} (sombra)`, errors);
    const shadowFlip = f.shadowFlip === undefined ? null : crop(f.shadowFlip, `${name} (sombra en espejo)`, errors);
    if (shadowFlip && !name.startsWith('img.unit.')) errors.push(`${name}: sombra en espejo fuera de una unidad`);
    frames.set(name, { ...base, mask: mask ? { ...mask, ax: base.ax, ay: base.ay } : null, shadow, shadowFlip, flag: flagOf(f, base, name, errors) });
  }
  const rects = [...frames].flatMap(([name, f]) => rectsOf(name, f));
  for (const [name, r] of rects) {
    if (r.w <= 0 || r.h <= 0) continue;
    if (r.x < 0 || r.y < 0 || r.x + r.w > width || r.y + r.h > height) errors.push(`${name}: recorte fuera de la imagen`);
  }
  // Por filas: de cada rectángulo sólo se miran los que empiezan antes de que acabe.
  const sorted = [...rects].sort((a, b) => a[1].y - b[1].y);
  for (let i = 0; i < sorted.length; i++) {
    const [na, a] = sorted[i] as [string, Crop];
    for (let j = i + 1; j < sorted.length; j++) {
      const [nb, b] = sorted[j] as [string, Crop];
      if (b.y >= a.y + a.h) break;
      if (a.x < b.x + b.w && b.x < a.x + a.w) errors.push(`${na} y ${nb} se solapan`);
    }
  }
  if (errors.length > 0) return { ok: false, errors };
  return { ok: true, value: { version: 1, image: image as string, width, height, resolution: resolution as number, frames } };
}

/**
 * Lo que ha llegado de los atlas de imagen: qué nombre está en qué atlas y qué tipos están
 * completos. Un tipo usa imágenes sólo con todos sus nombres (RN-LOOK-008); el resto se
 * pinta por código (RN-LOOK-007).
 */
export class ImageCatalog {
  private readonly frames = new Map<string, { readonly atlas: string; readonly frame: ImageFrame }>();
  private readonly atlases = new Map<string, ImageAtlas>();
  private complete = new Set<ImageKind>();

  /** Añade un atlas que llegó y validó; devuelve los tipos que pasan a usar imágenes. */
  add(id: string, atlas: ImageAtlas): ImageKind[] {
    this.atlases.set(id, atlas);
    for (const [name, frame] of atlas.frames) this.frames.set(name, { atlas: id, frame });
    const before = this.complete;
    this.complete = completeKinds(this.frames);
    return [...this.complete].filter((k) => !before.has(k));
  }

  /** Si un tipo se pinta con imágenes. */
  uses(kind: ImageKind): boolean {
    return this.complete.has(kind);
  }

  /** El recorte de un nombre y su atlas, sólo si su tipo está completo; si no, `null` y se pinta por código. */
  pick(name: string): { readonly atlas: string; readonly frame: ImageFrame } | null {
    const kind = kindOfImage(name);
    if (kind === null || !this.complete.has(kind)) return null;
    return this.frames.get(name) ?? null;
  }

  atlas(id: string): ImageAtlas | null {
    return this.atlases.get(id) ?? null;
  }

  get kinds(): ReadonlySet<ImageKind> {
    return this.complete;
  }
}
