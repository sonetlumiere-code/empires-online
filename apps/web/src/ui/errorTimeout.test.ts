import { readFileSync } from 'node:fs';
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest';

import { ERROR_VISIBLE_MS, clearAfter } from './errorTimeout';

beforeEach(() => void vi.useFakeTimers());
afterEach(() => void vi.useRealTimers());

describe('clearAfter: el error se va solo', () => {
  it('sigue a la vista hasta su tiempo y entonces se quita', () => {
    let error: object | null = { code: 'A' };
    clearAfter(() => error, () => (error = null));
    vi.advanceTimersByTime(ERROR_VISIBLE_MS - 1);
    expect(error).not.toBeNull();
    vi.advanceTimersByTime(1);
    expect(error).toBeNull();
  });

  it('no quita un error posterior, ni otro igual que llegó después', () => {
    let error: object | null = { code: 'A' };
    clearAfter(() => error, () => (error = null));
    error = { code: 'A' };
    vi.advanceTimersByTime(ERROR_VISIBLE_MS);
    expect(error).toEqual({ code: 'A' });
  });

  it('anulado, no quita nada; sin error, no pone temporizador', () => {
    let error: object | null = { code: 'A' };
    clearAfter(() => error, () => (error = null))();
    vi.advanceTimersByTime(ERROR_VISIBLE_MS);
    expect(error).not.toBeNull();
    clearAfter(() => null, () => {});
    expect(vi.getTimerCount()).toBe(0);
  });

  it('la página lo usa con el último error', () => {
    const page = readFileSync(new URL('../../app/page.tsx', import.meta.url), 'utf8');
    expect(page).toMatch(/clearAfter\(\s*\(\) => useWorldStore\.getState\(\)\.lastError/);
  });
});
