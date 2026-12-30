/**
 * Ruido que sale de las coordenadas (RN-LOOK-002): el mismo sitio da siempre el mismo valor, en
 * cada cliente y tras recargar. Puro, sin estado ni azar.
 */

/** Un valor de 0 a 1 de un punto entero de la rejilla. */
export function latticeHash(ix: number, iy: number, seed: number): number {
  let h = Math.imul(ix + 0x9e37, 374761393) ^ Math.imul(iy + 0x79b9, 668265263) ^ Math.imul(seed + 1, 2246822519);
  h = Math.imul(h ^ (h >>> 13), 1274126177);
  return ((h ^ (h >>> 16)) >>> 0) / 4294967295;
}

const ease = (t: number): number => t * t * (3 - 2 * t);

/** Ruido de valor, de 0 a 1, con manchas de `scale` de lado. */
export function valueNoise(x: number, y: number, scale: number, seed: number): number {
  const u = x / scale;
  const v = y / scale;
  const ix = Math.floor(u);
  const iy = Math.floor(v);
  const fx = ease(u - ix);
  const fy = ease(v - iy);
  const a = latticeHash(ix, iy, seed);
  const b = latticeHash(ix + 1, iy, seed);
  const c = latticeHash(ix, iy + 1, seed);
  const d = latticeHash(ix + 1, iy + 1, seed);
  return (a + (b - a) * fx) * (1 - fy) + (c + (d - c) * fx) * fy;
}

/** Varias octavas de `valueNoise`, de 0 a 1: manchas grandes con el borde roto. */
export function fbm(x: number, y: number, scale: number, seed: number, octaves = 3): number {
  let sum = 0;
  let amp = 1;
  let total = 0;
  for (let o = 0; o < octaves; o++) {
    sum += amp * valueNoise(x, y, scale / 2 ** o, seed + o * 17);
    total += amp;
    amp *= 0.5;
  }
  return sum / total;
}
