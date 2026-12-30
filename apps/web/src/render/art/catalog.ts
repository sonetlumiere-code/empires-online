/**
 * El catálogo de dibujos (SPEC-WORLD-LOOK §4.1): un dibujo por nombre, cada uno una función
 * pura sobre un contexto 2D con el origen en su ancla (el punto que se apoya en el suelo).
 * La escena los pide por nombre y no sabe cómo se hicieron: sustituir uno es cambiar su
 * entrada. Ningún dibujo copia los de otro juego (§4.2).
 */
import { PALETTE as C, iso, line, oval, poly, rect, rndOf, shadow, type Ctx, type Pt, type Rnd } from './draw';
import { fxArts, unitArts } from './units';

/** Cuántas variantes tiene cada terreno y cada adorno. */
export const VARIANTS = 4;

export interface Art {
  /** El tamaño, en píxeles de escena. */
  readonly w: number;
  readonly h: number;
  /** Dónde está el ancla dentro del dibujo. */
  readonly ax: number;
  readonly ay: number;
  readonly draw: (g: Ctx, rnd: Rnd) => void;
}

export const TERRAINS = ['grass', 'forest', 'hill', 'mountain', 'water', 'road'] as const;
export type TerrainArt = (typeof TERRAINS)[number];
export const DECOR = ['tree', 'stump', 'rock', 'rubble', 'peak'] as const;
export type DecorArt = (typeof DECOR)[number];
export const BUILDINGS = ['house', 'workshop', 'market', 'castle', 'wallBack', 'wallFront', 'city'] as const;
export type BuildingArt = (typeof BUILDINGS)[number];
/** Los tramos de una obra, según lo que le falta de su plazo. */
export const SITE_STAGES = ['site', 'site2', 'site3'] as const;
export type SiteStage = (typeof SITE_STAGES)[number];
/** En obras, por tramos; `ok`, entero; `worn` y `ruin`, con daño. */
export const STATES = [...SITE_STAGES, 'ok', 'worn', 'ruin'] as const;
export type BuildingState = (typeof STATES)[number];
export const OWNERS = ['own', 'other'] as const;
export type OwnerArt = (typeof OWNERS)[number];

// ── El terreno: un rectángulo lleno; la malla sólo enseña su rombo ──

function ground(kind: TerrainArt, v: number): Art {
  return {
    w: 64, h: 32, ax: 32, ay: 16,
    draw(g, rnd) {
      // Un solo tono por terreno (SPEC-GROUND Q8): las variantes cambian el grano, no el color.
      const base = C[kind][0];
      // Cubre también el margen: el filtrado no mezcla con el vecino del atlas.
      rect(g, -34, -18, 68, 36, base, false);
      const strokes = kind === 'water' ? 26 : 90;
      for (let i = 0; i < strokes; i++) {
        const light = rnd() < 0.5;
        g.fillStyle = light ? 'rgba(255,245,200,0.07)' : 'rgba(0,10,0,0.09)';
        g.fillRect(-34 + rnd() * 66, -18 + rnd() * 36, 1 + rnd() * (kind === 'water' ? 9 : 4), 1);
      }
      if (kind === 'grass') {
        for (let i = 0; i < 7; i++) {
          const x = -26 + rnd() * 52;
          const y = -11 + rnd() * 24;
          line(g, [x, y], [x + rnd() * 2 - 1, y - 2.5 - rnd() * 2], rnd() < 0.5 ? '#879a58' : '#566d3a', 0.8);
        }
      }
      if (kind === 'hill' || kind === 'road' || kind === 'mountain') {
        for (let i = 0; i < 6; i++) oval(g, -24 + rnd() * 48, -10 + rnd() * 20, 1 + rnd() * 1.4, 0.8, 'rgba(40,34,24,0.25)');
      }
    },
  };
}

// ── Los adornos: árboles, tocones, rocas, cascotes y picos ──

function tree(v: number): Art {
  return {
    w: 56, h: 70, ax: 24, ay: 61,
    draw(g, rnd) {
      shadow(g, 14, 5);
      rect(g, -1.8, -12, 3.6, 12, C.trunk, false);
      if (v >= 2) {
        // El pino: tres faldas, cada una con su lado a la luz.
        const z = v === 2 ? 0.92 : 0.76;
        for (let i = 0; i < 4; i++) {
          const w = (14 - i * 3) * z;
          const y = -(7 + i * 10) * z;
          const peak = y - 17 * z;
          poly(g, [[-w, y], [0, y + 3 * z], [w, y], [0, peak]], C.pineD, false);
          poly(g, [[-w, y], [0, y + 3 * z], [0, peak]], C.pineM, false);
          poly(g, [[-w * 0.85, y - 1], [-w * 0.2, y + 1], [-w * 0.1, peak + 5 * z]], C.pineL, false);
        }
        return;
      }
      // La copa: un borde oscuro, la masa y la luz de arriba a la izquierda, con poco grano.
      const z = v === 0 ? 1 : 0.86;
      const lobes = [[0, -22, 13], [-10, -24, 10], [10, -25, 10], [-6, -35, 11], [7, -36, 10], [0, -43, 9]] as const;
      for (const [x, y, q] of lobes) oval(g, x * z, y * z, (q + 1) * z, (q * 0.92 + 1) * z, C.leafE);
      for (const [x, y, q] of lobes) oval(g, x * z, y * z, q * z, q * 0.9 * z, C.leafD);
      for (const [x, y, q] of lobes) oval(g, (x - q * 0.22) * z, (y - q * 0.2) * z, q * 0.72 * z, q * 0.6 * z, C.leafM);
      for (const [x, y, q] of lobes.slice(1, 6)) if (x < 5) oval(g, (x - q * 0.35) * z, (y - q * 0.35) * z, q * 0.4 * z, q * 0.3 * z, C.leafL);
      for (let i = 0; i < 12; i++) oval(g, (-12 + rnd() * 24) * z, (-46 + rnd() * 32) * z, 1.3, 0.9, rnd() < 0.5 ? 'rgba(120,150,90,0.35)' : 'rgba(20,36,16,0.35)');
    },
  };
}

const stump = (v: number): Art => ({
  w: 24, h: 18, ax: 11, ay: 13,
  draw(g) {
    shadow(g, 5, 2);
    rect(g, -3, -4 - v * 0.5, 6, 4 + v * 0.5, C.trunk, false);
    oval(g, 0, -4 - v * 0.5, 3, 1.5, C.woodL);
  },
});

function rock(v: number): Art {
  const z = [1, 0.8, 0.9, 0.7][v] ?? 1;
  const flip = v % 2 ? -1 : 1;
  const p = (x: number, y: number): Pt => [x * z * flip, y * z];
  return {
    w: 50, h: 34, ax: 20, ay: 26,
    draw(g) {
      shadow(g, 13 * z, 4 * z);
      poly(g, [p(-15, 0), p(-9, -14), p(1, -19), p(10, -12), p(15, 0), p(2, 4)], C.rockD, false);
      // La luz viene siempre de la izquierda, también en la roca en espejo.
      poly(g, [[-15 * z, 0], [-9 * z, -14 * z], [0, -18 * z], [-1 * z, -7 * z], [-5 * z, 2]], C.rockL, false);
      poly(g, [[0, -18 * z], [9 * z, -12 * z], [4 * z, -8 * z], [-1 * z, -7 * z]], C.rockM, false);
    },
  };
}

const rubble = (v: number): Art => ({
  w: 36, h: 16, ax: 17, ay: 11,
  draw(g, rnd) {
    for (let i = 0; i < 5 + v; i++) {
      const x = -13 + rnd() * 26;
      const y = -4 + rnd() * 6;
      oval(g, x + 1, y + 1, 3, 1.4, C.shadow);
      oval(g, x, y, 2.4, 1.7, i % 2 ? C.rockL : C.rockM);
    }
  },
});

function peak(v: number): Art {
  const z = [1, 0.85, 0.95, 0.78][v] ?? 1;
  return {
    w: 76, h: 62, ax: 34, ay: 50,
    draw(g) {
      shadow(g, 22 * z, 7 * z);
      poly(g, [[-28 * z, 4], [-12 * z, -26 * z], [-2 * z, -42 * z], [12 * z, -22 * z], [28 * z, 4], [0, 10]], '#55524c', false);
      poly(g, [[-28 * z, 4], [-12 * z, -26 * z], [-2 * z, -42 * z], [-4 * z, -14 * z], [-8 * z, 8]], '#8a867d', false);
      poly(g, [[-7 * z, -34 * z], [-2 * z, -42 * z], [4 * z, -34 * z], [0, -30 * z], [-3 * z, -31 * z]], '#d9d8d2', false);
    },
  };
}

// ── Los edificios ──

/** El color de equipo y una forma propia: cola de golondrina el propio, triángulo el ajeno (RN-LOOK-004). */
function flag(g: Ctx, x: number, y: number, owner: OwnerArt, z = 1): void {
  rect(g, x - 0.6, y - 22 * z, 1.2, 22 * z, C.trunk, false);
  const t = y - 22 * z;
  if (owner === 'own') poly(g, [[x, t], [x + 12 * z, t], [x + 8.5 * z, t + 3.5 * z], [x + 12 * z, t + 7 * z], [x, t + 7 * z]], C.own);
  else poly(g, [[x, t], [x + 12 * z, t + 3.5 * z], [x, t + 7 * z]], C.other);
}

/** Un bloque con su cara izquierda (a la luz) y su cara derecha (a la sombra). */
function block(g: Ctx, a: number, b: number, h0: number, h1: number, light: string, dark: string): void {
  poly(g, [iso(-a, b, h0), iso(a, b, h0), iso(a, b, h1), iso(-a, b, h1)], light);
  poly(g, [iso(a, b, h0), iso(a, -b, h0), iso(a, -b, h1), iso(a, b, h1)], dark);
}

const top = (g: Ctx, a: number, b: number, h: number, fill: string): void =>
  poly(g, [iso(-a, -b, h), iso(a, -b, h), iso(a, b, h), iso(-a, b, h)], fill);

const isSite = (s: BuildingState): s is SiteStage => (SITE_STAGES as readonly string[]).includes(s);

const doorL = (g: Ctx, x: number, b: number, w: number, h: number, fill: string = C.dark): void =>
  poly(g, [iso(x - w, b), iso(x + w, b), iso(x + w, b, h), iso(x - w, b, h)], fill, false);

/** Los puntales y el andamio de una obra, sobre su planta. */
function scaffold(g: Ctx, a: number, b: number, h: number, state: BuildingState): void {
  top(g, a, b, 0, '#8f7d5c');
  // Las paredes suben por tramos: cimientos, media altura y casi terminada.
  block(g, a * 0.9, b * 0.9, 0, h * (state === 'site' ? 0.15 : state === 'site2' ? 0.45 : 0.78), C.wallL, C.wallD);
  for (const [x, y] of [[-a, b], [0, b], [a, b], [a, 0], [a, -b]] as const) line(g, iso(x, y), iso(x, y, h), C.wood, 1.3);
  for (const t of [0.5, 0.95]) {
    line(g, iso(-a, b, h * t), iso(a, b, h * t), C.woodL, 1.1);
    line(g, iso(a, b, h * t), iso(a, -b, h * t), C.wood, 1.1);
  }
}

/** Las grietas y los huecos negros del daño, en las dos caras. */
function damage(g: Ctx, a: number, b: number, h: number, state: BuildingState): void {
  if (state !== 'worn' && state !== 'ruin') return;
  const n = state === 'worn' ? 2 : 4;
  for (let i = 0; i < n; i++) {
    const x = -a + ((i + 0.6) / n) * 2 * a;
    const p = iso(x, b, h * 0.95);
    line(g, p, [p[0] + 2, p[1] + h * 0.3], C.dark, 1.1);
    line(g, [p[0] + 2, p[1] + h * 0.3], [p[0] - 1, p[1] + h * 0.6], C.dark, 1.1);
  }
  if (state === 'ruin') {
    poly(g, [iso(a * 0.1, b, h), iso(a * 0.7, b, h), iso(a * 0.5, b, h * 0.55), iso(a * 0.25, b, h * 0.7)], '#1d1610', false);
    for (const [dx, dy] of [[-a * 0.6, 3], [a * 0.5, 5], [a * 0.9, 1]] as const) oval(g, dx, b / 2 + dy, 2.4, 1.6, C.stoneD);
  }
}

/** Un tejado a dos aguas con la cumbrera de izquierda a derecha, y sus hileras de teja. */
function gable(g: Ctx, a: number, b: number, h: number, rise: number): void {
  poly(g, [iso(a, b, h), iso(a, -b, h), iso(a, 0, h + rise)], C.wallD);
  poly(g, [iso(-a - 2, b + 2, h - 1), iso(a + 2, b + 2, h - 1), iso(a + 2, 0, h + rise + 1), iso(-a - 2, 0, h + rise + 1)], C.roofL);
  for (let x = -a; x <= a; x += 3) line(g, iso(x, b + 2, h - 1), iso(x, 0, h + rise + 1), C.roofLine, 0.5);
}

/** Un tejado a cuatro aguas; con `hole`, abierto en el centro (el impluvio de la domus). */
function hip(g: Ctx, a: number, h: number, rise: number, hole: number): void {
  const q = (x: number, y: number) => iso(x, y, h);
  const t = (x: number, y: number) => iso(x * hole, y * hole, h + rise);
  poly(g, [q(-a, -a), q(a, -a), t(a, -a), t(-a, -a)], C.roofD);
  poly(g, [q(-a, -a), t(-a, -a), t(-a, a), q(-a, a)], C.roofL);
  poly(g, [q(a, -a), q(a, a), t(a, a), t(a, -a)], C.roofD);
  poly(g, [q(-a, a), t(-a, a), t(a, a), q(a, a)], C.roofL);
  for (let i = -a * 0.8; i <= a * 0.81; i += a / 6) {
    line(g, q(i, a), t(i, a), C.roofLine, 0.5);
    line(g, q(a, i), t(a, i), '#5c2c1b', 0.5);
  }
}

function house(owner: OwnerArt, state: BuildingState): Art {
  return {
    w: 72, h: 62, ax: 32, ay: 46,
    draw(g) {
      shadow(g, 20, 8);
      if (isSite(state)) return scaffold(g, 12, 12, 18, state);
      block(g, 12, 12, 0, 13, C.wallL, C.wallD);
      gable(g, 12, 12, 13, 10);
      doorL(g, -2, 12, 2.6, 9);
      poly(g, [iso(12, -3, 5), iso(12, 3, 5), iso(12, 3, 10), iso(12, -3, 10)], C.dark, false);
      damage(g, 12, 12, 13, state);
      flag(g, 0, -20, owner, 0.6);
    },
  };
}

function workshop(owner: OwnerArt, state: BuildingState): Art {
  return {
    w: 78, h: 66, ax: 34, ay: 48,
    draw(g) {
      shadow(g, 22, 9);
      if (isSite(state)) return scaffold(g, 14, 12, 18, state);
      block(g, 14, 12, 0, 12, C.stoneL, C.stoneD);
      gable(g, 14, 12, 12, 8);
      // El portón abierto con la fragua dentro, y la chimenea.
      doorL(g, 1, 12, 6, 10);
      oval(g, iso(1, 12, 3)[0], iso(1, 12, 3)[1], 2.6, 1.6, '#d9772c');
      const c = iso(7, -6, 20);
      rect(g, c[0] - 2.5, c[1] - 9, 5, 11, C.stoneM);
      rect(g, c[0] - 3.2, c[1] - 10.5, 6.4, 2.2, C.stoneD);
      damage(g, 14, 12, 12, state);
      flag(g, -13, -14, owner, 0.6);
    },
  };
}

function market(owner: OwnerArt, state: BuildingState): Art {
  return {
    w: 76, h: 60, ax: 34, ay: 44,
    draw(g) {
      shadow(g, 20, 8);
      if (isSite(state)) return scaffold(g, 13, 12, 16, state);
      top(g, 14, 13, 0, '#8f7d5c');
      for (const [x, y] of [[-13, -11], [13, -11]] as const) line(g, iso(x, y), iso(x, y, 20), C.trunk, 1.6);
      block(g, 11, 8, 0, 6, C.woodL, C.wood);
      top(g, 11, 8, 6, '#a98858');
      for (const [x, y, f] of [[-7, 2, '#b5622d'], [-1, 3, '#8aa04a'], [5, 1, '#c9a04a'], [1, -4, '#8d3f3a']] as const) {
        const p = iso(x, y, 7.5);
        oval(g, p[0], p[1], 2.6, 1.8, f);
      }
      for (const [x, y] of [[-13, 12], [13, 12]] as const) line(g, iso(x, y), iso(x, y, 18), C.trunk, 1.6);
      // El toldo, a rayas del color del dueño.
      const stripe = owner === 'own' ? C.own : C.other;
      for (let i = 0; i < 6; i++) {
        const x0 = -15 + i * 5;
        poly(g, [iso(x0, 14, 17), iso(x0 + 5, 14, 17), iso(x0 + 5, -13, 23), iso(x0, -13, 23)], i % 2 ? C.cloth : stripe, false);
      }
      poly(g, [iso(-15, 14, 17), iso(15, 14, 17), iso(15, -13, 23), iso(-15, -13, 23)], 'rgba(0,0,0,0)');
      if (state === 'worn' || state === 'ruin') poly(g, [iso(-4, 8, 18), iso(3, 10, 18), iso(1, 0, 20)], '#1d1610', false);
      if (state === 'ruin') poly(g, [iso(6, -2, 20), iso(13, 2, 19), iso(9, -10, 22)], '#1d1610', false);
      flag(g, -13, -24, owner, 0.5);
    },
  };
}

function castle(owner: OwnerArt, state: BuildingState): Art {
  return {
    w: 104, h: 106, ax: 46, ay: 78,
    draw(g) {
      shadow(g, 30, 11);
      if (isSite(state)) return scaffold(g, 17, 17, 30, state);
      const tower = (x: number, y: number, h: number): void => {
        g.save();
        const p = iso(x, y);
        g.translate(p[0], p[1]);
        block(g, 5.5, 5.5, 0, h, C.stoneL, C.stoneD);
        block(g, 6.8, 6.8, h, h + 4, C.stoneL, C.stoneD);
        top(g, 6.8, 6.8, h + 4, C.stoneM);
        for (const t of [-5, 0, 5]) {
          poly(g, [iso(t - 1.3, 6.8, h + 4), iso(t + 1.3, 6.8, h + 4), iso(t + 1.3, 6.8, h + 7), iso(t - 1.3, 6.8, h + 7)], C.stoneL);
          poly(g, [iso(6.8, t - 1.3, h + 4), iso(6.8, t + 1.3, h + 4), iso(6.8, t + 1.3, h + 7), iso(6.8, t - 1.3, h + 7)], C.stoneD);
        }
        poly(g, [iso(-1, 5.5, h * 0.55), iso(1, 5.5, h * 0.55), iso(1, 5.5, h * 0.8), iso(-1, 5.5, h * 0.8)], C.dark, false);
        g.restore();
      };
      tower(-15, -15, 30);
      tower(15, -15, 28);
      tower(-15, 15, 28);
      block(g, 15, 15, 0, 20, C.stoneL, C.stoneD);
      top(g, 15, 15, 20, C.stoneM);
      for (let t = -12; t <= 12; t += 6) {
        poly(g, [iso(t - 1.6, 15, 20), iso(t + 1.6, 15, 20), iso(t + 1.6, 15, 24), iso(t - 1.6, 15, 24)], C.stoneL);
        poly(g, [iso(15, t - 1.6, 20), iso(15, t + 1.6, 20), iso(15, t + 1.6, 24), iso(15, t - 1.6, 24)], C.stoneD);
      }
      for (const [x, h] of [[-9, 6], [3, 11], [-3, 15], [9, 5]] as const) line(g, iso(x - 2, 15, h), iso(x + 2, 15, h), C.stoneM, 0.8);
      doorL(g, 0, 15, 3.6, 11);
      tower(15, 15, 26);
      damage(g, 15, 15, 20, state);
      flag(g, 0, -20, owner, 1.1);
    },
  };
}

/** Medio anillo de muralla de 3 × 3 tiles, que la escena amplía al bloque: el de detrás o el de delante de la ciudad. */
function wall(part: 'back' | 'front', owner: OwnerArt, state: BuildingState): Art {
  return {
    w: 216, h: 148, ax: 108, ay: 82,
    draw(g) {
      const R = 48; // la mitad de los tres tiles, en unidades del suelo
      const H = 11;
      const T = 3;
      const seg = (a: Pt, b: Pt, lit: boolean): void => {
        const at = (t: number, h: number): Pt => iso(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t, h);
        if (isSite(state)) {
          const up = state === 'site' ? 0.2 : state === 'site2' ? 0.5 : 0.85;
          poly(g, [at(0, 0), at(1, 0), at(1, H * up), at(0, H * up)], lit ? C.stoneL : C.stoneD);
          for (let t = 0; t <= 1.001; t += 0.125) line(g, at(t, 0), at(t, H), C.wood, 1.2);
          line(g, at(0, H * 0.4), at(1, H * 0.4), C.woodL, 1.2);
          line(g, at(0, H * 0.9), at(1, H * 0.9), C.woodL, 1.2);
          return;
        }
        poly(g, [at(0, 0), at(1, 0), at(1, H), at(0, H)], lit ? C.stoneL : C.stoneD);
        const up = (t: number): Pt => [at(t, H)[0], at(t, H)[1] - T];
        poly(g, [at(0, H), at(1, H), up(1), up(0)], C.stoneM);
        for (let row = 1; row < 3; row++) line(g, at(0, (H * row) / 3), at(1, (H * row) / 3), C.stoneM, 0.6);
        for (let i = 0; i < 12; i++) {
          const t = (i + 0.5) / 12;
          line(g, at(t, (H * (i % 3)) / 3), at(t, (H * ((i % 3) + 1)) / 3), C.stoneM, 0.6);
          if (i % 2) continue;
          const u = (i + 1) / 12;
          poly(g, [at(i / 12, H), at(u, H), [at(u, H)[0], at(u, H)[1] - 4], [at(i / 12, H)[0], at(i / 12, H)[1] - 4]], lit ? C.stoneL : C.stoneD);
        }
        const cracks = state === 'worn' ? 2 : state === 'ruin' ? 5 : 0;
        for (let i = 0; i < cracks; i++) {
          const t = (i + 0.7) / cracks;
          line(g, at(t, H), at(t + 0.01, H * 0.55), C.dark, 1.2);
          line(g, at(t + 0.01, H * 0.55), at(t - 0.01, 0), C.dark, 1.2);
        }
        if (state === 'ruin') poly(g, [at(0.4, H + 4), at(0.6, H + 4), at(0.56, H * 0.45), at(0.46, H * 0.4)], '#1d1610', false);
      };
      const post = (x: number, y: number, withFlag: boolean): void => {
        const p = iso(x, y);
        g.save();
        g.translate(p[0], p[1]);
        if (isSite(state)) scaffold(g, 4, 4, 14, state);
        else {
          block(g, 4.5, 4.5, 0, 17, C.stoneL, C.stoneD);
          top(g, 4.5, 4.5, 17, C.stoneM);
          if (withFlag) flag(g, 0, -17, owner, 0.6);
        }
        g.restore();
      };
      if (part === 'back') {
        seg([-R, R], [-R, -R], false);
        seg([-R, -R], [R, -R], false);
        post(-R, -R, true);
      } else {
        seg([-R, R], [R, R], true);
        seg([R, R], [R, -R], false);
        post(-R, R, false);
        post(R, -R, false);
        post(R, R, true);
        if (!isSite(state)) doorL(g, 0, R, 5, 9);
      }
    },
  };
}

/** El centro urbano: una domus con su pórtico, el impluvio y la enseña del dueño. */
function city(owner: OwnerArt, state: BuildingState): Art {
  return {
    w: 100, h: 98, ax: 44, ay: 66,
    draw(g) {
      shadow(g, 27, 11);
      if (isSite(state)) return scaffold(g, 16, 16, 22, state);
      top(g, 21, 21, 0, C.stoneM);
      block(g, 16.5, 16.5, 0, 14, C.wallL, C.wallD);
      const pool = (x: number, y: number): Pt => iso(x * 7, y * 7, 15);
      poly(g, [pool(-1, -1), pool(1, -1), pool(1, 1), pool(-1, 1)], '#5f8ea0', false);
      hip(g, 20, 13.5, 7.5, 0.38);
      for (const x of [-14, -7, 7, 14]) poly(g, [iso(x - 1.1, 19), iso(x + 1.1, 19), iso(x + 1.1, 19, 12), iso(x - 1.1, 19, 12)], C.stoneL);
      doorL(g, 0, 17, 2.8, 9.5);
      for (const y of [-8, 8]) poly(g, [iso(17, y - 2, 5), iso(17, y + 2, 5), iso(17, y + 2, 9.5), iso(17, y - 2, 9.5)], C.dark, false);
      damage(g, 16.5, 16.5, 14, state);
      flag(g, 0, -21, owner, 1.2);
    },
  };
}

const BUILD: Readonly<Record<BuildingArt, (o: OwnerArt, s: BuildingState) => Art>> = {
  house, workshop, market, castle, city,
  wallBack: (o, s) => wall('back', o, s),
  wallFront: (o, s) => wall('front', o, s),
};
const MAKE_DECOR: Readonly<Record<DecorArt, (v: number) => Art>> = { tree, stump, rock, rubble, peak };

export const terrainName = (kind: TerrainArt, v: number): string => `terrain.${kind}.${v}`;
export const decorName = (kind: DecorArt, v: number): string => `decor.${kind}.${v}`;
export const buildingName = (kind: BuildingArt, owner: OwnerArt, state: BuildingState): string => `building.${kind}.${owner}.${state}`;

function build(): ReadonlyMap<string, Art> {
  const out = new Map<string, Art>();
  for (let v = 0; v < VARIANTS; v++) {
    for (const t of TERRAINS) out.set(terrainName(t, v), ground(t, v));
    for (const d of DECOR) out.set(decorName(d, v), MAKE_DECOR[d](v));
  }
  for (const b of BUILDINGS) for (const o of OWNERS) for (const s of STATES) out.set(buildingName(b, o, s), BUILD[b](o, s));
  for (const [name, art] of [...unitArts(), ...fxArts()]) out.set(name, art);
  return out;
}

export const CATALOG: ReadonlyMap<string, Art> = build();

/** La semilla de un dibujo sale de su nombre: cada arranque lo pinta igual (RN-LOOK-002). */
export function seedOf(name: string): number {
  let h = 2166136261;
  for (let i = 0; i < name.length; i++) h = Math.imul(h ^ name.charCodeAt(i), 16777619);
  return h;
}

/** Pinta un dibujo con su ancla en el origen del contexto. */
export function paint(g: Ctx, name: string): boolean {
  const art = CATALOG.get(name);
  if (!art) return false;
  art.draw(g, rndOf(seedOf(name)));
  return true;
}
