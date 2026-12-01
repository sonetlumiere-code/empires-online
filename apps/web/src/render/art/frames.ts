/**
 * Qué fotograma toca (SPEC-WORLD-LOOK §4.5), sin Pixi. Sale de lo que manda el servidor y
 * de su reloj, no de los fps (RN-LOOK-003): dos pantallas ven el mismo fotograma.
 */
import type { ActiveMovement } from '../../state/interpolation';
import { worldToIso } from '../iso';
import type { SceneBuilding, SceneUnit } from '../sceneData';
import type { SiteStage } from './catalog';
import { ANIMS, animsOf, type Anim, type Dir } from './units';

/** Lo que dura cada fotograma. */
export const FRAME_MS: Readonly<Record<Anim, number>> = { idle: 1_000, walk: 140, work: 170, attack: 180 };
/** El ciclo del golpe (`AttackIntervalMs` del servidor): los fotogramas y un descanso. */
export const ATTACK_CYCLE_MS = 1_500;
/** El destello del daño y lo que tarda en irse una unidad muerta. */
export const FLASH_MS = 150;
export const DEATH_MS = 600;
/** El adorno que se mueve siempre: agua y estandarte. */
export const AMBIENT_FRAMES = 3;
const AMBIENT_MS = 420;

/** Si la unidad va de camino a esta hora: una polilínea ya recorrida no es andar. */
export function isWalking(movement: ActiveMovement | null, nowMs: number): boolean {
  if (!movement) return false;
  const last = movement.path[movement.path.length - 1];
  const t = nowMs - movement.startTimeMs;
  return last !== undefined && t >= 0 && t < last.tMs;
}

export function animOf(unit: Pick<SceneUnit, 'unitType' | 'attacking' | 'working' | 'movement'>, nowMs: number): Anim {
  const has = animsOf(unit.unitType);
  if (isWalking(unit.movement, nowMs)) return 'walk';
  if (unit.attacking && has.attack > 0) return 'attack';
  if (unit.working && has.work > 0) return 'work';
  return 'idle';
}

/** El fotograma fijo de cada animación cuando se pide menos movimiento (RN-LOOK-006). */
const STILL: Readonly<Record<Anim, number>> = { idle: 0, walk: 0, work: 1, attack: 1 };

export function frameOf(unitType: string, anim: Anim, nowMs: number, id: number, reduced: boolean): number {
  const n = animsOf(unitType)[anim];
  if (n <= 1) return 0;
  if (reduced) return Math.min(STILL[anim], n - 1);
  // Cada una a su paso: un grupo no marcha al unísono.
  const t = nowMs + id * 37;
  if (anim === 'attack') {
    const k = Math.floor(mod(t, ATTACK_CYCLE_MS) / FRAME_MS.attack);
    return k < n ? k : 0;
  }
  return mod(Math.floor(t / FRAME_MS[anim]), n);
}

const mod = (a: number, n: number): number => ((a % n) + n) % n;

/** Hacia dónde mira: de frente o de espaldas, y hacia la izquierda o la derecha de la pantalla. */
export interface Facing {
  readonly dir: Dir;
  readonly left: boolean;
}
export const DEFAULT_FACING: Facing = { dir: 'front', left: false };

/** La dirección del tramo en curso; parada, la última que tuvo. */
export function facingOf(movement: ActiveMovement | null, nowMs: number, last: Facing): Facing {
  if (!movement || !isWalking(movement, nowMs)) return last;
  const t = nowMs - movement.startTimeMs;
  const i = movement.path.findIndex((p) => p.tMs > t);
  const from = movement.path[i - 1];
  const to = movement.path[i];
  if (!from || !to) return last;
  const d = worldToIso(to.x - from.x, to.y - from.y);
  if (d.x === 0 && d.y === 0) return last;
  return { dir: d.y === 0 ? last.dir : d.y > 0 ? 'front' : 'back', left: d.x === 0 ? last.left : d.x < 0 };
}

/** El tramo de la obra según lo que le falta de su plazo. */
export const BUILD_MS: Readonly<Record<string, number>> = {
  HOUSE: 15_000,
  WORKSHOP: 45_000,
  MARKET: 60_000,
  WALL: 120_000,
  CASTLE: 180_000,
};

export function siteStage(building: Pick<SceneBuilding, 'type' | 'completesAtMs'>, nowMs: number): SiteStage {
  const total = BUILD_MS[building.type] ?? 60_000;
  const left = (building.completesAtMs - nowMs) / total;
  return left > 2 / 3 ? 'site' : left > 1 / 3 ? 'site2' : 'site3';
}

export function ambientFrame(nowMs: number, reduced: boolean): number {
  return reduced ? 0 : mod(Math.floor(nowMs / AMBIENT_MS), AMBIENT_FRAMES);
}

/** Si la unidad tiene algo que animar esta vez: las demás no cuestan nada por frame. */
export const isAnimated = (unit: Pick<SceneUnit, 'unitType' | 'attacking' | 'working' | 'movement'>): boolean =>
  unit.movement !== null || (unit.attacking && animsOf(unit.unitType).attack > 0) || (unit.working && animsOf(unit.unitType).work > 0);

export { ANIMS };
