/**
 * La maquetación de la partida: la barra, el hueco del mapa y el mensaje de error. Está
 * fuera de la página para que sus tests digan lo que no se puede perder: con la barra
 * más ancha que la ventana los botones quedaban fuera, y el error, debajo del mapa.
 */
import type { CSSProperties } from 'react';

/** La partida ocupa la ventana: si las barras y los paneles no caben, se desplaza ella. */
export const shell = {
  height: '100dvh',
  display: 'flex',
  flexDirection: 'column',
  overflowX: 'hidden',
  overflowY: 'auto',
} as const satisfies CSSProperties;

/** Una barra: salta de línea en vez de salirse. */
export const hud = {
  display: 'flex',
  flexWrap: 'wrap',
  alignItems: 'center',
  gap: '0.35rem 0.75rem',
  padding: '0.4rem 0.75rem',
  background: 'var(--panel)',
  borderBottom: '1px solid var(--border)',
  fontSize: '0.82rem',
  flexShrink: 0,
} as const satisfies CSSProperties;

/** La barra de arriba, que en una ventana pequeña se desplaza antes que comerse el mapa. */
export const header = { ...hud, maxHeight: '45dvh', overflowY: 'auto' } as const satisfies CSSProperties;

/** La ayuda de la barra: una línea propia, entera, que no estrecha a los botones. */
export const help = { flex: '1 1 100%', color: 'var(--muted)' } as const satisfies CSSProperties;

/** El hueco del mapa: lo que sobra, nunca menos de un mínimo, y sin que nada se salga de él. */
export const stage = {
  flex: '1 0 0',
  minHeight: '240px',
  position: 'relative',
  overflow: 'hidden',
} as const satisfies CSSProperties;

/** El lienzo no empuja a su hueco: PixiJS le fija el tamaño en píxeles. */
export const canvas = {
  position: 'absolute',
  inset: 0,
  width: '100%',
  height: '100%',
  display: 'block',
  cursor: 'crosshair',
} as const satisfies CSSProperties;

/** El último error, al pie del mapa y por encima de él, sin moverlo ni quitarle clics. */
export const errorLine = {
  position: 'absolute',
  left: '50%',
  transform: 'translateX(-50%)',
  bottom: '0.75rem',
  zIndex: 6,
  margin: 0,
  width: 'max-content',
  maxWidth: 'calc(100% - 1.5rem)',
  padding: '0.5rem 0.75rem',
  background: 'var(--panel)',
  border: '1px solid var(--danger)',
  borderRadius: '8px',
  color: 'var(--danger)',
  fontSize: '0.82rem',
  pointerEvents: 'none',
} as const satisfies CSSProperties;
