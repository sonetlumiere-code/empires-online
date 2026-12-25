import { describe, expect, it } from 'vitest';

import { depthOf, screenToTile, worldToScreen, type Camera, type Point } from './iso';
import { standardLift, unitAtTile, unitDepth, unitFootprint, unitTop } from './unitPlace';
import { ImageCatalog, parseAtlas } from './art/imageAtlas';
import { IMAGE_KINDS, unitKind } from './art/imageNames';
import { UNIT_TYPES } from './art/units';

const LARGE = ['CATAPHRACT', 'HORSE_ARCHER', 'RAM', 'CARAVAN'];

describe('una imagen mayor que su casilla (RN-LOOK-018)', () => {
  interface Drawn { readonly unitType: string; readonly at: Point }
  const drawnAt = (_id: number, u: Drawn): Point => u.at;
  const camera: Camera = { x: 0, y: 320, zoom: 1, viewportWidth: 1280, viewportHeight: 800 };

  it('el clic elige por casilla: sobre lo que sobresale, la casilla de al lado o la unidad que hay en ella', () => {
    for (const unitType of UNIT_TYPES) {
      const units = new Map<number, Drawn>([[1, { unitType, at: { x: 10, y: 10 } }]]);
      const under = (x: number, y: number) => unitAtTile(units, screenToTile(x, y, camera), drawnAt);
      const foot = worldToScreen(10, 10, camera);
      expect(under(foot.x, foot.y), unitType).toBe(1);
      expect(under(foot.x + 14, foot.y + 4), 'dentro del rombo').toBe(1);
      // La cabeza cae sobre la casilla de detrás; el morro o el carro, sobre la de al lado.
      expect(under(foot.x, foot.y - 30), unitType).toBeNull();
      expect(under(foot.x + 28, foot.y + 6), unitType).toBeNull();
      expect(under(foot.x - 28, foot.y + 6), unitType).toBeNull();
      for (const [dx, dy] of [[-1, -1], [0, -1], [1, -1], [-1, 0], [1, 0], [-1, 1], [0, 1], [1, 1]] as const) {
        const p = worldToScreen(10 + dx, 10 + dy, camera);
        expect(under(p.x, p.y), `${unitType}: la vecina ${dx},${dy}`).toBeNull();
      }
      units.set(2, { unitType: 'VILLAGER', at: { x: 9, y: 9 } });
      expect(under(foot.x, foot.y - 30), unitType).toBe(2);
    }
  });

  it('andando, el clic va a la casilla más cercana a donde se ve', () => {
    const units = new Map<number, Drawn>([[7, { unitType: 'RAM', at: { x: 10.6, y: 10 } }]]);
    expect(unitAtTile(units, { x: 11, y: 10 }, drawnAt)).toBe(7);
    expect(unitAtTile(units, { x: 10, y: 10 }, drawnAt)).toBeNull();
  });

  it('el orden de dibujo sale de la casilla: la de delante tapa a la de detrás, y encima del suelo', () => {
    expect(unitDepth({ x: 10, y: 11 })).toBeGreaterThan(unitDepth({ x: 10, y: 10 }));
    expect(unitDepth({ x: 12, y: 10 })).toBe(unitDepth({ x: 10, y: 12 }));
    expect(unitDepth({ x: 10, y: 10 })).toBeGreaterThan(depthOf(10, 10));
    expect(unitDepth({ x: 10, y: 10 })).toBeLessThan(depthOf(11, 10));
  });

  it('la peana y el anillo: a pie, los de siempre; las monturas y las máquinas, mayores, y el anillo por fuera', () => {
    for (const type of UNIT_TYPES) {
      const { base, ring } = unitFootprint(type);
      if (!LARGE.includes(type)) expect({ base, ring }, type).toEqual({ base: [16, 6.8], ring: [30, 15] });
      expect(ring[0], type).toBeGreaterThan(base[0]);
      expect(ring[1], type).toBeGreaterThan(base[1]);
      expect(ring[0], 'plano sobre el suelo').toBe(ring[1] * 2);
    }
    expect(LARGE.map((t) => unitFootprint(t).ring[0])).toEqual([50, 50, 58, 62]);
    for (const t of LARGE) expect(unitFootprint(t).base[0], `la peana de ${t} asoma`).toBeGreaterThan(unitFootprint('WARRIOR').ring[0]);
    expect(unitFootprint('DESCONOCIDA')).toEqual(unitFootprint('VILLAGER'));
  });
});

describe('la barra y el estandarte, según lo alto de la imagen (SPEC-UNIT-SPRITES §4.4)', () => {
  /** Un catálogo con un tipo entero, cada nombre en su columna, con el ancla que diga `ay`. */
  function catalogOf(unitType: string, ay: (name: string) => number): ImageCatalog {
    const names = IMAGE_KINDS.get(unitKind(unitType)) ?? [];
    const frames = Object.fromEntries(names.map((n, i) => [n, { x: (i % 100) * 10, y: Math.floor(i / 100) * 200, w: 10, h: 180, ax: 5, ay: ay(n) }]));
    const p = parseAtlas({ version: 1, image: 'a.png', width: 1024, height: 1024, resolution: 2, frames });
    if (!p.ok) throw new Error(p.errors.join('\n'));
    const catalog = new ImageCatalog();
    catalog.add('a', p.value);
    return catalog;
  }

  it('lo alto es el del reposo más alto, en píxeles de escena: ni el golpe ni la dirección lo mueven', () => {
    const catalog = catalogOf('CATAPHRACT', (n) => (n.includes('.attack.') ? 170 : n === 'img.unit.CATAPHRACT.w.idle.0' ? 120 : 100));
    expect(unitTop(catalog, 'CATAPHRACT')).toBe(60);
    expect(unitTop(catalog, 'RAM'), 'sin imágenes').toBe(0);
  });

  it('lo alto no pasa del cuerpo del tipo: la barra no flota sobre la punta de la lanza', () => {
    // El reposo del catafracto mide 78 px por la lanza y el del guerrero 53; su cuerpo, 62 y 42.
    expect(unitTop(catalogOf('CATAPHRACT', () => 156), 'CATAPHRACT')).toBe(62);
    expect(unitTop(catalogOf('WARRIOR', () => 106), 'WARRIOR')).toBe(42);
    expect(unitTop(catalogOf('WARRIOR', () => 60), 'WARRIOR'), 'una imagen más baja que el cuerpo previsto manda').toBe(30);
  });

  it('el estandarte de una unidad baja se queda donde estaba; el de una alta sube lo que haga falta', () => {
    expect(standardLift(30)).toBe(0);
    expect(standardLift(34)).toBe(0);
    expect(standardLift(60)).toBe(26);
  });
});
