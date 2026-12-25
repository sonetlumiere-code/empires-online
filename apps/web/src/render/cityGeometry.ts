/**
 * Dónde se pinta lo de una ciudad y en qué orden (SPEC-CITY-SCALE §4.8), sin Pixi. La huella
 * sale de la tabla del protocolo (RN-SCALE-010).
 */
import { v1 } from '@empires-online/protocol';

import { depthOf, type Point, type Tile } from './iso';

/**
 * Lo que separa, en profundidad, dos unidades de `x + y` dentro de una ciudad. Toda la ciudad
 * cabe así en menos de una unidad alrededor de `centro + 0,5`: las unidades no entran en el
 * bloque, y las que lo rodean quedan enteras por delante (`> +1`) o por detrás (`< 0`).
 */
const CITY_DEPTH_STEP = 0.05;

/** Profundidad de lo que tiene su esquina delantera a `front` (`dx + dy`) del centro de su ciudad. */
const inCity = (center: Tile, front: number): number => depthOf(center.x, center.y) + 0.5 + front * CITY_DEPTH_STEP;

/** El centro urbano, por la esquina delantera de su hueco. */
export const cityDepth = (center: Tile): number => inCity(center, v1.CITY_LAYOUT.center.maxDx + v1.CITY_LAYOUT.center.maxDy);

export interface Place extends Point {
  /** El orden de dibujo. */
  readonly depth: number;
  /** El de la mitad delantera de la muralla. */
  readonly frontDepth: number;
}

/**
 * El sitio de un edificio: el centro de su hueco, en tiles continuos, y su orden, por la
 * esquina delantera del hueco. La muralla viaja con el tile del centro y rodea el bloque: una
 * mitad detrás de toda la ciudad y otra delante. Sin su ciudad a la vista (o fuera de un
 * ancla) no se sabe el hueco: va en su tile.
 */
export function buildingPlace(type: string, anchor: Tile, center: Tile | null): Place {
  const r = v1.CITY_LAYOUT.urbanRadius;
  if (type === 'WALL') return { x: anchor.x, y: anchor.y, depth: inCity(anchor, -2 * r - 1), frontDepth: inCity(anchor, 2 * r + 1) };
  const rect = center ? v1.citySlotAt(anchor.x - center.x, anchor.y - center.y)?.rect : undefined;
  if (!center || !rect) {
    const depth = depthOf(anchor.x, anchor.y) + 0.5;
    return { x: anchor.x, y: anchor.y, depth, frontDepth: depth };
  }
  const depth = inCity(center, rect.maxDx + rect.maxDy);
  return { x: center.x + (rect.minDx + rect.maxDx) / 2, y: center.y + (rect.minDy + rect.maxDy) / 2, depth, frontDepth: depth };
}

/** Los tiles del bloque urbano: sin árboles ni rocas. */
export function urbanTiles(center: Tile): Tile[] {
  const r = v1.CITY_LAYOUT.urbanRadius;
  return v1.tilesOfRect({ minDx: -r, minDy: -r, maxDx: r, maxDy: r }).map((o) => ({ x: center.x + o.dx, y: center.y + o.dy }));
}
