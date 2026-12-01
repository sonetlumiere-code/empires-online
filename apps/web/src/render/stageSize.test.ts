import { describe, expect, it } from 'vitest';

import { watchSize, type SizeObserver } from './stageSize';

/** Un observador falso: `change` hace de navegador. */
function fake(width = 800, height = 400) {
  const stage = { clientWidth: width, clientHeight: height };
  const sizes: [number, number][] = [];
  const observed: unknown[] = [];
  let notify = () => {};
  let connected = true;
  const stop = watchSize(
    stage,
    (w, h) => sizes.push([w, h]),
    (onChange): SizeObserver => {
      notify = () => connected && onChange();
      return { observe: (t) => void observed.push(t), disconnect: () => void (connected = false) };
    },
  );
  const change = (w: number, h: number) => {
    stage.clientWidth = w;
    stage.clientHeight = h;
    notify();
  };
  return { stage, sizes, observed, change, stop };
}

describe('watchSize: el lienzo mide lo que le deja la página', () => {
  it('observa el hueco y avisa de su tamaño inicial', () => {
    const f = fake();
    expect(f.observed).toEqual([f.stage]);
    f.change(800, 400);
    expect(f.sizes).toEqual([[800, 400]]);
  });

  it('avisa cuando el hueco encoge sin que cambie la ventana (la barra crece): antes tapaba el pie', () => {
    const f = fake();
    f.change(800, 400);
    f.change(800, 250);
    expect(f.sizes).toEqual([[800, 400], [800, 250]]);
  });

  it('avisa si sólo cambia el ancho', () => {
    const f = fake();
    f.change(800, 400);
    f.change(640, 400);
    expect(f.sizes).toEqual([[800, 400], [640, 400]]);
  });

  it('no repite el mismo tamaño', () => {
    const f = fake();
    f.change(800, 400);
    f.change(800, 400);
    expect(f.sizes).toHaveLength(1);
  });

  it('sin tamaño (pestaña oculta) no avisa, y avisa al volver', () => {
    const f = fake();
    f.change(0, 400);
    f.change(800, 0);
    expect(f.sizes).toEqual([]);
    f.change(800, 400);
    expect(f.sizes).toEqual([[800, 400]]);
  });

  it('parada, ya no avisa', () => {
    const f = fake();
    f.stop();
    f.change(800, 400);
    expect(f.sizes).toEqual([]);
  });
});
