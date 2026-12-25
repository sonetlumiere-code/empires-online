/** Qué dibujo toca a cada edificio y a cada ciudad (SPEC-WORLD-LOOK §4.3), sin Pixi. */
import { v1 } from '@empires-online/protocol';

import type { SceneBuilding, SceneCity } from '../sceneData';
import { buildingName, type BuildingArt, type BuildingState } from './catalog';
import { siteStage } from './frames';
import { buildingKind, imageBuildingName, type IMAGE_BUILDINGS, type ImageKind } from './imageNames';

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

/** Los edificios del protocolo con imágenes. */
const BUILDING_IMAGE: Readonly<Record<string, (typeof IMAGE_BUILDINGS)[number]>> = {
  HOUSE: 'house',
  MARKET: 'market',
  CASTLE: 'castle',
  WORKSHOP: 'workshop',
  WALL: 'wall',
};

/** El tipo de imágenes de un edificio; `null` si va siempre por código. */
export function buildingImageKind(type: string): ImageKind | null {
  const kind = BUILDING_IMAGE[type];
  return kind === undefined ? null : buildingKind(kind);
}

/** La imagen que toca a un edificio ahora; la escena la usa sólo si su tipo está completo (RN-LOOK-008). */
export function buildingImage(building: Parameters<typeof stateOf>[0], nowMs: number): string | null {
  const kind = BUILDING_IMAGE[building.type];
  return kind === undefined ? null : imageBuildingName(kind === 'wall' ? 'wallBack' : kind, stateOf(building, nowMs));
}

/** La mitad del frente de la muralla, en el mismo estado que la del fondo; `null` en los demás (RN-LOOK-021). */
export function buildingFrontImage(building: Parameters<typeof stateOf>[0], nowMs: number): string | null {
  return BUILDING_IMAGE[building.type] === 'wall' ? imageBuildingName('wallFront', stateOf(building, nowMs)) : null;
}

/** El centro urbano: una imagen para todos, con el dueño en la máscara (RN-LOOK-009). */
export const CITY_IMAGE_KIND = buildingKind('city');
export const CITY_IMAGE = imageBuildingName('city', 'ok');

export const cityArt = (city: Pick<SceneCity, 'isOwn'>): string => buildingName('city', city.isOwn ? 'own' : 'other', 'ok');
