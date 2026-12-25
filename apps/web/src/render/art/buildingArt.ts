/** Qué dibujo toca a cada edificio y a cada ciudad (SPEC-WORLD-LOOK §4.3), sin Pixi. */
import { v1 } from '@empires-online/protocol';

import type { SceneBuilding, SceneCity } from '../sceneData';
import { buildingName, type BuildingArt, type BuildingState } from './catalog';
import { siteStage } from './frames';

/** El tipo del protocolo → su dibujo. La muralla son dos: detrás y delante de la ciudad. */
export const BUILDING_ART: Readonly<Record<string, BuildingArt>> = {
  HOUSE: 'house',
  WORKSHOP: 'workshop',
  MARKET: 'market',
  CASTLE: 'castle',
  WALL: 'wallBack',
};

/**
 * Cuánto se amplía cada dibujo por código (SPEC-CITY-SCALE §4.8): se hicieron para un tile y
 * ahora llenan su hueco, de 2 × 2 (el castillo, el más ancho, menos). El centro urbano llena
 * su 3 × 3 y la muralla, hecha para rodear 3 tiles, rodea el bloque. Las imágenes no se
 * amplían: ya vienen a su tamaño.
 */
export const CODE_SCALE: Readonly<Record<BuildingArt, number>> = {
  house: 2,
  workshop: 2,
  market: 2,
  castle: 1.45,
  city: 2.25,
  wallBack: (2 * v1.CITY_LAYOUT.urbanRadius + 1) / 3,
  wallFront: (2 * v1.CITY_LAYOUT.urbanRadius + 1) / 3,
};

/** La ampliación del dibujo de un tipo del protocolo; la silueta de uno desconocido, como una casa. */
export const codeScaleOf = (type: string): number => CODE_SCALE[BUILDING_ART[type] ?? 'house'];

export function stateOf(building: Pick<SceneBuilding, 'type' | 'status' | 'hpRatio' | 'completesAtMs'>, nowMs: number): BuildingState {
  if (building.status !== 'COMPLETE') return siteStage(building, nowMs);
  return building.hpRatio > 0.66 ? 'ok' : building.hpRatio > 0.33 ? 'worn' : 'ruin';
}

/** El dibujo de un edificio, y el de delante si lo lleva; `null` si el tipo no tiene (RN-LOOK-001). */
export function buildingArt(
  building: Pick<SceneBuilding, 'type' | 'status' | 'hpRatio' | 'isOwn' | 'completesAtMs'>,
  nowMs: number,
): { readonly name: string; readonly front: string | null } | null {
  const kind = BUILDING_ART[building.type];
  if (kind === undefined) return null;
  const owner = building.isOwn ? 'own' : 'other';
  const state = stateOf(building, nowMs);
  return { name: buildingName(kind, owner, state), front: kind === 'wallBack' ? buildingName('wallFront', owner, state) : null };
}

export const cityArt = (city: Pick<SceneCity, 'isOwn'>): string => buildingName('city', city.isOwn ? 'own' : 'other', 'ok');
