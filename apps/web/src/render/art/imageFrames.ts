/**
 * Qué imagen toca a una unidad con imágenes (SPEC-WORLD-SPRITES §4.4, §4.6, §4.7), sin Pixi:
 * la dirección de ocho, la animación, el fotograma, el tinte del dueño y el ciclo del
 * cadáver. Como en `frames.ts`, todo sale de lo que manda el servidor y de su reloj
 * (RN-LOOK-003), no de los fps.
 */
import type { ActiveMovement } from '../../state/interpolation';
import type { SceneUnit } from '../sceneData';
import { PALETTE } from './draw';
import { isWalking } from './frames';
import { IMAGE_UNIT_FRAMES, imageDirOf, imageUnitName, type Dir8, type ImageAnim } from './imageNames';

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

/** La animación: andar (con carga, `carry`) manda sobre trabajar; sin nada, el reposo. */
export function imageAnimOf(unit: Pick<SceneUnit, 'working' | 'carrying' | 'movement'>, nowMs: number): ImageAnim {
  if (isWalking(unit.movement, nowMs)) return unit.carrying > 0 ? 'carry' : 'walk';
  if (unit.working) return 'work';
  return 'idle';
}

/** Lo que dura cada fotograma: ocho pasos por tile andado (600 ms), el golpe al ritmo del dibujo por código. */
export const IMAGE_FRAME_MS: Readonly<Record<ImageAnim, number>> = { idle: 1_000, walk: 75, carry: 75, work: 85, die: 100 };
/** El fotograma fijo de cada animación con menos movimiento (RN-LOOK-006): sigue diciendo qué hace. */
const STILL: Readonly<Record<ImageAnim, number>> = { idle: 0, walk: 0, carry: 0, work: 2, die: 0 };

export function imageFrameOf(unitType: string, anim: ImageAnim, nowMs: number, id: number, reduced: boolean): number {
  const n = IMAGE_UNIT_FRAMES[unitType]?.[anim] ?? 0;
  if (n <= 1) return 0;
  if (reduced) return Math.min(STILL[anim], n - 1);
  // Cada una a su paso, como en el dibujo por código.
  const k = Math.floor((nowMs + id * 37) / IMAGE_FRAME_MS[anim]);
  return ((k % n) + n) % n;
}

/** El nombre de la imagen y si va en espejo. */
export function unitImage(unitType: string, dir: Dir8, anim: ImageAnim, frame: number): { readonly name: string; readonly mirror: boolean } {
  const d = imageDirOf(dir);
  return { name: imageUnitName(unitType, d.dir, anim, frame), mirror: d.mirror };
}

const hex = (css: string): number => Number.parseInt(css.slice(1), 16);
/** RN-LOOK-009: el tinte de la máscara, con los dos colores de siempre. */
export const ownerTint = (isOwn: boolean): number => hex(isOwn ? PALETTE.own : PALETTE.other);

// ── La muerte y el cadáver (RN-LOOK-011) ──

/** Lo que tarda en caer (seis fotogramas de 100 ms) y en desvanecerse el cadáver. */
export const FALL_MS = 600;
export const CORPSE_FADE_MS = 10_000;

/** Cómo se ve un cadáver a los `elapsedMs` de morir: fotograma de `die`, opacidad y si ya se fue. */
export function corpseLook(unitType: string, elapsedMs: number): { readonly frame: number; readonly alpha: number; readonly done: boolean } {
  const n = Math.max(1, IMAGE_UNIT_FRAMES[unitType]?.die ?? 1);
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
