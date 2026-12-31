/**
 * Qué unidad queda tapada por un árbol (SPEC-FOREST-DECOR §4.5, RN-LOOK-033). Puro: la escena
 * dice dónde hay un árbol en pie y aquí se decide si cubre el cuerpo de la unidad, para pintar
 * su silueta encima.
 */
import { worldToIso, type Point } from './iso';
import type { Rect } from './culling';
import { decorDepth } from './art/chunkMesh';
import { unitDepth } from './unitPlace';

/** Lo que tapa un árbol en pie, en píxeles de escena desde su pie: media anchura de la copa y su alto. */
export interface TreeCover {
  readonly halfWidth: number;
  readonly height: number;
  /** Lo que queda libre junto al suelo: el tronco no tapa. */
  readonly clear: number;
}

/** Los árboles de imagen (1,7 tiles de media) y los que se pintan por código, más bajos. */
export const IMAGE_TREE_COVER: TreeCover = { halfWidth: 24, height: 72, clear: 10 };
export const CODE_TREE_COVER: TreeCover = { halfWidth: 13, height: 34, clear: 6 };

/** La altura del centro del cuerpo de una unidad sobre su pie, en píxeles de escena. */
export const UNIT_BODY_PX = 18;

/** El pie del árbol en pie de un tile, en píxeles de escena; `null` si no hay. */
export type TreeAt = (x: number, y: number) => Point | null;

/**
 * Si el cuerpo de una unidad en `pos` (tiles, continuo) queda detrás de la copa de algún árbol
 * que se pinta delante de ella. Sólo mira los tiles que pueden cubrirla: los de las diagonales
 * siguientes, en su columna de pantalla.
 */
export function hiddenByTree(pos: Point, treeAt: TreeAt, cover: TreeCover): boolean {
  const foot = worldToIso(pos.x, pos.y);
  const bodyY = foot.y - UNIT_BODY_PX;
  const depth = unitDepth(pos);
  const bx = Math.round(pos.x);
  const by = Math.round(pos.y);
  // Hasta dónde puede estar el pie de un árbol que la cubra, en diagonales.
  const reach = Math.ceil((cover.height + UNIT_BODY_PX) / 16) + 1;
  for (let dx = -1; dx <= reach; dx++) {
    for (let dy = -1; dy <= reach; dy++) {
      if (Math.abs(dx - dy) > 1 || dx + dy > reach) continue;
      const x = bx + dx;
      const y = by + dy;
      // Sólo tapa lo que se pinta delante.
      if (decorDepth(x + y) <= depth) continue;
      const tree = treeAt(x, y);
      if (!tree) continue;
      if (Math.abs(foot.x - tree.x) <= cover.halfWidth && bodyY <= tree.y - cover.clear && bodyY >= tree.y - cover.height) return true;
    }
  }
  return false;
}

/** Lo que hace falta de una silueta para saber cuánto ocupa: lo cumple un `Sprite` de Pixi. */
export interface GhostBox {
  readonly visible: boolean;
  readonly position: Point;
  readonly anchor: Point;
  readonly scale: Point;
  readonly texture: { readonly width: number; readonly height: number };
}

/**
 * La caja, en píxeles de escena, de las siluetas que se ven; `null` si no hay ninguna. Es el
 * área del filtro de su capa: el filtro cuesta por píxel y Pixi lo pasa entero aunque la capa
 * esté vacía, así que con toda la vista por área se pagaban dos pantallas en cada fotograma
 * sin nadie tapado (SPEC-FOREST-DECOR §9.1).
 */
export function ghostArea(ghosts: Iterable<GhostBox>): Rect | null {
  let area: Rect | null = null;
  for (const g of ghosts) {
    if (!g.visible) continue;
    const w = g.texture.width * g.scale.x;
    const h = g.texture.height * g.scale.y;
    // En espejo la escala es negativa: el ancla queda al otro lado.
    const x0 = g.position.x - g.anchor.x * w;
    const y0 = g.position.y - g.anchor.y * h;
    const box = { minX: Math.min(x0, x0 + w), maxX: Math.max(x0, x0 + w), minY: Math.min(y0, y0 + h), maxY: Math.max(y0, y0 + h) };
    area = area
      ? { minX: Math.min(area.minX, box.minX), maxX: Math.max(area.maxX, box.maxX), minY: Math.min(area.minY, box.minY), maxY: Math.max(area.maxY, box.maxY) }
      : box;
  }
  return area;
}
