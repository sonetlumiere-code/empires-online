import { describe, expect, it } from 'vitest';

import type { ActiveMovement } from '../../state/interpolation';
import {
  ATTACK_CYCLE_MS,
  DEFAULT_FACING,
  FRAME_MS,
  ambientFrame,
  animOf,
  facingOf,
  frameOf,
  isAnimated,
  isWalking,
  siteStage,
  BUILD_MS,
} from './frames';
import { ANIMS, UNIT_TYPES, animsOf } from './units';

const T = 1_757_376_000_000;
const move = (...tiles: [number, number][]): ActiveMovement => ({
  movementId: 1,
  path: tiles.map(([x, y], i) => ({ x, y, tMs: i * 600 })),
  startTimeMs: T,
  arrivalTimeMs: T + (tiles.length - 1) * 600,
  target: { x: tiles[tiles.length - 1]![0], y: tiles[tiles.length - 1]![1] },
});
const unit = (over: object = {}) => ({ unitType: 'WARRIOR', attacking: false, working: false, movement: null, ...over });

describe('qué animación toca (RN-LOOK-003: sólo lo que dice el servidor)', () => {
  const m = move([0, 0], [1, 0]);

  it('anda desde que sale hasta que llega, ni antes ni después', () => {
    expect([-1, 0, 599, 600].map((t) => isWalking(m, T + t))).toEqual([false, true, true, false]);
    expect(isWalking(null, T)).toBe(false);
    expect(isWalking({ ...m, path: [] }, T)).toBe(false);
  });

  it('andar manda sobre golpear y trabajar; golpear y trabajar, sólo quien sabe', () => {
    expect(animOf(unit({ movement: m, attacking: true }), T + 10)).toBe('walk');
    expect(animOf(unit({ movement: m, attacking: true }), T + 600)).toBe('attack');
    expect(animOf(unit({ unitType: 'VILLAGER', working: true }), T)).toBe('work');
    expect(animOf(unit({ working: true }), T)).toBe('idle');
    expect(animOf(unit({ unitType: 'VILLAGER', attacking: true }), T)).toBe('idle');
    expect(animOf(unit({ unitType: 'CARAVAN', attacking: true }), T)).toBe('idle');
    expect(animOf(unit(), T)).toBe('idle');
  });

  it('sólo cuesta por frame la que tiene algo que animar', () => {
    expect(isAnimated(unit())).toBe(false);
    expect(isAnimated(unit({ movement: m }))).toBe(true);
    expect(isAnimated(unit({ attacking: true }))).toBe(true);
    expect(isAnimated(unit({ working: true }))).toBe(false);
    expect(isAnimated(unit({ unitType: 'VILLAGER', working: true }))).toBe(true);
    expect(isAnimated(unit({ unitType: 'VILLAGER', attacking: true }))).toBe(false);
  });
});

describe('qué fotograma toca', () => {
  it('sale de la hora, no de los fps: la misma hora, el mismo fotograma, y recorre todos', () => {
    for (const a of ['walk', 'work'] as const) {
      const seen = Array.from({ length: 8 }, (_, k) => frameOf('VILLAGER', a, T + k * FRAME_MS[a], 0, false));
      expect(new Set(seen)).toEqual(new Set([0, 1, 2, 3]));
      for (let i = 1; i < seen.length; i++) expect(seen[i]).toBe((seen[i - 1]! + 1) % 4);
      expect(frameOf('VILLAGER', a, T + 77, 0, false)).toBe(frameOf('VILLAGER', a, T + 77, 0, false));
    }
  });

  it('el golpe es un ciclo con descanso, como el intervalo del servidor', () => {
    const at = (ms: number) => frameOf('WARRIOR', 'attack', Math.floor(T / ATTACK_CYCLE_MS) * ATTACK_CYCLE_MS + ms, 0, false);
    const f = FRAME_MS.attack;
    expect([0, f, 2 * f, 3 * f, ATTACK_CYCLE_MS - 1, ATTACK_CYCLE_MS].map(at)).toEqual([0, 1, 2, 0, 0, 0]);
    expect(at(ATTACK_CYCLE_MS + f)).toBe(1);
  });

  it('cada unidad va a su paso, y nunca se sale de sus fotogramas', () => {
    expect(new Set([1, 2, 3, 4, 5, 6, 7, 8].map((id) => frameOf('WARRIOR', 'walk', T, id, false))).size).toBeGreaterThan(1);
    for (const type of UNIT_TYPES) {
      for (const a of ANIMS) {
        for (const t of [-5_000, 0, T, T + 333]) {
          for (const reduced of [true, false]) {
            const k = frameOf(type, a, t, 9, reduced);
            expect(k).toBeGreaterThanOrEqual(0);
            expect(k).toBeLessThan(Math.max(1, animsOf(type)[a]));
          }
        }
      }
    }
  });

  it('RN-LOOK-006: con menos movimiento, un fotograma fijo que sigue diciendo qué hace', () => {
    const fixed = (type: string, a: (typeof ANIMS)[number]) => new Set(Array.from({ length: 40 }, (_, k) => frameOf(type, a, T + k * 55, 3, true)));
    expect(fixed('WARRIOR', 'walk')).toEqual(new Set([0]));
    expect(fixed('WARRIOR', 'attack')).toEqual(new Set([1]));
    expect(fixed('VILLAGER', 'work')).toEqual(new Set([1]));
    expect(new Set(Array.from({ length: 40 }, (_, k) => ambientFrame(T + k * 100, true)))).toEqual(new Set([0]));
  });

  it('el agua y el estandarte recorren sus tres fotogramas', () => {
    expect(new Set(Array.from({ length: 40 }, (_, k) => ambientFrame(T + k * 100, false)))).toEqual(new Set([0, 1, 2]));
    expect(ambientFrame(-100, false)).toBeGreaterThanOrEqual(0);
  });
});

describe('hacia dónde mira', () => {
  // En pantalla: x crece hacia abajo a la derecha, y hacia abajo a la izquierda.
  const look = (dx: number, dy: number, last = DEFAULT_FACING) => facingOf(move([5, 5], [5 + dx, 5 + dy]), T + 100, last);

  it('las cuatro diagonales de la pantalla', () => {
    expect(look(1, 0)).toEqual({ dir: 'front', left: false });
    expect(look(0, 1)).toEqual({ dir: 'front', left: true });
    expect(look(-1, 0)).toEqual({ dir: 'back', left: true });
    expect(look(0, -1)).toEqual({ dir: 'back', left: false });
  });

  it('recto en la pantalla, conserva lo que ese eje no dice', () => {
    const last = { dir: 'back', left: true } as const;
    expect(look(1, 1, last)).toEqual({ dir: 'front', left: true });
    expect(look(-1, -1, { dir: 'front', left: true })).toEqual({ dir: 'back', left: true });
    expect(look(1, -1, last)).toEqual({ dir: 'back', left: false });
    expect(look(-1, 1, { dir: 'front', left: false })).toEqual({ dir: 'front', left: true });
  });

  it('mira al tramo en curso, y parada conserva el último', () => {
    const m = move([5, 5], [6, 5], [6, 4]);
    expect(facingOf(m, T + 300, DEFAULT_FACING)).toEqual({ dir: 'front', left: false });
    expect(facingOf(m, T + 700, DEFAULT_FACING)).toEqual({ dir: 'back', left: false });
    const last = { dir: 'back', left: true } as const;
    expect(facingOf(m, T + 1_200, last)).toBe(last);
    expect(facingOf(null, T, last)).toBe(last);
    expect(facingOf(move([5, 5], [5, 5]), T + 100, last)).toBe(last);
  });
});

describe('la obra por tramos', () => {
  it('según lo que falta del plazo de su edificio', () => {
    for (const [type, total] of Object.entries(BUILD_MS)) {
      const at = (left: number) => siteStage({ type, completesAtMs: T + total * left }, T);
      expect([1, 0.67, 0.66, 0.34, 0.33, 0, -1].map(at), type).toEqual(['site', 'site', 'site2', 'site2', 'site3', 'site3', 'site3']);
    }
    expect(siteStage({ type: 'LIGHTHOUSE', completesAtMs: T + 50_000 }, T)).toBe('site');
  });
});
