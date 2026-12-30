import { beforeEach, describe, expect, it } from 'vitest';
import type { v1 } from '@empires-online/protocol';

import { projectAll, projectChanges } from './projection';
import { useWorldStore } from '../state/world';

const PLAYER = '11111111-1111-4111-8111-111111111111';
const OTHER = '22222222-2222-4222-8222-222222222222';

function unitView(over: Partial<v1.UnitView> = {}): v1.UnitView {
  return {
    id: 1,
    playerId: PLAYER,
    cityId: 10,
    unitType: 'VILLAGER',
    x: 5,
    y: 5,
    hp: 40,
    maxHp: 40,
    status: 'IDLE',
    movement: null,
    garrisonCityId: null,
    ...over,
  } as v1.UnitView;
}

function cityView(over: Partial<v1.CityView> = {}): v1.CityView {
  return {
    id: 10,
    ownerPlayerId: PLAYER,
    name: 'Testópolis',
    centerX: 5,
    centerY: 5,
    era: 'STONE_AGE', civilization: 'ROMAN', faction: 'NEUTRAL', factionJoin: null, clan: null,
    population: 3,
    populationLimit: 20,
    presenceState: 'ONLINE',
    protectionUntilMs: null,
    ...over,
  } as v1.CityView;
}

function territoryView(over: Partial<v1.TerritoryView> = {}): v1.TerritoryView {
  return {
    id: 30,
    name: 'Llanura',
    minX: 0,
    minY: 0,
    maxX: 15,
    maxY: 15,
    ownerType: 'NONE',
    ownerId: null,
    ownerFaction: null,
    ownerClan: null,
    contested: false,
    ...over,
  } as v1.TerritoryView;
}

function snapshot(over: Partial<v1.WorldSnapshot['payload']> = {}): v1.WorldSnapshot['payload'] {
  return {
    serverTimeMs: 1_757_376_000_000,
    tick: 42,
    chunks: [{ cx: 0, cy: 0 }],
    terrain: [],
    units: [unitView({ id: 1 }), unitView({ id: 2, playerId: OTHER }), unitView({ id: 3, garrisonCityId: 10 })],
    cities: [cityView()],
    territories: [territoryView(), territoryView({ id: 31, ownerType: 'PLAYER', ownerId: PLAYER })],
    ...over,
  } as v1.WorldSnapshot['payload'];
}

function server<T extends v1.ServerMessage['type']>(type: T, seq: number, payload: unknown): v1.ServerMessage {
  return { v: 1, type, seq, ts: 1_757_376_000_000, payload } as v1.ServerMessage;
}

const state = () => useWorldStore.getState();
/** Proyecta el último cambio del store, como hace GameCanvas en cada suscripción. */
const projectLast = () => projectChanges(state(), state().changes)!;

beforeEach(() => {
  state().reset();
  useWorldStore.setState({ playerId: PLAYER, world: { width: 64, height: 64, chunkSize: 32 } });
  state().applySnapshot(snapshot());
});

describe('projectAll', () => {
  it('sin mundo no hay nada que dibujar', () => {
    state().reset();
    expect(projectAll(state())).toBeNull();
  });

  it('lleva el conjunto completo, sin las unidades guarnecidas, y marca propio con el jugador de la sesión', () => {
    const update = projectAll(state())!;
    expect(update.complete).toBe(true);
    expect(update.units.map((u) => u.id)).toEqual([1, 2]);
    expect(update.units.map((u) => u.isOwn)).toEqual([true, false]);
    expect(update.cities.map((c) => [c.id, c.isOwn, c.name])).toEqual([[10, true, 'Testópolis']]);
    // Un territorio sin dueño nunca es propio; uno del jugador, sí.
    expect(update.territories.map((t) => [t.id, t.isOwn])).toEqual([
      [30, false],
      [31, true],
    ]);
    expect(update.terrain?.chunkSize).toBe(32);
  });

  it('un snapshot también se proyecta completo, con el terreno si llegó', () => {
    const base64 = Buffer.from(new Uint8Array(4)).toString('base64');
    state().applySnapshot(snapshot({ terrain: [{ cx: 0, cy: 0, size: 2, terrain: base64 }] }));
    const update = projectLast();
    expect(update.complete).toBe(true);
    expect(update.terrain?.chunkAt(0, 0)?.size).toBe(2);
    expect(update.terrain?.chunkAt(1, 1)).toBeUndefined();
  });
});

describe('projectChanges: un delta de X no toca Y', () => {
  it('entity.update sólo lleva la unidad tocada y no el terreno', () => {
    state().applyServerMessage(server('entity.update', 2, { id: 2, x: 9 }));
    const update = projectLast();
    expect(update.complete).toBe(false);
    expect(update.units.map((u) => [u.id, u.x, u.isOwn])).toEqual([[2, 9, false]]);
    expect(update.removedUnits).toEqual([]);
    expect(update.cities).toEqual([]);
    expect(update.territories).toEqual([]);
    expect(update.terrain).toBeNull();
  });

  it('una unidad despawneada o guarnecida se retira; al salir de la guarnición vuelve', () => {
    state().applyServerMessage(server('entity.despawn', 2, { id: 2, reason: 'DEAD' }));
    expect(projectLast().removedUnits).toEqual([2]);

    state().applyServerMessage(server('entity.update', 3, { id: 1, status: 'GARRISONED', garrisonCityId: 10 }));
    let update = projectLast();
    expect(update.units).toEqual([]);
    expect(update.removedUnits).toEqual([1]);

    state().applyServerMessage(server('entity.update', 4, { id: 3, status: 'IDLE', garrisonCityId: null }));
    update = projectLast();
    expect(update.units.map((u) => u.id)).toEqual([3]);
    expect(update.removedUnits).toEqual([]);
  });

  it('la selección lleva la unidad que la gana y la que la pierde, con su estado', () => {
    state().selectUnit(1);
    expect(projectLast().units.map((u) => [u.id, u.isSelected])).toEqual([[1, true]]);

    state().selectUnit(2);
    const update = projectLast();
    expect(update.units.map((u) => [u.id, u.isSelected]).sort()).toEqual([
      [1, false],
      [2, true],
    ]);
  });

  it('city.update y territory.update sólo llevan la suya', () => {
    state().applyServerMessage(server('city.update', 2, { id: 10, presenceState: 'PROTECTED' }));
    let update = projectLast();
    expect(update.cities.map((c) => [c.id, c.presenceState])).toEqual([[10, 'PROTECTED']]);
    expect(update.units).toEqual([]);

    // El nombre viaja con la ciudad: la escena lo compara con el último aplicado y redibuja la etiqueta.
    state().applyServerMessage(server('city.update', 3, { id: 10, name: 'Nueva Testópolis' }));
    update = projectLast();
    expect(update.cities.map((c) => [c.id, c.name, c.presenceState])).toEqual([[10, 'Nueva Testópolis', 'PROTECTED']]);
    state().applyServerMessage(server('city.update', 4, { id: 10, clan: { id: 3, tag: 'LOB' } }));
    expect(projectLast().cities.map((c) => c.name), 'SPEC-CLANS: la sigla delante del nombre').toEqual(['[LOB] Nueva Testópolis']);

    state().applyServerMessage(
      server('territory.update', 4, { territory: territoryView({ ownerType: 'PLAYER', ownerId: OTHER }) }),
    );
    update = projectLast();
    expect(update.territories.map((t) => [t.id, t.ownerType, t.isOwn])).toEqual([[30, 'PLAYER', false]]);
    expect(update.cities).toEqual([]);
  });

  it('un territorio de clan es propio si es del clan del jugador, y entrar en él lo vuelve a proyectar (SPEC-CLAN-TERRITORIES §4.8)', () => {
    const deClan = { ownerType: 'CLAN' as const, ownerId: '3', ownerClan: { id: 3, name: 'Los Lobos', tag: 'LOB' } };
    state().applyServerMessage(server('territory.update', 2, { territory: territoryView(deClan) }));
    expect(projectLast().territories.map((t) => [t.id, t.isOwn, t.isOwnClan])).toEqual([[30, false, false]]);

    const miembro = { playerId: PLAYER, cityId: 10, cityName: 'Testópolis', faction: 'NEUTRAL', role: 'LEADER', joinedAtMs: 1 };
    const clan = { id: 3, name: 'Los Lobos', tag: 'LOB', leaderId: PLAYER, members: [miembro], sentInvitations: [], territories: [], alliances: [], wars: [], warRecord: { won: 0, lost: 0, drawn: 0 } };
    state().applyServerMessage(server('clan.update', 3, { clan, invitations: [] }));
    expect(projectLast().territories.map((t) => [t.id, t.isOwnClan]), 'al entrar, su tierra pasa a propia').toEqual([[30, true]]);
    const antes = state().changes;
    state().applyServerMessage(server('clan.update', 4, { clan, invitations: [] }));
    expect(state().changes, 'el mismo clan no vuelve a proyectar nada').toBe(antes);
  });

  it('un cambio completo del store se proyecta completo aunque se pida por cambios', () => {
    state().applySnapshot(snapshot({ units: [unitView({ id: 9 })] }));
    const update = projectLast();
    expect(update.complete).toBe(true);
    expect(update.units.map((u) => u.id)).toEqual([9]);
  });
});

describe('economía en la escena (SPEC-ECON-WOOD)', () => {
  const casa = (over: Partial<v1.BuildingView> = {}): v1.BuildingView => ({
    id: 40, cityId: 10, type: 'HOUSE', x: 4, y: 4, status: 'UNDER_CONSTRUCTION', completesAtMs: 1, ...over,
  });

  it('el snapshot proyecta los edificios; propio es el de una ciudad propia', () => {
    state().applySnapshot(snapshot({ buildings: [casa(), casa({ id: 41, cityId: 99, x: 50, y: 50 })] }));
    const update = projectLast();
    expect(update.buildings.map((b) => [b.id, b.status, b.isOwn])).toEqual([
      [40, 'UNDER_CONSTRUCTION', true],
      [41, 'UNDER_CONSTRUCTION', false],
    ]);
  });

  it('RN-LOOK-034: el hueco de una casa sale de su ciudad y de su ancla; sin su ciudad a la vista no se sabe', () => {
    state().applySnapshot(snapshot({ buildings: [casa(), casa({ id: 41, cityId: 99, x: 50, y: 50 })] }));
    const city = state().cities.get(10)!;
    expect(projectLast().buildings.map((b) => b.slot)).toEqual([{ cityId: 10, dx: 4 - city.centerX, dy: 4 - city.centerY }, null]);
  });

  it('cuándo se completa un edificio llega a la escena: de ahí sale el tramo de la obra (SPEC-WORLD-LOOK §4.5)', () => {
    state().applySnapshot(snapshot({ buildings: [casa({ completesAtMs: 987_654 })] }));
    expect(projectLast().buildings.map((b) => b.completesAtMs)).toEqual([987_654]);
  });

  it('building.update sólo lleva el edificio, y una unidad WORKING con carga se marca', () => {
    state().applySnapshot(snapshot({ buildings: [casa()] }));
    projectLast();
    state().applyServerMessage(server('building.update', 3, { id: 40, status: 'COMPLETE' }));
    let update = projectLast();
    expect(update.buildings.map((b) => [b.id, b.status])).toEqual([[40, 'COMPLETE']]);
    expect(update.units).toEqual([]);

    state().applyServerMessage(server('entity.update', 4, { id: 1, status: 'WORKING' }));
    update = projectLast();
    expect(update.units.map((u) => [u.id, u.working, u.carrying])).toEqual([[1, true, 0]]);
    expect(update.buildings).toEqual([]);
    state().applyServerMessage(server('entity.update', 5, { id: 1, status: 'MOVING', carrying: 10 }));
    expect(projectLast().units.map((u) => [u.working, u.carrying])).toEqual([[false, 10]]);

    // SPEC-COMBAT-RAID: el estado ATTACKING y la vida que queda llegan a la escena.
    state().applyServerMessage(server('entity.update', 6, { id: 1, status: 'ATTACKING', hp: 10 }));
    const herida = projectLast().units[0]!;
    expect([herida.attacking, herida.unitType]).toEqual([true, 'VILLAGER']);
    expect(herida.hpRatio).toBeCloseTo(10 / 40);
  });

  it('una caravana llega a la escena con su forma, y la lista de caravanas al HUD (SPEC-CARAVANS)', () => {
    const caravana = unitView({ id: 77, unitType: 'CARAVAN', playerId: OTHER, hp: 80, maxHp: 80, status: 'MOVING' });
    const vista = {
      id: 5, unitId: 77, ownerPlayerId: OTHER, senderPlayerId: OTHER, fromCityId: 2, fromCityName: 'Bizancio',
      toCityId: 1, toCityName: 'Roma', originalToCityId: 1, cargo: [{ resource: 'SILK' as const, amount: 30 }],
      status: 'IN_TRANSIT' as const, arrivesAtMs: 1_000,
    };
    state().applySnapshot(snapshot({ units: [caravana], caravans: [vista] }));
    const u = projectLast().units.find((x) => x.id === 77)!;
    expect([u.unitType, u.isOwn]).toEqual(['CARAVAN', false]);
    expect(state().caravans.map((c) => c.unitId)).toEqual([77]);
    state().applyServerMessage(server('caravan.update', 9, { caravan: { ...vista, status: 'DELIVERED', arrivesAtMs: null } }));
    expect(state().caravans).toEqual([]);
  });

  it('SPEC-UNIT-SPRITES §4.5: una caravana capturada cambia de dueño sin dejar restos (RN-LOOK-011)', () => {
    const caravana = unitView({ id: 77, unitType: 'CARAVAN', playerId: OTHER, hp: 0, maxHp: 80, status: 'MOVING' });
    state().applySnapshot(snapshot({ units: [caravana] }));
    // Como la manda el servidor: se retira y vuelve a entrar, entera y con su dueño nuevo.
    state().applyServerMessage(server('entity.despawn', 2, { id: 77, reason: 'REMOVED' }));
    expect([projectLast().removedUnits, projectLast().deadUnits]).toEqual([[77], []]);
    state().applyServerMessage(server('entity.spawn', 3, { unit: { ...caravana, playerId: PLAYER, hp: 80 } }));
    expect(projectLast().units.map((u) => [u.id, u.isOwn, u.hpRatio])).toEqual([[77, true, 1]]);
  });

  it('RN-LOOK-017: qué recoge quien trabaja sale del terreno de su tile, y la carga, de carryingResource', () => {
    // Un chunk de 2 × 2: hierba, bosque, colina y montaña.
    useWorldStore.setState({ world: { width: 64, height: 64, chunkSize: 2 } });
    const terrain = [{ cx: 0, cy: 0, size: 2, terrain: Buffer.from([0, 1, 2, 3]).toString('base64') }];
    const at = (id: number, x: number, y: number, status = 'WORKING') => unitView({ id, x, y, status: status as never });
    state().applySnapshot(snapshot({
      terrain,
      units: [at(1, 0, 0), at(2, 1, 0), at(3, 0, 1), at(4, 0, 1, 'IDLE'), at(5, 9, 9)],
    }));
    expect(projectLast().units.map((u) => [u.id, u.workResource])).toEqual([[1, null], [2, 'WOOD'], [3, 'STONE'], [4, null], [5, null]]);

    // De la colina al bosque: el store guarda la piedra del viaje anterior y la herramienta no le hace caso.
    state().applyServerMessage(server('entity.update', 2, { id: 3, carrying: 10, carryingResource: 'STONE' }));
    expect(projectLast().units.map((u) => [u.carrying, u.carryingResource])).toEqual([[10, 'STONE']]);
    state().applyServerMessage(server('entity.update', 3, { id: 3, carrying: 0 }));
    state().applyServerMessage(server('unit.movement.completed', 4, { unitId: 3, movementId: 1, finalPosition: { x: 1, y: 0 } }));
    state().applyServerMessage(server('entity.update', 5, { id: 3, status: 'WORKING' }));
    expect(projectLast().units.map((u) => [u.carryingResource, u.workResource])).toEqual([['STONE', 'WOOD']]);
  });

  it('una casa asediada lleva su vida a la escena, y la derribada sale (SPEC-COMBAT-SIEGE)', () => {
    state().applySnapshot(snapshot({ buildings: [casa({ status: 'COMPLETE', hp: 150, maxHp: 150 })] }));
    expect(projectLast().buildings.map((b) => b.hpRatio)).toEqual([1]);
    state().applyServerMessage(server('building.update', 3, { id: 40, status: 'COMPLETE', hp: 75 }));
    expect(projectLast().buildings.map((b) => b.hpRatio)).toEqual([0.5]);
    state().applyServerMessage(server('building.destroyed', 4, { id: 40, cityId: 10 }));
    const update = projectLast();
    expect(update.buildings).toEqual([]);
    expect(update.removedBuildings).toEqual([40]);
  });

  it('el objetivo de un castillo llega a la escena y se borra con null (SPEC-CASTLE-AGE §4.7)', () => {
    state().applySnapshot(snapshot({ buildings: [casa({ type: 'CASTLE', status: 'COMPLETE', hp: 1000, maxHp: 1000 })] }));
    expect(projectLast().buildings.map((b) => b.targetUnitId)).toEqual([null]);
    state().applyServerMessage(server('building.update', 3, { id: 40, status: 'COMPLETE', targetUnitId: 77 }));
    expect(projectLast().buildings.map((b) => [b.type, b.targetUnitId])).toEqual([['CASTLE', 77]]);
    state().applyServerMessage(server('building.update', 4, { id: 40, status: 'COMPLETE', hp: 990 }));
    expect(projectLast().buildings.map((b) => b.targetUnitId), 'sin targetUnitId, no cambia').toEqual([77]);
    state().applyServerMessage(server('building.update', 5, { id: 40, status: 'COMPLETE', targetUnitId: null }));
    expect(projectLast().buildings.map((b) => b.targetUnitId)).toEqual([null]);
  });

  it('una casa de un servidor sin asedio, sin vida, se pinta entera', () => {
    state().applySnapshot(snapshot({ buildings: [casa()] }));
    expect(projectLast().buildings.map((b) => b.hpRatio)).toEqual([1]);
  });
});

describe('el asalto en el mapa (SPEC-ASSAULT-MAP)', () => {
  const asalto = { playerId: OTHER, unitId: 2, startedAtMs: 1_000, endsAtMs: 121_000 };

  it('el snapshot lleva la ciudad bajo asalto con su tono y al portaestandarte con su estandarte', () => {
    state().applySnapshot(
      snapshot({
        units: [unitView({ id: 1 }), unitView({ id: 2, playerId: OTHER, unitType: 'WARRIOR', status: 'CLAIMING' })],
        cities: [cityView({ assault: asalto })],
      }),
    );
    const update = projectAll(state())!;
    expect(update.cities.map((c) => c.assault)).toEqual([{ endsAtMs: 121_000, tone: 'loss' }]);
    expect(update.units.map((u) => [u.id, u.standard])).toEqual([
      [1, null],
      [2, 'loss'],
    ]);
  });

  it('el city.update que trae el asalto vuelve a proyectar al portaestandarte; el que lo quita, la ciudad', () => {
    state().applyServerMessage(server('entity.update', 2, { id: 2, status: 'CLAIMING' }));
    // Antes del asalto, el estandarte de una unidad ajena es de un tercero.
    expect(projectLast().units.map((u) => [u.id, u.standard])).toEqual([[2, 'other']]);

    state().applyServerMessage(server('city.update', 3, { id: 10, assault: asalto }));
    let update = projectLast();
    expect(update.cities.map((c) => c.assault?.tone)).toEqual(['loss']);
    expect(update.units.map((u) => [u.id, u.standard]), 'su tono pasa al de la ciudad').toEqual([[2, 'loss']]);

    state().applyServerMessage(server('city.update', 4, { id: 10, assault: null }));
    update = projectLast();
    expect(update.cities.map((c) => c.assault)).toEqual([null]);
  });

  it('SPEC-CITY-SCALE §4.8: un edificio va en el centro de su hueco; sin su ciudad a la vista, en su tile', () => {
    const taller = (id: number, cityId: number, x: number, y: number) =>
      ({ id, cityId, type: 'WORKSHOP', x, y, status: 'COMPLETE', completesAtMs: 1 }) as never;
    state().applySnapshot(snapshot({ buildings: [taller(40, 10, 7, 7), taller(41, 10, 5, 3), taller(42, 99, 22, 22)] }));
    expect(projectLast().buildings.map((b) => [b.id, b.x, b.y])).toEqual([[40, 7.5, 7.5], [41, 5, 2.5], [42, 22, 22]]);
  });

  it('la unidad que muere se retira marcada como muerta; la que sale de la vista o se guarnece, no (SPEC-WORLD-LOOK §4.5)', () => {
    state().applyServerMessage(server('entity.despawn', 2, { id: 1, reason: 'DEAD' }));
    let update = projectLast();
    expect(update.removedUnits).toEqual([1]);
    expect(update.deadUnits).toEqual([1]);

    state().applyServerMessage(server('entity.despawn', 3, { id: 2, reason: 'OUT_OF_INTEREST' }));
    update = projectLast();
    expect(update.removedUnits).toEqual([2]);
    expect(update.deadUnits).toEqual([]);
    expect(projectAll(state())?.deadUnits).toEqual([]);
  });

  it('la ciudad que cae se retira marcada como caída; la que sale de la vista, no (Q5)', () => {
    state().applyServerMessage(server('city.fallen', 2, { cityId: 10, ownerPlayerId: PLAYER, byPlayerId: OTHER, atMs: 1 }));
    const update = projectLast();
    expect(update.removedCities).toEqual([10]);
    expect(update.fallenCities).toEqual([10]);

    state().applySnapshot(snapshot({ cities: [cityView({ id: 11 })] }));
    state().applySnapshot(snapshot({ cities: [] }));
    expect(projectLast().fallenCities, 'un snapshot sin la ciudad no la da por caída').toEqual([]);
  });

  it('un territory.update vuelve a proyectar a quien sostiene un estandarte, y a nadie más', () => {
    state().applyServerMessage(server('entity.update', 2, { id: 2, status: 'CLAIMING' }));
    projectLast();
    const claim = { playerId: OTHER, cityId: 20, cityName: 'Ajena', startedAtMs: 1, endsAtMs: 2 };
    state().applyServerMessage(server('territory.update', 3, { territory: territoryView({ id: 31, ownerType: 'PLAYER', ownerId: PLAYER, contested: true, claim }) }));
    const update = projectLast();
    expect(update.territories.map((t) => t.id)).toEqual([31]);
    expect(update.units.map((u) => [u.id, u.standard]), 'reclama un territorio del jugador').toEqual([[2, 'loss']]);
  });
});

