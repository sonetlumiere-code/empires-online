/**
 * Las unidades (SPEC-WORLD-LOOK §4.4): ocho tipos, dos dueños, de frente y de espaldas
 * (las otras dos direcciones, en espejo) y sus fotogramas. Diseño propio (§4.2).
 */
import { PALETTE as C, line, oval, poly, rect, type Ctx, type Pt } from './draw';
import type { Art, OwnerArt } from './catalog';

export const UNIT_TYPES = ['VILLAGER', 'WARRIOR', 'CARAVAN', 'LEGIONARY', 'CATAPHRACT', 'HORSE_ARCHER', 'BERSERKER', 'RAM'] as const;
export type UnitArt = (typeof UNIT_TYPES)[number];
export const DIRS = ['front', 'back'] as const;
export type Dir = (typeof DIRS)[number];
export const ANIMS = ['idle', 'walk', 'work', 'attack'] as const;
export type Anim = (typeof ANIMS)[number];

const FIGHTER = { idle: 1, walk: 4, work: 0, attack: 3 } as const;
const FRAMES: Readonly<Record<UnitArt, Readonly<Record<Anim, number>>>> = {
  VILLAGER: { idle: 1, walk: 4, work: 4, attack: 0 },
  CARAVAN: { idle: 1, walk: 4, work: 0, attack: 0 },
  WARRIOR: FIGHTER, LEGIONARY: FIGHTER, CATAPHRACT: FIGHTER, HORSE_ARCHER: FIGHTER, BERSERKER: FIGHTER, RAM: FIGHTER,
};
const NONE = { idle: 0, walk: 0, work: 0, attack: 0 } as const;

/** Cuántos fotogramas tiene cada animación de un tipo; ninguno si no tiene dibujo (RN-LOOK-001). */
export const animsOf = (type: string): Readonly<Record<Anim, number>> => FRAMES[type as UnitArt] ?? NONE;

export const unitName = (type: string, owner: OwnerArt, dir: Dir, anim: Anim, frame: number): string =>
  `unit.${type}.${owner}.${dir}.${anim}.${frame}`;

const team = (o: OwnerArt): string => (o === 'own' ? C.own : C.other);
const teamD = (o: OwnerArt): string => (o === 'own' ? C.ownD : C.otherD);

/** La peana: redonda la propia, en rombo la ajena. El dueño se sabe sin el color (RN-LOOK-004). */
function base(g: Ctx, owner: OwnerArt, rx: number, ry: number): void {
  oval(g, rx * 0.4, 0, rx * 1.1, ry, C.shadow);
  const tint = owner === 'own' ? 'rgba(47,111,192,0.45)' : 'rgba(176,58,52,0.5)';
  if (owner === 'own') oval(g, 0, 0, rx, ry, tint);
  else poly(g, [[-rx * 1.1, 0], [0, -ry * 1.15], [rx * 1.1, 0], [0, ry * 1.15]], tint, false);
}

/** Un punto girado `a` radianes alrededor de `o`. */
const turn = (o: Pt, x: number, y: number, a: number): Pt => [
  o[0] + x * Math.cos(a) - y * Math.sin(a),
  o[1] + x * Math.sin(a) + y * Math.cos(a),
];

interface Pose {
  /** El paso, de -1 a 1. */
  readonly step: number;
  /** El golpe o el trabajo: de 0 (atrás) a 1 (dado); `null`, en reposo. */
  readonly swing: number | null;
  readonly back: boolean;
}

function poseOf(anim: Anim, frame: number, dir: Dir): Pose {
  const back = dir === 'back';
  if (anim === 'walk') return { step: [0, 1, 0, -1][frame] ?? 0, swing: null, back };
  if (anim === 'work') return { step: 0, swing: [0, 0.45, 1, 0.6][frame] ?? 0, back };
  if (anim === 'attack') return { step: 0, swing: [0, 1, 0.5][frame] ?? 0, back };
  return { step: 0, swing: null, back };
}

interface Outfit {
  readonly tunic: string;
  readonly legs: string;
  readonly band: string;
}

const SKIN = '#c8946c';
const HAIR = '#4a3424';

/** Un cuerpo de pie, mirando a la derecha de la pantalla, con los pies en (0,0). Devuelve el hombro y la cabeza. */
function body(g: Ctx, p: Pose, o: Outfit, y0 = 0): { hand: Pt; head: Pt } {
  const bob = Math.abs(p.step) * 1.2;
  const y = y0 - bob;
  const s = p.step * 3;
  rect(g, -3.6 + s * 0.6, y0 - 8, 3.2, 8, o.legs);
  rect(g, 0.6 - s * 0.6, y0 - 8, 3.2, 8, o.legs);
  poly(g, [[-5.6, y - 7], [5.6, y - 7], [4.6, y - 20], [-4.4, y - 20]], o.tunic);
  poly(g, [[-5.3, y - 10], [5.3, y - 10], [5, y - 12.8], [-5, y - 12.8]], o.band, false);
  oval(g, 0.4, y - 24.5, 4.1, 4.4, SKIN, true);
  if (p.back) oval(g, 0.2, y - 24.9, 3.9, 4, HAIR);
  else {
    oval(g, 0, y - 26.3, 4, 2.6, HAIR);
    oval(g, 2.4, y - 24.2, 0.6, 0.7, '#2a1c12');
  }
  return { hand: [4.6, y - 16], head: [0.4, y - 25] };
}

function arm(g: Ctx, from: Pt, to: Pt, sleeve: string): void {
  line(g, from, to, C.line, 3.6);
  line(g, from, to, sleeve, 2.4);
  oval(g, to[0], to[1], 1.5, 1.5, SKIN);
}

const angleOf = (p: Pose, rest: number, from: number, to: number): number => (p.swing === null ? rest : from + (to - from) * p.swing);

function spear(g: Ctx, at: Pt, p: Pose, length: number): void {
  const a = angleOf(p, 0.04, 0.5, 1.45);
  const reach = p.swing === null ? 0 : p.swing * 5;
  const tip = turn(at, reach, -length, a);
  const butt = turn(at, reach, 15, a);
  line(g, butt, tip, C.line, 2.4);
  line(g, butt, tip, C.wood, 1.4);
  poly(g, [turn(at, reach - 1.8, -length, a), turn(at, reach, -length - 6, a), turn(at, reach + 1.8, -length, a)], '#c9cdd0');
}

function axe(g: Ctx, at: Pt, p: Pose, z: number, rest: number): void {
  const a = angleOf(p, rest, -1.1, 1.3);
  const q = (x: number, y: number): Pt => turn(at, x * z, y * z, a);
  line(g, q(0, 5), q(0, -13), C.line, 2.6);
  line(g, q(0, 5), q(0, -13), C.wood, 1.6);
  poly(g, [q(0.6, -13.5), q(6.5, -15), q(7.2, -8.5), q(0.6, -9.5)], '#b4b9bd');
}

const shieldRound = (g: Ctx, x: number, y: number, r: number, o: OwnerArt): void => {
  oval(g, x, y, r * 0.8, r, team(o), true);
  oval(g, x, y, r * 0.5, r * 0.65, teamD(o));
  oval(g, x, y, 1.3, 1.5, '#d8c06a');
};

type Draw = (g: Ctx, p: Pose, o: OwnerArt) => void;

const villager: Draw = (g, p, o) => {
  base(g, o, 8, 3.4);
  const b = body(g, p, { tunic: C.cloth, legs: '#6d5540', band: team(o) });
  // El sombrero de paja y la herramienta, que sólo saca al trabajar.
  poly(g, [[b.head[0] - 6.4, b.head[1] - 1], [b.head[0] + 6.4, b.head[1] - 1], [b.head[0] + 3, b.head[1] - 3.2], [b.head[0] + 1.8, b.head[1] - 6], [b.head[0] - 1.8, b.head[1] - 6], [b.head[0] - 3, b.head[1] - 3.2]], '#cdab5e');
  if (p.swing === null) return arm(g, [3.6, b.hand[1]], [5.4 - p.step * 2, b.hand[1] + 6.5], C.cloth);
  const hand: Pt = [6.4, b.hand[1] + 2.4 + p.swing * 2];
  axe(g, hand, p, 0.95, 0);
  arm(g, [3.2, b.hand[1]], hand, C.cloth);
};

const warrior: Draw = (g, p, o) => {
  base(g, o, 8.6, 3.6);
  const b = body(g, p, { tunic: '#8a6242', legs: '#4d3a2a', band: team(o) });
  poly(g, [[b.head[0] - 4.4, b.head[1]], [b.head[0] - 3.4, b.head[1] - 4.6], [b.head[0], b.head[1] - 6.6], [b.head[0] + 3.4, b.head[1] - 4.6], [b.head[0] + 4.4, b.head[1]]], '#8f979c');
  const hand: Pt = [6.8, b.hand[1] + 2];
  spear(g, hand, p, 21);
  arm(g, [3.4, b.hand[1]], hand, '#8a6242');
  shieldRound(g, p.back ? -5.4 : -4.2, b.hand[1] + 3, 6, o);
};

const legionary: Draw = (g, p, o) => {
  base(g, o, 9, 3.8);
  const b = body(g, p, { tunic: '#9aa1a6', legs: '#7d2f28', band: '#6b7176' });
  for (const y of [1.4, 4.2]) line(g, [-4.6, b.hand[1] + y], [4.8, b.hand[1] + y], '#767d83', 0.9);
  poly(g, [[b.head[0] - 4.6, b.head[1] + 1], [b.head[0] - 3.6, b.head[1] - 4.4], [b.head[0] + 3.6, b.head[1] - 4.4], [b.head[0] + 4.6, b.head[1] + 1]], '#b9a35c');
  poly(g, [[b.head[0] - 4, b.head[1] - 4.4], [b.head[0] - 2.4, b.head[1] - 9], [b.head[0] + 2.4, b.head[1] - 9], [b.head[0] + 4, b.head[1] - 4.4]], team(o));
  // La espada corta, de abajo arriba.
  const a = angleOf(p, 0.5, -0.4, 1.5);
  const hand: Pt = [7.4, b.hand[1] + 3];
  poly(g, [turn(hand, -1.1, -1, a), turn(hand, 1.1, -1, a), turn(hand, 0.9, -11, a), turn(hand, 0, -13, a), turn(hand, -0.9, -11, a)], '#d2d6d9');
  arm(g, [3.6, b.hand[1]], hand, '#7d2f28');
  // El escudo grande, del color del dueño.
  const x = p.back ? -9 : -8.4;
  poly(g, [[x, b.hand[1] - 2], [x + 8, b.hand[1] - 3.2], [x + 8, b.hand[1] + 12], [x, b.hand[1] + 13]], team(o));
  line(g, [x + 4, b.hand[1] - 2.4], [x + 4, b.hand[1] + 12.4], '#d8c06a', 1);
  oval(g, x + 4, b.hand[1] + 5, 1.6, 1.8, '#d8c06a', true);
};

const berserker: Draw = (g, p, o) => {
  base(g, o, 9, 3.8);
  const b = body(g, p, { tunic: '#6a5238', legs: '#463527', band: team(o) });
  // La piel sobre los hombros y la barba.
  poly(g, [[-6.4, b.hand[1] - 1], [-4.4, b.hand[1] - 5], [5, b.hand[1] - 5], [6.6, b.hand[1] - 1], [3.4, b.hand[1] + 1.4], [0.4, b.hand[1] - 0.4], [-3.4, b.hand[1] + 1.4]], '#8d7b62');
  if (!p.back) poly(g, [[b.head[0] - 2.2, b.head[1] + 1.4], [b.head[0] + 4, b.head[1] + 1], [b.head[0] + 1.6, b.head[1] + 6.4]], '#b8752f', false);
  oval(g, b.head[0] - 0.4, b.head[1] - 2, 4.2, 2.8, '#b8752f');
  const hand: Pt = [6.6, b.hand[1] + 3];
  axe(g, hand, p, 1.3, 0.35);
  arm(g, [4, b.hand[1]], hand, SKIN);
  arm(g, [-3.4, b.hand[1]], [hand[0] - 3, hand[1] + 2.4], SKIN);
};

/** Un caballo mirando a la derecha, con las patas en el paso que toca. */
function horse(g: Ctx, p: Pose, coat: string, dark: string, barding: string | null): void {
  const s = p.step;
  for (const [x, k] of [[-11, 1], [-7, -1], [7, -1], [11, 1]] as const) {
    poly(g, [[x - 1.5, -12], [x + 1.5, -12], [x + 1.3 + s * 2.6 * k, 0], [x - 1.1 + s * 2.6 * k, 0]], k > 0 ? dark : coat);
  }
  const up = p.back ? -2.5 : 0;
  poly(g, [[-14, -19], [-9, -21.5], [8, -21], [13, -18 + up], [12, -11.5], [4, -10], [-9, -10], [-14, -13]], coat);
  poly(g, [[-13.6, -18.6], [-17.4, -15], [-16.6, -7], [-14.4, -12.6]], dark, false);
  poly(g, [[7, -20], [13.4, -31 + up], [18, -31.6 + up], [22.4, -26.6 + up], [20.8, -23.8 + up], [16, -25 + up], [13.4, -15]], coat);
  poly(g, [[7.6, -21.4], [13, -32.4 + up], [14.8, -31.6 + up], [10.6, -20]], dark, false);
  if (!p.back) oval(g, 18, -28.4, 0.7, 0.8, '#1c130c');
  if (barding === null) return;
  poly(g, [[-14, -19], [-9, -21.5], [8, -21], [13, -18], [12, -8], [4, -6.4], [-9, -6.4], [-14, -9]], '#8d959b');
  for (const y of [-17, -13, -9.4]) line(g, [-13.4, y], [12.2, y + 0.6], '#6f777d', 0.9);
  poly(g, [[-13.8, -8.6], [12, -7.6], [12, -5.6], [-13.8, -6.4]], barding);
}

/** El jinete, sentado: medio cuerpo sobre la silla. */
function rider(g: Ctx, p: Pose, o: OwnerArt, tunic: string): { hand: Pt; head: Pt } {
  const y = -20 - Math.abs(p.step) * 1.2;
  poly(g, [[-1.6, y + 1], [4, y + 1], [5.4, y + 10], [1.2, y + 10.6]], tunic);
  poly(g, [[-5, y + 1], [4.6, y + 1], [3.8, y - 11], [-4, y - 11]], tunic);
  poly(g, [[-4.8, y - 1], [4.4, y - 1], [4.2, y - 3.8], [-4.6, y - 3.8]], team(o), false);
  oval(g, 0.2, y - 15, 3.8, 4.1, SKIN, true);
  if (p.back) oval(g, 0, y - 15.3, 3.6, 3.7, HAIR);
  else oval(g, 2, y - 14.6, 0.6, 0.7, '#2a1c12');
  return { hand: [4, y - 8], head: [0.2, y - 15] };
}

const cataphract: Draw = (g, p, o) => {
  base(g, o, 17, 6);
  horse(g, p, '#77695a', '#57493c', team(o));
  const r = rider(g, p, o, '#8d959b');
  poly(g, [[r.head[0] - 4.4, r.head[1] + 2.6], [r.head[0] - 4, r.head[1] - 3], [r.head[0], r.head[1] - 7.6], [r.head[0] + 4, r.head[1] - 3], [r.head[0] + 4.4, r.head[1] + 0.4]], '#a9b1b6');
  const a = angleOf(p, 0.95, 0.7, 1.5);
  const hand: Pt = [6.4 + (p.swing ?? 0) * 3, r.hand[1] + 4];
  line(g, turn(hand, 0, 14, a), turn(hand, 0, -25, a), C.line, 2.6);
  line(g, turn(hand, 0, 14, a), turn(hand, 0, -25, a), C.woodL, 1.6);
  poly(g, [turn(hand, -1.8, -25, a), turn(hand, 0, -31, a), turn(hand, 1.8, -25, a)], '#d2d6d9');
  arm(g, [2.4, r.hand[1]], hand, '#8d959b');
};

const horseArcher: Draw = (g, p, o) => {
  base(g, o, 17, 6);
  horse(g, p, '#8f6a43', '#5e4229', null);
  poly(g, [[-5, -21.6], [6, -21.6], [6.4, -13.4], [-5.4, -13.4]], team(o));
  const r = rider(g, p, o, '#b58a4c');
  poly(g, [[r.head[0] - 4.2, r.head[1] - 0.6], [r.head[0] - 3, r.head[1] - 4.6], [r.head[0] + 0.6, r.head[1] - 7.6], [r.head[0] + 3.8, r.head[1] - 0.6]], '#7d5a35');
  const pull = p.swing === null ? 0.2 : 1 - p.swing;
  const hand: Pt = [10, r.hand[1] + 0.6];
  const tips: readonly Pt[] = [[7.6, hand[1] - 9], [7.6, hand[1] + 9]];
  for (const [c, w] of [[C.line, 2.6], ['#8a5a32', 1.6]] as const) {
    line(g, tips[0]!, [hand[0] + 1.4, hand[1] - 4], c, w);
    line(g, [hand[0] + 1.4, hand[1] - 4], [hand[0] + 1.4, hand[1] + 4], c, w);
    line(g, [hand[0] + 1.4, hand[1] + 4], tips[1]!, c, w);
  }
  const nock: Pt = [7.4 - pull * 6, hand[1]];
  line(g, tips[0]!, nock, '#d8d0bc', 0.7);
  line(g, nock, tips[1]!, '#d8d0bc', 0.7);
  if (pull > 0.4) line(g, nock, [hand[0] + 6, hand[1]], '#d8c9a4', 1.1);
  arm(g, [2.4, r.hand[1]], hand, '#b58a4c');
  arm(g, [0, r.hand[1]], nock, '#b58a4c');
};

const ram: Draw = (g, p, o) => {
  base(g, o, 25, 8);
  const push = p.swing === null ? 0 : p.swing * 9 - 4;
  // El tronco con su punta de hierro, colgado bajo el tejadillo.
  poly(g, [[-16 + push, -13], [27 + push, -13], [27 + push, -8], [-16 + push, -8]], '#7a5230');
  poly(g, [[26 + push, -14], [34 + push, -10.5], [26 + push, -7]], '#8c9297');
  for (const x of [-18, 16]) rect(g, x, -20, 3, 18, C.wood);
  poly(g, [[-24, -18], [20, -18], [12, -32], [-16, -32]], p.back ? '#6d5238' : '#87664a');
  for (let i = -20; i <= 14; i += 6) line(g, [i, -18.6], [i * 0.72 - 2, -31.4], '#5c432c', 0.9);
  poly(g, [[-24, -18], [20, -18], [20, -14.6], [-24, -14.6]], team(o));
  for (const x of [-15, 12]) {
    oval(g, x, -3.4, 5.4, 5.4, '#5c432c', true);
    oval(g, x, -3.4, 1.4, 1.4, '#b49a70');
    const a = p.step * 0.8;
    line(g, turn([x, -3.4], -4.4, 0, a), turn([x, -3.4], 4.4, 0, a), '#8a6a48', 1);
    line(g, turn([x, -3.4], 0, -4.4, a), turn([x, -3.4], 0, 4.4, a), '#8a6a48', 1);
  }
};

const caravan: Draw = (g, p, o) => {
  base(g, o, 27, 8);
  // La mula delante y el carro detrás, con su lona.
  g.save();
  g.translate(17, 0);
  horse(g, p, '#8b7c6a', '#63574a', null);
  g.restore();
  line(g, [-4, -10], [14, -14], C.wood, 1.8);
  poly(g, [[-33, -16], [-3, -16], [-5, -7], [-31, -7]], C.woodL);
  poly(g, [[-33, -16], [-31, -27], [-24, -33], [-12, -33], [-5, -27], [-3, -16]], C.cloth);
  for (const x of [-27, -18, -9]) line(g, [x, -16.4], [x * 0.86 - 2.4, -32], '#bfae8b', 0.9);
  poly(g, [[-33, -16], [-3, -16], [-3.4, -19], [-32.6, -19]], team(o));
  for (const x of [-26, -10]) {
    oval(g, x, -4.6, 6, 6, '#5c432c', true);
    oval(g, x, -4.6, 1.5, 1.5, '#b49a70');
    const a = p.step * 0.8;
    line(g, turn([x, -4.6], -5, 0, a), turn([x, -4.6], 5, 0, a), '#8a6a48', 1);
    line(g, turn([x, -4.6], 0, -5, a), turn([x, -4.6], 0, 5, a), '#8a6a48', 1);
  }
};

const DRAW: Readonly<Record<UnitArt, Draw>> = {
  VILLAGER: villager, WARRIOR: warrior, LEGIONARY: legionary, BERSERKER: berserker,
  CATAPHRACT: cataphract, HORSE_ARCHER: horseArcher, RAM: ram, CARAVAN: caravan,
};
const BOX: Readonly<Record<UnitArt, Omit<Art, 'draw'>>> = {
  VILLAGER: { w: 48, h: 50, ax: 20, ay: 42 },
  WARRIOR: { w: 62, h: 62, ax: 24, ay: 54 },
  LEGIONARY: { w: 50, h: 52, ax: 22, ay: 44 },
  BERSERKER: { w: 64, h: 62, ax: 30, ay: 54 },
  CATAPHRACT: { w: 78, h: 68, ax: 30, ay: 58 },
  HORSE_ARCHER: { w: 60, h: 60, ax: 24, ay: 50 },
  RAM: { w: 80, h: 50, ax: 34, ay: 38 },
  CARAVAN: { w: 90, h: 54, ax: 40, ay: 42 },
};

/** Todos los fotogramas de todas las unidades, con su nombre. */
export function unitArts(): [string, Art][] {
  const out: [string, Art][] = [];
  for (const type of UNIT_TYPES) {
    for (const owner of ['own', 'other'] as const) {
      for (const dir of DIRS) {
        for (const anim of ANIMS) {
          for (let f = 0; f < FRAMES[type][anim]; f++) {
            out.push([unitName(type, owner, dir, anim, f), { ...BOX[type], draw: (g) => DRAW[type](g, poseOf(anim, f, dir), owner) }]);
          }
        }
      }
    }
  }
  return out;
}

// ── Los efectos: la carga, el estandarte y las olas ──

export const TONES = ['loss', 'own', 'other'] as const;
export const standardName = (tone: string, frame: number): string => `fx.standard.${tone}.${frame}`;
export const waveName = (frame: number): string => `fx.wave.${frame}`;
export const LOAD_NAME = 'fx.load';

const TONE_FILL: Readonly<Record<(typeof TONES)[number], string>> = { loss: '#ff6b6b', own: '#ffd23f', other: '#e0a030' };

export function fxArts(): [string, Art][] {
  const out: [string, Art][] = [[
    LOAD_NAME,
    {
      w: 20, h: 14, ax: 10, ay: 10,
      draw(g) {
        for (const [x, y] of [[-3, 0], [3, 0], [0, -4]] as const) {
          rect(g, x - 5, y - 2, 10, 4, C.wood);
          oval(g, x - 5, y, 1.4, 2, C.woodL);
        }
      },
    },
  ]];
  for (const tone of TONES) {
    for (let k = 0; k < 3; k++) {
      out.push([standardName(tone, k), {
        w: 44, h: 62, ax: 10, ay: 56,
        draw(g) {
          const w = [0, 2.4, -1.6][k] ?? 0;
          rect(g, -1, -52, 2, 52, C.trunk);
          poly(g, [[1, -52], [12, -50 + w], [26, -52 - w], [21, -44], [26, -36 - w], [12, -34 + w], [1, -36]], TONE_FILL[tone]);
        },
      }]);
    }
  }
  for (let k = 0; k < 3; k++) {
    out.push([waveName(k), {
      w: 40, h: 14, ax: 20, ay: 7,
      draw(g) {
        const s = k * 3 - 3;
        const c = `rgba(196,220,230,${[0.3, 0.5, 0.22][k] ?? 0.3})`;
        line(g, [-13 + s, 0], [-7 + s, -2.4], c, 1.3);
        line(g, [-7 + s, -2.4], [0 + s, 0], c, 1.3);
        line(g, [0 + s, 0], [7 + s, 2], c, 1.3);
        line(g, [7 + s, 2], [13 + s, 0], c, 1.3);
      },
    }]);
  }
  return out;
}
