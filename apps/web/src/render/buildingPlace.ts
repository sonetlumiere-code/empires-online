/**
 * Dónde va lo que acompaña a un edificio con imagen (SPEC-BUILDING-SPRITES §4.4), sin Pixi: su
 * enseña, su barra de vida y de dónde dispara un castillo. Todo en píxeles de escena desde el
 * ancla del edificio, con la `y` negativa hacia arriba.
 */
import type { Point } from './iso';
import type { ImageFrame } from './art/imageAtlas';

/** Lo que hace falta de una imagen: lo más alto que llega y la punta de su mástil, si la dice. */
export interface ImagePlace {
  readonly top: number;
  readonly flag: Point | null;
}

export const imagePlace = (frame: Pick<ImageFrame, 'ax' | 'ay' | 'flag'>, resolution: number): ImagePlace => ({
  top: -frame.ay / resolution,
  flag: frame.flag && { x: (frame.flag.x - frame.ax) / resolution, y: (frame.flag.y - frame.ay) / resolution },
});

/** El vuelo de la enseña, lo que entra la cola de golondrina y lo que mide junto al asta. */
const FLY = 14;
const NOTCH = 9.8;
const HOIST = 8.4;
/** El asta de la enseña de una imagen que no dice dónde la lleva. */
const POLE = 16;

export interface Pennant {
  /** El pie y la punta del asta; `null` si el mástil ya lo trae la imagen. */
  readonly pole: readonly [Point, Point] | null;
  /** El contorno del paño, desde la punta del asta. */
  readonly cloth: readonly Point[];
}

/**
 * La única enseña de un edificio (RN-LOOK-022), con la forma del dibujo por código: cola de
 * golondrina la propia, triángulo la ajena (RN-LOOK-004). Cuelga de la punta del mástil de la
 * imagen o, si no la dice, de un asta propia centrada sobre lo más alto, para no tapar nada.
 */
export function pennantOf(image: ImagePlace, isOwn: boolean): Pennant {
  const foot = { x: 0, y: image.top + 1 }; // un píxel dentro de la imagen: sin hueco
  const tip = image.flag ?? { x: 0, y: foot.y - POLE };
  const at = (dx: number, dy: number): Point => ({ x: tip.x + dx, y: tip.y + dy });
  return {
    pole: image.flag ? null : [foot, tip],
    cloth: isOwn ? [at(0, 0), at(FLY, 0), at(NOTCH, HOIST / 2), at(FLY, HOIST), at(0, HOIST)] : [at(0, 0), at(FLY, HOIST / 2), at(0, HOIST)],
  };
}

/** Lo más alto de un edificio con su enseña puesta: encima van la barra, el nombre y la cuenta atrás. */
export const topWithPennant = (image: ImagePlace): number =>
  Math.min(image.top, ...pennantOf(image, true).cloth.map((p) => p.y));

/** Por dónde empieza la barra de vida, de tres píxeles: por encima de la imagen y de la enseña. */
export const buildingBarTop = (image: ImagePlace): number => topWithPennant(image) - 5;

/**
 * La barra de vida de la muralla: justo encima de la enseña de la mitad del frente, sobre la
 * puerta. Lo más alto de la imagen no cuenta: son las torres de los lados, lejos de ella.
 */
export function wallBar(front: ImagePlace): Point {
  const { cloth } = pennantOf(front, true);
  return { x: cloth[0]!.x, y: Math.min(...cloth.map((p) => p.y)) - 5 };
}

/**
 * De dónde sale el disparo de un castillo con imagen: la corona de la torre del homenaje, a dos
 * tercios de lo alto; por encima sólo está el chapitel con su mástil. Medido sobre
 * `tools/art/models/castle.py`.
 */
export const shotHeight = (image: ImagePlace): number => (image.top * 2) / 3;
