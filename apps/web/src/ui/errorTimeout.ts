/** Lo que se ve un error antes de irse: encima del mapa, uno viejo estorba y confunde. */
export const ERROR_VISIBLE_MS = 8_000;

/**
 * Quita el error a la vista cuando pasa su tiempo, salvo que ya sea otro (el nuevo trae el
 * suyo). Devuelve cómo anularlo.
 */
export function clearAfter(current: () => unknown, clear: () => void, ms: number = ERROR_VISIBLE_MS): () => void {
  const shown = current();
  if (shown === null) return () => {};
  const timer = setTimeout(() => {
    if (current() === shown) clear();
  }, ms);
  return () => clearTimeout(timer);
}
