/**
 * Los trazos del estilo B, naturalista (SPEC-WORLD-LOOK Q1): paleta apagada, luz desde la
 * izquierda, sombra hacia la derecha y contorno fino. Todo sobre un contexto 2D, sin Pixi:
 * los tests pasan uno falso.
 */
export type Ctx = Pick<
  CanvasRenderingContext2D,
  | 'beginPath' | 'moveTo' | 'lineTo' | 'closePath' | 'ellipse' | 'fill' | 'stroke' | 'fillRect'
  | 'save' | 'restore' | 'translate' | 'scale' | 'fillStyle' | 'strokeStyle' | 'lineWidth' | 'lineJoin'
>;

export type Pt = readonly [number, number];
/** Un generador de 0 a 1 con semilla: el mismo dibujo sale igual en cada arranque (RN-LOOK-002). */
export type Rnd = () => number;

export const PALETTE = {
  grass: ['#70884a', '#6b8246', '#748b4d', '#678044'],
  forest: ['#475c31', '#43572e', '#4b6134', '#40532c'],
  hill: ['#857c61', '#7d745a', '#8a8166', '#796f56'],
  mountain: ['#6d6a64', '#65625d', '#74716a', '#5f5c57'],
  water: ['#38667f', '#356179', '#3b6a83', '#325c73'],
  road: ['#a08e69', '#98865f', '#a79570', '#918058'],
  line: 'rgba(28,22,14,0.62)',
  shadow: 'rgba(15,20,8,0.34)',
  leafD: '#2d4a28', leafM: '#436436', leafL: '#648350', leafE: '#1f361d', pineD: '#26402a', pineM: '#34553a', pineL: '#4d7049',
  trunk: '#4d3826', wood: '#7a5a3a', woodL: '#9a7850',
  rockD: '#625c52', rockM: '#7a7366', rockL: '#989081',
  wallL: '#d8c8a6', wallD: '#9d8862', roofL: '#a85a38', roofD: '#7c3d26', roofLine: '#6b3421',
  stoneL: '#bdb39c', stoneM: '#a09682', stoneD: '#7d7566', dark: '#3b2a1c', cloth: '#e4d8bc',
  own: '#2f6fc0', ownD: '#1f4f8f', other: '#b03a34', otherD: '#7d2723',
} as const;

/** El contorno de unidades y edificios (Q1). */
const LINE_WIDTH = 0.9;

export function rndOf(seed: number): Rnd {
  let s = seed | 0;
  return () => {
    s = (Math.imul(s ^ (s >>> 15), 2246822519) + 0x6d2b79f5) | 0;
    return (s >>> 0) / 4294967296;
  };
}

function path(g: Ctx, pts: readonly Pt[]): void {
  g.beginPath();
  pts.forEach(([x, y], i) => (i === 0 ? g.moveTo(x, y) : g.lineTo(x, y)));
  g.closePath();
}

export function poly(g: Ctx, pts: readonly Pt[], fill: string, outline = true): void {
  path(g, pts);
  g.fillStyle = fill;
  g.fill();
  if (!outline) return;
  g.lineJoin = 'round';
  g.strokeStyle = PALETTE.line;
  g.lineWidth = LINE_WIDTH;
  g.stroke();
}

export function oval(g: Ctx, x: number, y: number, rx: number, ry: number, fill: string, outline = false): void {
  g.beginPath();
  g.ellipse(x, y, rx, ry, 0, 0, Math.PI * 2);
  g.fillStyle = fill;
  g.fill();
  if (!outline) return;
  g.strokeStyle = PALETTE.line;
  g.lineWidth = LINE_WIDTH;
  g.stroke();
}

export function line(g: Ctx, a: Pt, b: Pt, color: string, width: number): void {
  g.beginPath();
  g.moveTo(a[0], a[1]);
  g.lineTo(b[0], b[1]);
  g.strokeStyle = color;
  g.lineWidth = width;
  g.stroke();
}

export const rect = (g: Ctx, x: number, y: number, w: number, h: number, fill: string, outline = true): void =>
  poly(g, [[x, y], [x + w, y], [x + w, y + h], [x, y + h]], fill, outline);

/** La sombra de algo apoyado en (0,0), hacia la derecha. */
export const shadow = (g: Ctx, rx: number, ry: number): void => oval(g, rx * 0.45, 0, rx * 1.25, ry, PALETTE.shadow);

/** Un punto del suelo (a, b) a la altura h, en isométrico, desde el centro de la base. */
export const iso = (a: number, b: number, h = 0): Pt => [a - b, (a + b) / 2 - h];
