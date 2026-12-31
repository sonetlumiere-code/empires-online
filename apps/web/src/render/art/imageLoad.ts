/**
 * El interruptor y la carga de los atlas de imagen (SPEC-WORLD-SPRITES §4.1, §4.9). Puro: la
 * red, la imagen y el aviso llegan como funciones, para probarlo sin navegador.
 *
 * Apagado (`?arte=codigo`) no se pide nada (RN-LOOK-014). Encendido se pide el índice y, a la
 * vez, cada atlas que no es de una unidad; el que llega y valida se entrega, y el que falla se
 * avisa una vez y sus nombres siguen con el dibujo por código (RN-LOOK-007). Los de un tipo de
 * unidad se piden la primera vez que hace falta (RN-LOOK-019). Las texturas del suelo
 * (SPEC-GROUND) se piden también al encender, cada una por su cuenta: la que falla se avisa y
 * esa clase de suelo sigue pintada por código (RN-LOOK-028).
 */
import { parseAtlas, parseIndex, type GroundEntry, type ImageAtlas, type IndexEntry } from './imageAtlas';

/** Donde se sirven los atlas (`apps/web/public/art/`). */
export const ART_BASE = '/art/';

/**
 * Si las imágenes se ven sin pedirlas. Encendidas para todos desde el 2026-12-30, con los fps
 * medidos (RN-LOOK-023); el dibujo por código queda de respaldo y tras `?arte=codigo`.
 */
export const IMAGES_BY_DEFAULT: boolean = true;

/** El interruptor en la dirección de la página: `?arte=imagen` enciende y `?arte=codigo` apaga; sin él, lo que haya por defecto. */
export function imagesEnabled(search: string, byDefault: boolean = IMAGES_BY_DEFAULT): boolean {
  const arte = new URLSearchParams(search).get('arte');
  return arte === 'imagen' || (arte !== 'codigo' && byDefault);
}

export interface LoadedImage<I> {
  readonly image: I;
  readonly width: number;
  readonly height: number;
}

export interface ImageLoadDeps<I> {
  fetchJson(url: string): Promise<unknown>;
  loadImage(url: string): Promise<LoadedImage<I>>;
  warn(message: string, detail?: unknown): void;
}

/** Un atlas que llegó entero y validó, con su imagen. */
export interface ArrivedAtlas<I> {
  readonly entry: IndexEntry;
  readonly atlas: ImageAtlas;
  readonly image: I;
}

/** Una textura del suelo que llegó con el tamaño que dice el índice. */
export interface ArrivedGround<I> {
  readonly entry: GroundEntry;
  readonly image: I;
}

/**
 * Pide las imágenes y entrega las que llegan. Nunca rechaza: lo que falla se avisa y se sigue.
 * Al crearlo pide el índice y los atlas sin `unitType`; `needUnit` pide los de un tipo.
 */
export class ImageArtLoader<I> {
  /** Cuántos atlas de los que se piden al encender llegaron. */
  readonly started: Promise<number>;
  /** Cuántas texturas del suelo llegaron. */
  readonly ground: Promise<number>;
  private readonly index: Promise<readonly IndexEntry[]>;
  /** Los tipos de unidad ya pedidos: una sola vez cada uno, también si falló. */
  private readonly asked = new Map<string, Promise<boolean>>();

  constructor(
    private readonly deps: ImageLoadDeps<I>,
    private readonly onAtlas: (a: ArrivedAtlas<I>) => void,
    private readonly base: string = ART_BASE,
    private readonly onGround: (g: ArrivedGround<I>) => void = () => undefined,
  ) {
    const whole = this.fetchIndex();
    this.index = whole.then((i) => i.atlases);
    this.ground = whole.then(async (i) => (await Promise.all(i.ground.map((g) => this.loadGround(g)))).filter(Boolean).length);
    this.started = this.index.then(async (atlases) => {
      const got = await Promise.all(atlases.filter((a) => a.unitType === undefined).map((a) => this.loadCommon(a)));
      return got.filter(Boolean).length;
    });
  }

  /**
   * RN-LOOK-019: hace falta un tipo de unidad. La primera vez pide sus atlas (en cuanto haya
   * índice) y los entrega cuando han llegado todos; si alguno falla, no entrega ninguno, avisa
   * una vez y el tipo sigue por código (RN-LOOK-007). Dice si llegaron; `false` también si el
   * índice no trae ese tipo.
   */
  needUnit(unitType: string): Promise<boolean> {
    let asked = this.asked.get(unitType);
    if (!asked) {
      asked = this.index.then((atlases) => this.loadUnit(unitType, atlases.filter((a) => a.unitType === unitType)));
      this.asked.set(unitType, asked);
    }
    return asked;
  }

  private async fetchIndex(): Promise<{ readonly atlases: readonly IndexEntry[]; readonly ground: readonly GroundEntry[] }> {
    let raw: unknown;
    try {
      raw = await this.deps.fetchJson(`${this.base}index.json`);
    } catch (err) {
      this.deps.warn('arte: no llegó el índice de imágenes; todo se pinta por código', err);
      return { atlases: [], ground: [] };
    }
    const index = parseIndex(raw);
    if (index.ok) return index.value;
    this.deps.warn('arte: el índice de imágenes no valida; todo se pinta por código', index.errors);
    return { atlases: [], ground: [] };
  }

  private async loadGround(entry: GroundEntry): Promise<boolean> {
    try {
      const loaded = await this.deps.loadImage(`${this.base}${entry.image}`);
      if (loaded.width !== entry.size || loaded.height !== entry.size) {
        throw new Error(`${entry.id}: la imagen mide ${loaded.width} × ${loaded.height} y el índice dice ${entry.size}`);
      }
      this.onGround({ entry, image: loaded.image });
      return true;
    } catch (err) {
      this.deps.warn(`arte: la textura del suelo ${entry.id} no se pudo usar; ese suelo se pinta por código`, err);
      return false;
    }
  }

  private async loadCommon(entry: IndexEntry): Promise<boolean> {
    try {
      this.onAtlas(await this.fetchAtlas(entry));
      return true;
    } catch (err) {
      this.deps.warn(`arte: el atlas ${entry.id} no se pudo usar; sus nombres se pintan por código`, err);
      return false;
    }
  }

  private async loadUnit(unitType: string, entries: readonly IndexEntry[]): Promise<boolean> {
    if (entries.length === 0) return false;
    try {
      for (const a of await Promise.all(entries.map((e) => this.fetchAtlas(e)))) this.onAtlas(a);
      return true;
    } catch (err) {
      this.deps.warn(`arte: las imágenes de ${unitType} no se pudieron usar; ese tipo se pinta por código`, err);
      return false;
    }
  }

  /** Un atlas con su imagen, validado; rechaza si algo no cuadra. */
  private async fetchAtlas(entry: IndexEntry): Promise<ArrivedAtlas<I>> {
    const [json, loaded] = await Promise.all([this.deps.fetchJson(`${this.base}${entry.json}`), this.deps.loadImage(`${this.base}${entry.image}`)]);
    const atlas = parseAtlas(json);
    if (!atlas.ok) throw new Error(`${entry.id}: ${atlas.errors.slice(0, 5).join('; ')}`);
    if (atlas.value.image !== entry.image) throw new Error(`${entry.id}: el JSON pide ${atlas.value.image} y el índice ${entry.image}`);
    if (loaded.width !== atlas.value.width || loaded.height !== atlas.value.height) {
      throw new Error(`${entry.id}: la imagen mide ${loaded.width} × ${loaded.height} y el JSON ${atlas.value.width} × ${atlas.value.height}`);
    }
    return { entry, atlas: atlas.value, image: loaded.image };
  }
}

/** RN-LOOK-014: con el interruptor apagado no se pide nada y devuelve `null`; encendido, el cargador en marcha. */
export function startImageArt<I>(
  enabled: boolean,
  deps: ImageLoadDeps<I>,
  onAtlas: (a: ArrivedAtlas<I>) => void,
  onGround?: (g: ArrivedGround<I>) => void,
): ImageArtLoader<I> | null {
  return enabled ? new ImageArtLoader(deps, onAtlas, ART_BASE, onGround) : null;
}
