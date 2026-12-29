/**
 * Dónde va lo que acompaña a una unidad y a cuál se pulsa (SPEC-UNIT-SPRITES §4.4), sin Pixi.
 *
 * Una unidad ocupa una casilla aunque su imagen se salga de ella: el orden de dibujo y el clic
 * salen de la casilla y no saben de qué tipo es (RN-LOOK-018). La peana y el anillo de la
 * selección, en cambio, crecen con el tipo; la barra y el estandarte van según lo alto que es.
 */
import { depthOf, type Point, type Tile } from './iso';
import type { ImageCatalog } from './art/imageAtlas';
import { IMAGE_DIRS, imageUnitName } from './art/imageNames';

/** El tamaño en el suelo de la peana y del anillo de la selección, en píxeles de escena: ancho y alto. */
export interface UnitFootprint {
  readonly base: readonly [number, number];
  readonly ring: readonly [number, number];
}

const ON_FOOT: UnitFootprint = { base: [16, 6.8], ring: [30, 15] };
/** Las que no caben en su casilla: la peana, justo por dentro del anillo, para que asome del cuerpo. */
const LARGE: Readonly<Record<string, UnitFootprint>> = {
  CATAPHRACT: { base: [46, 23], ring: [50, 25] },
  HORSE_ARCHER: { base: [46, 23], ring: [50, 25] },
  RAM: { base: [54, 27], ring: [58, 29] },
  CARAVAN: { base: [58, 29], ring: [62, 31] },
};

/**
 * Hasta dónde llega el cuerpo de cada tipo, sin lo que sobresale (la lanza, el arco, el mástil
 * del ariete): la barra y el estandarte van ahí, no sobre la punta de la lanza. En píxeles de
 * escena, medido en las hojas de contactos.
 */
const BODY_TOP: Readonly<Record<string, number>> = {
  VILLAGER: 42,
  WARRIOR: 42,
  LEGIONARY: 46,
  BERSERKER: 42,
  CATAPHRACT: 62,
  HORSE_ARCHER: 62,
  RAM: 60,
  CARAVAN: 50,
};

export const unitFootprint = (unitType: string): UnitFootprint => LARGE[unitType] ?? ON_FOOT;

/**
 * Lo alto de un tipo con imágenes sobre su ancla, en píxeles de escena: el de su reposo más
 * alto, sin pasar de su cuerpo (`BODY_TOP`). No el del fotograma puesto: la barra subiría y
 * bajaría con cada golpe. 0 si no tiene.
 */
export function unitTop(catalog: Pick<ImageCatalog, 'pick' | 'atlas'>, unitType: string): number {
  let top = 0;
  for (const dir of IMAGE_DIRS) {
    const got = catalog.pick(imageUnitName(unitType, dir, 'idle', 0));
    if (got) top = Math.max(top, got.frame.ay / (catalog.atlas(got.atlas)?.resolution ?? 1));
  }
  return Math.min(top, BODY_TOP[unitType] ?? top);
}

/** Por dónde pasa el borde de abajo del paño del estandarte, dibujado para una unidad a pie. */
const STANDARD_CLOTH_PX = 34;
/** Lo que sube el estandarte para que la imagen, que va delante, no le tape el paño. */
export const standardLift = (top: number): number => Math.max(0, top - STANDARD_CLOTH_PX);

/** El orden de dibujo: el de su casilla, por delante del terreno y de la ciudad. */
export const unitDepth = (at: Point): number => depthOf(at.x, at.y) + 0.5;

/** La unidad que se dibuja en ese tile, si la hay; `drawnAt` dice dónde se ve cada una. */
export function unitAtTile<E>(units: Iterable<readonly [number, E]>, tile: Tile, drawnAt: (id: number, entry: E) => Point): number | null {
  for (const [id, entry] of units) {
    const at = drawnAt(id, entry);
    if (Math.round(at.x) === tile.x && Math.round(at.y) === tile.y) return id;
  }
  return null;
}
