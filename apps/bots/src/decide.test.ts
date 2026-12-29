import { describe, expect, it } from 'vitest';
import { v1 } from '@empires-online/protocol';

import {
  EMPTY_MEMORY,
  RAID_ASSAULT_FIELDS,
  chooseTarget,
  decide,
  depositTile,
  fieldFocus,
  marchStep,
  onRaidLoss,
  onRejected,
  rallyPoint,
  ramReserve,
  villagerCount,
  type Command,
  type Memory,
  type Raid,
} from './decide';
import {
  HILLS,
  HUMAN,
  ME,
  OTHER_BOT,
  botCity,
  building,
  city,
  stocks,
  terrain,
  unit,
  view,
} from './fixtures.test-helpers';
import { GUARD_RADIUS, PROFILES, colonyProfile } from './profiles';
import { createRng } from './random';

const NOW = 1_757_376_000_000;
const constructor = PROFILES.constructor;
const saqueador = PROFILES.saqueador;
const rng = () => createRng(42);

const types = (cs: readonly Command[]) => cs.map((c) => c.type);
/** Las pruebas de la partida, sin el comercio de SPEC-BOTS-TRADE de por medio. */
const solo = { contraHumanos: false, comercio: false } as const;

describe('regla 1: los aldeanos parados, a recolectar', () => {
  it('manda a cada aldeano parado a un bosque cercano, repartidos', () => {
    const v = view({ units: [unit({ id: 1 }), unit({ id: 2 })] });
    const { commands } = decide(v, constructor, EMPTY_MEMORY, NOW, rng());
    expect(commands).toEqual([
      { key: 'gather:1', type: 'unit.gather', unitId: 1, target: { x: 105, y: 100 }, resource: 'WOOD' },
      { key: 'gather:2', type: 'unit.gather', unitId: 2, target: { x: 106, y: 100 }, resource: 'WOOD' },
    ]);
  });

  it('no ordena nada a un aldeano que ya se mueve, trabaja o está guarnecido', () => {
    const v = view({
      units: [unit({ id: 1, status: 'MOVING' }), unit({ id: 2, status: 'WORKING' }), unit({ id: 3, garrisonCityId: 10 })],
    });
    expect(decide(v, constructor, EMPTY_MEMORY, NOW, rng()).commands).toEqual([]);
  });

  it('con piedra por debajo de la meta y una colina conocida, manda a uno a la piedra', () => {
    const v = view({ units: [unit({ id: 3 })], hills: HILLS, city: city({ population: 3 }) });
    const { commands, memory } = decide(v, constructor, EMPTY_MEMORY, NOW, rng());
    expect(commands[0]).toMatchObject({ type: 'unit.gather', unitId: 3, target: HILLS[0] });
    expect(memory.stoneUnits).toEqual([3]);
  });

  it('no pasa de un tercio de los aldeanos en la piedra', () => {
    const mem: Memory = { ...EMPTY_MEMORY, stoneUnits: [7] };
    const v = view({ units: [unit({ id: 3 })], hills: HILLS, city: city({ population: 3 }) });
    const { commands } = decide(v, constructor, mem, NOW, rng());
    expect(commands[0]).toMatchObject({ unitId: 3, target: { y: 100 } });
    expect((commands[0] as { target: { x: number } }).target.x).toBeLessThan(200);
  });

  it('no vuelve a un tile que el servidor rechazó hasta que caduque', () => {
    const mem: Memory = { ...EMPTY_MEMORY, badTiles: { '104,100': NOW + 1, '105,100': NOW + 1 } };
    const v = view({ units: [unit({ id: 4 })] });
    expect(decide(v, constructor, mem, NOW, rng()).commands[0]).toMatchObject({ target: { x: 106, y: 100 } });
  });
});

describe('RN-BOT-003: como mucho dos comandos por despertar', () => {
  it('con cinco aldeanos parados y madera de sobra sólo salen dos', () => {
    const v = view({
      units: [1, 2, 3, 4, 5].map((id) => unit({ id })),
      city: city({ stocks: stocks(1_000, 1_000), population: 9, populationLimit: 10 }),
    });
    expect(decide(v, constructor, EMPTY_MEMORY, NOW, rng()).commands).toHaveLength(2);
  });
});

describe('reglas 2 y 3: casas y aldeanos', () => {
  it('con la población al tope encarga una casa en el primer hueco', () => {
    const v = view({ city: city({ population: 10, populationLimit: 10, stocks: stocks(30) }) });
    expect(decide(v, constructor, EMPTY_MEMORY, NOW, rng()).commands).toEqual([
      { key: 'build:HOUSE', type: 'city.build', cityId: 10, building: 'HOUSE', tile: { x: 98, y: 98 } },
    ]);
  });

  it('no encarga otra casa mientras una está en obra', () => {
    const v = view({
      city: city({ population: 10, populationLimit: 10, stocks: stocks(100) }),
      buildings: [building({ id: 1, status: 'UNDER_CONSTRUCTION' })],
    });
    expect(types(decide(v, constructor, EMPTY_MEMORY, NOW, rng()).commands)).not.toContain('city.build');
  });

  it('el constructor deja libre el hueco del taller y el del mercado; el saqueador, sólo el del taller', () => {
    const seven = [
      [98, 98],
      [100, 98],
      [102, 98],
      [98, 100],
      [102, 100],
      [98, 102],
      [100, 102],
    ].map(([x, y], i) => building({ id: i + 1, x: x as number, y: y as number }));
    const v = view({ city: city({ population: 40, populationLimit: 40, stocks: stocks(100) }), buildings: seven });
    expect(types(decide(v, constructor, EMPTY_MEMORY, NOW, rng()).commands)).not.toContain('city.build');
    // Desde E29 el saqueador también elabora su bien, así que guarda el hueco del taller.
    expect(types(decide(v, saqueador, EMPTY_MEMORY, NOW, rng()).commands)).not.toContain('city.build');
    const withWorkshop = { ...v, buildings: [...seven.slice(1), building({ id: 1, type: 'WORKSHOP', x: 98, y: 98 })] };
    expect(types(decide(withWorkshop, saqueador, EMPTY_MEMORY, NOW, rng()).commands)).toContain('city.build');
    expect(types(decide(withWorkshop, constructor, EMPTY_MEMORY, NOW, rng()).commands)).not.toContain('city.build');
  });

  it('entrena aldeanos hasta los de su era y lleva la cuenta del presupuesto', () => {
    // 79 de madera: la casa (30) va antes que el aldeano (50), que ya no cabe.
    const v = view({ city: city({ population: 9, populationLimit: 10, stocks: stocks(79) }) });
    expect(types(decide(v, constructor, EMPTY_MEMORY, NOW, rng()).commands)).toEqual(['city.build']);
    const rich = view({ city: city({ population: 3, populationLimit: 10, stocks: stocks(80) }) });
    expect(decide(rich, constructor, EMPTY_MEMORY, NOW, rng()).commands).toEqual([
      { key: 'train:VILLAGER', type: 'city.train', cityId: 10, unitType: 'VILLAGER' },
    ]);
  });

  it('cuenta como aldeanos la población menos los militares que ve', () => {
    const v = view({ city: city({ population: 8 }), units: [unit({ id: 1, unitType: 'WARRIOR' })] });
    expect(villagerCount(v)).toBe(7);
  });
});

describe('RN-BOT-002: no envía lo que el HUD tendría deshabilitado', () => {
  it('no entrena mientras la ciudad entrena, ni avanza mientras entrena', () => {
    const v = view({
      city: city({ stocks: stocks(1_000, 1_000), production: { unitType: 'VILLAGER', completesAtMs: NOW + 1 } }),
    });
    const t = types(decide(v, constructor, EMPTY_MEMORY, NOW, rng()).commands);
    expect(t).not.toContain('city.train');
    expect(t).not.toContain('city.advance');
  });

  it('una orden rechazada no se repite hasta su enfriamiento', () => {
    const v = view({ city: city({ stocks: stocks(80) }) });
    const first = decide(v, constructor, EMPTY_MEMORY, NOW, rng()).commands[0] as Command;
    const mem = onRejected(EMPTY_MEMORY, first, 'INSUFFICIENT_RESOURCES', NOW, constructor);
    expect(first.key).toBe('train:VILLAGER');
    // Enfriado el aldeano, el despertar siguiente pasa a la regla siguiente (el guardia).
    const keys = (n: number) => decide(v, constructor, mem, n, rng()).commands.map((c) => c.key);
    expect(keys(NOW + 1_000)).not.toContain('train:VILLAGER');
    expect(keys(NOW + constructor.rejectCooldownMs)).toEqual(['train:VILLAGER']);
  });

  it('una colina sin ruta aparta la piedra entera y el aldeano va a la madera', () => {
    const v = view({ units: [unit({ id: 3 })], hills: HILLS, city: city({ population: 3 }) });
    const first = decide(v, constructor, EMPTY_MEMORY, NOW, rng());
    const cmd = first.commands[0] as Command;
    expect(cmd).toMatchObject({ type: 'unit.gather', resource: 'STONE' });
    const mem = onRejected(first.memory, cmd, 'PATH_TOO_LONG', NOW, constructor);
    expect(mem.stoneBlockedUntilMs).toBe(NOW + constructor.targetCooldownMs);
    const other = view({ units: [unit({ id: 4 })], hills: HILLS, city: city({ population: 3 }) });
    expect(decide(other, constructor, mem, NOW + 1, rng()).commands[0]).toMatchObject({ resource: 'WOOD', target: { y: 100 } });
  });

  it('un rechazo de recolección aparta el tile y saca al aldeano de la piedra', () => {
    const cmd: Command = { key: 'gather:3', type: 'unit.gather', unitId: 3, target: { x: 260, y: 100 }, resource: 'STONE' };
    const mem = onRejected({ ...EMPTY_MEMORY, stoneUnits: [3] }, cmd, 'PATH_TOO_LONG', NOW, constructor);
    expect(mem.badTiles['260,100']).toBe(NOW + constructor.targetCooldownMs);
    expect(mem.stoneUnits).toEqual([]);
  });
});

describe('reglas 4 a 7 del constructor', () => {
  const villagersDone = { population: 8, populationLimit: 15 };
  const NO_SITE = { ...EMPTY_MEMORY, foundNoSite: true };

  it('avanza a Bronce con 400 de madera y 200 de piedra', () => {
    const v = view({ city: city({ ...villagersDone, stocks: stocks(400, 200) }) });
    expect(decide(v, constructor, EMPTY_MEMORY, NOW, rng()).commands[0]).toEqual({
      key: 'advance',
      type: 'city.advance',
      cityId: 10,
    });
  });

  it('en Bronce: taller primero, y muralla sólo si sobra piedra', () => {
    const v = view({ city: city({ ...villagersDone, era: 'BRONZE_AGE', population: 12, stocks: stocks(400, 340) }) });
    // Sin sitio para fundar: la piedra de la segunda no se aparta (eso, en found.test.ts).
    const cs = decide(v, constructor, NO_SITE, NOW, rng()).commands;
    expect(cs[0]).toMatchObject({ type: 'city.build', building: 'WORKSHOP' });
    // Quedan 290 de piedra: no llega a 200 + 100 de reserva para la muralla.
    expect(cs.map((c) => (c.type === 'city.build' ? c.building : c.type))).not.toContain('WALL');
  });

  it('con taller elabora su bien, y con piedra de sobra levanta la muralla', () => {
    const v = view({
      city: city({ era: 'BRONZE_AGE', population: 12, populationLimit: 15, stocks: stocks(400, 400) }),
      buildings: [building({ id: 5, type: 'WORKSHOP' })],
    });
    expect(decide(v, constructor, NO_SITE, NOW, rng()).commands).toEqual([
      { key: 'craft', type: 'city.craft', cityId: 10 },
      { key: 'build:WALL', type: 'city.build', cityId: 10, building: 'WALL', tile: { x: 100, y: 100 } },
    ]);
  });

  it('investiga la primera tecnología que puede pagar y entrena sus dos guardias', () => {
    const v = view({ city: city({ population: 8, populationLimit: 15, stocks: stocks(399, 60) }) });
    const cs = decide(v, constructor, EMPTY_MEMORY, NOW, rng()).commands;
    expect(cs[0]).toEqual({ key: 'research:STONE_TOOLS', type: 'city.research', cityId: 10, technology: 'STONE_TOOLS' });
    expect(cs[1]).toMatchObject({ type: 'city.train', unitType: 'WARRIOR' });
  });
});

describe('RN-BOT-004: a quién ataca un saqueador', () => {
  const human = city({ id: 30, ownerPlayerId: HUMAN, name: 'smoke_runnerpolis', centerX: 110, centerY: 100 });

  it('sin --contra-humanos, sólo ciudades de bots, aunque haya una humana más cerca', () => {
    const v = view({ foreignCities: [human], botCities: [botCity()] });
    expect(chooseTarget(v, EMPTY_MEMORY, NOW, false, rng())?.cityId).toBe(20);
  });

  it('sin bots, nadie', () => {
    const v = view({ foreignCities: [human] });
    expect(chooseTarget(v, EMPTY_MEMORY, NOW, false, rng())).toBeNull();
  });

  it('una entrada del directorio que no es de un bot no se elige', () => {
    const v = view({ botCities: [botCity({ name: 'smoke_victimpolis' })] });
    expect(chooseTarget(v, EMPTY_MEMORY, NOW, false, rng())).toBeNull();
  });

  it('con --contra-humanos, también la humana, y gana la más cercana', () => {
    const v = view({ foreignCities: [human], botCities: [botCity()] });
    expect(chooseTarget(v, EMPTY_MEMORY, NOW, true, rng())?.cityId).toBe(30);
  });

  it('nunca su propia ciudad, ni una protegida o en enfriamiento', () => {
    const v = view({
      foreignCities: [city({ id: 20, ownerPlayerId: OTHER_BOT, name: 'bot_constructor_2polis', presenceState: 'PROTECTED' })],
      botCities: [botCity({ playerId: ME, cityId: 10, name: 'bot_constructor_1polis' }), botCity(), botCity({ playerId: 'x', cityId: 21, name: 'bot_saqueador_9polis', centerX: 300 })],
    });
    expect(chooseTarget(v, EMPTY_MEMORY, NOW, false, rng())?.cityId).toBe(21);
    expect(chooseTarget(v, { ...EMPTY_MEMORY, targetCooldowns: { 21: NOW + 1 } }, NOW, false, rng())).toBeNull();
  });
});

describe('RN-BOT-005: la misma semilla y el mismo espejo dan los mismos comandos', () => {
  it('dos decisiones con la misma semilla son idénticas', () => {
    const v = view({
      units: [1, 2, 3].map((id) => unit({ id, unitType: 'WARRIOR', hp: 60, maxHp: 60 })),
      city: city({ name: 'bot_saqueador_1polis', population: 7, stocks: stocks(500, 100) }),
      botCities: [botCity(), botCity({ playerId: 'y', cityId: 22, centerX: 60 })],
    });
    const a = decide(v, saqueador, EMPTY_MEMORY, NOW, createRng(7));
    const b = decide(v, saqueador, EMPTY_MEMORY, NOW, createRng(7));
    expect(a).toEqual(b);
  });
});

describe('el saqueo', () => {
  const warriors = [1, 2, 3].map((id) => unit({ id, unitType: 'WARRIOR', hp: 60, maxHp: 60 }));
  const base = { city: city({ name: 'bot_saqueador_1polis', population: 4, populationLimit: 5, stocks: stocks(0) }) };

  it('RN-BOT-012: con tres guerreros parados en casa sale una partida, primero al punto de reunión', () => {
    const v = view({ ...base, units: warriors, botCities: [botCity()] });
    const { commands, memory } = decide(v, saqueador, EMPTY_MEMORY, NOW, rng(), solo);
    // A 16 tiles del blanco (140,100), en la línea hacia casa (100,100).
    expect(commands).toEqual([
      { key: 'raid:march:1:124,100', type: 'unit.move', unitId: 1, target: { x: 124, y: 100 } },
      { key: 'raid:march:2:124,100', type: 'unit.move', unitId: 2, target: { x: 124, y: 100 } },
    ]);
    expect(memory.raid).toMatchObject({
      targetCityId: 20,
      warriors: [1, 2, 3],
      ordered: [1, 2],
      phase: 'march',
      rally: { x: 124, y: 100 },
      rallyAtMs: null,
    });
    expect(fieldFocus(memory)).toEqual({ x: 124, y: 100 });

    // El despertar siguiente manda al tercero aunque los dos primeros ya caminen (lo
    // encontró la prueba en vivo del 2026-11-21: esperaba a que se pararan); desde
    // ahí corre el plazo de reunión.
    const walkingFirst = view({
      ...base,
      units: [unit({ id: 1, unitType: 'WARRIOR', status: 'MOVING' }), unit({ id: 2, unitType: 'WARRIOR', status: 'MOVING' }),
        unit({ id: 3, unitType: 'WARRIOR' })],
      botCities: [botCity()],
    });
    const next = decide(walkingFirst, saqueador, memory, NOW + 2_000, rng(), solo);
    expect(next.commands[0]).toEqual({ key: 'raid:march:3:124,100', type: 'unit.move', unitId: 3, target: { x: 124, y: 100 } });
    expect(next.memory.raid).toMatchObject({ ordered: [1, 2, 3], rallyAtMs: NOW + 2_000 });

    // Mientras alguno camina, nadie saquea.
    const walking = view({
      ...base,
      units: [unit({ id: 1, unitType: 'WARRIOR', x: 124, y: 100 }), unit({ id: 2, unitType: 'WARRIOR', x: 124, y: 101 }),
        unit({ id: 3, unitType: 'WARRIOR', x: 115, y: 100, status: 'MOVING' })],
    });
    expect(decide(walking, saqueador, next.memory, NOW + 20_000, rng(), solo).commands.some((c) => c.type === 'unit.pillage')).toBe(false);

    // Reunidos los tres: la orden de saquear a todos, sin intercalar nada.
    const gathered = view({
      ...base,
      units: [1, 2, 3].map((id) => unit({ id, unitType: 'WARRIOR', x: 124, y: 99 + id })),
      city: city({ name: 'bot_saqueador_1polis', population: 4, populationLimit: 5, stocks: stocks(500) }),
    });
    const strike = decide(gathered, saqueador, next.memory, NOW + 30_000, rng(), solo);
    expect(strike.commands).toEqual([
      { key: 'raid:pillage:1', type: 'unit.pillage', unitId: 1, cityId: 20 },
      { key: 'raid:pillage:2', type: 'unit.pillage', unitId: 2, cityId: 20 },
    ]);
    expect(strike.memory.raid).toMatchObject({ phase: 'strike', gathered: 3, rallyWaitMs: 28_000 });
    expect(fieldFocus(strike.memory)).toEqual({ x: 140, y: 100 });
    // El despertar siguiente, el tercero.
    const withVillager = view({ ...gathered, units: [...gathered.units, unit({ id: 9 })] });
    const third = decide(withVillager, saqueador, strike.memory, NOW + 32_000, rng(), solo);
    expect(third.commands[0]).toEqual({ key: 'raid:pillage:3', type: 'unit.pillage', unitId: 3, cityId: 20 });
    // Si la orden del tercero está en enfriamiento, nada se intercala mientras tanto:
    // ni el aldeano parado recibe la suya.
    const cooling = { ...strike.memory, cooldowns: { 'raid:pillage:3': NOW + 40_000 } };
    expect(decide(withVillager, saqueador, cooling, NOW + 32_000, rng(), solo).commands).toEqual([]);
  });

  it('RN-BOT-012: vencido el plazo de reunión, sale con los que haya si son bastantes; si no, vuelve', () => {
    const four = [1, 2, 3, 4];
    const mem = { ...EMPTY_MEMORY, raid: raid({ phase: 'march', warriors: four, size: 4, ordered: four, waypoint: { x: 124, y: 100 },
      rallyAtMs: NOW }) };
    const late = NOW + saqueador.rallyTimeoutMs + 1;
    const three = view({
      ...base,
      units: [...[1, 2, 3].map((id) => unit({ id, unitType: 'WARRIOR', x: 124, y: 100 })),
        unit({ id: 4, unitType: 'WARRIOR', x: 110, y: 100 })],
    });
    expect(decide(three, saqueador, mem, NOW + 10_000, rng(), solo).memory.raid?.phase).toBe('march');
    const out = decide(three, saqueador, mem, late, rng(), solo);
    expect(out.memory.raid).toMatchObject({ phase: 'strike', gathered: 3 });
    expect(types(out.commands)).toEqual(['unit.pillage', 'unit.pillage']);

    const two = view({
      ...base,
      units: [...[1, 2].map((id) => unit({ id, unitType: 'WARRIOR', x: 124, y: 100 })),
        ...[3, 4].map((id) => unit({ id, unitType: 'WARRIOR', x: 110, y: 100 }))],
    });
    const back = decide(two, saqueador, mem, late, rng(), solo);
    expect(back.memory.raid?.phase).toBe('march');
    expect(back.commands.some((c) => c.type === 'unit.pillage')).toBe(false);
    // Al despertar siguiente, la partida vencida vuelve a casa.
    const home = decide(two, saqueador, back.memory, late + 2_000, rng(), solo);
    expect(home.commands.every((c) => c.key.startsWith('raid:home:'))).toBe(true);
  });

  it('sin partida, los guerreros parados lejos de casa vuelven (varados al parar el proceso)', () => {
    // Lo encontró la prueba en vivo del 2026-11-20: los seis guerreros de una
    // partida cortada por el fin de la ejecución anterior se quedaron a 50 tiles,
    // fuera del radio de casa; con el máximo de guerreros ya cubierto, el
    // saqueador ni entrenaba ni salía.
    const stranded = [1, 2, 3].map((id) => unit({ id, unitType: 'WARRIOR', x: 150, y: 120 + id }));
    const v = view({ ...base, units: stranded, botCities: [botCity()] });
    const home = depositTile(v.city, v.terrainAt);
    const { commands, memory } = decide(v, saqueador, EMPTY_MEMORY, NOW, rng(), solo);
    expect(memory.raid).toBeNull();
    expect(commands).toEqual([
      { key: 'raid:recall:1', type: 'unit.move', unitId: 1, target: home },
      { key: 'raid:recall:2', type: 'unit.move', unitId: 2, target: home },
    ]);

    // Si el servidor rechaza la vuelta (sin ruta, o un destino que no se pisa),
    // la siguiente va por tramos de la marcha, y cada rechazo desplaza el tramo.
    const far = view({ ...base, units: [unit({ id: 1, unitType: 'WARRIOR', x: 300, y: 100 })], botCities: [botCity()] });
    const farHome = depositTile(far.city, far.terrainAt);
    const first = decide(far, saqueador, EMPTY_MEMORY, NOW, rng(), solo);
    const recall = first.commands[0] as Command;
    expect(recall).toEqual({ key: 'raid:recall:1', type: 'unit.move', unitId: 1, target: farHome });
    let mem = onRejected(first.memory, recall, 'PATH_TOO_LONG', NOW, saqueador);
    const second = decide(far, saqueador, mem, NOW + 2_000, rng(), solo);
    expect(second.commands[0]).toMatchObject({ key: 'raid:recall:1', target: marchStep({ x: 300, y: 100 }, farHome, 0) });
    mem = onRejected(second.memory, second.commands[0] as Command, 'TARGET_NOT_WALKABLE', NOW + 2_000, saqueador);
    const third = decide(far, saqueador, mem, NOW + 4_000, rng(), solo);
    expect(third.commands[0]).toMatchObject({ key: 'raid:recall:1', target: marchStep({ x: 300, y: 100 }, farHome, 1) });
    expect(marchStep({ x: 300, y: 100 }, farHome, 1)).not.toEqual(marchStep({ x: 300, y: 100 }, farHome, 0));

    // En casa, la cuenta de rechazos se olvida.
    const back = view({ ...base, units: [unit({ id: 1, unitType: 'WARRIOR' })], botCities: [botCity()] });
    expect(decide(back, saqueador, third.memory, NOW + 6_000, rng(), solo).memory.recallTries).toEqual({});
  });

  it('con menos de tres, o en la espera tras una derrota, no sale', () => {
    const two = view({ ...base, units: warriors.slice(0, 2), botCities: [botCity()] });
    expect(decide(two, saqueador, EMPTY_MEMORY, NOW, rng(), solo).memory.raid).toBeNull();
    const three = view({ ...base, units: warriors, botCities: [botCity()] });
    expect(decide(three, saqueador, { ...EMPTY_MEMORY, raidWaitUntilMs: NOW + 1 }, NOW, rng(), solo).memory.raid).toBeNull();
  });

  const raid = (over: Partial<Raid> = {}): Raid => ({
    targetCityId: 20,
    targetName: 'bot_constructor_2polis',
    target: { x: 140, y: 100 },
    warriors: [1, 2, 3],
    startedAtMs: NOW,
    phase: 'strike',
    ordered: [1, 2, 3],
    waypoint: null,
    waypointTries: 0,
    lost: 0,
    size: 3,
    departed: true,
    rally: { x: 124, y: 100 },
    rallyAtMs: null,
    gathered: 0,
    rallyWaitMs: 0,
    ...RAID_ASSAULT_FIELDS,
    ...over,
  });

  it('un blanco lejano: marcha por tramos de 48 tiles hacia el punto de reunión', () => {
    const far = { x: 300, y: 100 };
    const v = view({ ...base, units: warriors, botCities: [botCity({ centerX: far.x })] });
    const { commands, memory } = decide(v, saqueador, EMPTY_MEMORY, NOW, rng(), solo);
    expect(memory.raid?.rally).toEqual({ x: 284, y: 100 });
    expect(memory.raid?.waypoint).toEqual({ x: 152, y: 100 });
    expect(commands).toEqual([
      { key: 'raid:march:1:152,100', type: 'unit.move', unitId: 1, target: { x: 152, y: 100 } },
      { key: 'raid:march:2:152,100', type: 'unit.move', unitId: 2, target: { x: 152, y: 100 } },
    ]);
    expect(fieldFocus(memory)).toEqual({ x: 152, y: 100 });
  });

  it('un último tramo desplazado lejos en espiral también es el del punto de reunión: no se repite sin fin', () => {
    // La pasada en vivo de E32 (bots/runs/…-34.jsonl): el punto de reunión no se pisaba,
    // el espiral lo desplazó 9 tiles (26 intentos) y, con los tres ya allí, el bot
    // mandaba en cada despertar el mismo raid:march, que el servidor aceptaba con
    // movementId 0 (ya estaban en el tile).
    const at = marchStep({ x: 124, y: 100 }, { x: 124, y: 100 }, 26);
    expect(at).toEqual({ x: 115, y: 91 });
    const march = raid({ phase: 'march', ordered: [], waypoint: at, waypointTries: 26, departed: false });
    const ordering = decide(view({ ...base, units: warriors }), saqueador, { ...EMPTY_MEMORY, raid: march }, NOW, rng(), solo);
    const ordered = decide(view({ ...base, units: warriors }), saqueador, ordering.memory, NOW + 2_000, rng(), solo);
    // Dada la orden a los tres, corre el plazo de reunión.
    expect(ordered.memory.raid).toMatchObject({ ordered: [1, 2, 3], rallyAtMs: NOW + 2_000 });

    const there = view({ ...base, units: [1, 2, 3].map((id) => unit({ id, unitType: 'WARRIOR', hp: 60, maxHp: 60, ...at })) });
    const next = decide(there, saqueador, ordered.memory, NOW + 30_000, rng(), solo);
    expect(next.commands.some((c) => c.key.startsWith('raid:march:'))).toBe(false);
    expect(next.memory.raid).toMatchObject({ phase: 'strike', gathered: 3 });
    expect(types(next.commands)).toEqual(['unit.pillage', 'unit.pillage']);
  });

  it('sin ruta desde el punto de reunión, el blanco se enfría y la partida vuelve', () => {
    const pillage: Command = { key: 'raid:pillage:1', type: 'unit.pillage', unitId: 1, cityId: 20 };
    const mem = onRejected({ ...EMPTY_MEMORY, raid: raid({ ordered: [1] }) }, pillage, 'PATH_TOO_LONG', NOW, saqueador);
    expect(mem.targetCooldowns[20]).toBe(NOW + saqueador.targetCooldownMs);
    expect(NOW - (mem.raid as Raid).startedAtMs).toBeGreaterThan(saqueador.raidTimeoutMs);
  });

  it('el punto de reunión evita el agua y la montaña', () => {
    const water = (x: number, y: number) => (x === 124 && y === 100 ? 3 : 0);
    expect(rallyPoint({ x: 140, y: 100 }, { x: 100, y: 100 }, 16, water)).toEqual({ x: 123, y: 99 });
    expect(rallyPoint({ x: 140, y: 100 }, { x: 130, y: 100 }, 16, terrain())).toEqual({ x: 130, y: 100 });
  });

  it('con la carga llena, a casa; sin carga junto a la víctima, a derribar una casa', () => {
    const units = [
      unit({ id: 1, unitType: 'WARRIOR', x: 138, y: 100, carrying: 20 }),
      unit({ id: 2, unitType: 'WARRIOR', x: 138, y: 101, carrying: 5 }),
      unit({ id: 3, unitType: 'WARRIOR', x: 138, y: 102, status: 'ATTACKING' }),
    ];
    const v = view({
      ...base,
      units,
      foreignBuildings: [building({ id: 77, cityId: 20, x: 139, y: 99 })],
      terrainAt: terrain(),
    });
    const { commands } = decide(v, saqueador, { ...EMPTY_MEMORY, raid: raid() }, NOW, rng(), solo);
    expect(commands).toEqual([
      { key: 'raid:home:1', type: 'unit.move', unitId: 1, target: depositTile(base.city, terrain()) },
      { key: 'raid:demolish:2', type: 'unit.demolish', unitId: 2, buildingId: 77 },
    ]);

    // RN-COMBAT-040: tras responder, el saqueador queda parado sin la carga llena y
    // no reanuda solo. Si el almacén de la víctima sigue por encima del suelo, el bot
    // vuelve a ordenar el saqueo en el despertar siguiente.
    const victim = city({ id: 20, ownerPlayerId: OTHER_BOT, name: 'bot_constructor_2polis', centerX: 140, stocks: stocks(300) });
    const again = decide({ ...v, foreignCities: [victim] }, saqueador, { ...EMPTY_MEMORY, raid: raid() }, NOW, rng(), solo);
    expect(again.commands[1]).toEqual({ key: 'raid:pillage:2', type: 'unit.pillage', unitId: 2, cityId: 20 });
    const floor = { ...victim, stocks: stocks(50) };
    const done = decide({ ...v, foreignCities: [floor] }, saqueador, { ...EMPTY_MEMORY, raid: raid() }, NOW, rng(), solo);
    expect(done.commands[1]).toMatchObject({ type: 'unit.demolish', unitId: 2 });
  });

  it('termina cuando todos vuelven a casa; si murió más de la mitad, espera', () => {
    const home = [unit({ id: 1, unitType: 'WARRIOR' })];
    const v = view({ ...base, units: home });
    const lost = onRaidLoss(onRaidLoss({ ...EMPTY_MEMORY, raid: raid() }, 2), 3);
    expect(lost.raid).toMatchObject({ warriors: [1], lost: 2 });
    const { memory } = decide(v, saqueador, lost, NOW + 5_000, rng(), solo);
    expect(memory.raid).toBeNull();
    expect(memory.raidWaitUntilMs).toBe(NOW + 5_000 + saqueador.defeatWaitMs);
  });

  it('la vuelta a casa de una partida lejana va por tramos si el servidor rechaza la recta', () => {
    // Lo encontró la ejecución larga del 2026-11-22: una partida a 375 tiles de casa
    // pedía la vuelta en línea recta, el servidor la rechazaba (PATH_TOO_LONG) y la
    // partida no terminaba nunca (652 rechazos en dos horas).
    const far = [unit({ id: 1, unitType: 'WARRIOR', x: 470, y: 100, carrying: 20 })];
    const v = view({ ...base, units: far, terrainAt: terrain() });
    const home = depositTile(base.city, terrain());
    const mem = { ...EMPTY_MEMORY, raid: raid({ warriors: [1], ordered: [1], size: 1, target: { x: 472, y: 100 } }) };
    const first = decide(v, saqueador, mem, NOW, rng(), solo);
    const back = first.commands[0] as Command;
    expect(back).toEqual({ key: 'raid:home:1', type: 'unit.move', unitId: 1, target: home });
    const after = onRejected(first.memory, back, 'PATH_TOO_LONG', NOW, saqueador);
    expect(after.cooldowns[back.key]).toBeUndefined();
    const second = decide(v, saqueador, after, NOW + 2_000, rng(), solo);
    expect(second.commands[0]).toEqual({ key: 'raid:home:1', type: 'unit.move', unitId: 1, target: marchStep({ x: 470, y: 100 }, home, 0) });
  });

  it('un tramo de vuelta que acaba fuera de la vista: la campaña va a mirar donde se dejó a cada uno', () => {
    // La pasada corta de E32 del 2026-11-24: la partida volvía por tramos desde 70,149,
    // el primero acabó en 106,247, fuera de la vista de casa y de la del blanco, y el
    // bot, sin verlos, no les dio el tramo siguiente: la partida no terminaba nunca.
    const leg = { x: 106, y: 247 };
    const movement = { movementId: 7, path: [{ x: 75, y: 160, tMs: NOW }, { ...leg, tMs: NOW + 60_000 }], startTimeMs: NOW,
      arrivalTimeMs: NOW + 60_000, target: leg };
    const walking = [1, 2].map((id) => unit({ id, unitType: 'WARRIOR', x: 75, y: 160, carrying: 20, status: 'MOVING', movement }));
    const target = { x: 70, y: 149 };
    const mem = { ...EMPTY_MEMORY, raid: raid({ warriors: [1, 2], ordered: [1, 2], size: 2, target }) };
    const seen = decide(view({ ...base, units: walking, terrainAt: terrain() }), saqueador, mem, NOW, rng(), solo);
    expect(fieldFocus(seen.memory)).toEqual(target);
    // Salen de la vista (entity.despawn OUT_OF_INTEREST): la campaña va al final de su tramo.
    const gone = decide(view({ ...base, units: [], terrainAt: terrain() }), saqueador, seen.memory, NOW + 30_000, rng(), solo);
    expect(gone.commands).toEqual([]);
    expect(fieldFocus(gone.memory)).toEqual(leg);
    // Allí los ve parados y les da el tramo siguiente; mientras los ve, la vista no se mueve.
    const idle = [1, 2].map((id) => unit({ id, unitType: 'WARRIOR', ...leg, carrying: 20 }));
    const there = decide(view({ ...base, units: idle, terrainAt: terrain() }), saqueador, gone.memory, NOW + 70_000, rng(), solo);
    expect(there.commands.map((c) => c.key)).toEqual(['raid:home:1', 'raid:home:2']);
    expect(fieldFocus(there.memory)).toEqual(leg);
  });

  it('un blanco protegido se enfría y la partida vuelve', () => {
    const pillage: Command = { key: 'raid:pillage:1', type: 'unit.pillage', unitId: 1, cityId: 20 };
    const mem = onRejected({ ...EMPTY_MEMORY, raid: raid() }, pillage, 'CITY_PROTECTED', NOW, saqueador);
    expect(mem.targetCooldowns[20]).toBe(NOW + saqueador.targetCooldownMs);
    const away = [1, 2, 3].map((id) => unit({ id, unitType: 'WARRIOR', x: 120, y: 100 }));
    const { commands } = decide(view({ ...base, units: away }), saqueador, mem, NOW, rng(), solo);
    expect(commands.every((c) => c.type === 'unit.move' && c.key.startsWith('raid:home:'))).toBe(true);
  });
});

describe('ayudantes', () => {
  it('el depósito es el primer tile transitable del anillo, en el orden del servidor', () => {
    const water = (x: number, y: number) => (x === 104 && y === 100 ? 3 : 0);
    expect(depositTile(city(), () => 0)).toEqual({ x: 104, y: 100 });
    expect(depositTile(city(), water)).toEqual({ x: 96, y: 100 });
  });

  it('SPEC-CITY-SCALE: el punto junto a un blanco nunca cae en su bloque, aunque lo de alrededor no se pise', () => {
    const target = { x: 140, y: 100 };
    for (const home of [{ x: 100, y: 100 }, { x: 180, y: 130 }, { x: 140, y: 60 }]) {
      const base = rallyPoint(target, home, v1.CITY_LAYOUT.spawnRadius + 1, () => 0);
      expect(v1.inUrbanBlock(base.x - target.x, base.y - target.y)).toBe(false);
      // Con todo a un tile de la base bajo el agua, salvo hacia la ciudad.
      const water = (x: number, y: number) => (v1.inUrbanBlock(x - target.x, y - target.y) || Math.max(Math.abs(x - base.x), Math.abs(y - base.y)) > 3 ? 0 : 3);
      const moved = rallyPoint(target, home, v1.CITY_LAYOUT.spawnRadius + 1, water);
      expect(v1.inUrbanBlock(moved.x - target.x, moved.y - target.y), JSON.stringify(moved)).toBe(false);
    }
  });

  it('un tramo de marcha no pasa de 48 tiles y se desplaza al reintentar', () => {
    expect(marchStep({ x: 0, y: 0 }, { x: 200, y: 100 })).toEqual({ x: 48, y: 24 });
    expect(marchStep({ x: 0, y: 0 }, { x: 10, y: 0 })).toEqual({ x: 10, y: 0 });
    expect(marchStep({ x: 0, y: 0 }, { x: 200, y: 0 }, 1)).toEqual({ x: 50, y: 0 });
  });
});

describe('el saqueo: plazos y tramos rechazados', () => {
  const base = { city: city({ name: 'bot_saqueador_1polis', population: 4, populationLimit: 5, stocks: stocks(0) }) };
  const raid = (over: Partial<Raid> = {}): Raid => ({
    targetCityId: 20,
    targetName: 'bot_constructor_2polis',
    target: { x: 140, y: 100 },
    warriors: [1, 2],
    startedAtMs: NOW,
    phase: 'march',
    ordered: [],
    waypoint: { x: 130, y: 100 },
    waypointTries: 0,
    lost: 0,
    size: 2,
    departed: true,
    rally: { x: 124, y: 100 },
    rallyAtMs: null,
    gathered: 0,
    rallyWaitMs: 0,
    ...RAID_ASSAULT_FIELDS,
    ...over,
  });

  it('vencido el plazo, todos vuelven a casa aunque no tuvieran orden en este tramo', () => {
    const away = [1, 2].map((id) => unit({ id, unitType: 'WARRIOR', x: 125, y: 100 }));
    const v = view({ ...base, units: away, terrainAt: terrain() });
    const late = NOW + saqueador.raidTimeoutMs + 1;
    const { commands } = decide(v, saqueador, { ...EMPTY_MEMORY, raid: raid() }, late, rng(), solo);
    const home = depositTile(base.city, terrain());
    expect(commands).toEqual([
      { key: 'raid:home:1', type: 'unit.move', unitId: 1, target: home },
      { key: 'raid:home:2', type: 'unit.move', unitId: 2, target: home },
    ]);
  });

  it('el punto de reunión que la vista descubre que no se pisa se vuelve a elegir y los rechazos empiezan de cero', () => {
    // La pasada 5 de E32 (2026-11-24): hacia `_2_e30` el punto de reunión caía en un
    // tile que no se pisa y que no se conocía al salir; la marcha gastaba 26 rechazos
    // TARGET_NOT_WALKABLE cada vez desplazándolo en espiral.
    const water = (x: number, y: number) => (x === 124 && y === 100 ? 3 : 0);
    const near = [1, 2].map((id) => unit({ id, unitType: 'WARRIOR', x: 110, y: 100 }));
    const mem = { ...EMPTY_MEMORY, raid: raid({ waypoint: null, waypointTries: 5, rallyAtMs: NOW }) };
    const { commands, memory } = decide(view({ ...base, units: near, terrainAt: water }), saqueador, mem, NOW, rng(), solo);
    const rally = rallyPoint({ x: 140, y: 100 }, { x: 100, y: 100 }, 16, water);
    expect(rally).toEqual({ x: 123, y: 99 });
    expect(memory.raid).toMatchObject({ rally, waypointTries: 0, rallyAtMs: NOW, waypoint: rally });
    expect(commands[0]).toEqual({ key: 'raid:march:1:123,99', type: 'unit.move', unitId: 1, target: rally });
    // Con el terreno aún sin conocer, el punto de reunión no cambia.
    const unknown = () => undefined;
    const kept = decide(view({ ...base, units: near, terrainAt: unknown }), saqueador, mem, NOW, rng(), solo);
    expect(kept.memory.raid).toMatchObject({ rally: { x: 124, y: 100 }, waypointTries: 5 });
  });

  it('un tramo que no se puede pisar se desplaza en espiral y no se enfría', () => {
    const cmd: Command = { key: 'raid:march:1:130,100', type: 'unit.move', unitId: 1, target: { x: 130, y: 100 } };
    const mem = onRejected({ ...EMPTY_MEMORY, raid: raid({ ordered: [1] }) }, cmd, 'TARGET_NOT_WALKABLE', NOW, saqueador);
    expect(mem.raid).toMatchObject({ waypoint: null, ordered: [], waypointTries: 1 });
    expect(mem.cooldowns[cmd.key]).toBeUndefined();
    expect(fieldFocus({ ...EMPTY_MEMORY, raid: null })).toBeNull();
  });
});

describe('RN-BOT-027: la reserva de los arietes (SPEC-BOTS-RAM-STONE §4.1)', () => {
  // El saqueador en Castillos, con los militares y los arietes completos en casa, el taller
  // hecho y sus pieles por debajo de `craftCap`: lo único que le queda es elaborar.
  const army = [
    ...[1, 2, 3, 4, 7, 8].map((id) => unit({ id, unitType: 'WARRIOR', hp: 60, maxHp: 60 })),
    unit({ id: 5, unitType: 'RAM', hp: 250, maxHp: 250 }),
    unit({ id: 6, unitType: 'RAM', hp: 250, maxHp: 250 }),
  ];
  const raider = (era: string, stone: number, extra: Partial<ReturnType<typeof stocks>> = {}) =>
    view({
      city: city({
        name: 'bot_saqueador_1polis',
        civilization: 'NORSE',
        era,
        population: 18,
        populationLimit: 40,
        stocks: stocks(1_000, stone, { FURS: 30, ...extra }),
      }),
      buildings: [building({ id: 61, type: 'WORKSHOP', x: 98, y: 98 })],
      units: army,
    });

  it('lo que cuestan assaultRams arietes, desde Hierro, como mucho lo que tiene', () => {
    const iron = { era: 'IRON_AGE', civilization: 'NORSE', stocks: stocks(1_000, 100) };
    expect(ramReserve(saqueador, iron)).toEqual({ WOOD: 300, STONE: 100 });
    expect(ramReserve(saqueador, { ...iron, stocks: stocks(1_000, 900) })).toEqual({ WOOD: 300, STONE: 150 });
    expect(ramReserve(saqueador, { ...iron, era: 'BRONZE_AGE' })).toEqual({});
    // Ni el constructor ni la colonia del saqueador asaltan.
    expect(ramReserve(constructor, iron)).toEqual({});
    expect(ramReserve(colonyProfile(saqueador), iron)).toEqual({});
  });

  it('no elabora si le dejaría por debajo; por encima, sí', () => {
    // 160 − 15 = 145 < 150: en la larga de E43 elaboraba así hasta quedarse sin piedra.
    expect(types(decide(raider('CASTLE_AGE', 160), saqueador, EMPTY_MEMORY, NOW, rng(), solo).commands)).not.toContain('city.craft');
    expect(decide(raider('CASTLE_AGE', 165), saqueador, EMPTY_MEMORY, NOW, rng(), solo).commands).toContainEqual(
      { key: 'craft', type: 'city.craft', cityId: 10 },
    );
    // Antes de Hierro no hay reserva: elabora con lo justo.
    expect(types(decide(raider('BRONZE_AGE', 15), saqueador, EMPTY_MEMORY, NOW, rng(), solo).commands)).toContain('city.craft');
  });

  it('el ariete y el avance de era sí la gastan', () => {
    const noRams = raider('IRON_AGE', 75);
    const v = { ...noRams, units: army.filter((u) => u.unitType !== 'RAM') };
    expect(decide(v, saqueador, EMPTY_MEMORY, NOW, rng(), solo).commands).toContainEqual(
      expect.objectContaining({ type: 'city.train', unitType: 'RAM' }),
    );
    // A Castillos: 1 600 de madera, 800 de piedra y 120 bienes ajenos, sin esperar a la reserva.
    const ready = raider('IRON_AGE', 800, { WOOD: 1_600, SILK: 120 });
    expect(types(decide(ready, saqueador, EMPTY_MEMORY, NOW, rng(), solo).commands)).toContain('city.advance');
  });
});

describe('la defensa del constructor (SPEC-BOTS-DEFENSE §4)', () => {
  // Sin buscar sitio para fundar: no es lo que se prueba y barre el anillo entero.
  const CALM: Memory = { ...EMPTY_MEMORY, foundNoSite: true, foundSearchAtMs: NOW + 3_600_000 };
  const guard = (id: number, over: Partial<ReturnType<typeof unit>> = {}) =>
    unit({ id, unitType: 'WARRIOR', hp: 60, maxHp: 60, x: 105, y: 100, ...over });
  const castle = (over: Parameters<typeof city>[0] = {}) =>
    city({ era: 'CASTLE_AGE', population: 22, populationLimit: 60, stocks: stocks(5_000, 5_000), ...over });
  const assault = { playerId: OTHER_BOT, unitId: 900, startedAtMs: NOW, endsAtMs: NOW + 900_000 };
  const trainsGuard = (cs: readonly Command[]) => cs.some((c) => c.type === 'city.train' && c.unitType === 'WARRIOR');
  const of = <T extends Command['type']>(cs: readonly Command[], type: T) =>
    cs.filter((c): c is Extract<Command, { type: T }> => c.type === type);

  it('RN-BOT-029: los guardias van por era, y la colonia y el saqueador no tienen', () => {
    expect(constructor.guardsByEra).toEqual({ STONE_AGE: 2, BRONZE_AGE: 3, IRON_AGE: 4, CASTLE_AGE: 6 });
    expect(colonyProfile(constructor).guardsByEra).toEqual({});
    expect(saqueador.guardsByEra).toEqual({});
    for (const [era, n] of Object.entries(constructor.guardsByEra)) {
      const guards = (k: number) => Array.from({ length: k }, (_, i) => guard(i + 1, { y: 98 + i }));
      // Con la ciudad en alarma el entrenamiento va primero: se ve el número sin las demás reglas.
      const at = (k: number) =>
        decide(
          view({ city: castle({ era, population: 22 + k, besiegedAtMs: NOW }), units: guards(k) }),
          constructor,
          CALM,
          NOW,
          rng(),
          solo,
        ).commands;
      expect(trainsGuard(at(n - 1))).toBe(true);
      expect(trainsGuard(at(n))).toBe(false);
    }
  });

  it('RN-BOT-030: el guardia parado fuera del radio va a un tile dentro de él, cada uno al suyo', () => {
    const v = view({ city: castle(), units: [guard(1, { x: 82, y: 98 }), guard(2, { x: 82, y: 98 })] });
    const moves = of(decide(v, constructor, CALM, NOW, rng(), solo).commands, 'unit.move');
    expect(moves.map((m) => m.unitId)).toEqual([1, 2]);
    for (const m of moves) {
      const d = Math.max(Math.abs(m.target.x - 100), Math.abs(m.target.y - 100));
      // Fuera del bloque (3) y del anillo (4), dentro del radio de respuesta (6).
      expect(d).toBeGreaterThan(v1.CITY_LAYOUT.spawnRadius);
      expect(d).toBeLessThanOrEqual(GUARD_RADIUS);
    }
    expect(moves[0]?.target).not.toEqual(moves[1]?.target);
  });

  it('RN-BOT-030: no toca al que está en su puesto, pelea, camina, está guarnecido o es un varado', () => {
    const posted = (u: ReturnType<typeof guard>, memory: Memory = CALM) =>
      decide(view({ city: castle(), units: [u] }), constructor, memory, NOW, rng(), solo).commands.filter((c) => c.key.startsWith('post:'));
    expect(posted(guard(1, { x: 106, y: 100 }))).toEqual([]);
    expect(posted(guard(1, { x: 107, y: 100 }))).toHaveLength(1);
    expect(posted(guard(1, { x: 82, status: 'ATTACKING' }))).toEqual([]);
    expect(posted(guard(1, { x: 82, status: 'MOVING' }))).toEqual([]);
    expect(posted(guard(1, { x: 82, garrisonCityId: 10 }))).toEqual([]);
    // A 18 tiles, dentro de lo que la regla mira: lo suelta la vuelta de los varados, no el puesto.
    const stray = { unitId: 1, at: { x: 82, y: 100 }, untilMs: NOW + 60_000, tries: 0, seenAtMs: NOW };
    expect(posted(guard(1, { x: 82 }))).toHaveLength(1);
    expect(posted(guard(1, { x: 82 }), { ...CALM, strays: [stray] })).toEqual([]);
  });

  it('RN-BOT-030: un puesto rechazado se aparta y el guardia va a otro, nunca a lo que no se pisa', () => {
    const v = view({ city: castle(), units: [guard(1, { x: 82 })] });
    const first = of(decide(v, constructor, CALM, NOW, rng(), solo).commands, 'unit.move')[0];
    if (!first) throw new Error('sin orden de puesto');
    const memory = onRejected(CALM, first, 'TARGET_NOT_WALKABLE', NOW, constructor);
    const second = of(decide(v, constructor, memory, NOW, rng(), solo).commands, 'unit.move')[0];
    expect(second?.unitId).toBe(1);
    expect(second?.target).not.toEqual(first.target);
    const water = { ...v, terrainAt: (x: number, y: number) => (x === first.target.x && y === first.target.y ? 3 : 0) };
    const dry = of(decide(water, constructor, CALM, NOW, rng(), solo).commands, 'unit.move')[0];
    expect(dry?.unitId).toBe(1);
    expect(dry?.target).not.toEqual(first.target);
  });

  it('RN-BOT-031: en alarma entrena guardias antes que nada; sin ella, después de su economía', () => {
    const hungry = { population: 5, buildings: [] };
    const first = (over: Parameters<typeof city>[0], units = [unit({ id: 9 })]) =>
      decide(view({ city: castle({ population: hungry.population, ...over }), units }), constructor, CALM, NOW, rng(), solo).commands[0];
    expect(first({ assault })).toMatchObject({ type: 'city.train', unitType: 'WARRIOR' });
    expect(first({ besiegedAtMs: NOW - 60_000 })).toMatchObject({ type: 'city.train', unitType: 'WARRIOR' });
    expect(first({ besiegedAtMs: NOW - 60_001 })).not.toMatchObject({ unitType: 'WARRIOR' });
    expect(first({})).not.toMatchObject({ unitType: 'WARRIOR' });
  });

  it('RN-BOT-031: en alarma aparta lo que cuestan los guardias que faltan, salvo con la población al tope', () => {
    // Entrena el primero (o ya lo entrena): lo que queda de madera es para los que faltan, no para la muralla.
    const training = { production: { unitType: 'WARRIOR', completesAtMs: NOW + 25_000 } };
    const workshop = building({ id: 5, type: 'WORKSHOP' });
    const builds = (over: Parameters<typeof city>[0]) =>
      of(
        decide(
          view({ city: castle({ stocks: stocks(200, 5_000), ...training, ...over }), buildings: [workshop] }),
          constructor,
          CALM,
          NOW,
          rng(),
          solo,
        ).commands,
        'city.build',
      ).map((c) => c.building);
    expect(builds({})).toContain('WALL');
    expect(builds({ assault })).not.toContain('WALL');
    expect(builds({ assault, population: 60 })).not.toEqual([]);
  });

  it('RN-BOT-033: con su ciudad asaltada, los guardias parados atacan al portaestandarte', () => {
    const units = [guard(1), guard(2, { x: 82 }), guard(3, { status: 'ATTACKING' }), guard(4, { x: 60 })];
    const training = { production: { unitType: 'WARRIOR', completesAtMs: NOW + 25_000 } };
    const { commands } = decide(view({ city: castle({ assault, ...training }), units }), constructor, CALM, NOW, rng(), solo);
    expect(commands).toEqual([
      { key: 'defend:1:900', type: 'unit.attack', unitId: 1, targetUnitId: 900 },
      { key: 'defend:2:900', type: 'unit.attack', unitId: 2, targetUnitId: 900 },
    ]);
    // El rechazo enfría la orden (RN-BOT-002).
    const memory = onRejected(CALM, commands[0] as Command, 'INVALID_TARGET', NOW, constructor);
    const again = decide(view({ city: castle({ assault, ...training }), units }), constructor, memory, NOW, rng(), solo).commands;
    expect(of(again, 'unit.attack').map((c) => c.unitId)).toEqual([2]);
  });

  it('RN-BOT-033: sin asalto ajeno no ataca nadie, y el saqueador no defiende', () => {
    const attacks = (over: Parameters<typeof city>[0], profile = constructor) =>
      of(decide(view({ city: castle(over), units: [guard(1)] }), profile, CALM, NOW, rng(), solo).commands, 'unit.attack');
    expect(attacks({})).toEqual([]);
    expect(attacks({ besiegedAtMs: NOW })).toEqual([]);
    expect(attacks({ assault: { ...assault, playerId: ME } })).toEqual([]);
    expect(attacks({ assault }, saqueador)).toEqual([]);
    expect(attacks({ assault }, colonyProfile(constructor))).toEqual([]);
  });
});
