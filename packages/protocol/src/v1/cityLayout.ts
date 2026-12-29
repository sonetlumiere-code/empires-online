/**
 * La huella de la ciudad y de sus huecos (SPEC-CITY-SCALE §4.1, ADR-055).
 *
 * Es la tabla que el cliente y los bots necesitan para saber qué tiles ocupa una ciudad y
 * cada uno de sus edificios sin preguntarle al servidor: el protocolo sólo manda el centro
 * de la ciudad y el ancla de cada edificio. NO es la fuente de la geometría: ésa es el
 * dominio de Go (`city`, `building`), y el servidor no mira este fichero. Se exporta a
 * `city-layout.json` junto a los JSON Schema y un test del Game Server lo compara con el
 * dominio, para que cambiar la geometría en un lado y no en el otro rompa la CI
 * (RN-SCALE-010).
 *
 * Todo va en desplazamientos respecto al tile del centro de la ciudad.
 */

/** Un desplazamiento en tiles respecto al centro de la ciudad. */
export interface CityOffset {
  readonly dx: number;
  readonly dy: number;
}

/** Un rectángulo de tiles, con los dos extremos dentro, respecto al centro de la ciudad. */
export interface CityRect {
  readonly minDx: number;
  readonly minDy: number;
  readonly maxDx: number;
  readonly maxDy: number;
}

/** Un hueco de alrededor: su ancla (lo que viaja como `x, y` del edificio) y los tiles que ocupa. */
export interface CitySlot {
  readonly anchor: CityOffset;
  readonly rect: CityRect;
}

export interface CityLayout {
  /** El semilado del bloque urbano: 3 es un 7 × 7 (RN-SCALE-001). */
  readonly urbanRadius: number;
  /** La distancia Chebyshev al centro del anillo de nacimiento y de depósito (RN-SCALE-005). */
  readonly spawnRadius: number;
  /** El hueco del centro urbano; la muralla pertenece a su tile central. */
  readonly center: CityRect;
  /** Los ocho huecos de alrededor. El orden es estable, pero no es el del «primer hueco libre». */
  readonly slots: readonly CitySlot[];
  /** El anillo de nacimiento, en su orden fijo: este, oeste, sur, norte y las diagonales. */
  readonly spawnOffsets: readonly CityOffset[];
}

const URBAN_RADIUS = 3;
const SPAWN_RADIUS = 4;
/** A qué distancia del centro está el ancla de un hueco, en cada eje en que no es 0. */
const ANCHOR_STEP = 2;

/** Lo que ocupa un hueco en un eje, según el desplazamiento de su ancla en ese eje. */
function span(d: number): readonly [number, number] {
  if (d === 0) return [-1, 1];
  return d > 0 ? [ANCHOR_STEP, URBAN_RADIUS] : [-URBAN_RADIUS, -ANCHOR_STEP];
}

function slot(dx: number, dy: number): CitySlot {
  const [minDx, maxDx] = span(dx);
  const [minDy, maxDy] = span(dy);
  return { anchor: { dx, dy }, rect: { minDx, minDy, maxDx, maxDy } };
}

const ring = (r: number): readonly CityOffset[] => [
  { dx: r, dy: 0 },
  { dx: -r, dy: 0 },
  { dx: 0, dy: r },
  { dx: 0, dy: -r },
  { dx: r, dy: r },
  { dx: -r, dy: -r },
  { dx: r, dy: -r },
  { dx: -r, dy: r },
];

export const CITY_LAYOUT: CityLayout = {
  urbanRadius: URBAN_RADIUS,
  spawnRadius: SPAWN_RADIUS,
  center: { minDx: -1, minDy: -1, maxDx: 1, maxDy: 1 },
  slots: ring(ANCHOR_STEP).map((o) => slot(o.dx, o.dy)),
  spawnOffsets: ring(SPAWN_RADIUS),
};

/** El hueco cuya ancla está en ese desplazamiento, o `undefined` si no es un ancla. */
export function citySlotAt(dx: number, dy: number): CitySlot | undefined {
  return CITY_LAYOUT.slots.find((s) => s.anchor.dx === dx && s.anchor.dy === dy);
}

/** Si un desplazamiento cae dentro del bloque urbano. */
export function inUrbanBlock(dx: number, dy: number): boolean {
  return Math.max(Math.abs(dx), Math.abs(dy)) <= CITY_LAYOUT.urbanRadius;
}

/**
 * El rectángulo del hueco que contiene ese desplazamiento: el del centro, el de uno de los
 * ocho de alrededor, o `undefined` fuera del bloque.
 */
export function cityRectContaining(dx: number, dy: number): CityRect | undefined {
  if (!inUrbanBlock(dx, dy)) return undefined;
  const inside = (r: CityRect): boolean => dx >= r.minDx && dx <= r.maxDx && dy >= r.minDy && dy <= r.maxDy;
  if (inside(CITY_LAYOUT.center)) return CITY_LAYOUT.center;
  return CITY_LAYOUT.slots.find((s) => inside(s.rect))?.rect;
}

/** Los tiles de un rectángulo, por filas, como desplazamientos respecto al centro. */
export function tilesOfRect(rect: CityRect): CityOffset[] {
  const out: CityOffset[] = [];
  for (let dy = rect.minDy; dy <= rect.maxDy; dy++) {
    for (let dx = rect.minDx; dx <= rect.maxDx; dx++) out.push({ dx, dy });
  }
  return out;
}

/**
 * La huella de un edificio: los tiles del mundo que ocupa, dados el centro de su ciudad y su
 * ancla (`BuildingView.x, y`). `undefined` si ese tile no es el ancla de ningún hueco. La
 * muralla, que viaja con el tile del centro, no tiene hueco propio: rodea el bloque.
 */
export function buildingFootprint(
  center: { readonly x: number; readonly y: number },
  anchor: { readonly x: number; readonly y: number },
): { x: number; y: number }[] | undefined {
  const found = citySlotAt(anchor.x - center.x, anchor.y - center.y);
  if (!found) return undefined;
  return tilesOfRect(found.rect).map((o) => ({ x: center.x + o.dx, y: center.y + o.dy }));
}
