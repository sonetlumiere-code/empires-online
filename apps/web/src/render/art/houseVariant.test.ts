import { v1 } from '@empires-online/protocol';
import { describe, expect, it } from 'vitest';

import { CLASSIC_HOUSE, HOUSE_KINDS, houseKindOf } from './houseVariant';
import { TURNED_HOUSE } from './imageNames';

const SLOTS = v1.CITY_LAYOUT.slots;
const CITIES = Array.from({ length: 200 }, (_, i) => i + 1);
const seenAt = (cityId: number, a: { dx: number; dy: number }) => houseKindOf({ cityId, dx: a.dx, dy: a.dy });
/** Sin mirar si va girada: cuál de las cuatro es. */
const kindAt = (cityId: number, a: { dx: number; dy: number }) => {
  const kind = seenAt(cityId, a);
  return kind === TURNED_HOUSE ? CLASSIC_HOUSE : kind;
};

describe('qué casa toca a cada hueco (RN-LOOK-034)', () => {
  it('siempre la misma para la misma ciudad y el mismo hueco', () => {
    // Valores fijos: si cambian, todas las ciudades del mundo cambian de casas.
    const at = (id: number) => SLOTS.map((s) => HOUSE_KINDS.indexOf(kindAt(id, s.anchor)));
    expect([1, 2, 3].map(at)).toEqual([[2, 2, 3, 3, 1, 1, 0, 0], [0, 0, 2, 2, 3, 3, 1, 1], [0, 0, 3, 3, 2, 2, 1, 1]]);
  });

  it('dos huecos que se tocan, también en diagonal, nunca llevan la misma, y cada ciudad enseña las cuatro', () => {
    const touch = (a: v1.CityRect, b: v1.CityRect) =>
      a.minDx <= b.maxDx + 1 && b.minDx <= a.maxDx + 1 && a.minDy <= b.maxDy + 1 && b.minDy <= a.maxDy + 1;
    let pairs = 0;
    for (const id of CITIES) {
      for (const a of SLOTS) for (const b of SLOTS) {
        if (a === b || !touch(a.rect, b.rect)) continue;
        pairs++;
        expect(kindAt(id, a.anchor), `ciudad ${id}`).not.toBe(kindAt(id, b.anchor));
      }
      expect(new Set(SLOTS.map((s) => kindAt(id, s.anchor))).size).toBe(HOUSE_KINDS.length);
    }
    expect(pairs / CITIES.length).toBeGreaterThanOrEqual(16);
  });

  it('de una ciudad a otra cambia el orden: en un mismo hueco salen las cuatro, sin que mande ninguna', () => {
    for (const s of SLOTS) {
      for (const kind of HOUSE_KINDS) {
        const share = CITIES.filter((id) => kindAt(id, s.anchor) === kind).length / CITIES.length;
        expect(share, `${kind} en ${s.anchor.dx},${s.anchor.dy}`).toBeGreaterThan(0.12);
        expect(share, `${kind} en ${s.anchor.dx},${s.anchor.dy}`).toBeLessThan(0.4);
      }
    }
  });

  it('la de siempre mira a la calle de su lado: de las dos de cada ciudad, enfrentadas, una va girada y la otra no (Q2)', () => {
    const facing = new Map<string, Set<string>>();
    for (const id of CITIES) {
      const own = SLOTS.map((s) => ({ s, kind: seenAt(id, s.anchor) })).filter(({ kind }) => kind === CLASSIC_HOUSE || kind === TURNED_HOUSE);
      expect(own.map((o) => o.kind).sort(), `ciudad ${id}`).toEqual([CLASSIC_HOUSE, TURNED_HOUSE]);
      for (const { s, kind } of own) {
        const at = `${s.anchor.dx},${s.anchor.dy}`;
        facing.set(at, (facing.get(at) ?? new Set()).add(kind));
      }
    }
    // Es cosa del hueco, no de la ciudad.
    expect([...facing].filter(([, kinds]) => kinds.has(TURNED_HOUSE)).map(([at]) => at).sort()).toEqual(['0,-2', '2,-2', '2,0', '2,2']);
    expect([...facing.values()].every((kinds) => kinds.size === 1)).toBe(true);
  });

  it('sin su ciudad a la vista, o fuera de un hueco, la de siempre', () => {
    expect(houseKindOf(null)).toBe(CLASSIC_HOUSE);
    expect(houseKindOf(undefined)).toBe(CLASSIC_HOUSE);
    expect(houseKindOf({ cityId: 1, dx: 0, dy: 0 })).toBe(CLASSIC_HOUSE);
  });
});
