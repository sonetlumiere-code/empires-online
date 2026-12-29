import { describe, expect, it } from 'vitest';
import { v1 } from '@empires-online/protocol';

import { buildingPlace, cityDepth, urbanTiles } from './cityGeometry';
import { decorMesh, decorOf } from './art/chunkMesh';
import { layout } from './art/atlas';
import { depthOf, worldToIso } from './iso';

const C = { x: 100, y: 200 };
const at = (dx: number, dy: number) => ({ x: C.x + dx, y: C.y + dy });
const { slots, urbanRadius: R } = v1.CITY_LAYOUT;
const houses = slots.map((s) => ({ s, place: buildingPlace('HOUSE', at(s.anchor.dx, s.anchor.dy), C) }));
/** El orden de una unidad en la escena. */
const unitDepth = (x: number, y: number) => depthOf(C.x + x, C.y + y) + 0.5;

describe('el sitio de un edificio (SPEC-CITY-SCALE §4.8)', () => {
  it('el dibujo se apoya en el centro de su hueco', () => {
    for (const { s, place } of houses) {
      const tiles = v1.buildingFootprint(C, at(s.anchor.dx, s.anchor.dy))!;
      const mean = (k: 'x' | 'y') => tiles.reduce((sum, t) => sum + t[k], 0) / tiles.length;
      expect({ x: place.x, y: place.y }).toEqual({ x: mean('x'), y: mean('y') });
    }
    // Una esquina cae en el cruce de cuatro tiles; un lado, a media altura entre dos.
    expect(buildingPlace('HOUSE', at(2, 2), C)).toMatchObject(at(2.5, 2.5));
    expect(buildingPlace('HOUSE', at(-2, 0), C)).toMatchObject(at(-2.5, 0));
  });

  it('sin su ciudad a la vista, o fuera de un ancla, va en su tile', () => {
    expect(buildingPlace('HOUSE', at(2, 2), null)).toMatchObject(at(2, 2));
    expect(buildingPlace('HOUSE', at(1, 1), C)).toMatchObject(at(1, 1));
  });
});

describe('el orden de dibujo de una ciudad', () => {
  const wall = buildingPlace('WALL', C, C);

  it('por la esquina delantera de cada hueco, con la muralla detrás y delante de todo', () => {
    const corner = (s: (typeof slots)[number]) => s.rect.maxDx + s.rect.maxDy;
    for (const a of houses) {
      for (const b of houses) expect(Math.sign(a.place.depth - b.place.depth)).toBe(Math.sign(corner(a.s) - corner(b.s)));
      expect(Math.sign(a.place.depth - cityDepth(C))).toBe(Math.sign(corner(a.s) - 2));
      expect(wall.depth).toBeLessThan(a.place.depth);
      expect(wall.frontDepth).toBeGreaterThan(a.place.depth);
    }
    expect(wall).toMatchObject(C);
  });

  it('una unidad delante de la ciudad no queda tapada, ni una de detrás por delante, en todo el contorno', () => {
    const all = [wall.depth, wall.frontDepth, cityDepth(C), ...houses.map((h) => h.place.depth)];
    const reach = 7 * 32; // medio ancho del bloque en pantalla
    for (let x = -R - 3; x <= R + 3; x += 0.25) {
      for (let y = -R - 3; y <= R + 3; y += 0.25) {
        if (Math.abs(x) < R + 1 && Math.abs(y) < R + 1) continue; // el bloque no se pisa
        if (Math.abs(worldToIso(x, y).x) >= reach) continue; // al lado: no se cruzan en pantalla
        const front = x >= R + 1 || y >= R + 1;
        for (const d of all) expect(front ? unitDepth(x, y) > d : unitDepth(x, y) < d, `${x},${y}`).toBe(true);
      }
    }
  });
});

describe('la zona sin árboles', () => {
  it('es el bloque entero, y sólo él', () => {
    const urban = new Set(urbanTiles({ x: 8, y: 8 }).map((t) => `${t.x},${t.y}`));
    expect(urban.size).toBe(49);
    const size = 16;
    const chunk = { cx: 0, cy: 0, size, tiles: new Uint8Array(size * size).fill(1) } as never;
    const mesh = decorMesh(chunk, size, layout(), () => 100, (x, y) => urban.has(`${x},${y}`))!;
    expect(mesh.indices.length / 6).toBe((size * size - 49) * decorOf('forest', 0, 0, 100).length);
  });
});
