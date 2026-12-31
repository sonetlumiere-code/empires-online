/** La unidad tapada por un árbol (SPEC-FOREST-DECOR §4.5, RN-LOOK-032, RN-LOOK-033). */
import { describe, expect, it } from 'vitest';

import { worldToIso } from './iso';
import { decorDepth } from './art/chunkMesh';
import { CODE_TREE_COVER, IMAGE_TREE_COVER, UNIT_BODY_PX, ghostArea, hiddenByTree, type TreeAt } from './occlusion';
import { unitDepth } from './unitPlace';

/** Árboles en pie, cada uno en el centro de su tile. */
const trees = (...at: [number, number][]): TreeAt => (x, y) => (at.some(([tx, ty]) => tx === x && ty === y) ? worldToIso(x, y) : null);

describe('qué árbol tapa a una unidad', () => {
  const unit = { x: 10, y: 10 };

  it('sin árboles, o con árboles sólo detrás o en su mismo tile, no queda tapada', () => {
    expect(hiddenByTree(unit, trees(), IMAGE_TREE_COVER)).toBe(false);
    expect(hiddenByTree(unit, trees([9, 9], [8, 8], [9, 10], [10, 9]), IMAGE_TREE_COVER)).toBe(false);
    // El árbol de su tile se pinta detrás de ella.
    expect(decorDepth(20)).toBeLessThan(unitDepth(unit));
    expect(hiddenByTree(unit, trees([10, 10]), IMAGE_TREE_COVER)).toBe(false);
  });

  it('un árbol alto en un tile de delante, en su columna de pantalla, la tapa', () => {
    expect(hiddenByTree(unit, trees([11, 11]), IMAGE_TREE_COVER)).toBe(true);
    // Dos tiles más allá, la copa sólo le llega a la cabeza: se sigue viendo.
    expect(hiddenByTree(unit, trees([12, 12]), IMAGE_TREE_COVER)).toBe(false);
    // El de justo delante en diagonal de al lado le cae medio tile a un lado: no le cubre el cuerpo.
    expect(hiddenByTree(unit, trees([11, 10]), IMAGE_TREE_COVER)).toBe(false);
    expect(hiddenByTree(unit, trees([12, 11]), IMAGE_TREE_COVER)).toBe(false);
  });

  it('un árbol de delante pero a un lado, o demasiado lejos para que su copa llegue, no la tapa', () => {
    expect(hiddenByTree(unit, trees([13, 10], [10, 13], [14, 11]), IMAGE_TREE_COVER)).toBe(false);
    expect(hiddenByTree(unit, trees([16, 16]), IMAGE_TREE_COVER)).toBe(false);
  });

  it('la copa tapa, el tronco no: el alcance sale de la altura del árbol', () => {
    const body = worldToIso(unit.x, unit.y).y - UNIT_BODY_PX;
    for (let d = 1; d <= 8; d++) {
      const foot = worldToIso(unit.x + d, unit.y + d).y;
      const covered = body <= foot - IMAGE_TREE_COVER.clear && body >= foot - IMAGE_TREE_COVER.height;
      expect(hiddenByTree(unit, trees([unit.x + d, unit.y + d]), IMAGE_TREE_COVER), `a ${d}`).toBe(covered);
    }
    // Un árbol por código es más bajo: tapa de más cerca y menos.
    expect(CODE_TREE_COVER.height).toBeLessThan(IMAGE_TREE_COVER.height);
    // Un árbol por código es bajo: su copa no llega al cuerpo de la unidad del tile de detrás.
    expect(hiddenByTree(unit, trees([11, 11]), CODE_TREE_COVER)).toBe(false);
    expect(hiddenByTree({ x: 10.6, y: 10.6 }, trees([11, 11]), CODE_TREE_COVER)).toBe(true);
  });

  it('vale a mitad de un paso: la posición es continua', () => {
    const walking = { x: 10.5, y: 10 };
    // Entre dos columnas, la cubre la copa del árbol de cualquiera de las dos.
    expect(hiddenByTree(walking, trees([11, 11]), IMAGE_TREE_COVER)).toBe(true);
    expect(hiddenByTree(walking, trees([12, 11]), IMAGE_TREE_COVER)).toBe(true);
    expect(hiddenByTree(walking, trees([11, 10]), IMAGE_TREE_COVER)).toBe(true);
    // Y sigue sin taparla el del tile del que sale, que se pinta detrás.
    expect(hiddenByTree(walking, trees([10, 10]), IMAGE_TREE_COVER)).toBe(false);
  });
});

describe('el área del filtro de las siluetas', () => {
  const ghost = (x: number, y: number, visible = true, flip = 1) => ({
    visible,
    position: { x, y },
    anchor: { x: 0.25, y: 1 },
    scale: { x: 0.5 * flip, y: 0.5 },
    texture: { width: 80, height: 120 },
  });

  it('sin ninguna unidad tapada no hay área: la capa no se pinta y su filtro no cuesta', () => {
    expect(ghostArea([])).toBeNull();
    expect(ghostArea([ghost(0, 0, false), ghost(500, 90, false)])).toBeNull();
  });

  it('con una, sólo su dibujo, también en espejo', () => {
    expect(ghostArea([ghost(100, 200)])).toEqual({ minX: 90, maxX: 130, minY: 140, maxY: 200 });
    expect(ghostArea([ghost(100, 200, true, -1)])).toEqual({ minX: 70, maxX: 110, minY: 140, maxY: 200 });
  });

  it('con varias, la caja de todas las que se ven', () => {
    expect(ghostArea([ghost(100, 200), ghost(9_000, 9_000, false), ghost(300, 100)])).toEqual({ minX: 90, maxX: 330, minY: 40, maxY: 200 });
  });
});
