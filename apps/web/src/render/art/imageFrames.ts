/**
 * Qué imagen toca a una unidad con imágenes (SPEC-WORLD-SPRITES §4.4, §4.6, §4.7;
 * SPEC-UNIT-SPRITES §4.3), sin Pixi:
 * la dirección de ocho, la animación, el fotograma, el tinte del dueño y el ciclo del
 * cadáver. Como en `frames.ts`, todo sale de lo que manda el servidor y de su reloj
 * (RN-LOOK-003), no de los fps.
 */
import type { ActiveMovement } from '../../state/interpolation';
import type { SceneUnit } from '../sceneData';
import { PALETTE } from './draw';
import { isWalking } from './frames';
import { imageDirOf, imageFrames, imageUnitName, type Dir8, type ImageAnim } from './imageNames';

/** Hacia donde mira una unidad con imágenes que aún no se ha movido: hacia el espectador. */
export const DEFAULT_DIR8: Dir8 = 's';

/**
 * La dirección de pantalla de un paso del mundo. Con `screenX = (x − y)·32` y
 * `screenY = (x + y)·16`: (1,1) baja (`s`), (1,0) baja a la derecha (`se`), (0,1) baja a la
 * izquierda (`sw`)… `null` si no hay paso.
 */
export function dir8Of(dx: number, dy: number): Dir8 | null {
  return STEP_DIR[`${Math.sign(dx)},${Math.sign(dy)}`] ?? null;
}

const STEP_DIR: Readonly<Record<string, Dir8>> = {
  '1,1': 's', '0,1': 'sw', '-1,1': 'w', '-1,0': 'nw', '-1,-1': 'n', '0,-1': 'ne', '1,-1': 'e', '1,0': 'se',
};

/** RN-LOOK-010: la dirección del paso en curso de la polilínea; parada, la última que tuvo. */
export function facing8Of(movement: ActiveMovement | null, nowMs: number, last: Dir8): Dir8 {
  if (!movement || !isWalking(movement, nowMs)) return last;
  const t = nowMs - movement.startTimeMs;
  const i = movement.path.findIndex((p) => p.tMs > t);
  const from = movement.path[i - 1];
  const to = movement.path[i];
  if (!from || !to) return last;
  return dir8Of(to.x - from.x, to.y - from.y) ?? last;
}

/**
 * La animación: andar (con carga, si el tipo la enseña) manda sobre golpear, y golpear sobre
 * trabajar, como en el dibujo por código; sin nada, el reposo. La carga y la herramienta del
 * aldeano salen de lo que manda el servidor; si no lo dice, el tronco y el hacha (RN-LOOK-017).
 */
export function imageAnimOf(
  unit: Pick<SceneUnit, 'unitType' | 'working' | 'workResource' | 'attacking' | 'carrying' | 'carryingResource' | 'movement'>,
  nowMs: number,
): ImageAnim {
  const has = (anim: ImageAnim): boolean => imageFrames(unit.unitType, anim) > 0;
  if (isWalking(unit.movement, nowMs)) {
    const load = unit.carryingResource === 'STONE' ? 'carry_stone' : 'carry';
    return unit.carrying > 0 && has(load) ? load : 'walk';
  }
  if (unit.attacking && has('attack')) return 'attack';
  const work = unit.workResource === 'STONE' ? 'work_pick' : 'work';
  return unit.working && has(work) ? work : 'idle';
}

/** Si la carga se pinta aparte, con el fardo por código: las imágenes de su tipo no la llevan (el botín de un guerrero). */
export const loadApart = (unit: Pick<SceneUnit, 'unitType' | 'carrying'>): boolean =>
  unit.carrying > 0 && imageFrames(unit.unitType, 'carry') === 0;

/** Lo que tarda cada tipo en andar un tile de coste 1 en línea recta (`BaseMsPerTile` del servidor). */
const TILE_MS: Readonly<Record<string, number>> = { CATAPHRACT: 450, HORSE_ARCHER: 540, RAM: 1_800, CARAVAN: 1_200 };
const DEFAULT_TILE_MS = 600;
const FIXED_FRAME_MS = { idle: 1_000, work: 85, work_pick: 85, attack: 85, die: 100 } as const;

/** Lo que dura cada fotograma. Andar es un ciclo por tile andado, tenga los fotogramas que tenga; lo demás, fijo. */
export function imageFrameMs(unitType: string, anim: ImageAnim): number {
  if (anim === 'walk' || anim === 'carry' || anim === 'carry_stone') {
    return (TILE_MS[unitType] ?? DEFAULT_TILE_MS) / Math.max(1, imageFrames(unitType, anim));
  }
  return FIXED_FRAME_MS[anim];
}

/**
 * Cada cuánto golpea cada tipo en el servidor (RN-LOOK-016): el ariete, su `SiegeIntervalMs`;
 * los demás, su `AttackIntervalMs`, el mismo contra unidades, contra edificios y saqueando.
 */
const ATTACK_CYCLES: Readonly<Record<string, number>> = { RAM: 3_000 };
const DEFAULT_ATTACK_CYCLE_MS = 1_500;
export const attackCycleMs = (unitType: string): number => ATTACK_CYCLES[unitType] ?? DEFAULT_ATTACK_CYCLE_MS;

/** El fotograma del impacto en un golpe de ocho; el del ariete, de seis, llega antes. */
const IMPACT_FRAME = 5;
const RAM_IMPACT_FRAME = 3;

/** El fotograma fijo de cada animación con menos movimiento (RN-LOOK-006): sigue diciendo qué hace. */
function stillFrame(unitType: string, anim: ImageAnim): number {
  if (anim === 'attack') return unitType === 'RAM' ? RAM_IMPACT_FRAME : IMPACT_FRAME;
  return anim === 'work' || anim === 'work_pick' ? 2 : 0;
}

export function imageFrameOf(unitType: string, anim: ImageAnim, nowMs: number, id: number, reduced: boolean): number {
  const n = imageFrames(unitType, anim);
  if (n <= 1) return 0;
  if (reduced) return Math.min(stillFrame(unitType, anim), n - 1);
  // Cada una a su paso, como en el dibujo por código.
  const t = nowMs + id * 37;
  if (anim === 'attack') {
    // RN-LOOK-016: un golpe por ciclo del ataque del servidor, y el resto en guardia.
    const k = Math.floor(mod(t, attackCycleMs(unitType)) / imageFrameMs(unitType, anim));
    return k < n ? k : 0;
  }
  return mod(Math.floor(t / imageFrameMs(unitType, anim)), n);
}

const mod = (a: number, n: number): number => ((a % n) + n) % n;

/** El nombre de la imagen y si va en espejo. */
export function unitImage(unitType: string, dir: Dir8, anim: ImageAnim, frame: number): { readonly name: string; readonly mirror: boolean } {
  const d = imageDirOf(dir);
  return { name: imageUnitName(unitType, d.dir, anim, frame), mirror: d.mirror };
}

const hex = (css: string): number => Number.parseInt(css.slice(1), 16);
/** RN-LOOK-009: el tinte de la máscara, con los dos colores de siempre. */
export const ownerTint = (isOwn: boolean): number => hex(isOwn ? PALETTE.own : PALETTE.other);

// ── La muerte y el cadáver (RN-LOOK-011) ──

/** Lo que tarda en caer (los fotogramas de `die` de su tipo, repartidos) y en desvanecerse el cadáver. */
export const FALL_MS = 600;
export const CORPSE_FADE_MS = 10_000;

/** Si un tipo deja cadáver: el que no tiene caída (la caravana) se desvanece como con el dibujo por código. */
export const leavesCorpse = (unitType: string): boolean => imageFrames(unitType, 'die') > 0;

/** Cómo se ve un cadáver a los `elapsedMs` de morir: fotograma de `die`, opacidad y si ya se fue. */
export function corpseLook(unitType: string, elapsedMs: number): { readonly frame: number; readonly alpha: number; readonly done: boolean } {
  const n = Math.max(1, imageFrames(unitType, 'die'));
  const t = Math.max(0, elapsedMs);
  // La caída se queda también con menos movimiento: informa (§4.7).
  if (t < FALL_MS) return { frame: Math.min(n - 1, Math.floor((t / FALL_MS) * n)), alpha: 1, done: false };
  const fade = (t - FALL_MS) / CORPSE_FADE_MS;
  return { frame: n - 1, alpha: Math.max(0, 1 - fade), done: fade >= 1 };
}

/**
 * Los cadáveres a la vista: adorno del cliente, no entidades. Avanzan con el dt del ticker
 * (el reloj que se le pase); cada paso dice cómo se ve cada uno y cuáles se fueron.
 */
export class Corpses<T> {
  private readonly list: { item: T; unitType: string; elapsedMs: number }[] = [];

  add(item: T, unitType: string): void {
    this.list.push({ item, unitType, elapsedMs: 0 });
  }

  /** Avanza `deltaMs`: llama a `look` con los que siguen y devuelve los que se fueron, ya fuera de la lista. */
  step(deltaMs: number, look: (item: T, frame: number, alpha: number) => void): T[] {
    const gone: T[] = [];
    for (let i = this.list.length - 1; i >= 0; i--) {
      const c = this.list[i] as { item: T; unitType: string; elapsedMs: number };
      c.elapsedMs += deltaMs;
      const l = corpseLook(c.unitType, c.elapsedMs);
      if (l.done) {
        gone.push(c.item);
        this.list.splice(i, 1);
      } else {
        look(c.item, l.frame, l.alpha);
      }
    }
    return gone;
  }

  /** Retira los que cumplen `out` (los que salieron de la vista) y los devuelve. */
  drop(out: (item: T) => boolean): T[] {
    const gone: T[] = [];
    for (let i = this.list.length - 1; i >= 0; i--) {
      const c = this.list[i] as { item: T };
      if (!out(c.item)) continue;
      gone.push(c.item);
      this.list.splice(i, 1);
    }
    return gone;
  }

  /** Los retira todos (al destruir la escena). */
  clear(): T[] {
    return this.list.splice(0).map((c) => c.item);
  }

  get size(): number {
    return this.list.length;
  }
}
