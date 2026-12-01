import { describe, expect, it } from 'vitest';

import { RunLog, parseLog, redact } from './log';
import { formatSummary, summarize } from './summary';

const PASSWORD = 'contraseña-de-bots-123';
const TICKET = 'eyJhbGciOiJIUzI1NiJ9.eyJzdWIiOiJ4In0.c2lnbmF0dXJh';

describe('RN-BOT-006: ninguna línea lleva la contraseña, la cookie ni un ticket', () => {
  it('redact tacha los tres, también escapados en JSON', () => {
    const line = JSON.stringify({ a: PASSWORD, b: `eo_session=abc123; Path=/`, c: TICKET, d: 'contraseña-de-bots-123"' });
    const out = redact(line, [PASSWORD]);
    expect(out).not.toContain(PASSWORD);
    expect(out).not.toContain('abc123');
    expect(out).not.toContain(TICKET);
    expect(out).toContain('[secreto]');
    expect(out).toContain('[ticket]');
    expect(out).toContain('eo_session=[cookie]');
  });

  it('RunLog escribe una línea JSON por suceso, ya tachada', () => {
    const lines: string[] = [];
    const log = new RunLog((l) => lines.push(l), [PASSWORD]);
    log.emit(1, 'error', 'bot_x', { message: `falló con ${PASSWORD} y ${TICKET}` });
    expect(lines).toHaveLength(1);
    expect(lines[0]?.endsWith('\n')).toBe(true);
    const parsed = parseLog(lines.join(''));
    expect(parsed[0]).toMatchObject({ t: 1, event: 'error', bot: 'bot_x' });
    expect(lines[0]).not.toContain(PASSWORD);
    expect(lines[0]).not.toContain(TICKET);
  });

  it('parseLog ignora una línea a medias', () => {
    expect(parseLog('{"t":1,"event":"start","bot":"a"}\n{"t":2,"ev')).toHaveLength(1);
  });
});

describe('el resumen sale sólo del JSONL', () => {
  const H = 3_600_000;
  const jsonl = [
    { t: 0, event: 'start', bot: 'bot_constructor_1', profile: 'constructor', civilization: 'ROMAN', era: 'STONE_AGE' },
    { t: 10, event: 'command', bot: 'bot_constructor_1', type: 'city.train' },
    { t: 20, event: 'rejected', bot: 'bot_constructor_1', code: 'INSUFFICIENT_RESOURCES' },
    { t: 30, event: 'trained', bot: 'bot_constructor_1', unitType: 'VILLAGER' },
    { t: 40, event: 'built', bot: 'bot_constructor_1', building: 'HOUSE' },
    { t: 30 * 60_000, event: 'era', bot: 'bot_constructor_1', era: 'BRONZE_AGE' },
    { t: 40 * 60_000, event: 'pillaged', bot: 'bot_constructor_1' },
    { t: 41 * 60_000, event: 'lost', bot: 'bot_constructor_1', unitType: 'WARRIOR' },
    { t: 2 * H, event: 'stop', bot: 'bot_constructor_1', era: 'BRONZE_AGE', gathered: { WOOD: 1_000, STONE: 300 } },
    { t: 0, event: 'start', bot: 'bot_saqueador_1', profile: 'saqueador', civilization: 'NORSE', era: 'STONE_AGE' },
    { t: 5, event: 'raid', bot: 'bot_saqueador_1', target: 'bot_constructor_1polis', size: 3 },
    { t: 6, event: 'pillage_done', bot: 'bot_saqueador_1', amount: 5 },
    { t: 7, event: 'pillage_done', bot: 'bot_saqueador_1', amount: 5 },
    { t: 8, event: 'killed', bot: 'bot_saqueador_1', unitType: 'WARRIOR' },
    { t: H, event: 'stop', bot: 'bot_saqueador_1', era: 'STONE_AGE', gathered: { WOOD: 200, STONE: 0 } },
  ]
    .map((l) => JSON.stringify(l))
    .join('\n');

  it('cuenta eras, recursos por hora, entrenadas, combate y rechazos por código', () => {
    const [c, s] = summarize(parseLog(jsonl));
    expect(c).toMatchObject({
      bot: 'bot_constructor_1',
      profile: 'constructor',
      playedMs: 2 * H,
      eras: { STONE_AGE: 0, BRONZE_AGE: 30 * 60_000 },
      finalEra: 'BRONZE_AGE',
      gatheredPerHour: { WOOD: 500, STONE: 150 },
      trained: { VILLAGER: 1 },
      built: { HOUSE: 1 },
      lost: 1,
      pillagedHits: 1,
      commands: 1,
      rejected: { INSUFFICIENT_RESOURCES: 1 },
    });
    expect(s).toMatchObject({ bot: 'bot_saqueador_1', raids: 1, pillageDone: 10, killed: 1, gatheredPerHour: { WOOD: 200 } });
  });

  it('el texto nombra a cada bot y cada perfil', () => {
    const text = formatSummary(summarize(parseLog(jsonl)));
    expect(text).toContain('bot_constructor_1 (constructor, ROMAN) · jugado 2h00m · era final BRONZE_AGE');
    expect(text).toContain('eras: STONE_AGE 0m00s → BRONZE_AGE 30m00s');
    expect(text).toContain('constructor: 1 bots · a Bronce 1/1 (media 30m00s)');
    expect(text).toContain('saqueador: 1 bots · a Bronce 0/1');
  });
});

describe('el resumen del comercio y de las partidas (SPEC-BOTS-TRADE §4.7)', () => {
  const H = 3_600_000;
  const C = 'bot_constructor_1';
  const S = 'bot_saqueador_1';
  const jsonl = [
    { t: 0, event: 'start', bot: C, profile: 'constructor', civilization: 'ROMAN', era: 'BRONZE_AGE' },
    { t: 1, event: 'treaty', bot: C, with: 'bot_constructor_2polis', type: 'TRADE', status: 'proposed' },
    { t: 2, event: 'treaty', bot: C, with: 'bot_constructor_2polis', type: 'TRADE', status: 'accepted' },
    { t: 3, event: 'trade', bot: C, with: 'x', give: [{ resource: 'WINE', amount: 10 }], receive: [{ resource: 'SPICES', amount: 10 }], status: 'accepted' },
    { t: 4, event: 'trade', bot: C, with: 'x', give: [{ resource: 'WOOD', amount: 40 }], receive: [{ resource: 'STONE', amount: 20 }], status: 'accepted' },
    { t: 5, event: 'trade', bot: C, with: 'x', give: [{ resource: 'WINE', amount: 10 }], receive: [{ resource: 'SILK', amount: 10 }], status: 'rejected' },
    { t: 6, event: 'market', bot: C, status: 'posted', give: { resource: 'WINE', amount: 10 }, receive: { resource: 'SILK', amount: 10 }, lots: 3, commission: 3 },
    { t: 7, event: 'market', bot: C, status: 'bought', give: { resource: 'WINE', amount: 8 }, receive: { resource: 'FURS', amount: 10 }, lots: 2, commission: 2 },
    { t: 8, event: 'caravan', bot: C, status: 'lost', cargo: [{ resource: 'FURS', amount: 10 }] },
    { t: 9, event: 'caravan', bot: C, status: 'arrived', cargo: [{ resource: 'FURS', amount: 10 }] },
    { t: 90 * 60_000, event: 'era', bot: C, era: 'IRON_AGE' },
    { t: 2 * H, event: 'stop', bot: C, era: 'IRON_AGE', gathered: {} },
    { t: 0, event: 'start', bot: S, profile: 'saqueador', civilization: 'NORSE', era: 'STONE_AGE' },
    { t: 10, event: 'raid', bot: S, target: 'bot_constructor_1polis', size: 3 },
    { t: 20, event: 'rally', bot: S, target: 'bot_constructor_1polis', warriors: 3, alive: 3, waitMs: 40_000 },
    { t: 30, event: 'pillage_done', bot: S, amount: 5 },
    { t: 31, event: 'killed', bot: S, unitType: 'WARRIOR' },
    { t: 32, event: 'lost', bot: S, unitType: 'WARRIOR' },
    { t: 40, event: 'raid_end', bot: S, target: 'bot_constructor_1polis', lost: 1, size: 3 },
    { t: 50, event: 'raid', bot: S, target: 'bot_constructor_2polis', size: 3 },
    { t: 60, event: 'lost', bot: S, unitType: 'WARRIOR' },
    { t: H, event: 'stop', bot: S, era: 'STONE_AGE', gathered: {} },
  ]
    .map((l) => JSON.stringify(l))
    .join('\n');

  it('suma tratados, tratos, bienes ajenos por cada vía, comisión, caravanas perdidas y el balance de cada partida', () => {
    const [c, s] = summarize(parseLog(jsonl));
    expect(c).toMatchObject({
      treaties: 1,
      trades: 2,
      goodsByTrade: 10,
      goodsByMarket: 20,
      commission: 5,
      caravansLost: 1,
      eras: { BRONZE_AGE: 0, IRON_AGE: 90 * 60_000 },
    });
    // Una partida de saqueo, sin lo del asalto (SPEC-BOTS-ASSAULT §4.7).
    const PILLAGE = { kind: 'pillage', ramsLost: 0, outcome: null, msToFall: null };
    expect(s?.raidLog).toEqual([
      { target: 'bot_constructor_1polis', gathered: 3, rallyWaitMs: 40_000, lost: 1, killed: 1, wood: 5, ...PILLAGE },
      { target: 'bot_constructor_2polis', gathered: null, rallyWaitMs: null, lost: 1, killed: 0, wood: 0, ...PILLAGE },
    ]);
    const text = formatSummary([c, s].filter((r) => r !== undefined));
    expect(text).toContain('comercio: tratados 1 · tratos 2 · bienes ajenos por trato 10 y por mercado 20 · comisión 5 · caravanas perdidas 1');
    expect(text).toContain('partida contra bot_constructor_1polis: reunidos 3 en 0m40s · perdidos 1 · muertos 1 · madera 5');
    expect(text).toContain('partida contra bot_constructor_2polis: sin reunirse · perdidos 1 · muertos 0 · madera 0');
    expect(text).toContain('a Hierro 1/1 (media 1h30m)');
    // Arrancó en Bronce: eso no es llegar a Bronce (la prueba en vivo del 2026-11-21 lo contaba).
    expect(text).toContain('constructor: 1 bots · a Bronce 0/1 (media —)');
  });
});

describe('el resumen del asalto (SPEC-BOTS-ASSAULT §4.7, Q9)', () => {
  const H = 3_600_000;
  const M = 60_000;
  const S = 'bot_saqueador_1';
  const C = 'bot_constructor_1';
  const jsonl = [
    { t: 0, event: 'start', bot: S, profile: 'saqueador', civilization: 'NORSE', era: 'IRON_AGE' },
    { t: 10 * M, event: 'raid', bot: S, target: 'bot_constructor_1polis', size: 6, kind: 'assault', rams: 2 },
    { t: 20 * M, event: 'assault', bot: S, status: 'rallied', target: 'bot_constructor_1polis', warriors: 6, rams: 2, waitMs: 60_000 },
    { t: 22 * M, event: 'lost', bot: S, unitType: 'RAM' },
    { t: 23 * M, event: 'assault', bot: S, status: 'breached', target: 'bot_constructor_1polis', rams: 1 },
    { t: 24 * M, event: 'assault', bot: S, status: 'planted', target: 'bot_constructor_1polis', holder: 1 },
    { t: 26 * M, event: 'lost', bot: S, unitType: 'WARRIOR' },
    { t: 26 * M, event: 'assault', bot: S, status: 'broken', target: 'bot_constructor_1polis', cause: 'holder_died' },
    { t: 27 * M, event: 'assault', bot: S, status: 'planted', target: 'bot_constructor_1polis', holder: 2 },
    { t: 42 * M, event: 'assault', bot: S, status: 'fell', target: 'bot_constructor_1polis' },
    { t: 50 * M, event: 'raid_end', bot: S, target: 'bot_constructor_1polis', lost: 2, size: 6 },
    { t: 55 * M, event: 'raid', bot: S, target: 'bot_constructor_2polis', size: 6, kind: 'assault', rams: 2 },
    { t: 70 * M, event: 'assault', bot: S, status: 'abandoned', target: 'bot_constructor_2polis', cause: 'no_rams' },
    { t: 75 * M, event: 'raid_end', bot: S, target: 'bot_constructor_2polis', lost: 0, size: 6 },
    { t: 2 * H, event: 'stop', bot: S, era: 'IRON_AGE', gathered: {} },
    { t: 0, event: 'start', bot: C, profile: 'constructor', civilization: 'ROMAN', era: 'BRONZE_AGE' },
    { t: 5 * M, event: 'stock', bot: C, era: 'BRONZE_AGE', population: 14, gathered: {} },
    { t: 21 * M, event: 'wall', bot: C, status: 'breached' },
    { t: 24 * M, event: 'assault', bot: C, status: 'suffered', by: 'bot_saqueador_1polis' },
    { t: 42 * M, event: 'fell', bot: C, cityId: 10, newCityId: 11, by: 'bot_saqueador_1polis', era: 'BRONZE_AGE', population: 14 },
    { t: 50 * M, event: 'stock', bot: C, era: 'BRONZE_AGE', population: 9, gathered: {} },
    { t: 62 * M, event: 'built', bot: C, building: 'WALL' },
    { t: 72 * M, event: 'stock', bot: C, era: 'BRONZE_AGE', population: 14, gathered: {} },
    { t: 2 * H, event: 'stop', bot: C, era: 'BRONZE_AGE', gathered: {} },
  ]
    .map((l) => JSON.stringify(l))
    .join('\n');

  it('suma estandartes, ciudades tumbadas, causas y la recuperación del vencido', () => {
    const [c, s] = summarize(parseLog(jsonl));
    expect(s).toMatchObject({
      assaultsPlanted: 2,
      citiesTaken: 1,
      assaultBreaks: { holder_died: 1 },
      assaultAbandons: { no_rams: 1 },
    });
    expect(s?.raidLog).toEqual([
      { target: 'bot_constructor_1polis', gathered: null, rallyWaitMs: null, lost: 2, killed: 0, wood: 0, kind: 'assault', ramsLost: 1, outcome: 'fell', msToFall: 32 * M },
      { target: 'bot_constructor_2polis', gathered: null, rallyWaitMs: null, lost: 0, killed: 0, wood: 0, kind: 'assault', ramsLost: 0, outcome: 'no_rams', msToFall: null },
    ]);
    expect(c).toMatchObject({ assaultsSuffered: 1, wallsBreached: 1 });
    expect(c?.falls).toEqual([
      { by: 'bot_saqueador_1polis', era: 'BRONZE_AGE', kept: false, capital: true, wallMs: 20 * M, populationMs: 30 * M, nextEraMs: null },
    ]);

    const text = formatSummary([c, s].filter((r) => r !== undefined));
    expect(text).toContain('asalto contra bot_constructor_1polis: sin reunirse · perdidos 2 (arietes 1) · muertos 0 · cae en 32m00s');
    expect(text).toContain('asalto contra bot_constructor_2polis: sin reunirse · perdidos 0 (arietes 0) · muertos 0 · vuelve (no_rams)');
    expect(text).toContain('cayó ante bot_saqueador_1polis en BRONZE_AGE: muralla 20m00s · población de antes 30m00s · era siguiente no');
    expect(text).toContain('Caídas: 1 en 2h00m (0.50 por hora)');
  });

  // La prueba en vivo de E41: el saqueador replantó tres veces el asalto contra la misma
  // capital, cada vez abandonado con `blocked`, y el resumen daba tres líneas iguales.
  it('agrupa en una línea los asaltos replantados contra el mismo blanco con la misma vuelta', () => {
    const T = 'bot_constructor_3polis';
    const assault = (at: number, waitMs: number, lost: number, killed: number) => [
      { t: at, event: 'raid', bot: S, target: T, size: 6, kind: 'assault', rams: 2 },
      { t: at + 2 * M, event: 'assault', bot: S, status: 'rallied', target: T, warriors: 6, rams: 2, waitMs },
      { t: at + 2 * M, event: 'rally', bot: S, target: T, warriors: 6, alive: 6, waitMs },
      ...Array.from({ length: lost }, () => ({ t: at + 3 * M, event: 'lost', bot: S, unitType: 'RAM' })),
      ...Array.from({ length: killed }, () => ({ t: at + 3 * M, event: 'killed', bot: S, unitType: 'WARRIOR' })),
      { t: at + 4 * M, event: 'assault', bot: S, status: 'abandoned', target: T, cause: 'blocked' },
      { t: at + 6 * M, event: 'raid_end', bot: S, target: T, lost, size: 6 },
    ];
    const log = [
      { t: 0, event: 'start', bot: S, profile: 'saqueador', civilization: 'NORSE', era: 'CASTLE_AGE' },
      ...assault(10 * M, 122_000, 0, 5),
      ...assault(17 * M, 122_000, 1, 5),
      ...assault(24 * M, 124_000, 0, 3),
      ...assault(31 * M, 26_000, 1, 6).map((l) => ({ ...l, target: 'bot_constructor_2polis' })),
      { t: H, event: 'stop', bot: S, era: 'CASTLE_AGE', gathered: {} },
    ]
      .map((l) => JSON.stringify(l))
      .join('\n');
    const [s] = summarize(parseLog(log));
    // Los datos siguen siendo los de cada partida.
    expect(s?.raidLog).toHaveLength(4);

    const text = formatSummary(s ? [s] : []);
    const lines = text.split('\n').filter((l) => l.includes('asalto contra'));
    expect(lines).toEqual([
      `  asalto contra ${T} ×3: reunidos 6 en 2m03s de media · perdidos 1 (arietes 1) · muertos 13 · vuelve (blocked)`,
      '  asalto contra bot_constructor_2polis: reunidos 6 en 0m26s · perdidos 1 (arietes 1) · muertos 6 · vuelve (blocked)',
    ]);
  });
});

describe('el resumen de la piedra de los arietes (SPEC-BOTS-RAM-STONE §4.5)', () => {
  const M = 60_000;
  const S = 'bot_saqueador_1';
  const T = 'bot_constructor_1polis';
  const log = [
    { t: 0, event: 'start', bot: S, profile: 'saqueador', civilization: 'NORSE', era: 'CASTLE_AGE' },
    { t: 1 * M, event: 'raid', bot: S, target: T, size: 6, kind: 'assault', rams: 2 },
    { t: 4 * M, event: 'demolished', bot: S, buildingType: 'WALL', of: T },
    { t: 5 * M, event: 'assault', bot: S, status: 'planted', target: T, holder: 1 },
    { t: 6 * M, event: 'demolished', bot: S, buildingType: 'WALL', of: T },
    { t: 7 * M, event: 'lost', bot: S, unitType: 'RAM' },
    { t: 8 * M, event: 'demolished', bot: S, buildingType: 'HOUSE', of: T },
    { t: 9 * M, event: 'lost', bot: S, unitType: 'RAM' },
    { t: 10 * M, event: 'assault', bot: S, status: 'abandoned', target: T, cause: 'too_few' },
    { t: 11 * M, event: 'demolished', bot: S, buildingType: 'WALL', of: T },
    { t: 12 * M, event: 'raid_end', bot: S, target: T, lost: 2, size: 6 },
    { t: 13 * M, event: 'crafted', bot: S, good: 'FURS', amount: 5 },
    { t: 14 * M, event: 'trade', bot: S, status: 'accepted', give: [{ resource: 'STONE', amount: 20 }], receive: [{ resource: 'WOOD', amount: 40 }] },
    { t: 15 * M, event: 'trade', bot: S, status: 'rejected', give: [{ resource: 'STONE', amount: 20 }], receive: [{ resource: 'WOOD', amount: 40 }] },
    { t: 30 * M, event: 'trained', bot: S, unitType: 'RAM' },
    { t: 40 * M, event: 'trained', bot: S, unitType: 'RAM' },
    { t: 50 * M, event: 'lost', bot: S, unitType: 'RAM' },
    { t: 60 * M, event: 'stop', bot: S, era: 'CASTLE_AGE', gathered: {} },
  ]
    .map((l) => JSON.stringify(l))
    .join('\n');

  it('la espera de cada ariete, el tiempo sin ninguno, la piedra por uso y las murallas derribadas sosteniendo', () => {
    const [s] = summarize(parseLog(log));
    // Los dos perdidos a los 7 y 9 min, rehechos a los 30 y 40; el de los 50, sin rehacer.
    expect(s?.ramWaitsMs).toEqual([23 * M, 31 * M]);
    // Sin ninguno de los 9 a los 30 min; el de los 50 deja otro en pie.
    expect(s?.ramlessMs).toBe(21 * M);
    expect(s?.stoneSpent).toEqual({ rams: 150, craft: 15, trades: 20 });
    // Sólo la muralla del minuto 6: la del 4 abre la brecha y la del 11 es tras abandonar.
    expect(s?.wallsDemolishedHolding).toBe(1);
    expect(formatSummary(s ? [s] : [])).toContain(
      '  arietes: espera media 27m00s, máxima 31m00s (2) · sin ninguno 21m00s · piedra en arietes 150, elaboración 15, tratos 20 · ' +
        'murallas derribadas con el asalto en pie 1',
    );
  });

  it('el ariete que no se rehace cuenta sin ninguno hasta el final, y no en la espera', () => {
    const lost = [
      { t: 0, event: 'start', bot: S, profile: 'saqueador', civilization: 'NORSE', era: 'IRON_AGE' },
      { t: 1 * M, event: 'raid', bot: S, target: T, size: 6, kind: 'assault', rams: 2 },
      { t: 5 * M, event: 'lost', bot: S, unitType: 'RAM' },
      { t: 8 * M, event: 'lost', bot: S, unitType: 'RAM' },
      { t: 20 * M, event: 'stop', bot: S, era: 'IRON_AGE', gathered: {} },
    ]
      .map((l) => JSON.stringify(l))
      .join('\n');
    const [s] = summarize(parseLog(lost));
    expect(s?.ramWaitsMs).toEqual([]);
    expect(s?.ramlessMs).toBe(12 * M);
    expect(formatSummary(s ? [s] : [])).toContain('  arietes: espera media —, máxima — (0) · sin ninguno 12m00s');
  });

  it('un bot sin arietes ni asaltos no da la línea', () => {
    const quiet = [
      { t: 0, event: 'start', bot: 'bot_constructor_1', profile: 'constructor', civilization: 'ROMAN', era: 'BRONZE_AGE' },
      { t: M, event: 'crafted', bot: 'bot_constructor_1', good: 'WINE', amount: 5 },
      { t: 2 * M, event: 'stop', bot: 'bot_constructor_1', era: 'BRONZE_AGE', gathered: {} },
    ]
      .map((l) => JSON.stringify(l))
      .join('\n');
    expect(formatSummary(summarize(parseLog(quiet)))).not.toContain('arietes:');
  });
});

describe('el resumen de la defensa (SPEC-BOTS-DEFENSE §4.7)', () => {
  const C = 'bot_constructor_1';
  const M = 60_000;
  const start = { t: 0, event: 'start', bot: C, profile: 'constructor', civilization: 'ROMAN', era: 'CASTLE_AGE' };
  const trained = (t: number) => ({ t, event: 'trained', bot: C, unitType: 'WARRIOR' });
  const text = (ls: unknown[]) => ls.map((l) => JSON.stringify(l)).join('\n');

  it('cuenta los guardias en su puesto por asalto y los entrenados con un asalto en pie', () => {
    const log = text([
      start,
      trained(M),
      { t: 2 * M, event: 'assault', bot: C, status: 'suffered', by: 'bot_saqueador_1polis', guards: 6 },
      trained(3 * M),
      trained(4 * M),
      { t: 5 * M, event: 'assault', bot: C, status: 'repelled' },
      trained(6 * M),
      { t: 7 * M, event: 'assault', bot: C, status: 'suffered', by: 'bot_saqueador_1polis', guards: 0 },
      trained(8 * M),
      { t: 9 * M, event: 'fell', bot: C, cityId: 1, newCityId: 2, by: 'bot_saqueador_1polis', era: 'CASTLE_AGE', population: 20, kept: false, capital: true },
      trained(10 * M),
      { t: 11 * M, event: 'stop', bot: C },
    ]);
    const [s] = summarize(parseLog(log));
    expect(s).toMatchObject({ guardsAtPost: [6, 0], guardsTrainedDefending: 3 });
    expect(formatSummary(s ? [s] : [])).toContain('  defensa: guardias en su puesto al asalto 6, 0 · entrenados con el asalto en pie 3');
  });

  it('un registro de antes de E45, sin guards, no da la línea', () => {
    const log = text([start, { t: M, event: 'assault', bot: C, status: 'suffered', by: 'x' }, { t: 2 * M, event: 'stop', bot: C }]);
    expect(formatSummary(summarize(parseLog(log)))).not.toContain('defensa:');
  });
});

describe('el resumen de la fundación (SPEC-BOTS-FOUND §4.7)', () => {
  const M = 60_000;
  const C = 'bot_constructor_1';
  const jsonl = [
    { t: 0, event: 'start', bot: C, profile: 'constructor', civilization: 'ROMAN', era: 'STONE_AGE' },
    { t: 4 * M, event: 'era', bot: C, era: 'BRONZE_AGE' },
    { t: 5 * M, event: 'found', bot: C, status: 'started', unitId: 3, site: { x: 128, y: 90 }, distance: 28 },
    { t: 6 * M, event: 'found', bot: C, status: 'failed', cause: 'rejected', code: 'INVALID_TARGET', site: { x: 128, y: 90 }, ms: M },
    { t: 7 * M, event: 'found', bot: C, status: 'started', unitId: 3, site: { x: 128, y: 91 }, distance: 28 },
    { t: 9 * M, event: 'found', bot: C, status: 'founded', cityId: 30, center: { x: 128, y: 91 }, ms: 2 * M },
    { t: 10 * M, event: 'colony', bot: C, cityId: 30, population: 3, populationLimit: 10, wood: 0, houses: 0, target: 8 },
    { t: 15 * M, event: 'colony', bot: C, cityId: 30, population: 6, populationLimit: 15, wood: 10, houses: 1, target: 8 },
    { t: 21 * M, event: 'colony', bot: C, cityId: 30, population: 8, populationLimit: 15, wood: 40, houses: 1, target: 8 },
    { t: 30 * M, event: 'fell', bot: C, cityId: 30, newCityId: 10, by: 'bot_saqueador_1polis', era: 'BRONZE_AGE', population: 8, kept: true, capital: false },
    { t: 40 * M, event: 'stop', bot: C, era: 'BRONZE_AGE', gathered: {} },
  ]
    .map((l) => JSON.stringify(l))
    .join('\n');

  it('cuenta las fundaciones, cuándo, cuánto tardó la segunda en crecer y su caída', () => {
    const [c] = summarize(parseLog(jsonl));
    expect(c).toMatchObject({ foundsStarted: 2, foundFailures: { rejected: 1 } });
    expect(c?.colonies).toEqual([
      // Sin ordinal en un registro de E35: la segunda. Madera de 0 a 40 en 11 min.
      { cityId: 30, origin: 'founded', ordinal: 2, foundedMs: 9 * M, fromEraMs: 5 * M, grownMs: 12 * M, finalPopulation: 8, woodPerHour: 218, fell: true },
    ]);
    expect(c?.falls[0]).toMatchObject({ kept: true, capital: false });
    const text = formatSummary(c ? [c] : []);
    expect(text).toContain('fundaciones: empezadas 2 · logradas 1 · fallidas: rejected 1');
    expect(text).toContain(
      'colonia 30: la 2.ª, fundada a los 9m00s (5m00s desde la era que la permite) · crecida 12m00s · población final 8 · madera 218 por hora · cayó',
    );
    expect(text).toContain('cayó (una colonia) ante bot_saqueador_1polis');
    expect(text).toContain('constructor: fundaciones 1 (media hasta fundar 9m00s) · colonias crecidas 1');
  });

  it('la primera línea de la colonia antes que su founded no la cuenta dos veces (la prueba en vivo de E42)', () => {
    const log = jsonl
      .split('\n')
      .map((l) => JSON.parse(l) as Record<string, unknown>)
      .map((l) => (l.event === 'found' && l.status === 'founded' ? { ...l, t: 10 * M + 500, ordinal: 3 } : l))
      .sort((a, b) => Number(a.t) - Number(b.t))
      .map((l) => JSON.stringify(l))
      .join('\n');
    const [c] = summarize(parseLog(log));
    expect(c?.colonies).toHaveLength(1);
    expect(c?.colonies[0]).toMatchObject({ cityId: 30, origin: 'founded', ordinal: 3, foundedMs: 10 * M + 500 });
    expect(formatSummary(c ? [c] : [])).toContain('fundaciones: empezadas 2 · logradas 1');
  });

  it('cuenta las que salieron del anillo de una colonia (SPEC-BOTS-FOUND-SITE §4.4)', () => {
    const log = jsonl
      .split('\n')
      .map((l) => JSON.parse(l) as Record<string, unknown>)
      .map((l) => (l.status === 'started' ? { ...l, from: l.t === 5 * M ? 10 : 30, fromCapital: l.t === 5 * M } : l))
      .map((l) => JSON.stringify(l))
      .join('\n');
    const [c] = summarize(parseLog(log));
    expect(c).toMatchObject({ foundsStarted: 2, foundsFromColony: 1 });
    expect(formatSummary(c ? [c] : [])).toContain('fundaciones: empezadas 2 (1 junto a una colonia) · logradas 1 · fallidas: rejected 1');
  });
});

describe('el resumen de todas las ciudades (SPEC-BOTS-ALL-CITIES §4.7)', () => {
  const M = 60_000;
  const S = 'bot_saqueador_1';
  const jsonl = [
    { t: 0, event: 'start', bot: S, profile: 'saqueador', civilization: 'NORSE', era: 'IRON_AGE' },
    { t: 1 * M, event: 'stray', bot: S, status: 'seen', units: 2, cityId: 10, near: { x: 400, y: 400 }, distance: 300, sweep: false },
    { t: 2 * M, event: 'stray', bot: S, status: 'seen', units: 1, cityId: 40, near: { x: 480, y: 480 }, distance: 340, sweep: true },
    { t: 2 * M, event: 'sweep', bot: S, missing: 4, views: 6, found: 3, left: 1 },
    { t: 3 * M, event: 'cities', bot: S, standing: 2, played: 1, cap: 4 },
    { t: 4 * M, event: 'cities', bot: S, standing: 3, played: 3, cap: 4 },
    { t: 4 * M, event: 'colony', bot: S, cityId: 40, origin: 'taken', population: 3, villagers: 3, wood: 0, houses: 0, target: 8 },
    { t: 7 * M, event: 'era', bot: S, era: 'CASTLE_AGE' },
    { t: 10 * M, event: 'found', bot: S, status: 'founded', cityId: 50, center: { x: 9, y: 9 }, ms: M, ordinal: 4 },
    { t: 16 * M, event: 'colony', bot: S, cityId: 40, origin: 'taken', population: 9, villagers: 8, wood: 600, houses: 0, target: 8 },
    { t: 20 * M, event: 'stray', bot: S, status: 'home', unitId: 7, cityId: 10, ms: 19 * M },
    { t: 21 * M, event: 'stray', bot: S, status: 'lost', unitId: 8, cityId: 10, ms: 20 * M, cause: 'stuck' },
    { t: 22 * M, event: 'cities', bot: S, standing: 4, played: 4, cap: 4 },
    { t: 60 * M, event: 'stop', bot: S, era: 'CASTLE_AGE', gathered: {} },
  ]
    .map((l) => JSON.stringify(l))
    .join('\n');

  it('cuenta las ciudades jugadas, cada colonia por su origen, el barrido y los varados', () => {
    const [s] = summarize(parseLog(jsonl));
    expect(s).toMatchObject({
      citiesFinal: 4,
      citiesMax: 4,
      unplayedMinutes: 1,
      sweep: { missing: 4, views: 6, found: 3 },
      straysSeen: 3,
      straysSwept: 1,
      straysHome: 1,
      straysLost: { stuck: 1 },
    });
    expect(s?.colonies).toEqual([
      // La tomada: desde su primera línea; 8 aldeanos a los 12 min; 600 de madera en 12 min.
      { cityId: 40, origin: 'taken', ordinal: null, foundedMs: 4 * M, fromEraMs: 4 * M, grownMs: 12 * M, finalPopulation: 9, woodPerHour: 3000, fell: false },
      // La cuarta, desde Castillos (minuto 7).
      { cityId: 50, origin: 'founded', ordinal: 4, foundedMs: 10 * M, fromEraMs: 3 * M, grownMs: null, finalPopulation: null, woodPerHour: null, fell: false },
    ]);
    const text = formatSummary(s ? [s] : []);
    expect(text).toContain('colonia 40: tomada, vista a los 4m00s · crecida 12m00s · población final 9 · madera 3000 por hora');
    expect(text).toContain('colonia 50: la 4.ª, fundada a los 10m00s (3m00s desde la era que la permite)');
    expect(text).toContain('ciudades: al final 4 · máximo 4 · minutos con alguna sin jugar 1');
    expect(text).toContain('varados: barrido de 6 vistas (faltaban 4, encontradas 3) · vistos 3 (por el barrido 1) · de vuelta 1 · perdidos: stuck 1');
    expect(text).toContain('saqueador: ciudades al final 4.0 de media · madera por colonia 3000 por hora · minutos sin jugar 1');
  });
});
