/**
 * Decisiones puras de la economía en el cliente (SPEC-ECON-WOOD, SPEC-ECON-STONE).
 *
 * Ninguna decide nada autoritativo: eligen QUÉ INTENCIÓN enviar a partir de
 * lo que el servidor ya contó, y el servidor la acepta o la rechaza. Están
 * aquí, sin React ni Pixi, para poder probarlas.
 *
 * Ver ../../../../docs/architecture/frontend.md §4.4
 */
import { v1 } from '@empires-online/protocol';
import type { BuildingView, CityView, UnitView } from './world';
import { goodOf, goodLabel } from './civilizations';
import { civilizationUnit, isSiegeEngine, listJoin, resourceLabel, unitAttacks, unitInfoOf, unitLabel } from './units';

/** El byte de terreno de un bosque (`world.TerrainType`, internal/game/world/tile.go). */
export const TERRAIN_FOREST = 1;
/** El byte de terreno de una colina: da piedra (SPEC-ECON-STONE). */
export const TERRAIN_HILL = 2;

/** Una orden que el clic sobre el mapa traduce en intención. */
export type TileOrder =
  | { readonly kind: 'garrison'; readonly cityId: number }
  | { readonly kind: 'pillage'; readonly cityId: number }
  | { readonly kind: 'demolish'; readonly buildingId: number }
  | { readonly kind: 'gather' }
  | { readonly kind: 'move' }
  | { readonly kind: 'none' }
  /** La orden no se manda: el cliente ya sabe que no cabe y dice por qué (SPEC-SIEGE-ENGINES §4.5). */
  | { readonly kind: 'blocked'; readonly reason: string };

/**
 * Qué orden es un clic sobre un tile con una unidad propia seleccionada:
 *
 *   1. sobre el hueco de una casa de una ciudad ajena, con un guerrero → derribarla
 *      (`unit.demolish`, SPEC-COMBAT-SIEGE Q10); en el resto de su bloque
 *      (7 × 7, SPEC-CITY-SCALE) → saquearla (`unit.pillage`, SPEC-COMBAT-PILLAGE);
 *   2. dentro de la zona urbana de cualquier otra ciudad → guarnecerse en ella;
 *   3. sobre un bosque o una colina, con un aldeano → recolectar
 *      (`unit.gather`): el servidor decide por el terreno si es madera o piedra;
 *   4. en cualquier otro caso → moverse (`unit.move`).
 *
 * Una caravana no admite órdenes (SPEC-CARAVANS RN-CARAVAN-003): un clic con una
 * seleccionada no manda nada.
 *
 * Un aldeano que ya recolecta y recibe un clic en otro bosque cambia de
 * bosque (RN-ECON-006); en hierba deja de recolectar y se mueve (RN-ECON-003).
 * Si el bosque está a tiro lo decide el servidor, no el cliente.
 */
export function decideTileOrder(
  tile: { x: number; y: number },
  unit: Pick<UnitView, 'unitType'>,
  terrain: number | undefined,
  cityAt: (tile: { x: number; y: number }) => Pick<CityView, 'id' | 'ownerPlayerId'> & Partial<Pick<CityView, 'centerX' | 'centerY'>> | undefined,
  playerId: string | null,
  buildingAt: (tile: { x: number; y: number }) => (Pick<BuildingView, 'id' | 'cityId'> & Partial<Pick<BuildingView, 'type' | 'status'>>) | undefined = () => undefined,
): TileOrder {
  if (unit.unitType === 'CARAVAN') return { kind: 'none' };
  const city = cityAt(tile);
  if (city) {
    const ajena = city.ownerPlayerId !== playerId;
    // SPEC-SIEGE-ENGINES §4.3: la muralla completa, en el centro, deja la ciudad amurallada.
    const center = city.centerX !== undefined && city.centerY !== undefined ? buildingAt({ x: city.centerX, y: city.centerY }) : undefined;
    const wall = center && center.cityId === city.id && center.type === 'WALL' ? center : undefined;
    const walled = wall !== undefined && wall.status === 'COMPLETE';
    const house = buildingAt(tile);
    const target = house && house.cityId === city.id ? house : undefined;
    if (isSiegeEngine(unit.unitType)) {
      // El ariete sólo derriba: amurallada, la muralla, pulse donde pulse en su bloque.
      if (!ajena) return { kind: 'none' };
      if (walled && wall) return { kind: 'demolish', buildingId: wall.id };
      if (target) return { kind: 'demolish', buildingId: target.id };
      if (wall) return { kind: 'demolish', buildingId: wall.id };
      return { kind: 'blocked', reason: 'El ariete sólo derriba edificios: pulsa sobre uno.' };
    }
    if (unitAttacks(unit.unitType) && ajena) {
      // El centro (con o sin muralla) sigue siendo saquear, como en E8.
      if (target && target.type !== 'WALL') {
        if (walled) return { kind: 'blocked', reason: 'La muralla está en pie: sólo un ariete la derriba.' };
        return { kind: 'demolish', buildingId: target.id };
      }
      return { kind: 'pillage', cityId: city.id };
    }
    return { kind: 'garrison', cityId: city.id };
  }
  if ((terrain === TERRAIN_FOREST || terrain === TERRAIN_HILL) && unit.unitType === 'VILLAGER') return { kind: 'gather' };
  return { kind: 'move' };
}

/** Cuánto dura el aviso de saqueo en el HUD tras el último golpe. */
export const PILLAGE_ALERT_MS = 5_000;

/**
 * Si el aviso de saqueo de una ciudad sigue vigente (SPEC-COMBAT-PILLAGE
 * RN-COMBAT-028): hubo un golpe hace menos de PILLAGE_ALERT_MS. El instante
 * lo pone el servidor, y sólo lo envía al dueño.
 */
export function pillageAlertActive(city: Pick<CityView, 'pillagedAtMs'> | null, serverNowMs: number): boolean {
  if (!city || city.pillagedAtMs === undefined) return false;
  return serverNowMs - city.pillagedAtMs < PILLAGE_ALERT_MS;
}

/** Cuánto dura el aviso de asedio en el HUD tras el último golpe a una casa. */
export const SIEGE_ALERT_MS = 5_000;

/**
 * Si el aviso de asedio de una ciudad sigue vigente (SPEC-COMBAT-SIEGE
 * RN-COMBAT-038): hubo un golpe a una de sus casas hace menos de SIEGE_ALERT_MS.
 */
export function siegeAlertActive(city: Pick<CityView, 'besiegedAtMs'> | null, serverNowMs: number): boolean {
  if (!city || city.besiegedAtMs === undefined) return false;
  return serverNowMs - city.besiegedAtMs < SIEGE_ALERT_MS;
}

/** La ciudad cuyo bloque urbano contiene el tile, si la hay (RN-SCALE-001). */
export function cityAt<C extends Pick<CityView, 'centerX' | 'centerY'>>(
  cities: Iterable<C>,
  tile: { x: number; y: number },
): C | undefined {
  for (const c of cities) if (v1.inUrbanBlock(tile.x - c.centerX, tile.y - c.centerY)) return c;
  return undefined;
}

/**
 * El edificio en pie cuyo hueco contiene el tile, si lo hay: un edificio viaja con el ancla
 * de su hueco y lo ocupa entero (RN-SCALE-002, RN-SCALE-003). En el hueco central, la muralla.
 */
export function buildingAt(
  buildings: ReadonlyMap<number, BuildingView>,
  cities: Iterable<Pick<CityView, 'id' | 'centerX' | 'centerY'>>,
  tile: { x: number; y: number },
): BuildingView | undefined {
  const city = cityAt(cities, tile);
  if (!city) return undefined;
  const rect = v1.cityRectContaining(tile.x - city.centerX, tile.y - city.centerY);
  const anchor = v1.CITY_LAYOUT.slots.find((s) => s.rect === rect)?.anchor ?? { dx: 0, dy: 0 };
  const x = city.centerX + anchor.dx;
  const y = city.centerY + anchor.dy;
  for (const b of buildings.values()) if (b.cityId === city.id && b.x === x && b.y === y) return b;
  return undefined;
}

/** Si la ciudad tiene más población que límite: perdió casas (SPEC-COMBAT-SIEGE RN-COMBAT-034). */
export function overPopulationLimit(city: Pick<CityView, 'population' | 'populationLimit'>): boolean {
  return city.population > city.populationLimit;
}

/**
 * Por qué no se puede entrenar ahora, o `null` si se puede intentar. El cliente
 * sólo lo explica: quien decide es el servidor (`CITY_BUSY`,
 * `POPULATION_LIMIT_REACHED`).
 */
export function trainBlockReason(
  city: Pick<CityView, 'population' | 'populationLimit' | 'production' | 'advance'>,
): string | null {
  if (city.production !== null) return 'Ya está entrenando una unidad.';
  // RN-ECON-026: mientras avanza de era, la ciudad no entrena.
  if (city.advance !== null) return 'La ciudad está avanzando de era: espera a que termine.';
  if (overPopulationLimit(city)) {
    return 'La ciudad tiene más población que límite: perdió casas. Reconstrúyelas para volver a entrenar.';
  }
  if (city.population >= city.populationLimit) return 'Población al tope: construye una casa para subir el límite.';
  return null;
}

const ERA_ORDER = ['STONE_AGE', 'BRONZE_AGE', 'IRON_AGE', 'CASTLE_AGE'];

/**
 * Por qué no se puede entrenar ahora la unidad propia de la civilización, o
 * `null` si se puede intentar (SPEC-CIVILIZATION-UNITS RN-CIVUNIT-002 y 003): la
 * era, lo de siempre (producción, avance, población) y cada recurso que falta,
 * también el bien propio. Lo decide el servidor (INVALID_TARGET,
 * INSUFFICIENT_RESOURCES).
 */
export function civilizationUnitBlockReason(
  city: Pick<CityView, 'era' | 'civilization' | 'stocks' | 'population' | 'populationLimit' | 'production' | 'advance'>,
): string | null {
  const type = civilizationUnit(city.civilization);
  const u = type ? unitInfoOf(type) : undefined;
  if (!type || !u) return 'Tu civilización no tiene unidad propia.';
  if (u.requiresEra && ERA_ORDER.indexOf(city.era) < ERA_ORDER.indexOf(u.requiresEra)) {
    return `El ${unitLabel(type)} pide la ${eraLabel(u.requiresEra)}.`;
  }
  const common = trainBlockReason(city);
  if (common) return common;
  const stocks = city.stocks as unknown as Readonly<Record<string, number>>;
  const faltan: string[] = [];
  for (const c of u.trainCosts) {
    const have = stocks[c.resource] ?? 0;
    if (have < c.amount) faltan.push(`${c.amount - have} de ${resourceLabel(c.resource)}`);
  }
  const good = goodOf(city.civilization);
  if (u.ownGoodCost > 0 && good) {
    const have = stocks[good] ?? 0;
    if (have < u.ownGoodCost) faltan.push(`${u.ownGoodCost - have} de ${goodLabel(good)}`);
  }
  return faltan.length === 0 ? null : `Faltan ${listJoin(faltan)}.`;
}

/**
 * Lo que cuesta llegar a la Edad de Bronce (SPEC-ECON-STONE §4.4). Es sólo para
 * explicarlo en el HUD: el coste lo cobra y lo decide el servidor, que responde
 * INSUFFICIENT_RESOURCES si no alcanza.
 */
export const BRONZE_AGE_COST = { WOOD: 400, STONE: 200 } as const;

/**
 * Lo que cuesta llegar a la Edad de Hierro (SPEC-CIVILIZATION-GOODS §4.4): madera,
 * piedra y bienes de otras civilizaciones, en cualquier mezcla. Como el de Bronce,
 * es sólo para explicarlo: lo cobra y lo decide el servidor.
 */
export const IRON_AGE_COST = { WOOD: 800, STONE: 400, FOREIGN_GOODS: 60 } as const;

/**
 * Lo que cuesta llegar a la Edad de los Castillos (SPEC-CASTLE-AGE §4.1): madera,
 * piedra y 120 bienes de otras civilizaciones, en cualquier mezcla. Sólo para
 * explicarlo: lo cobra y lo decide el servidor.
 */
export const CASTLE_AGE_COST = { WOOD: 1_600, STONE: 800, FOREIGN_GOODS: 120 } as const;

/** Lo que cuesta el castillo (SPEC-CASTLE-AGE Q4). */
export const CASTLE_COST = { WOOD: 500, STONE: 800 } as const;

/** Lo que cuesta la muralla (SPEC-SIEGE-ENGINES Q9). */
export const WALL_COST = { WOOD: 100, STONE: 200 } as const;

/** Lo que cuesta el taller (SPEC-CIVILIZATION-GOODS Q6). */
export const WORKSHOP_COST = { WOOD: 100, STONE: 50 } as const;

/** Lo que cuesta y da una elaboración (SPEC-CIVILIZATION-GOODS Q7). */
export const CRAFT_COST = { WOOD: 30, STONE: 15 } as const;
export const CRAFT_AMOUNT = 5;

/** «Faltan 20 de madera y 5 de piedra», o `null` si alcanza. */
function missing(stocks: { WOOD: number; STONE: number }, cost: { WOOD: number; STONE: number }): string | null {
  const faltan: string[] = [];
  if (stocks.WOOD < cost.WOOD) faltan.push(`${cost.WOOD - stocks.WOOD} de madera`);
  if (stocks.STONE < cost.STONE) faltan.push(`${cost.STONE - stocks.STONE} de piedra`);
  return faltan.length > 0 ? `Faltan ${faltan.join(' y ')}.` : null;
}

/**
 * Por qué no se puede encargar el taller, o `null` si se puede intentar
 * (RN-GOODS-003): pide Bronce, uno por ciudad, un hueco y 100 de madera y 50 de
 * piedra. Lo decide el servidor (INVALID_TARGET, INSUFFICIENT_RESOURCES).
 */
export function workshopBlockReason(
  city: Pick<CityView, 'era' | 'stocks' | 'centerX' | 'centerY' | 'id'>,
  cityBuildings: readonly Pick<BuildingView, 'type' | 'x' | 'y'>[],
): string | null {
  if (city.era === 'STONE_AGE') return 'El taller pide la Edad de Bronce.';
  if (cityBuildings.some((b) => b.type === 'WORKSHOP')) return 'La ciudad ya tiene un taller.';
  if (firstFreeHouseTile(city, cityBuildings) === null) return 'No queda hueco en la zona urbana.';
  return missing(city.stocks, WORKSHOP_COST);
}

/**
 * Por qué no se puede encargar el castillo, o `null` si se puede intentar
 * (RN-CASTLE-002): pide la Edad de los Castillos, uno por ciudad, un hueco y 500
 * de madera y 800 de piedra. Lo decide el servidor (INVALID_TARGET,
 * INSUFFICIENT_RESOURCES).
 */
export function castleBlockReason(
  city: Pick<CityView, 'era' | 'stocks' | 'centerX' | 'centerY' | 'id'>,
  cityBuildings: readonly Pick<BuildingView, 'type' | 'x' | 'y'>[],
): string | null {
  if (city.era !== 'CASTLE_AGE') return 'El castillo pide la Edad de los Castillos.';
  if (cityBuildings.some((b) => b.type === 'CASTLE')) return 'La ciudad ya tiene un castillo.';
  if (firstFreeHouseTile(city, cityBuildings) === null) return 'No queda hueco en la zona urbana.';
  return missing(city.stocks, CASTLE_COST);
}

/**
 * Por qué no se puede encargar la muralla, o `null` si se puede intentar
 * (RN-SIEGE-001): pide Bronce, una por ciudad, y 200 de piedra y 100 de madera.
 * Va en el centro, que siempre está libre. Lo decide el servidor.
 */
export function wallBlockReason(
  city: Pick<CityView, 'era' | 'stocks'>,
  cityBuildings: readonly Pick<BuildingView, 'type'>[],
): string | null {
  if (city.era === 'STONE_AGE') return 'La muralla pide la Edad de Bronce.';
  if (cityBuildings.some((b) => b.type === 'WALL')) return 'La ciudad ya tiene una muralla.';
  return missing(city.stocks, WALL_COST);
}

/**
 * Por qué no se puede entrenar un ariete, o `null` si se puede intentar
 * (RN-SIEGE-003): pide Hierro, dos plazas y su coste, además de lo de cualquier
 * unidad.
 */
export function ramBlockReason(
  city: Pick<CityView, 'era' | 'stocks' | 'population' | 'populationLimit' | 'production' | 'advance'>,
): string | null {
  if (city.era === 'STONE_AGE' || city.era === 'BRONZE_AGE') return 'El ariete pide la Edad de Hierro.';
  const busy = trainBlockReason(city);
  if (busy) return busy;
  const info = unitInfoOf('RAM');
  if (info && city.population + info.populationCost > city.populationLimit) {
    return 'El ariete ocupa dos plazas: construye una casa para subir el límite.';
  }
  const cost = { WOOD: 0, STONE: 0 };
  for (const c of info?.trainCosts ?? []) {
    if (c.resource === 'WOOD') cost.WOOD = c.amount;
    if (c.resource === 'STONE') cost.STONE = c.amount;
  }
  return missing(city.stocks, cost);
}

/**
 * Por qué no se puede elaborar, o `null` si se puede intentar (RN-GOODS-004): un
 * taller completo, ninguna elaboración en curso y 30 de madera y 15 de piedra.
 */
export function craftBlockReason(
  city: Pick<CityView, 'stocks' | 'craft'>,
  cityBuildings: readonly Pick<BuildingView, 'type' | 'status'>[],
): string | null {
  const taller = cityBuildings.find((b) => b.type === 'WORKSHOP');
  if (!taller) return 'Construye antes un taller.';
  if (taller.status !== 'COMPLETE') return 'El taller está en obras.';
  if (city.craft !== null) return 'El taller ya está elaborando.';
  return missing(city.stocks, CRAFT_COST);
}

/** El nombre de una era en el HUD. */
export function eraLabel(era: string): string {
  switch (era) {
    case 'STONE_AGE':
      return 'Edad de Piedra';
    case 'BRONZE_AGE':
      return 'Edad de Bronce';
    case 'IRON_AGE':
      return 'Edad de Hierro';
    case 'CASTLE_AGE':
      return 'Edad de los Castillos';
    default:
      return era;
  }
}

/** La era a la que avanza una ciudad, o `null` si no hay más (RN-ECON-024, SPEC-CASTLE-AGE Q10). */
export function nextEra(era: string): string | null {
  if (era === 'STONE_AGE') return 'BRONZE_AGE';
  if (era === 'BRONZE_AGE') return 'IRON_AGE';
  if (era === 'IRON_AGE') return 'CASTLE_AGE';
  return null;
}

/**
 * Por qué no se puede avanzar de era ahora, o `null` si se puede intentar
 * (RN-ECON-024): la ciudad no puede estar entrenando ni avanzando, y hace falta
 * todo el coste; para Hierro, también 60 bienes de otras civilizaciones
 * (RN-GOODS-006), y para Castillos, 120 (RN-CASTLE-001). `foreign` es cuántos
 * tiene.
 */
export function advanceBlockReason(
  city: Pick<CityView, 'era' | 'production' | 'advance' | 'stocks'> & Partial<Pick<CityView, 'research'>>,
  foreign = 0,
): string | null {
  const next = nextEra(city.era);
  if (next === null) return 'No hay más eras por ahora.';
  if (city.advance !== null) return 'La ciudad ya está avanzando de era.';
  // SPEC-TECHNOLOGIES RN-TECH-003: un avance y una investigación no conviven.
  if (city.research) return 'La ciudad está investigando: espera a que termine.';
  if (city.production !== null) return 'La ciudad está entrenando una unidad: espera a que termine.';
  if (next === 'BRONZE_AGE') {
    const falta = missing(city.stocks, BRONZE_AGE_COST);
    return falta && `${falta} La piedra está en las colinas.`;
  }
  const cost = next === 'CASTLE_AGE' ? CASTLE_AGE_COST : IRON_AGE_COST;
  const falta = missing(city.stocks, cost);
  const bienes = cost.FOREIGN_GOODS - foreign;
  if (bienes > 0) {
    const otros = `${bienes} bienes de otras civilizaciones: cómpralos con un trato.`;
    return falta ? `${falta.slice(0, -1)} y ${otros}` : `Faltan ${otros}`;
  }
  return falta;
}

/** Lo que es un clic sobre una unidad. */
export type UnitClick =
  | { readonly kind: 'select' }
  | { readonly kind: 'attack' }
  | { readonly kind: 'none' };

/**
 * Qué es un clic sobre una unidad (SPEC-COMBAT-RAID):
 *
 *   1. una propia → seleccionarla;
 *   2. una ajena, con un guerrero propio seleccionado → atacarla (`unit.attack`);
 *   3. una ajena sin guerrero seleccionado → nada: no se seleccionan ajenas.
 *
 * Si el ataque se puede (protección, Safe Zone, tratado) lo decide el servidor.
 */
export function decideUnitClick(
  clicked: Pick<UnitView, 'playerId'>,
  selected: Pick<UnitView, 'playerId' | 'unitType'> | undefined,
  ownPlayerId: string | null,
): UnitClick {
  if (clicked.playerId === ownPlayerId) return { kind: 'select' };
  if (selected && selected.playerId === ownPlayerId && unitAttacks(selected.unitType)) return { kind: 'attack' };
  return { kind: 'none' };
}

/** El nombre de un tipo de unidad en el HUD (SPEC-CIVILIZATION-UNITS §4.6). */
export function unitTypeLabel(type: string): string {
  return unitLabel(type);
}

/**
 * El tile donde el botón «Casa» pide construir: el ancla del primer hueco libre
 * de los ocho de alrededor del centro (SPEC-CITY-SCALE §4.1), en orden (y, x).
 * `null` si no quedan huecos.
 *
 * Es una comodidad, no una regla: si entre tanto alguien ocupa el hueco, el
 * servidor responde INVALID_TARGET (RN-ECON-007).
 */
export function firstFreeHouseTile(
  city: Pick<CityView, 'id' | 'centerX' | 'centerY'>,
  buildings: Iterable<Pick<BuildingView, 'x' | 'y'>>,
): { x: number; y: number } | null {
  const occupied = new Set<string>();
  for (const b of buildings) occupied.add(`${b.x},${b.y}`);
  for (const { dx, dy } of ANCHORS) {
    const x = city.centerX + dx;
    const y = city.centerY + dy;
    if (!occupied.has(`${x},${y}`)) return { x, y };
  }
  return null;
}

/** Las anclas de los ocho huecos, en orden (y, x). */
const ANCHORS = v1.CITY_LAYOUT.slots.map((s) => s.anchor).sort((a, b) => a.dy - b.dy || a.dx - b.dx);

/** Los edificios de una ciudad, en el orden del store. */
export function buildingsOf(buildings: ReadonlyMap<number, BuildingView>, cityId: number): BuildingView[] {
  const out: BuildingView[] = [];
  for (const b of buildings.values()) if (b.cityId === cityId) out.push(b);
  return out;
}

/** Segundos que faltan (redondeados hacia arriba) hasta un instante del servidor; nunca negativos. */
export function secondsUntil(atMs: number, serverNowMs: number): number {
  return Math.max(0, Math.ceil((atMs - serverNowMs) / 1000));
}

/**
 * El mensaje que ve una persona por un código del servidor. La lógica nunca
 * mira el texto: sólo el código (websocket-protocol.md §9). Los de la economía
 * dicen qué hacer; el resto conserva el código para diagnosticar.
 */
export function readableError(code: string, message: string): string {
  switch (code) {
    case 'INSUFFICIENT_RESOURCES':
      return 'No hay recursos suficientes. Manda aldeanos a un bosque a por madera o a una colina a por piedra.';
    case 'CITY_BUSY':
      return 'La ciudad ya está entrenando una unidad o avanzando de era: espera a que termine.';
    case 'NOT_IMPLEMENTED':
      return 'Eso todavía no existe en el juego.';
    case 'PATH_TOO_LONG':
      return 'Demasiado lejos: el camino, o la vuelta a la ciudad con la carga, supera lo que una unidad puede recorrer de una vez. Un trato necesita que las caravanas puedan ir de una ciudad a la otra.';
    case 'PATH_NOT_FOUND':
      return 'No hay camino hasta ahí. Un trato necesita un camino por tierra entre las dos ciudades para sus caravanas.';
    case 'UNIT_NOT_MOVABLE':
      return 'Esa unidad no puede recibir esa orden ahora. Las caravanas no obedecen órdenes: van solas a su destino.';
    case 'CITY_PROTECTED':
      return 'Ese jugador está protegido mientras está desconectado: no se le puede atacar.';
    case 'UNIT_NOT_FOUND':
      return 'Esa unidad ya no está: ha muerto, se ha escondido o se ha ido.';
    case 'POPULATION_LIMIT_REACHED':
      return 'No caben más habitantes: construye una casa para subir el límite de población.';
    case 'INVALID_TARGET':
      // El servidor dice el motivo (los bandos, la paz, la tregua de una guerra…): llega
      // tal cual (SPEC-CLAN-WARS §4.7). Sin motivo, el texto general.
      if (message.trim() !== '') return `No se puede: ${message.trim().replace(/\.$/, '')}.`;
      return 'Ahí no se puede: no se ataca en una zona segura, a un aliado ni a una unidad propia; para recolectar, elige un bosque o una colina que no esté agotada.';
    default:
      return `${code}: ${message}`;
  }
}
