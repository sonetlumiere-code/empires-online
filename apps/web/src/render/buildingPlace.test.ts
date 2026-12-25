import { describe, expect, it } from 'vitest';

import { buildingBarTop, imagePlace, pennantOf, shotHeight, topWithPennant, wallBar, type ImagePlace } from './buildingPlace';

/** Con mástil, su punta a la izquierda del ancla y en lo más alto; sin él, sólo lo alto. */
const masted: ImagePlace = { top: -120, flag: { x: -22, y: -120 } };
const bare: ImagePlace = { top: -80, flag: null };

describe('la enseña de un edificio con imagen (RN-LOOK-022, SPEC-BUILDING-SPRITES §4.4)', () => {
  it('el punto de la imagen pasa a píxeles de escena desde el ancla', () => {
    expect(imagePlace({ ax: 100, ay: 240, flag: { x: 56, y: 10 } }, 2)).toEqual({ top: -120, flag: { x: -22, y: -115 } });
    expect(imagePlace({ ax: 100, ay: 240, flag: null }, 2)).toEqual({ top: -120, flag: null });
  });

  it('con mástil en la imagen, el paño cuelga de su punta y no se pinta otra asta', () => {
    for (const isOwn of [true, false]) {
      const p = pennantOf(masted, isOwn);
      expect(p.pole).toBeNull();
      expect(p.cloth[0]).toEqual({ x: -22, y: -120 });
      expect(Math.min(...p.cloth.map((q) => q.y)), 'nada por encima de la punta').toBe(-120);
      expect(p.cloth.every((q) => q.x >= -22)).toBe(true);
    }
    // El mástil puede no ser lo más alto: la enseña va en él.
    expect(pennantOf({ top: -120, flag: { x: 5, y: -60 } }, true).cloth[0]).toEqual({ x: 5, y: -60 });
  });

  it('sin él, un asta propia centrada sobre lo más alto, y el paño entero por encima de la imagen', () => {
    for (const isOwn of [true, false]) {
      const { pole, cloth } = pennantOf(bare, isOwn);
      const [foot, tip] = pole!;
      expect(foot).toEqual({ x: 0, y: -79 });
      expect(tip.x).toBe(0);
      expect(cloth[0]).toEqual(tip);
      expect(Math.max(...cloth.map((q) => q.y)), 'no tapa la imagen').toBeLessThan(bare.top);
    }
  });

  it('la forma dice el dueño sin el color (RN-LOOK-004): cola de golondrina la propia, triángulo la ajena, las dos de 14 px', () => {
    for (const image of [masted, bare]) {
      const own = pennantOf(image, true).cloth;
      const other = pennantOf(image, false).cloth;
      expect([own.length, other.length]).toEqual([5, 3]);
      const fly = (c: typeof own) => Math.max(...c.map((q) => q.x)) - Math.min(...c.map((q) => q.x));
      expect([fly(own), fly(other)]).toEqual([14, 14]);
      // La muesca de la propia entra; la ajena acaba en punta a media altura.
      expect(own[2]!.x).toBeLessThan(own[1]!.x);
      expect(own[2]!.y).toBeCloseTo((own[1]!.y + own[3]!.y) / 2);
      expect(other[1]!.y).toBeCloseTo((other[0]!.y + other[2]!.y) / 2);
    }
  });

  it('la barra de vida va por encima de la imagen y de la enseña, sin tocarlas', () => {
    for (const image of [masted, bare, { top: -120, flag: { x: 5, y: -60 } }]) {
      const bottom = buildingBarTop(image) + 3;
      expect(bottom).toBeLessThan(image.top);
      for (const isOwn of [true, false]) expect(bottom).toBeLessThan(Math.min(...pennantOf(image, isOwn).cloth.map((q) => q.y)));
      expect(topWithPennant(image)).toBeLessThanOrEqual(image.top);
    }
    expect(buildingBarTop(masted), 'pegada a la imagen si la enseña no sobresale').toBe(-125);
  });

  it('la barra de la muralla va sobre su puerta, encima de la enseña, y no sobre el centro ni sobre las torres', () => {
    // La mitad del frente: la puerta en su lado izquierdo, y las torres de los lados más altas.
    const front: ImagePlace = { top: -60, flag: { x: -112, y: 6 } };
    const bar = wallBar(front);
    expect(bar.x).toBe(-112);
    for (const isOwn of [true, false]) expect(bar.y + 3).toBeLessThan(Math.min(...pennantOf(front, isOwn).cloth.map((q) => q.y)));
    expect(bar.y, 'junto a la enseña, no en lo alto de las torres').toBe(1);
  });

  it('el disparo del castillo sale de la torre: dentro de la imagen, por debajo del chapitel (SPEC-CASTLE-AGE §4.7)', () => {
    expect(shotHeight(masted)).toBe(-80);
    // La torre en ruinas es más baja, y el disparo baja con ella.
    expect(shotHeight({ top: -84, flag: null })).toBe(-56);
  });
});
