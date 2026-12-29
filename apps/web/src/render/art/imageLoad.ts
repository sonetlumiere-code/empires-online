/**
 * El interruptor y la carga de los atlas de imagen (SPEC-WORLD-SPRITES §4.1, §4.9). Puro: la
 * red, la imagen y el aviso llegan como funciones, para probarlo sin navegador.
 *
 * Apagado (lo de siempre) no se pide nada (RN-LOOK-014). Encendido se pide el índice y, a la
 * vez, cada atlas; el que llega y valida se entrega, y el que falla se avisa una vez y sus
 * nombres siguen con el dibujo por código (RN-LOOK-007).
 */
import { parseAtlas, parseIndex, type ImageAtlas, type IndexEntry } from './imageAtlas';

/** Donde se sirven los atlas (`apps/web/public/art/`). */
export const ART_BASE = '/art/';

/** El interruptor: `?arte=imagen` en la dirección de la página. */
export function imagesEnabled(search: string): boolean {
  return new URLSearchParams(search).get('arte') === 'imagen';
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

/**
 * Pide el índice y sus atlas, y entrega cada uno al llegar. Nunca rechaza: lo que falla se
 * avisa y se sigue. Devuelve cuántos atlas llegaron.
 */
export async function loadImageArt<I>(deps: ImageLoadDeps<I>, onAtlas: (a: ArrivedAtlas<I>) => void, base: string = ART_BASE): Promise<number> {
  let raw: unknown;
  try {
    raw = await deps.fetchJson(`${base}index.json`);
  } catch (err) {
    deps.warn('arte: no llegó el índice de imágenes; todo se pinta por código', err);
    return 0;
  }
  const index = parseIndex(raw);
  if (!index.ok) {
    deps.warn('arte: el índice de imágenes no valida; todo se pinta por código', index.errors);
    return 0;
  }
  const results = await Promise.all(
    index.value.atlases.map(async (entry) => {
      try {
        const [json, loaded] = await Promise.all([deps.fetchJson(`${base}${entry.json}`), deps.loadImage(`${base}${entry.image}`)]);
        const atlas = parseAtlas(json);
        if (!atlas.ok) throw new Error(atlas.errors.slice(0, 5).join('; '));
        if (atlas.value.image !== entry.image) throw new Error(`el JSON pide ${atlas.value.image} y el índice ${entry.image}`);
        if (loaded.width !== atlas.value.width || loaded.height !== atlas.value.height) {
          throw new Error(`la imagen mide ${loaded.width} × ${loaded.height} y el JSON ${atlas.value.width} × ${atlas.value.height}`);
        }
        onAtlas({ entry, atlas: atlas.value, image: loaded.image });
        return true;
      } catch (err) {
        deps.warn(`arte: el atlas ${entry.id} no se pudo usar; sus nombres se pintan por código`, err);
        return false;
      }
    }),
  );
  return results.filter(Boolean).length;
}

/** RN-LOOK-014: con el interruptor apagado no se pide nada y devuelve `null`; encendido, `loadImageArt`. */
export function startImageArt<I>(enabled: boolean, deps: ImageLoadDeps<I>, onAtlas: (a: ArrivedAtlas<I>) => void): Promise<number> | null {
  return enabled ? loadImageArt(deps, onAtlas) : null;
}
