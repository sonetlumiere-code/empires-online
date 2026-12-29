/**
 * El zoom de la cámara (SPEC-WORLD-SPRITES §4.8): pasos fijos, el tope que pone el área de
 * interés del servidor (RN-LOOK-012), el punto fijo bajo el cursor y la rueda. Puro, sin Pixi
 * ni DOM.
 *
 * Ver ../../../../docs/architecture/frontend.md §6.4
 */
import { TILE_H, TILE_W, type Point } from './iso';

/** Los pasos, de lejos a cerca. Arranca en 1 y no se guarda: al recargar, vuelve a 1. */
export const ZOOM_STEPS = [0.5, 0.75, 1, 1.5, 2] as const;
export const DEFAULT_ZOOM = 1;

/**
 * El radio del área de interés en chunks (`EO_INTEREST_RADIUS_CHUNKS` del servidor, 2 por
 * defecto): el servidor manda 5 × 5 chunks alrededor del chunk del centro de la vista. El
 * protocolo no lo dice, así que el cliente usa el valor por defecto.
 */
export const INTEREST_RADIUS_CHUNKS = 2;

/**
 * Cuántos tiles del mundo se alejan del centro las esquinas de la vista, en cada eje del
 * mundo. El rectángulo de pantalla es un rombo en el mundo: su punta está a
 * `medio alto / TILE_H + medio ancho / TILE_W` tiles del centro.
 */
export function viewReachTiles(zoom: number, viewportWidth: number, viewportHeight: number): number {
  return viewportHeight / (2 * zoom) / TILE_H + viewportWidth / (2 * zoom) / TILE_W;
}

/**
 * RN-LOOK-012: si a ese zoom la vista cabe en lo que manda el servidor, esté donde esté el
 * centro dentro de su chunk. Lo que hay suscrito llega, por cada lado, al menos a
 * `radio · chunkSize` tiles del centro (medio tile menos: el borde del rombo del último).
 */
export function zoomFits(zoom: number, viewportWidth: number, viewportHeight: number, chunkSize: number, radius = INTEREST_RADIUS_CHUNKS): boolean {
  return viewReachTiles(zoom, viewportWidth, viewportHeight) <= radius * chunkSize - 0.5;
}

/**
 * Los pasos que se ofrecen para una ventana. Acercar nunca enseña más mundo, así que de 1
 * en adelante siempre están (a 1 la escena es la de antes del zoom); por debajo, sólo los
 * que caben (RN-LOOK-012). Sin el tamaño del chunk (antes del `session.welcome`), ninguno
 * por debajo de 1.
 */
export function allowedZooms(viewportWidth: number, viewportHeight: number, chunkSize: number | null, radius = INTEREST_RADIUS_CHUNKS): number[] {
  return ZOOM_STEPS.filter(
    (z) => z >= DEFAULT_ZOOM || (chunkSize !== null && viewportWidth > 0 && viewportHeight > 0 && zoomFits(z, viewportWidth, viewportHeight, chunkSize, radius)),
  );
}

/** El paso que queda si el actual deja de ofrecerse: el siguiente más cercano que sí. */
export function clampZoom(zoom: number, allowed: readonly number[]): number {
  if (allowed.includes(zoom)) return zoom;
  return allowed.find((z) => z >= zoom) ?? allowed[allowed.length - 1] ?? DEFAULT_ZOOM;
}

/** El paso siguiente: `+1` acerca, `-1` aleja; en el borde, el mismo. */
export function nextZoom(zoom: number, dir: 1 | -1, allowed: readonly number[]): number {
  const current = clampZoom(zoom, allowed);
  const i = allowed.indexOf(current);
  return allowed[Math.min(allowed.length - 1, Math.max(0, i + dir))] ?? current;
}

/**
 * El centro isométrico nuevo para que el punto bajo `anchor` (píxeles de la vista) no se
 * mueva al pasar de `from` a `to`. Con el ancla en el centro de la vista, el centro no cambia.
 */
export function zoomAround(center: Point, anchor: Point, viewportWidth: number, viewportHeight: number, from: number, to: number): Point {
  const ox = anchor.x - viewportWidth / 2;
  const oy = anchor.y - viewportHeight / 2;
  const px = center.x + ox / from;
  const py = center.y + oy / from;
  return { x: px - ox / to, y: py - oy / to };
}

/** Lo que hay que girar la rueda para un paso, en píxeles: una muesca de ratón (~100) basta. */
export const WHEEL_STEP_PX = 50;
/** Sin eventos durante este tiempo, el gesto se acabó y el siguiente puede dar otro paso. */
export const WHEEL_GESTURE_GAP_MS = 200;
const LINE_PX = 16;

/**
 * La rueda, por gestos: acumula el desplazamiento y da un paso al pasar del umbral; después
 * ignora el resto del gesto (la inercia de un trackpad manda decenas de eventos) hasta una
 * pausa. Así un gesto es un paso, y no tres.
 */
export class WheelZoom {
  private acc = 0;
  private lastMs = -Infinity;
  private spent = false;

  /**
   * Un evento `wheel` (`deltaMode`: 0 píxeles, 1 líneas, 2 páginas). Devuelve `+1` para
   * acercar (rueda hacia arriba), `-1` para alejar o `0` si todavía no toca.
   */
  push(deltaY: number, deltaMode: number, timeMs: number, pagePx = 800): 1 | -1 | 0 {
    if (timeMs - this.lastMs >= WHEEL_GESTURE_GAP_MS) {
      this.acc = 0;
      this.spent = false;
    }
    this.lastMs = timeMs;
    if (this.spent) return 0;
    this.acc += deltaY * (deltaMode === 1 ? LINE_PX : deltaMode === 2 ? pagePx : 1);
    if (Math.abs(this.acc) < WHEEL_STEP_PX) return 0;
    const dir = this.acc < 0 ? 1 : -1;
    this.acc = 0;
    this.spent = true;
    return dir;
  }
}

/** Las teclas del zoom: `+` (y `=`, la misma tecla sin mayúsculas en un teclado inglés) y `-`. */
export function zoomKeyOf(key: string): 1 | -1 | undefined {
  if (key === '+' || key === '=') return 1;
  if (key === '-' || key === '−') return -1;
  return undefined;
}
