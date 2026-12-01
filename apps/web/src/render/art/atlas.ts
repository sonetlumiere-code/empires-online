/**
 * El atlas (SPEC-WORLD-LOOK §4.1): todos los dibujos del catálogo en un solo lienzo, por
 * estantes. El reparto es puro; pintarlo pide un contexto 2D.
 */
import { CATALOG, paint, type Art } from './catalog';
import type { Ctx } from './draw';

export const ATLAS_WIDTH = 2048;
/** Margen entre dibujos: el filtrado lineal no debe leer el de al lado. */
export const ATLAS_PAD = 2;

export interface Frame {
  readonly x: number;
  readonly y: number;
  readonly w: number;
  readonly h: number;
  readonly ax: number;
  readonly ay: number;
}

export interface Layout {
  readonly width: number;
  readonly height: number;
  readonly frames: ReadonlyMap<string, Frame>;
}

/** Reparte los dibujos en estantes, del más alto al más bajo. El mismo catálogo da el mismo reparto. */
export function layout(art: ReadonlyMap<string, Art> = CATALOG, width: number = ATLAS_WIDTH): Layout {
  const items = [...art.entries()].sort(([na, a], [nb, b]) => b.h - a.h || (na < nb ? -1 : 1));
  const frames = new Map<string, Frame>();
  let x = ATLAS_PAD;
  let y = ATLAS_PAD;
  let shelf = 0;
  for (const [name, a] of items) {
    if (x + a.w + ATLAS_PAD > width) {
      x = ATLAS_PAD;
      y += shelf + ATLAS_PAD * 2;
      shelf = 0;
    }
    frames.set(name, { x, y, w: a.w, h: a.h, ax: a.ax, ay: a.ay });
    x += a.w + ATLAS_PAD * 2;
    shelf = Math.max(shelf, a.h);
  }
  return { width, height: y + shelf + ATLAS_PAD, frames };
}

/** Un contexto que además recorta: cada dibujo se queda en su hueco (y su margen). */
export type AtlasCtx = Ctx & Pick<CanvasRenderingContext2D, 'rect' | 'clip'>;

export function paintAtlas(g: AtlasCtx, plan: Layout): void {
  for (const [name, f] of plan.frames) {
    g.save();
    g.beginPath();
    g.rect(f.x - ATLAS_PAD, f.y - ATLAS_PAD, f.w + ATLAS_PAD * 2, f.h + ATLAS_PAD * 2);
    g.clip();
    g.translate(f.x + f.ax, f.y + f.ay);
    paint(g, name);
    g.restore();
  }
}
