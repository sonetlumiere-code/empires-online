/**
 * Los nombres de las imágenes (SPEC-WORLD-SPRITES §4.1, §4.6, §4.7, §4.9; SPEC-UNIT-SPRITES
 * §4.3) y lo que cada tipo necesita para pintarse con ellas (RN-LOOK-008). Es el único sitio con estas listas: el
 * catálogo, la escena y el test de los ficheros de `public/art/` las toman de aquí. Puro.
 */

/** Las direcciones de pantalla que se generan: `s` hacia el espectador, `n` hacia arriba, `w` a la izquierda. */
export const IMAGE_DIRS = ['s', 'sw', 'w', 'nw', 'n'] as const;
export type ImageDir = (typeof IMAGE_DIRS)[number];
/** Las ocho direcciones de pantalla; `se`, `e` y `ne` son espejo de `sw`, `w` y `nw`. */
export const DIRS8 = ['s', 'sw', 'w', 'nw', 'n', 'ne', 'e', 'se'] as const;
export type Dir8 = (typeof DIRS8)[number];

const MIRROR: Readonly<Record<Dir8, { readonly dir: ImageDir; readonly mirror: boolean }>> = {
  s: { dir: 's', mirror: false },
  sw: { dir: 'sw', mirror: false },
  w: { dir: 'w', mirror: false },
  nw: { dir: 'nw', mirror: false },
  n: { dir: 'n', mirror: false },
  ne: { dir: 'nw', mirror: true },
  e: { dir: 'w', mirror: true },
  se: { dir: 'sw', mirror: true },
};

/** La imagen que se pinta para una dirección, y si va en espejo. */
export const imageDirOf = (dir: Dir8): { readonly dir: ImageDir; readonly mirror: boolean } => MIRROR[dir];

/**
 * Las animaciones de una unidad con imágenes. `carry` y `carry_stone` son andar con carga (un
 * tronco, un capazo de piedra): va en la imagen. `work` es el hacha y `work_pick`, el pico.
 */
export const IMAGE_ANIMS = ['idle', 'walk', 'carry', 'carry_stone', 'work', 'work_pick', 'attack', 'die'] as const;
export type ImageAnim = (typeof IMAGE_ANIMS)[number];

type UnitFrames = Readonly<Record<ImageAnim, number>>;
const NO_FRAMES: UnitFrames = { idle: 0, walk: 0, carry: 0, carry_stone: 0, work: 0, work_pick: 0, attack: 0, die: 0 };
const FIGHTER: UnitFrames = { ...NO_FRAMES, idle: 1, walk: 8, attack: 8, die: 6 };

/**
 * Los tipos del protocolo que tienen imágenes, y cuántos fotogramas por dirección
 * (SPEC-UNIT-SPRITES §4.3); con 0, ese tipo no tiene esa animación. Lo mismo que `UNIT_FRAMES`
 * de `tools/art/render.py`.
 */
export const IMAGE_UNIT_FRAMES: Readonly<Record<string, UnitFrames>> = {
  VILLAGER: { ...NO_FRAMES, idle: 1, walk: 8, carry: 8, carry_stone: 8, work: 8, work_pick: 8, die: 6 },
  WARRIOR: FIGHTER,
  LEGIONARY: FIGHTER,
  BERSERKER: FIGHTER,
  CATAPHRACT: FIGHTER,
  HORSE_ARCHER: FIGHTER,
  RAM: { ...NO_FRAMES, idle: 1, walk: 4, attack: 6, die: 4 },
  // Sin caída: el servidor nunca la da por muerta (se captura, llega o se pierde; RN-CARAVAN-006).
  CARAVAN: { ...NO_FRAMES, idle: 1, walk: 8 },
};

/** Cuántos fotogramas de imagen tiene una animación de un tipo; 0 si no la tiene, o si el tipo no tiene imágenes. */
export const imageFrames = (type: string, anim: ImageAnim): number => IMAGE_UNIT_FRAMES[type]?.[anim] ?? 0;

/** Los estados de un edificio con imágenes: los mismos que el dibujo por código. */
export const IMAGE_BUILDING_STATES = ['site', 'site2', 'site3', 'ok', 'worn', 'ruin'] as const;
/**
 * Las casas distintas (SPEC-BUILDING-VARIANTS Q1): la de corredor, la de la parra y la del palomar.
 * Cada una es un tipo aparte: la que no ha llegado entera se pinta con la de siempre, `house`
 * (RN-LOOK-036). No tienen dibujo por código ni obras propias.
 */
export const IMAGE_HOUSES = ['houseGallery', 'houseVine', 'houseDovecote'] as const;
/** La casa de siempre, vuelta a la otra calle (SPEC-BUILDING-VARIANTS Q2): otra imagen, no un espejo. */
export const TURNED_HOUSE = 'houseTurned';
/** Los edificios con imágenes (sus nombres del catálogo por código, y las casas distintas). */
export const IMAGE_BUILDINGS = ['house', 'market', 'castle', 'workshop', 'wall', 'city', ...IMAGE_HOUSES, TURNED_HOUSE] as const;
/** Los de una casa terminada: en obras se ve la de siempre (SPEC-BUILDING-VARIANTS Q6). */
const FINISHED_STATES = ['ok', 'worn', 'ruin'] as const;
/** Los estados que necesita cada uno: el centro urbano no se construye ni se daña (SPEC-CITY-SCALE Q6). */
const STATES_OF: Readonly<Record<(typeof IMAGE_BUILDINGS)[number], readonly string[]>> = {
  house: IMAGE_BUILDING_STATES,
  market: IMAGE_BUILDING_STATES,
  castle: IMAGE_BUILDING_STATES,
  workshop: IMAGE_BUILDING_STATES,
  wall: IMAGE_BUILDING_STATES,
  city: ['ok'],
  houseGallery: FINISHED_STATES,
  houseVine: FINISHED_STATES,
  houseDovecote: FINISHED_STATES,
  houseTurned: FINISHED_STATES,
};
/**
 * Las dos mitades de la muralla, la del fondo y la del frente, con los nombres del dibujo por
 * código. Son un solo tipo: con una sola no se usa ninguna (RN-LOOK-008).
 */
export const WALL_HALVES = ['wallBack', 'wallFront'] as const;
/**
 * Los adornos con imágenes y cuántas tiene cada uno (SPEC-FOREST-DECOR Q2, Q4, Q5): seis árboles y
 * sus dos tocones; las rocas de la colina y sus cascotes; el peñasco de la montaña; y los once
 * adornos del prado, que no tienen dibujo por código.
 */
export const IMAGE_DECOR = ['tree', 'stump', 'rock', 'rubble', 'peak', 'meadow'] as const;
export const IMAGE_DECOR_COUNT: Readonly<Record<(typeof IMAGE_DECOR)[number], number>> = { tree: 6, stump: 2, rock: 2, rubble: 2, peak: 2, meadow: 11 };

export const imageUnitName = (type: string, dir: ImageDir, anim: ImageAnim, i: number): string => `img.unit.${type}.${dir}.${anim}.${i}`;
export const imageBuildingName = (kind: string, state: string): string => `img.building.${kind}.${state}`;
export const imageDecorName = (kind: string, v: number): string => `img.decor.${kind}.${v}`;

/** Un tipo que cambia entero o no cambia (RN-LOOK-008): `unit.VILLAGER`, `building.house`, `decor.tree`… */
export type ImageKind = string;
export const unitKind = (type: string): ImageKind => `unit.${type}`;
export const buildingKind = (kind: string): ImageKind => `building.${kind}`;
export const decorKind = (kind: string): ImageKind => `decor.${kind}`;

function build(): ReadonlyMap<ImageKind, readonly string[]> {
  const out = new Map<ImageKind, readonly string[]>();
  for (const [type, frames] of Object.entries(IMAGE_UNIT_FRAMES)) {
    const names: string[] = [];
    for (const dir of IMAGE_DIRS) for (const anim of IMAGE_ANIMS) for (let i = 0; i < frames[anim]; i++) names.push(imageUnitName(type, dir, anim, i));
    out.set(unitKind(type), names);
  }
  for (const b of IMAGE_BUILDINGS) {
    const parts = b === 'wall' ? WALL_HALVES : [b];
    out.set(buildingKind(b), parts.flatMap((p) => STATES_OF[b].map((s) => imageBuildingName(p, s))));
  }
  for (const d of IMAGE_DECOR) out.set(decorKind(d), Array.from({ length: IMAGE_DECOR_COUNT[d] }, (_, v) => imageDecorName(d, v)));
  return out;
}

/** Cada tipo con imágenes y TODOS los nombres que necesita para usarlas. */
export const IMAGE_KINDS: ReadonlyMap<ImageKind, readonly string[]> = build();

const KIND_OF = new Map<string, ImageKind>();
for (const [kind, names] of IMAGE_KINDS) for (const n of names) KIND_OF.set(n, kind);

/** El tipo al que pertenece un nombre de imagen; `null` si no es de ninguno. */
export const kindOfImage = (name: string): ImageKind | null => KIND_OF.get(name) ?? null;

/** Los tipos que tienen todos sus nombres entre los que hay (RN-LOOK-008). */
export function completeKinds(available: { has(name: string): boolean }): Set<ImageKind> {
  const out = new Set<ImageKind>();
  for (const [kind, names] of IMAGE_KINDS) if (names.every((n) => available.has(n))) out.add(kind);
  return out;
}
