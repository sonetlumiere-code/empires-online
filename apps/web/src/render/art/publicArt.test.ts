/**
 * Los atlas de imagen que hay en el repo (`apps/web/public/art/`, SPEC-WORLD-SPRITES §4.3, §9):
 * se leen tal cual de disco. Con el índice vacío pasa; cada atlas que se añada tiene que validar,
 * estar completo y llevar su procedencia (RN-LOOK-013).
 */
import { existsSync, readFileSync, readdirSync, statSync } from 'node:fs';
import { fileURLToPath } from 'node:url';
import { describe, expect, it } from 'vitest';

import { parseAtlas, parseIndex, type ImageAtlas } from './imageAtlas';
import { IMAGE_KINDS, kindOfImage } from './imageNames';

const DIR = fileURLToPath(new URL('../../../public/art/', import.meta.url));
const REPO = fileURLToPath(new URL('../../../../../', import.meta.url));
/** Lo que se descarga para el piloto, como mucho (Q6). */
const MAX_DOWNLOAD_BYTES = 3 * 1024 * 1024;

const read = (file: string): unknown => JSON.parse(readFileSync(DIR + file, 'utf8'));

/** El ancho y el alto de un PNG, de su cabecera IHDR. */
function pngSize(file: string): { width: number; height: number } {
  const b = readFileSync(DIR + file);
  expect(b.subarray(0, 8).toString('hex'), `${file} no es un PNG`).toBe('89504e470d0a1a0a');
  expect(b.subarray(12, 16).toString('ascii')).toBe('IHDR');
  return { width: b.readUInt32BE(16), height: b.readUInt32BE(20) };
}

describe('los atlas de imagen del repo (RN-LOOK-013)', () => {
  const index = parseIndex(read('index.json'));

  it('el índice valida, y cada atlas lleva su procedencia completa', () => {
    expect(index.ok ? [] : index.errors).toEqual([]);
    if (!index.ok) return;
    for (const a of index.value.atlases) {
      // La fuente es un fichero del repo: la procedencia se puede seguir.
      expect(existsSync(REPO + a.provenance.source), `${a.id}: ${a.provenance.source} no está en el repo`).toBe(true);
      expect(a.provenance.tool, a.id).toMatch(/\d/); // con su versión
    }
  });

  it('cada atlas valida, su imagen existe y mide lo que dice, y sus tipos están completos (RN-LOOK-008)', () => {
    if (!index.ok) return;
    for (const a of index.value.atlases) {
      const p = parseAtlas(read(a.json));
      expect(p.ok ? [] : p.errors, a.id).toEqual([]);
      if (!p.ok) continue;
      const atlas: ImageAtlas = p.value;
      expect(atlas.image, a.id).toBe(a.image);
      expect(pngSize(a.image), a.id).toEqual({ width: atlas.width, height: atlas.height });
      const kinds = new Set([...atlas.frames.keys()].map(kindOfImage));
      for (const kind of kinds) {
        const missing = (IMAGE_KINDS.get(kind ?? '') ?? []).filter((n) => !atlas.frames.has(n));
        expect(missing, `${a.id}: a ${kind} le faltan nombres`).toEqual([]);
      }
    }
  });

  it('todo PNG y JSON del directorio está en el índice, y lo que se descarga no pasa de 3 MB', () => {
    if (!index.ok) return;
    const listed = new Set(index.value.atlases.flatMap((a) => [a.json, a.image]));
    const files = readdirSync(DIR).filter((f) => /\.(png|json)$/.test(f) && f !== 'index.json');
    expect(files.filter((f) => !listed.has(f))).toEqual([]);
    const bytes = [...listed].reduce((sum, f) => sum + statSync(DIR + f).size, statSync(`${DIR}index.json`).size);
    expect(bytes).toBeLessThanOrEqual(MAX_DOWNLOAD_BYTES);
  });
});
