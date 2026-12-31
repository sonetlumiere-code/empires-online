import { describe, expect, it } from 'vitest';
import { v1 } from '@empires-online/protocol';

import { FRONT_CLEARING, assaultOutline, buildingPlace, cityDepth, clearedByCity, frontTiles, urbanTiles } from './cityGeometry';
import { decorMesh, decorOf } from './art/chunkMesh';
import { layout } from './art/atlas';
import { depthOf, screenToTile, worldToIso, worldToScreen } from './iso';
import { buildingAt } from '../state/economy';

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

describe('la muralla en dos mitades (RN-LOOK-021)', () => {
  const wall = buildingPlace('WALL', C, C);

  it('la del fondo, detrás de los ocho huecos y del centro urbano, y la del frente, delante; las dos sobre el centro del bloque', () => {
    for (const depth of [cityDepth(C), ...houses.map((h) => h.place.depth)]) {
      expect(wall.depth).toBeLessThan(depth);
      expect(wall.frontDepth).toBeGreaterThan(depth);
    }
    expect([wall.x, wall.y]).toEqual([C.x, C.y]);
  });

  it('una unidad pegada por fuera queda delante de la muralla en los dos lados del frente y detrás en los del fondo', () => {
    for (let k = -R; k <= R; k++) {
      for (const [x, y] of [[R + 1, k], [k, R + 1], [R + 1, R + 1]] as const) expect(unitDepth(x, y), `${x},${y}`).toBeGreaterThan(wall.frontDepth);
      for (const [x, y] of [[-R - 1, k], [k, -R - 1], [-R - 1, -R - 1]] as const) expect(unitDepth(x, y), `${x},${y}`).toBeLessThan(wall.depth);
    }
  });

  it('el clic atraviesa la mitad del frente: cada tile da su edificio, y la muralla sólo se elige en el centro (RN-LOOK-005)', () => {
    const city = { id: 10, centerX: C.x, centerY: C.y };
    const view = (id: number, type: string, at: { x: number; y: number }) => ({ id, cityId: 10, type, x: at.x, y: at.y, status: 'COMPLETE', completesAtMs: 1 });
    // La muralla, la primera: si contara el dibujo, taparía a los demás.
    const buildings = new Map([view(99, 'WALL', C), ...slots.map((s, i) => view(i + 1, 'HOUSE', at(s.anchor.dx, s.anchor.dy)))].map((b) => [b.id, b] as const));
    const iso = worldToIso(C.x, C.y);
    const cam = { x: iso.x, y: iso.y, zoom: 1, viewportWidth: 1280, viewportHeight: 800 };
    let covered = 0;
    slots.forEach((s, i) => {
      for (const t of v1.buildingFootprint(C, at(s.anchor.dx, s.anchor.dy))!) {
        const p = worldToScreen(t.x, t.y, cam);
        // El pretil: 0,55 tiles (unos 22 px) sobre el borde del frente del bloque.
        const edge = 400 + (R + 0.5) * 32 - Math.abs(p.x - 640) / 2;
        if (p.y > edge - 22 && p.y < edge) covered++;
        expect(buildingAt(buildings, [city], screenToTile(p.x, p.y, cam))?.id, `${t.x},${t.y}`).toBe(i + 1);
      }
    });
    expect(covered, 'el pretil pasa por delante de la fila del frente').toBeGreaterThan(0);
    expect(buildingAt(buildings, [city], C)?.id).toBe(99);
    expect(buildingAt(buildings, [city], at(R + 1, 0)), 'por fuera no se pulsa la muralla').toBeUndefined();
  });
});

describe('el contorno del asalto (SPEC-ASSAULT-MAP §4.2)', () => {
  it('rodea el bloque entero, con la muralla dentro, y llega a lo alto del centro urbano', () => {
    for (const top of [60, 108, 224]) {
      const o = assaultOutline(top);
      for (const [dx, dy] of [[-R - 0.5, -R - 0.5], [R + 0.5, -R - 0.5], [-R - 0.5, R + 0.5], [R + 0.5, R + 0.5]] as const) {
        const p = worldToIso(dx, dy);
        expect(p.x > o.x && p.x < o.x + o.w && p.y > o.y && p.y < o.y + o.h, `${dx},${dy}`).toBe(true);
      }
      expect(o.x, 'la muralla de imagen mide unos 500 px de ancho').toBeLessThan(-250);
      expect(o.x + o.w).toBe(-o.x);
      expect(-o.y).toBeGreaterThanOrEqual(top);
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

describe('el bosque delante de una ciudad (RN-LOOK-037)', () => {
  const key = (t: { x: number; y: number }) => `${t.x - C.x},${t.y - C.y}`;
  const front = new Set(frontTiles(C).map(key));

  it('se despejan dos tiles por los dos lados del frente, con su esquina, y ninguno del fondo ni del bloque', () => {
    expect(FRONT_CLEARING).toBe(2);
    for (let dx = -R - 4; dx <= R + 4; dx++) {
      for (let dy = -R - 4; dy <= R + 4; dy++) {
        const ahead = Math.max(dx, dy) > R && Math.max(dx, dy) <= R + 2 && Math.min(dx, dy) >= -R;
        expect(front.has(`${dx},${dy}`), `${dx},${dy}`).toBe(ahead);
      }
    }
    for (const t of urbanTiles(C)) expect(front.has(key(t))).toBe(false);
  });

  it('en el frente sólo se quita el bosque; en el bloque, todo', () => {
    expect(clearedByCity(false, true, 'forest')).toBe(true);
    for (const ground of ['grass', 'hill', 'mountain', 'dirt', undefined]) expect(clearedByCity(false, true, ground), String(ground)).toBe(false);
    for (const ground of ['forest', 'grass', undefined]) expect(clearedByCity(true, false, ground), String(ground)).toBe(true);
    expect(clearedByCity(false, false, 'forest')).toBe(false);
  });
});
