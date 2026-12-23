import { describe, expect, it } from 'vitest';

import { CameraController } from './camera';
import { visibleWorldRect } from './culling';
import { screenToTile, worldToScreen, type Camera } from './iso';
import {
  DEFAULT_ZOOM,
  INTEREST_RADIUS_CHUNKS,
  WHEEL_GESTURE_GAP_MS,
  WHEEL_STEP_PX,
  WheelZoom,
  ZOOM_STEPS,
  allowedZooms,
  clampZoom,
  nextZoom,
  viewReachTiles,
  zoomAround,
  zoomFits,
  zoomKeyOf,
} from './zoom';

const CHUNK = 32;
const WORLD = { width: 512, height: 512, chunkSize: CHUNK };

function camera(w = 1280, h = 800, at = { x: 200, y: 200 }): CameraController {
  const c = new CameraController();
  c.setBounds(WORLD);
  c.setViewport(w, h);
  c.centerOn(at);
  return c;
}

describe('los pasos del zoom (SPEC-WORLD-SPRITES §4.8)', () => {
  it('fijos entre 0,5 y 2, y arranca en 1', () => {
    expect(ZOOM_STEPS).toEqual([0.5, 0.75, 1, 1.5, 2]);
    expect(DEFAULT_ZOOM).toBe(1);
    expect(new CameraController().zoomLevel()).toBe(1);
  });

  it('de paso en paso, sin salirse de los extremos', () => {
    const all = [...ZOOM_STEPS];
    expect(nextZoom(1, 1, all)).toBe(1.5);
    expect(nextZoom(1, -1, all)).toBe(0.75);
    expect(nextZoom(2, 1, all)).toBe(2);
    expect(nextZoom(0.5, -1, all)).toBe(0.5);
    // Con los lejanos vetados, alejar se para en el último que se ofrece.
    expect(nextZoom(1, -1, [1, 1.5, 2])).toBe(1);
  });

  it('las teclas: `+` (o `=`) acerca y `-` aleja; las demás, nada', () => {
    expect(['+', '=', '-', '−', 'h', 'ArrowUp'].map(zoomKeyOf)).toEqual([1, 1, -1, -1, undefined, undefined]);
  });
});

describe('RN-LOOK-012: el zoom no enseña más mundo del que manda el servidor', () => {
  it('lo que alcanza la vista desde su centro, en tiles', () => {
    expect(viewReachTiles(1, 1280, 800)).toBe(800 / 2 / 32 + 1280 / 2 / 64);
    expect(viewReachTiles(0.5, 1280, 800)).toBe(2 * viewReachTiles(1, 1280, 800));
    expect(INTEREST_RADIUS_CHUNKS).toBe(2);
  });

  it('en una ventana normal se ofrecen todos; en una grande, 0,5 no cabe', () => {
    expect(allowedZooms(1280, 800, CHUNK)).toEqual([0.5, 0.75, 1, 1.5, 2]);
    expect(zoomFits(0.5, 1920, 1080, CHUNK)).toBe(false); // 63,75 tiles > 63,5
    expect(allowedZooms(1920, 1080, CHUNK)).toEqual([0.75, 1, 1.5, 2]);
    expect(allowedZooms(3840, 2160, CHUNK)).toEqual([1, 1.5, 2]);
    // Acercar no enseña más: de 1 en adelante, siempre, aunque la ventana sea enorme.
    expect(allowedZooms(10_000, 8_000, CHUNK)).toEqual([1, 1.5, 2]);
    // Con chunks pequeños, el tope baja.
    expect(allowedZooms(1280, 800, 16)).toEqual([0.75, 1, 1.5, 2]);
  });

  it('sin saber el tamaño del chunk, o sin ventana, nada por debajo de 1', () => {
    expect(allowedZooms(1280, 800, null)).toEqual([1, 1.5, 2]);
    expect(allowedZooms(0, 0, CHUNK)).toEqual([1, 1.5, 2]);
  });

  it('un paso que cabe deja la vista dentro de los 5 × 5 chunks, esté donde esté el centro en su chunk', () => {
    for (const [w, h] of [[1280, 800], [1920, 1080], [2560, 1440], [800, 600]] as const) {
      for (const zoom of allowedZooms(w, h, CHUNK).filter((z) => z < 1)) {
        for (const [cx, cy] of [[64, 64], [95.49, 95.49], [64, 95.49], [80, 70]] as const) {
          const cam: Camera = { ...isoOf(cx, cy), zoom, viewportWidth: w, viewportHeight: h };
          const r = visibleWorldRect(cam);
          // El chunk del centro es el (2, 2): lo suscrito va del tile 0 al 159.
          expect(r.minX, `${w}×${h} a ${zoom}`).toBeGreaterThanOrEqual(0);
          expect(r.minY).toBeGreaterThanOrEqual(0);
          expect(r.maxX).toBeLessThanOrEqual(5 * CHUNK - 1);
          expect(r.maxY).toBeLessThanOrEqual(5 * CHUNK - 1);
        }
      }
    }
  });

  it('al encoger la ventana el paso sigue; al agrandarla, si deja de caber, sube al siguiente que quepa', () => {
    const c = camera(1280, 800);
    c.zoomStep(-1);
    c.zoomStep(-1);
    expect(c.zoomLevel()).toBe(0.5);
    c.setViewport(1920, 1080);
    expect(c.zoomLevel()).toBe(0.75);
    c.setViewport(3840, 2160);
    expect(c.zoomLevel()).toBe(1);
    c.setViewport(1280, 800);
    expect(c.zoomLevel()).toBe(1); // no vuelve solo
    expect(clampZoom(0.5, [0.75, 1, 1.5, 2])).toBe(0.75);
    expect(clampZoom(1.5, [0.75, 1, 1.5, 2])).toBe(1.5);
  });

  it('en una ventana grande, alejar se para en el último que cabe', () => {
    const c = camera(1920, 1080);
    expect(c.zoomStep(-1)).toBe(true);
    expect(c.zoomStep(-1)).toBe(false);
    expect(c.zoomLevel()).toBe(0.75);
  });
});

function isoOf(x: number, y: number) {
  return { x: (x - y) * 32, y: (x + y) * 16 };
}

describe('el punto bajo el cursor no se mueve', () => {
  it('zoomAround: el punto del ancla queda en el mismo sitio de la pantalla', () => {
    const center = { x: 100, y: 40 };
    const anchor = { x: 900, y: 150 };
    for (const [from, to] of [[1, 2], [2, 0.5], [0.75, 1.5]] as const) {
      const c2 = zoomAround(center, anchor, 1280, 800, from, to);
      const world = { x: center.x + (anchor.x - 640) / from, y: center.y + (anchor.y - 400) / from };
      expect((world.x - c2.x) * to + 640).toBeCloseTo(anchor.x, 9);
      expect((world.y - c2.y) * to + 400).toBeCloseTo(anchor.y, 9);
    }
    expect(zoomAround(center, { x: 640, y: 400 }, 1280, 800, 1, 2)).toEqual(center);
  });

  it('con la cámara: el tile bajo el cursor es el mismo a cada paso, y con teclado no se mueve el centro', () => {
    const c = camera();
    const anchor = { x: 1000, y: 120 };
    const tileUnder = () => screenToTile(anchor.x, anchor.y, c.camera(1280, 800)!);
    const first = tileUnder();
    const before = c.camera(1280, 800)!;
    const worldUnder = { x: (anchor.x - 640) / before.zoom + before.x, y: (anchor.y - 400) / before.zoom + before.y };
    for (const dir of [1, 1, -1, -1, -1, -1, 1] as const) {
      c.zoomStep(dir, anchor);
      const cam = c.camera(1280, 800)!;
      expect(tileUnder(), `a ${cam.zoom}`).toEqual(first);
      expect((anchor.x - 640) / cam.zoom + cam.x).toBeCloseTo(worldUnder.x, 6);
      expect((anchor.y - 400) / cam.zoom + cam.y).toBeCloseTo(worldUnder.y, 6);
    }
    const centro = c.centerWorld();
    c.zoomStep(1);
    expect(c.centerWorld()).toEqual(centro);
  });

  it('el clic a cada paso cae en el tile que se ve debajo', () => {
    const c = camera();
    for (const zoom of ZOOM_STEPS) {
      while (c.zoomLevel() > zoom) c.zoomStep(-1);
      while (c.zoomLevel() < zoom) c.zoomStep(1);
      const cam = c.camera(1280, 800)!;
      expect(cam.zoom).toBe(zoom);
      for (const t of [{ x: 200, y: 200 }, { x: 205, y: 198 }, { x: 196, y: 203 }]) {
        const p = worldToScreen(t.x, t.y, cam);
        expect(screenToTile(p.x, p.y, cam), `${t.x},${t.y} a ${zoom}`).toEqual(t);
        // Casi en el borde de su rombo, sigue siendo el mismo.
        expect(screenToTile(p.x + 31 * 0.5 * zoom, p.y, cam)).toEqual(t);
      }
    }
  });

  it('el arrastre sigue al cursor a cualquier paso', () => {
    const c = camera();
    c.zoomStep(1);
    c.zoomStep(1);
    const a = c.camera(1280, 800)!;
    c.dragBy(-100, 0);
    const b = c.camera(1280, 800)!;
    expect((b.x - a.x) * b.zoom).toBeCloseTo(100, 6);
  });
});

describe('la rueda, por gestos', () => {
  it('una muesca de ratón es un paso; hacia arriba acerca', () => {
    const w = new WheelZoom();
    expect(w.push(-100, 0, 0)).toBe(1);
    expect(w.push(100, 0, 1_000)).toBe(-1);
    expect(w.push(3, 1, 2_000)).toBe(0); // tres líneas son 48 px: aún no
    expect(w.push(1, 1, 2_010)).toBe(-1); // y una más, sí
    expect(new WheelZoom().push(3, 1, 0)).toBe(0);
    expect(new WheelZoom().push(4, 1, 0)).toBe(-1);
  });

  it('un gesto de trackpad (muchos eventos pequeños con inercia) da un solo paso', () => {
    const w = new WheelZoom();
    const steps: number[] = [];
    for (let i = 0; i < 80; i++) steps.push(w.push(-8 + i * 0.05, 0, i * 16));
    expect(steps.filter((s) => s !== 0)).toEqual([1]);
    // Tras una pausa, el siguiente gesto da otro.
    let got = 0;
    for (let i = 0; i < 20 && got === 0; i++) got = w.push(-8, 0, 80 * 16 + WHEEL_GESTURE_GAP_MS + i * 16);
    expect(got).toBe(1);
  });

  it('bajo el umbral no hace nada, y lo acumulado se olvida tras una pausa', () => {
    const w = new WheelZoom();
    expect(w.push(-(WHEEL_STEP_PX - 1), 0, 0)).toBe(0);
    expect(w.push(-(WHEEL_STEP_PX - 1), 0, WHEEL_GESTURE_GAP_MS)).toBe(0);
    expect(w.push(-2, 0, WHEEL_GESTURE_GAP_MS + 10)).toBe(1);
  });
});
