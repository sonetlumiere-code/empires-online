/** Qué dibujo toca a cada edificio y a cada ciudad (SPEC-WORLD-LOOK §4.3), sin Pixi. */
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
