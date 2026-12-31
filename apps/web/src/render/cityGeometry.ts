/**
 * Dónde se pinta lo de una ciudad y en qué orden (SPEC-CITY-SCALE §4.8), sin Pixi. La huella
 * sale de la tabla del protocolo (RN-SCALE-010).
 */
import { v1 } from '@empires-online/protocol';

import { TILE_H, TILE_W, depthOf, type Point, type Tile } from './iso';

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

/**
 * El contorno de una ciudad bajo asalto (SPEC-ASSAULT-MAP §4.2), en píxeles de escena desde su
 * centro: el recuadro del bloque entero, con medio tile de más, por fuera de la muralla, y hasta
 * lo alto del centro urbano pintado (`top`).
 */
export function assaultOutline(top: number): { readonly x: number; readonly y: number; readonly w: number; readonly h: number } {
  const side = v1.CITY_LAYOUT.urbanRadius + 1;
  const up = Math.max(top, side * TILE_H);
  return { x: -side * TILE_W, y: -up, w: 2 * side * TILE_W, h: up + side * TILE_H };
}

/** El lado del bloque urbano, en tiles. */
export const URBAN_SIDE = v1.CITY_LAYOUT.urbanRadius * 2 + 1;

/** Los tiles del bloque urbano: sin árboles ni rocas. */
export function urbanTiles(center: Tile): Tile[] {
  const r = v1.CITY_LAYOUT.urbanRadius;
  return v1.tilesOfRect({ minDx: -r, minDy: -r, maxDx: r, maxDy: r }).map((o) => ({ x: center.x + o.dx, y: center.y + o.dy }));
}

/** Cuántos tiles de bosque se despejan delante de una ciudad (SPEC-FOREST-DECOR Q9). */
export const FRONT_CLEARING = 2;

/**
 * Los tiles de delante del bloque, por sus dos lados del frente: los árboles que habría en
 * ellos tapan la muralla y la puerta. Lo de detrás y los lados del fondo no tapa nada.
 */
export function frontTiles(center: Tile): Tile[] {
  const r = v1.CITY_LAYOUT.urbanRadius;
  const far = r + FRONT_CLEARING;
  return v1
    .tilesOfRect({ minDx: -r, minDy: -r, maxDx: far, maxDy: far })
    .filter((o) => o.dx > r || o.dy > r)
    .map((o) => ({ x: center.x + o.dx, y: center.y + o.dy }));
}

/**
 * Si un tile va sin adornos por la ciudad que tiene encima o detrás: el bloque, siempre; el
 * frente, sólo si es bosque (RN-LOOK-037). Una flor o una roca del frente no tapan la muralla.
 */
export const clearedByCity = (inBlock: boolean, inFront: boolean, ground: string | undefined): boolean => inBlock || (inFront && ground === 'forest');
