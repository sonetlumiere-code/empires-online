/**
 * El tamaño del mapa (frontend.md §7.1): el del hueco que le deja la página, no el del
 * lienzo. PixiJS escribe en el lienzo su ancho y su alto en píxeles (`autoDensity`), así
 * que medir el lienzo devuelve siempre lo último que se le dio: cuando la barra crecía,
 * el lienzo no encogía y tapaba el pie con el mensaje de error.
 */

/** Lo que hace falta de `ResizeObserver`; los tests ponen uno falso. */
export interface SizeObserver {
  observe(target: Element): void;
  disconnect(): void;
}
export type SizeObserverFactory = (onChange: () => void) => SizeObserver;

/** Un elemento con tamaño: el hueco del mapa. */
export type Sized = Pick<Element, 'clientWidth' | 'clientHeight'>;

const domObserver: SizeObserverFactory = (onChange) => new ResizeObserver(onChange);

/**
 * Avisa del tamaño del hueco cada vez que cambia, también si lo cambia la propia página
 * (una barra que crece, un panel que se abre) y no la ventana. Un hueco sin tamaño (la
 * pestaña oculta) no avisa: un lienzo de 0×0 no se puede dibujar. Devuelve cómo parar.
 */
export function watchSize(
  stage: Sized,
  onSize: (width: number, height: number) => void,
  create: SizeObserverFactory = domObserver,
): () => void {
  let width = 0;
  let height = 0;
  const check = () => {
    const w = stage.clientWidth;
    const h = stage.clientHeight;
    if (w === 0 || h === 0 || (w === width && h === height)) return;
    width = w;
    height = h;
    onSize(w, h);
  };
  const observer = create(check);
  observer.observe(stage as Element);
  return () => observer.disconnect();
}
