/**
 * Las texturas del suelo pintadas por código (ADR-056 §5): lo que se ve con las imágenes
 * apagadas o si una textura no llega (RN-LOOK-028). Un solo tono por terreno (SPEC-GROUND Q8) y
 * un grano fino, sobre un cuadrado que casa consigo mismo: lo que sale por un borde entra por el
 * de enfrente. Puro: sólo pide un contexto 2D.
 */
import { PALETTE, rndOf, type Ctx } from './draw';
import { GROUND_KINDS, GROUND_TEXTURE_PX, type GroundKind } from './ground';

/** El tono de cada textura: el primero de su terreno en la paleta, y los que no son un terreno. */
export const GROUND_TONE: Readonly<Record<GroundKind, string>> = {
  grass: PALETTE.grass[0],
  dry: '#8b8a52',
  forest: PALETTE.forest[0],
  earth: PALETTE.road[0],
  hill: PALETTE.hill[0],
  mountain: PALETTE.mountain[0],
  sand: '#b9a87e',
  water: PALETTE.water[0],
};

type GroundCtx = Pick<Ctx, 'fillStyle' | 'fillRect'>;

/** Pinta la textura de `kind` en un cuadrado de `size` píxeles con el origen en su esquina. */
export function paintGround(g: GroundCtx, kind: GroundKind, size: number = GROUND_TEXTURE_PX): void {
  const rnd = rndOf(4001 + GROUND_KINDS.indexOf(kind) * 97);
  g.fillStyle = GROUND_TONE[kind];
  g.fillRect(0, 0, size, size);
  /** Un trazo que da la vuelta: si se sale por la derecha o por abajo, entra por el otro lado. */
  const mark = (x: number, y: number, w: number, h: number): void => {
    for (const ox of x + w > size ? [0, -size] : [0]) {
      for (const oy of y + h > size ? [0, -size] : [0]) g.fillRect(x + ox, y + oy, w, h);
    }
  };
  // El grano: trazos casi transparentes, claros y oscuros, tendidos como el suelo en isométrico.
  const long = kind === 'water' ? 9 : 4;
  const strokes = kind === 'water' ? 3300 : 11_000;
  for (let i = 0; i < strokes; i++) {
    g.fillStyle = rnd() < 0.5 ? 'rgba(255,245,200,0.07)' : 'rgba(0,10,0,0.09)';
    mark(rnd() * size, rnd() * size, 1 + rnd() * long, 1);
  }
  if (kind === 'grass' || kind === 'dry') {
    const blades = kind === 'grass' ? ['#879a58', '#566d3a'] : ['#a7a268', '#74733f'];
    for (let i = 0; i < 900; i++) {
      g.fillStyle = blades[rnd() < 0.5 ? 0 : 1] as string;
      mark(rnd() * size, rnd() * size, 1, 2 + rnd() * 2);
    }
  }
  if (kind === 'hill' || kind === 'earth' || kind === 'mountain' || kind === 'forest') {
    g.fillStyle = 'rgba(40,34,24,0.25)';
    for (let i = 0; i < 750; i++) mark(rnd() * size, rnd() * size, 2 + rnd() * 2, 1 + rnd());
  }
}

/** Lado de la textura de ruido que desplaza los bordes, en píxeles. */
export const NOISE_PX = 256;

/**
 * El ruido del sombreador: dos canales independientes de 0 a 255 que casan consigo mismos, con
 * manchas de `cell` píxeles. Sale de una semilla fija: es el mismo en cada cliente (RN-LOOK-002).
 */
export function noisePixels(size: number = NOISE_PX, cell = 16): Uint8ClampedArray {
  const n = size / cell;
  const out = new Uint8ClampedArray(size * size * 4);
  const ease = (t: number): number => t * t * (3 - 2 * t);
  for (const channel of [0, 1]) {
    const rnd = rndOf(9001 + channel * 31);
    // Dos octavas: una rejilla de `n` celdas y otra del doble, las dos cerradas sobre sí mismas.
    const grids = [n, n * 2].map((m) => ({ m, v: Float32Array.from({ length: m * m }, () => rnd()) }));
    for (let y = 0; y < size; y++) {
      for (let x = 0; x < size; x++) {
        let sum = 0;
        let amp = 1;
        let total = 0;
        for (const { m, v } of grids) {
          const u = (x / size) * m;
          const w = (y / size) * m;
          const ix = Math.floor(u);
          const iy = Math.floor(w);
          const fx = ease(u - ix);
          const fy = ease(w - iy);
          const at = (i: number, j: number): number => v[(j % m) * m + (i % m)] as number;
          sum += amp * ((at(ix, iy) + (at(ix + 1, iy) - at(ix, iy)) * fx) * (1 - fy) + (at(ix, iy + 1) + (at(ix + 1, iy + 1) - at(ix, iy + 1)) * fx) * fy);
          total += amp;
          amp *= 0.5;
        }
        out[(y * size + x) * 4 + channel] = Math.round((sum / total) * 255);
      }
    }
  }
  for (let i = 0; i < size * size; i++) out[i * 4 + 3] = 255;
  return out;
}
