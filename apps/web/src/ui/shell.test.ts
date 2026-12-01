import { readFileSync } from 'node:fs';
import { describe, expect, it } from 'vitest';

import * as shell from './shell';

const page = readFileSync(new URL('../../app/page.tsx', import.meta.url), 'utf8');
const gameCanvas = readFileSync(new URL('../components/GameCanvas.tsx', import.meta.url), 'utf8');

describe('la maquetación de la partida', () => {
  it('la barra salta de línea: a 1440 px medía 1 914 y «Guerrero» y «Salir» quedaban fuera', () => {
    expect(shell.header).toMatchObject({ flexWrap: 'wrap', flexShrink: 0, overflowY: 'auto' });
    expect(page).toContain('<header style={ui.header}>');
  });

  it('la ayuda va en su propia línea: estrecha, hacía de la barra una columna de 220 px', () => {
    expect(shell.help.flex).toBe('1 1 100%');
    expect(page).toContain('<span style={ui.help}>');
  });

  it('la página no se desplaza a lo ancho, y el mapa ocupa lo que sobra con un mínimo', () => {
    expect(shell.shell).toMatchObject({ height: '100dvh', overflowX: 'hidden', overflowY: 'auto', flexDirection: 'column' });
    expect(shell.stage).toMatchObject({ flex: '1 0 0', minHeight: '240px', position: 'relative', overflow: 'hidden' });
    expect(page).toContain('<main style={ui.shell}>');
    expect(page).toContain('<div style={ui.stage}>');
  });

  it('el lienzo no empuja a su hueco y mide el hueco, no a sí mismo', () => {
    expect(shell.canvas).toMatchObject({ position: 'absolute', inset: 0 });
    expect(gameCanvas).toContain('style={canvasStyle}');
    expect(gameCanvas).not.toMatch(/canvas\.client(Width|Height)/);
  });

  it('el error sale encima del mapa, dentro de su hueco, y no le quita clics', () => {
    expect(shell.errorLine).toMatchObject({ position: 'absolute', bottom: '0.75rem', pointerEvents: 'none' });
    const stage = page.slice(page.indexOf('<div style={ui.stage}>'), page.indexOf('</main>', page.indexOf('<div style={ui.stage}>')));
    const error = stage.indexOf('<p style={ui.errorLine} role="alert">');
    expect(error).toBeGreaterThan(0);
    // Antes del cierre del hueco: es el primer `</div>` con su sangría.
    expect(error).toBeLessThan(stage.indexOf('\n      </div>'));
  });
});
