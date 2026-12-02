/**
 * Estado del mundo en el cliente.
 *
 * Es una RÉPLICA DE SOLO LECTURA de lo que dice el servidor, construida a partir
 * de `world.snapshot` y mantenida con deltas incrementales. Ninguna acción del
 * jugador la modifica directamente: el jugador envía una intención, el servidor
 * decide, y el cambio llega como un delta.
 *
 * Un delta cuesta lo que cambia, no lo que existe: los mapas de entidades son
 * mutables y de referencia estable, cada entidad es un objeto inmutable que se
 * reemplaza al cambiar, y cada `set` que toca el mundo publica en `changes` qué
 * ids tocó. Los consumidores actualizan sólo eso (ver `WorldChanges`).
 *
 * Ver ../../../../docs/architecture/networking.md y frontend.md §4
 */
import { create } from 'zustand';
import { createStore, type StateCreator, type StoreApi } from 'zustand/vanilla';
import { applyTreatyUpdate, type TreatyView } from './diplomacy';
import { applyTradeUpdate, type TradeOfferView } from './trade';
import { applyCaravanUpdate, type CaravanView } from './caravans';
import { applyMarketListing, applyMarketUpdate, EMPTY_MARKET, type MarketState } from './market';
import { applyEventLogPage, EMPTY_EVENT_LOG, markSeenLocally, type EventLogState } from './eventLog';
import { applyNotice, EMPTY_NOTICES, markLogOpened, setTabHidden, type NoticeState } from './notices';
import {
  applyInbox,
  applyNewMessage,
  applyPage,
  applySendError,
  closeConversation,
  dismissWhileAway,
  EMPTY_MESSAGES,
  markConversationRead,
  openConversation,
  setMessagesTabHidden,
  type MessagesState,
} from './messages';
import {
  applyChatNew,
  applyChatPage,
  applyChatSendError,
  applyClanInfo,
  applyClanUpdate,
  EMPTY_CLANS,
  setChatReading,
  type ClansState,
} from './clans';
import type { v1 } from '@empires-online/protocol';
import type { ActiveMovement } from './interpolation';

export interface UnitView {
  id: number;
  playerId: string;
  cityId: number | null;
  unitType: string;
  /** Posición autoritativa consolidada que envió el servidor. */
  x: number;
  y: number;
  hp: number;
  maxHp: number;
  status: string;
  movement: ActiveMovement | null;
  /** Ciudad que la aloja si está GARRISONED; `null` en el mapa. `cityId` es la de origen. */
  garrisonCityId: number | null;
  /** Lo que lleva encima una unidad que recolecta (SPEC-ECON-WOOD); 0 si nada. */
  carrying: number;
  /** El recurso de `carrying`, `WOOD` o `STONE` (SPEC-ECON-STONE); `null` si el servidor no lo dijo. */
  carryingResource: string | null;
}

/**
 * Territorio tal y como lo ve el cliente.
 *
 * El cliente NO calcula ownership: `ownerType` y `ownerId` llegan tal cual del
 * servidor y no se derivan de nada local. La geometría viaja en cada mensaje, así
 * que tampoco hay que mantener un catálogo aparte que invalidar.
 */
export interface TerritoryView {
  id: number;
  name: string;
  minX: number;
  minY: number;
  maxX: number;
  maxY: number;
  ownerType: string;
  ownerId: string | null;
  /** Facción del jugador dueño, o `null` si no tiene un jugador por dueño (SPEC-FACTIONS §6). */
  ownerFaction: string | null;
  /** El clan dueño cuando `ownerType` es `CLAN`; `null` en otro caso (SPEC-CLAN-TERRITORIES §6). */
  ownerClan: { id: number; name: string; tag: string } | null;
  /** `true` exactamente mientras hay una reclamación activa (SPEC-TERRITORY-CONQUEST §6). */
  contested: boolean;
  /**
   * La reclamación activa: quién reclama, cuándo termina y, si es para un clan, para cuál
   * (SPEC-CLAN-TERRITORIES §6). Ausente si no la hay.
   */
  claim?: {
    playerId: string;
    cityId: number | null;
    cityName: string | null;
    startedAtMs: number;
    endsAtMs: number;
    clan?: { id: number; tag: string };
  };
}

/** El almacén de una ciudad: madera, piedra y los cuatro bienes de civilización. */
export type CityStocks = { WOOD: number; STONE: number; WINE: number; SILK: number; SPICES: number; FURS: number };

/** Una ciudad propia en pie, esté o no en el área de interés (SPEC-MULTI-CITY Q9). */
export interface OwnCityHome {
  x: number;
  y: number;
  era: string;
}

export interface CityView {
  id: number;
  ownerPlayerId: string;
  name: string;
  centerX: number;
  centerY: number;
  era: string;
  /** Civilización de su dueño, pública y fija (SPEC-CIVILIZATION RN-CIV-009). */
  civilization: string;
  /** Facción de su dueño, pública (SPEC-FACTIONS RN-FAC-009). */
  faction: string;
  /** Entrada pendiente de su dueño en un bando, o `null`. Pública. */
  factionJoin: { faction: string; atMs: number } | null;
  /** Clan de su dueño (id y sigla), o `null`. Público (SPEC-CLANS RN-CLAN-008). */
  clan: { id: number; tag: string } | null;
  population: number;
  populationLimit: number;
  presenceState: string;
  protectionUntilMs: number | null;
  /**
   * Stock de la ciudad, tal cual lo envía el servidor (SPEC-ECON-WOOD,
   * SPEC-ECON-STONE, SPEC-CIVILIZATION-GOODS).
   */
  stocks: CityStocks;
  /** Entrenamiento en curso, o `null`. */
  production: { unitType: string; completesAtMs: number } | null;
  /** Avance de era en curso, o `null` (SPEC-ECON-STONE). */
  advance: { era: string; completesAtMs: number } | null;
  /** Elaboración en curso del taller, o `null` (SPEC-CIVILIZATION-GOODS). */
  craft: { good: string; amount: number; completesAtMs: number } | null;
  /**
   * Investigación en curso, o `null`. Sólo la conoce el dueño: en una ciudad
   * ajena es siempre `null` (SPEC-TECHNOLOGIES RN-TECH-008).
   */
  research: { technology: string; completesAtMs: number } | null;
  /** Tecnologías de su dueño, en orden de código; vacía en una ciudad ajena (RN-TECH-008). */
  technologies: readonly string[];
  /**
   * Instante del último golpe de saqueo, si lo hubo en esta sesión. Sólo lo
   * recibe el dueño (SPEC-COMBAT-PILLAGE RN-COMBAT-028).
   */
  pillagedAtMs?: number;
  /**
   * Instante del último golpe de asedio a una casa de la ciudad, si lo hubo en esta
   * sesión. Sólo lo recibe el dueño (SPEC-COMBAT-SIEGE RN-COMBAT-038).
   */
  besiegedAtMs?: number;
  /** El asalto activo sobre la ciudad, si lo hay; público (SPEC-CITY-FALL §6). */
  assault?: { playerId: string; unitId: number; startedAtMs: number; endsAtMs: number };
  /** Hasta cuándo no se la puede asaltar, si aún no venció su inmunidad (RN-CITY-029). */
  fallImmuneUntilMs?: number;
}

/** Edificio tal y como lo ve el cliente (SPEC-ECON-WOOD §4.3). */
export interface BuildingView {
  id: number;
  cityId: number;
  type: string;
  x: number;
  y: number;
  status: string;
  completesAtMs: number;
  /** Vida frente a un asedio y su máximo (SPEC-COMBAT-SIEGE); un servidor sin asedio no la manda. */
  hp?: number;
  maxHp?: number;
  /** La unidad a la que apunta un castillo, o `null` (SPEC-CASTLE-AGE §6); un servidor anterior no la manda. */
  targetUnitId?: number | null;
}

/**
 * Madera de un tile de bosque que no está lleno (SPEC-ECON-FOREST). Un tile
 * FOREST que no está en el mapa está lleno. Es una capa aparte del terreno, que
 * no cambia nunca.
 */
export interface ForestView {
  x: number;
  y: number;
  remaining: number;
  regrowsAtMs: number;
}

/** Clave de un tile en el mapa de bosque o de colina. */
export const forestKey = (x: number, y: number) => `${x},${y}`;

/**
 * Piedra de un tile de colina que no está lleno (SPEC-ECON-STONE): la misma forma
 * que el bosque, en su propio mapa.
 */
export type HillView = ForestView;

export interface ChunkTerrain {
  cx: number;
  cy: number;
  size: number;
  /** Bytes de terreno ya decodificados del base64. */
  tiles: Uint8Array;
}

export interface WorldInfo {
  width: number;
  height: number;
  chunkSize: number;
}

/**
 * Qué tocó el último cambio del mundo.
 *
 * Los mapas de entidades NO se copian por mensaje (con 2 000 unidades, copiar
 * `units` costaba más de 100 µs por `entity.update`): la referencia del mapa
 * es siempre la misma y no sirve para detectar cambios. Lo que se compara es
 * este objeto, que se reemplaza en cada `set` que toca el mundo y enumera los
 * ids afectados, de modo que la escena actualiza sólo esos sprites y el HUD
 * decide con un selector por valor. Cada entidad sí es un objeto inmutable que
 * se reemplaza entero al cambiar: `units.get(id)` de antes y de después se
 * pueden comparar por identidad.
 */
export interface WorldChanges {
  /** Crece con cada cambio del mundo; dos cambios nunca comparten número. */
  readonly revision: number;
  /** Cambió el conjunto entero (snapshot, welcome, reset): los ids no se enumeran. */
  readonly all: boolean;
  /** Unidades añadidas, modificadas o retiradas, y las que entran o salen de la selección. */
  readonly units: ReadonlySet<number>;
  readonly cities: ReadonlySet<number>;
  readonly territories: ReadonlySet<number>;
  readonly buildings: ReadonlySet<number>;
  /** De `cities`, las que cayeron (`city.fallen`): la escena las desvanece (SPEC-ASSAULT-MAP Q5). */
  readonly fallenCities: ReadonlySet<number>;
  /** De `units`, las que murieron (`entity.despawn` con `DEAD`): la escena las desvanece (SPEC-WORLD-LOOK §4.5). */
  readonly deadUnits: ReadonlySet<number>;
  /** Llegaron chunks de terreno nuevos. */
  readonly terrain: boolean;
  /** Cambió la madera de algún tile de bosque. */
  readonly forests: boolean;
  /** Cambió la piedra de algún tile de colina. */
  readonly hills: boolean;
}

export interface WorldState {
  playerId: string | null;
  sessionId: string | null;
  world: WorldInfo | null;
  tick: number;

  /**
   * Réplica de sólo lectura. Los mapas pertenecen al store y son los mismos
   * objetos durante toda la vida de la pestaña: un snapshot o un `reset` los
   * vacían y rellenan en sitio, nunca los sustituyen.
   */
  units: ReadonlyMap<number, UnitView>;
  cities: ReadonlyMap<number, CityView>;
  territories: ReadonlyMap<number, TerritoryView>;
  buildings: ReadonlyMap<number, BuildingView>;
  terrain: ReadonlyMap<string, ChunkTerrain>;
  /** Tiles de bosque que no están llenos, por `forestKey`. */
  forests: ReadonlyMap<string, ForestView>;
  /** Tiles de colina que no están llenos, por `forestKey`. */
  hills: ReadonlyMap<string, HillView>;
  /**
   * Tratados abiertos del jugador (SPEC-DIPLOMACY), por id. A diferencia de los
   * mapas de arriba se sustituye en cada cambio: sólo lo lee el HUD.
   */
  treaties: readonly TreatyView[];
  /** Ofertas de comercio pendientes del jugador (SPEC-TRADE), por id. Sólo las lee el HUD. */
  tradeOffers: readonly TradeOfferView[];
  /**
   * Caravanas en camino que el jugador ve con su carga (SPEC-CARAVANS), por unidad.
   * Sólo las lee el HUD: en el mapa son unidades `CARAVAN` como cualquier otra.
   */
  caravans: readonly CaravanView[];
  /** El mercado (SPEC-MARKETS): las ofertas propias y el último tablón. Sólo lo lee el HUD. */
  market: MarketState;
  /** El registro (SPEC-EVENT-LOG): lo que el servidor contó que pasó. Sólo lo lee el HUD. */
  eventLog: EventLogState;
  /**
   * Los avisos en vivo (SPEC-LIVE-NOTICES), aparte del registro: no tienen `id` ni
   * entran en su lista. Sólo los lee el HUD.
   */
  notices: NoticeState;
  /** Los mensajes entre jugadores (SPEC-MESSAGES): la bandeja y la conversación abierta. Sólo los lee el HUD. */
  messages: MessagesState;
  /** El clan propio, sus invitaciones y su canal (SPEC-CLANS). Sólo lo lee el HUD. */
  clans: ClansState;
  changes: WorldChanges;

  selectedUnitId: number | null;
  /**
   * La ciudad propia a la que llevó «H» por última vez, la que muestra el panel
   * (SPEC-MULTI-CITY Q9); `null`, la capital. Estado de interfaz: la escena no lo lee.
   */
  homeCityId: number | null;
  /**
   * Las ciudades propias en pie, por id, aunque no estén en el área de interés
   * (SPEC-MULTI-CITY Q9): su centro, adónde puede llevar «H», y su era, para el tope de
   * «Fundar ciudad». Las dice cada snapshot (`ownCities`) y se muta en sitio.
   */
  ownCityHomes: ReadonlyMap<number, OwnCityHome>;
  lastError: { code: string; message: string } | null;

  applyWelcome: (payload: v1.SessionWelcome['payload']) => void;
  applySnapshot: (payload: v1.WorldSnapshot['payload']) => void;
  applyServerMessage: (message: v1.ServerMessage) => void;
  selectUnit: (unitId: number | null) => void;
  /** Anota la ciudad propia que muestra el panel (tecla «H», SPEC-MULTI-CITY). */
  setHomeCity: (cityId: number | null) => void;
  /**
   * Anota que se pidió una página del registro con ese requestId: `null` para la
   * primera, o el `beforeId` de una anterior. Sólo se aplican las páginas pedidas.
   */
  expectEventLogPage: (requestId: string, beforeId: number | null) => void;
  /** Lo da por visto en esta pestaña hasta `upToId`. */
  markEventLogSeen: (upToId: number) => void;
  /** Se abrió el registro: «Registro» pierde el punto de avisos (SPEC-LIVE-NOTICES). */
  markNoticesOpened: () => void;
  /** La pestaña se ocultó o volvió: el contador del título (SPEC-LIVE-NOTICES Q7). */
  setTabHidden: (hidden: boolean) => void;
  /**
   * Anota un envío (SPEC-MESSAGES): su rechazo va al cuadro de texto de su
   * conversación, no al pie del HUD.
   */
  expectMessageSend: (requestId: string, otherPlayerId: string) => void;
  /** Anota que se pidió una página de una conversación: `null` la primera. */
  expectMessagePage: (requestId: string, otherPlayerId: string, beforeId: number | null) => void;
  openConversation: (otherPlayerId: string, otherCityId: number | null, otherCityName: string | null) => void;
  closeConversation: () => void;
  /** Pone a cero los no leídos de una conversación en la bandeja local. */
  markConversationRead: (otherPlayerId: string) => void;
  /** «Entendido» o abrir la bandeja: la línea de mensajes de «Mientras no estabas» no vuelve. */
  dismissMessagesWhileAway: () => void;
  /** Anota un envío al canal del clan: su rechazo va a su cuadro de texto. */
  expectClanChatSend: (requestId: string) => void;
  /** Anota que se pidió una página del canal: `null` la primera. */
  expectClanChatPage: (requestId: string, beforeId: number | null) => void;
  /** El canal del clan está (o deja de estar) a la vista. */
  setClanChatReading: (reading: boolean) => void;
  /** Olvida la vista pública pedida con «Ver clan». */
  closeClanInfo: () => void;
  reset: () => void;
}

const chunkKey = (cx: number, cy: number) => `${cx}:${cy}`;

/** Decodifica el terreno base64 de un chunk. */
function decodeTerrain(base64: string): Uint8Array {
  const binary = typeof atob === 'function' ? atob(base64) : Buffer.from(base64, 'base64').toString('binary');
  const out = new Uint8Array(binary.length);
  for (let i = 0; i < binary.length; i++) out[i] = binary.charCodeAt(i);
  return out;
}

function unitFromView(u: v1.UnitView): UnitView {
  return {
    id: u.id,
    playerId: u.playerId,
    cityId: u.cityId,
    unitType: u.unitType,
    x: u.x,
    y: u.y,
    hp: u.hp,
    maxHp: u.maxHp,
    status: u.status,
    movement: u.movement ?? null,
    garrisonCityId: u.garrisonCityId ?? null,
    carrying: u.carrying ?? 0,
    carryingResource: u.carryingResource ?? null,
  };
}

/** Un recurso que el servidor no manda (uno anterior) vale lo que había, o 0. */
function stocksFrom(s: v1.Stocks | undefined, prev?: CityStocks): CityStocks {
  return {
    WOOD: s?.WOOD ?? prev?.WOOD ?? 0,
    STONE: s?.STONE ?? prev?.STONE ?? 0,
    WINE: s?.WINE ?? prev?.WINE ?? 0,
    SILK: s?.SILK ?? prev?.SILK ?? 0,
    SPICES: s?.SPICES ?? prev?.SPICES ?? 0,
    FURS: s?.FURS ?? prev?.FURS ?? 0,
  };
}

function cityFromView(c: v1.CityView): CityView {
  return {
    ...c,
    stocks: stocksFrom(c.stocks),
    production: c.production ?? null,
    advance: c.advance ?? null,
    craft: c.craft ?? null,
    research: c.research ?? null,
    technologies: c.technologies ?? [],
    factionJoin: c.factionJoin ?? null,
    clan: c.clan ?? null,
    assault: c.assault ?? undefined,
    fallImmuneUntilMs: c.fallImmuneUntilMs ?? undefined,
  };
}

/** Un conjunto vacío compartido: la mayoría de los deltas no toca dos familias a la vez. */
const NO_IDS: ReadonlySet<number> = new Set<number>();

const INITIAL_CHANGES: WorldChanges = {
  revision: 0,
  all: true,
  units: NO_IDS,
  cities: NO_IDS,
  territories: NO_IDS,
  buildings: NO_IDS,
  fallenCities: NO_IDS,
  deadUnits: NO_IDS,
  terrain: false,
  forests: true,
  hills: true,
};

/**
 * El estado del mundo y sus reductores, sin atar a ningún store. El navegador lo
 * monta una vez en `useWorldStore`; cada bot (SPEC-BOTS, ADR-049) monta el suyo con
 * `createWorldStore`, porque varios jugadores en un proceso no pueden compartir uno.
 */
const createWorldState: StateCreator<WorldState> = (set, get) => {
  // Los mapas viven en esta clausura y se mutan en sitio: son los que el estado
  // expone como `ReadonlyMap`. Fuera del store nadie debe sustituirlos.
  const units = new Map<number, UnitView>();
  const cities = new Map<number, CityView>();
  // Dónde están las ciudades propias, aunque salgan del área de interés: «H» lleva a
  // ellas (SPEC-MULTI-CITY Q9). Sólo las olvida su caída o un cambio de jugador.
  const ownCityHomes = new Map<number, OwnCityHome>();
  const territories = new Map<number, TerritoryView>();
  const buildings = new Map<number, BuildingView>();
  // Páginas del registro pedidas y aún sin respuesta: requestId → beforeId (null
  // para la primera). No es estado observable.
  const eventLogRequests = new Map<string, number | null>();
  // Envíos y páginas de mensajes pedidos y aún sin respuesta (SPEC-MESSAGES).
  const messageSends = new Map<string, string>();
  const messagePageRequests = new Map<string, { otherPlayerId: string; beforeId: number | null }>();
  // Envíos y páginas del canal del clan pedidos y aún sin respuesta (SPEC-CLANS).
  const clanSends = new Set<string>();
  const clanPageRequests = new Map<string, number | null>();
  const terrain = new Map<string, ChunkTerrain>();
  const forests = new Map<string, ForestView>();
  const hills = new Map<string, HillView>();

  let revision = 0;
  const changed = (partial: Partial<Omit<WorldChanges, 'revision'>>): WorldChanges => ({
    revision: ++revision,
    all: false,
    units: NO_IDS,
    cities: NO_IDS,
    territories: NO_IDS,
    buildings: NO_IDS,
    fallenCities: NO_IDS,
    deadUnits: NO_IDS,
    terrain: false,
    forests: false,
    hills: false,
    ...partial,
  });
  const unitChanged = (id: number): WorldChanges => changed({ units: new Set([id]) });

  return {
    playerId: null,
    sessionId: null,
    world: null,
    tick: 0,
    units,
    cities,
    territories,
    buildings,
    terrain,
    forests,
    hills,
    treaties: [],
    tradeOffers: [],
    caravans: [],
    market: EMPTY_MARKET,
    eventLog: EMPTY_EVENT_LOG,
    notices: EMPTY_NOTICES,
    messages: EMPTY_MESSAGES,
    clans: EMPTY_CLANS,
    changes: INITIAL_CHANGES,
    selectedUnitId: null,
    homeCityId: null,
    ownCityHomes,
    lastError: null,

    // Cambiar de jugador cambia qué es «propio» en todas las entidades: se
    // señala el conjunto entero, que al conectar está vacío y al reconectar se
    // reemplaza enseguida por el snapshot.
    applyWelcome: (payload) =>
      set({
        playerId: payload.playerId,
        sessionId: payload.sessionId,
        world: payload.world,
        changes: changed({ all: true }),
      }),

    /**
     * El snapshot REEMPLAZA el estado observable, no lo mezcla.
     *
     * Es la razón por la que reconectar es fiable: no hay que reproducir deltas
     * perdidos ni razonar sobre qué se quedó a medias. Se tira lo que había y se
     * parte de la foto que acaba de enviar el servidor.
     *
     * El terreno es la excepción: es inmutable, así que los chunks ya conocidos se
     * conservan y sólo se añaden los nuevos.
     */
    applySnapshot: (payload) => {
      units.clear();
      for (const u of payload.units) units.set(u.id, unitFromView(u));

      territories.clear();
      for (const t of payload.territories) territories.set(t.id, { ...t });

      cities.clear();
      for (const c of payload.cities) cities.set(c.id, cityFromView(c));
      // SPEC-MULTI-CITY Q9: el servidor dice todas las propias, también las de fuera del
      // área; uno anterior no las manda, y se recuerdan las que se han visto.
      if (payload.ownCities !== undefined) {
        ownCityHomes.clear();
        for (const c of payload.ownCities) ownCityHomes.set(c.id, { x: c.centerX, y: c.centerY, era: c.era });
      }
      for (const c of payload.cities) {
        if (c.ownerPlayerId === get().playerId) ownCityHomes.set(c.id, { x: c.centerX, y: c.centerY, era: c.era });
      }

      buildings.clear();
      for (const b of payload.buildings ?? []) buildings.set(b.id, { ...b });

      // El snapshot trae todo el bosque a medias de su área: lo que no viene está lleno.
      forests.clear();
      for (const f of payload.forests ?? []) {
        if (f.regrowsAtMs !== null) forests.set(forestKey(f.x, f.y), { ...f, regrowsAtMs: f.regrowsAtMs });
      }
      // Igual la colina (SPEC-ECON-STONE).
      hills.clear();
      for (const h of payload.hills ?? []) {
        if (h.regrowsAtMs !== null) hills.set(forestKey(h.x, h.y), { ...h, regrowsAtMs: h.regrowsAtMs });
      }

      let newTerrain = false;
      for (const t of payload.terrain) {
        terrain.set(chunkKey(t.cx, t.cy), {
          cx: t.cx,
          cy: t.cy,
          size: t.size,
          tiles: decodeTerrain(t.terrain),
        });
        newTerrain = true;
      }

      const selected = get().selectedUnitId;
      set({
        tick: payload.tick,
        // Si la unidad seleccionada ya no está en el área de interés, se deselecciona.
        selectedUnitId: selected !== null && units.has(selected) ? selected : null,
        changes: changed({ all: true, terrain: newTerrain, forests: true, hills: true }),
        // Como el resto del snapshot, la lista de tratados se reemplaza (ADR-027 §5).
        treaties: [...(payload.treaties ?? [])].sort((a, b) => a.id - b.id),
        // Y la de ofertas de comercio, igual (SPEC-TRADE §6).
        tradeOffers: [...(payload.tradeOffers ?? [])].sort((a, b) => a.id - b.id),
        // Y la de caravanas (SPEC-CARAVANS §6).
        caravans: [...(payload.caravans ?? [])].sort((a, b) => a.unitId - b.unitId),
        // Y las ofertas propias del mercado (SPEC-MARKETS §6); el tablón se pide aparte.
        market: { ...get().market, own: [...(payload.marketOffers ?? [])].sort((a, b) => a.id - b.id) },
      });
    },

    applyServerMessage: (message) => {
      switch (message.type) {
        case 'session.welcome':
          get().applyWelcome(message.payload);
          break;

        case 'world.snapshot':
          get().applySnapshot(message.payload);
          break;

        case 'entity.spawn': {
          const u = message.payload.unit;
          units.set(u.id, unitFromView(u));
          set({ changes: unitChanged(u.id) });
          break;
        }

        case 'entity.update': {
          const p = message.payload;
          const existing = units.get(p.id);
          // Un delta sobre una entidad desconocida se ignora: llegará su spawn
          // o el próximo snapshot. Inventarla a partir de un delta parcial
          // produciría una unidad con campos fantasma.
          if (!existing) break;

          // Los campos ausentes no se tocan; `null` sí es un valor (cityId,
          // movement y garrisonCityId), por eso se compara con `undefined`.
          units.set(p.id, {
            ...existing,
            x: p.x !== undefined ? p.x : existing.x,
            y: p.y !== undefined ? p.y : existing.y,
            hp: p.hp !== undefined ? p.hp : existing.hp,
            status: p.status !== undefined ? p.status : existing.status,
            cityId: p.cityId !== undefined ? p.cityId : existing.cityId,
            movement: p.movement !== undefined ? p.movement : existing.movement,
            garrisonCityId: p.garrisonCityId !== undefined ? p.garrisonCityId : existing.garrisonCityId,
            carrying: p.carrying !== undefined ? p.carrying : existing.carrying,
            carryingResource: p.carryingResource !== undefined ? p.carryingResource : existing.carryingResource,
          });
          set({ changes: unitChanged(p.id) });
          break;
        }

        case 'entity.despawn': {
          const { id, reason } = message.payload;
          if (!units.delete(id)) break;
          const selected = get().selectedUnitId;
          set({
            selectedUnitId: selected === id ? null : selected,
            changes: changed({ units: new Set([id]), deadUnits: reason === 'DEAD' ? new Set([id]) : NO_IDS }),
          });
          break;
        }

        case 'territory.update': {
          // A diferencia de `entity.update`, esto NO es un delta parcial: el
          // mensaje trae el `TerritoryView` completo, geometría incluida
          // (RN-TERR-014). Por eso un territorio desconocido se añade en lugar de
          // ignorarse — no hay campos que quedaran sin rellenar.
          const t = message.payload.territory;
          territories.set(t.id, { ...t });
          set({ changes: changed({ territories: new Set([t.id]) }) });
          break;
        }

        case 'city.update': {
          const p = message.payload;
          const existing = cities.get(p.id);
          if (!existing) break;
          cities.set(p.id, {
            ...existing,
            name: p.name !== undefined ? p.name : existing.name,
            population: p.population !== undefined ? p.population : existing.population,
            populationLimit: p.populationLimit !== undefined ? p.populationLimit : existing.populationLimit,
            presenceState: p.presenceState !== undefined ? p.presenceState : existing.presenceState,
            protectionUntilMs: p.protectionUntilMs !== undefined ? p.protectionUntilMs : existing.protectionUntilMs,
            // Un servidor anterior a la piedra o a los bienes no los manda: se
            // conserva lo que había.
            stocks: p.stocks !== undefined ? stocksFrom(p.stocks, existing.stocks) : existing.stocks,
            production: p.production !== undefined ? p.production : existing.production,
            era: p.era !== undefined ? p.era : existing.era,
            advance: p.advance !== undefined ? p.advance : existing.advance,
            craft: p.craft !== undefined ? p.craft : existing.craft,
            // SPEC-TECHNOLOGIES §6: sólo llegan al dueño.
            research: p.research !== undefined ? p.research : existing.research,
            technologies: p.technologies !== undefined ? p.technologies : existing.technologies,
            faction: p.faction !== undefined ? p.faction : existing.faction,
            factionJoin: p.factionJoin !== undefined ? p.factionJoin : existing.factionJoin,
            clan: p.clan !== undefined ? p.clan : existing.clan,
            pillagedAtMs: p.pillagedAtMs !== undefined ? p.pillagedAtMs : existing.pillagedAtMs,
            besiegedAtMs: p.besiegedAtMs !== undefined ? p.besiegedAtMs : existing.besiegedAtMs,
            // SPEC-CITY-FALL §6: el asalto empieza (vista) o termina sin caída (null).
            assault: p.assault === undefined ? existing.assault : (p.assault ?? undefined),
          });
          // La era de una ciudad propia, para el tope de «Fundar ciudad» (RN-CITY-040).
          const home = ownCityHomes.get(p.id);
          if (home && p.era !== undefined) ownCityHomes.set(p.id, { ...home, era: p.era });
          set({ changes: changed({ cities: new Set([p.id]) }) });
          break;
        }

        case 'city.fallen': {
          // Una ciudad caída deja de existir, con sus edificios (SPEC-CITY-FALL §6): la
          // ciudad nueva de su dueño llega como cualquier ciudad que entra en la vista,
          // y al vencido, en el snapshot que le sigue.
          const p = message.payload;
          ownCityHomes.delete(p.cityId);
          if (!cities.delete(p.cityId)) break;
          const gone = new Set<number>();
          for (const [id, b] of buildings) {
            if (b.cityId === p.cityId) {
              buildings.delete(id);
              gone.add(id);
            }
          }
          set({ changes: changed({ cities: new Set([p.cityId]), fallenCities: new Set([p.cityId]), buildings: gone }) });
          break;
        }

        case 'building.spawn': {
          // Como territory.update, trae la vista completa: un edificio que no
          // se conocía se añade, uno conocido se reemplaza.
          const b = message.payload.building;
          buildings.set(b.id, { ...b });
          set({ changes: changed({ buildings: new Set([b.id]) }) });
          break;
        }

        case 'building.update': {
          const p = message.payload;
          const existing = buildings.get(p.id);
          if (!existing) break;
          buildings.set(p.id, {
            ...existing,
            status: p.status,
            hp: p.hp !== undefined ? p.hp : existing.hp,
            // SPEC-CASTLE-AGE §6: el objetivo del castillo; null deja de apuntar,
            // ausente no cambia.
            targetUnitId: p.targetUnitId !== undefined ? p.targetUnitId : existing.targetUnitId,
          });
          set({ changes: changed({ buildings: new Set([p.id]) }) });
          break;
        }

        case 'building.destroyed': {
          // Una casa derribada por un asedio deja de existir, como una unidad
          // muerta (SPEC-COMBAT-SIEGE §6): la escena la retira por su id.
          const p = message.payload;
          if (!buildings.delete(p.id)) break;
          set({ changes: changed({ buildings: new Set([p.id]) }) });
          break;
        }

        case 'treaty.update':
          set({ treaties: applyTreatyUpdate(get().treaties, message.payload.treaty) });
          break;

        case 'trade.update':
          set({ tradeOffers: applyTradeUpdate(get().tradeOffers, message.payload.offer) });
          break;

        case 'caravan.update':
          set({ caravans: applyCaravanUpdate(get().caravans, message.payload.caravan) });
          break;

        case 'market.update':
          set({ market: applyMarketUpdate(get().market, message.payload.offer, get().playerId) });
          break;

        case 'market.listing':
          set({ market: applyMarketListing(get().market, message.payload.offers) });
          break;

        case 'forest.update': {
          // Sin instante de regeneración, el tile vuelve a estar lleno y sale de la capa.
          const f = message.payload;
          if (f.regrowsAtMs === null) forests.delete(forestKey(f.x, f.y));
          else forests.set(forestKey(f.x, f.y), { ...f, regrowsAtMs: f.regrowsAtMs });
          set({ changes: changed({ forests: true }) });
          break;
        }

        case 'hill.update': {
          // Como el bosque: sin instante de regeneración, la colina vuelve a estar llena.
          const h = message.payload;
          if (h.regrowsAtMs === null) hills.delete(forestKey(h.x, h.y));
          else hills.set(forestKey(h.x, h.y), { ...h, regrowsAtMs: h.regrowsAtMs });
          set({ changes: changed({ hills: true }) });
          break;
        }

        case 'unit.movement.started': {
          const { unitId, movement } = message.payload;
          const existing = units.get(unitId);
          if (!existing) break;
          units.set(unitId, { ...existing, movement, status: 'MOVING' });
          set({ changes: unitChanged(unitId) });
          break;
        }

        case 'unit.movement.completed': {
          const { unitId, finalPosition } = message.payload;
          const existing = units.get(unitId);
          if (!existing) break;
          units.set(unitId, {
            ...existing,
            movement: null,
            status: 'IDLE',
            x: finalPosition.x,
            y: finalPosition.y,
          });
          set({ changes: unitChanged(unitId) });
          break;
        }

        case 'unit.movement.cancelled': {
          const { unitId, stoppedAt } = message.payload;
          const existing = units.get(unitId);
          if (!existing) break;
          units.set(unitId, {
            ...existing,
            movement: null,
            status: 'IDLE',
            x: stoppedAt.x,
            y: stoppedAt.y,
          });
          set({ changes: unitChanged(unitId) });
          break;
        }

        case 'event_log.page': {
          const id = message.requestId;
          const before = id !== undefined ? eventLogRequests.get(id) : undefined;
          if (id === undefined || before === undefined) break;
          eventLogRequests.delete(id);
          set({ eventLog: applyEventLogPage(get().eventLog, message.payload, before) });
          break;
        }

        case 'event_log.notice':
          // No es una entrada: no toca la lista ni el cursor (RN-NOTICE-004).
          set({ notices: applyNotice(get().notices, message.payload) });
          break;

        case 'message.new': {
          if (message.requestId !== undefined) messageSends.delete(message.requestId);
          set({ messages: applyNewMessage(get().messages, message.payload.message, get().playerId) });
          break;
        }

        case 'message.inbox':
          set({ messages: applyInbox(get().messages, message.payload) });
          break;

        case 'message.page': {
          const id = message.requestId;
          const req = id !== undefined ? messagePageRequests.get(id) : undefined;
          if (id === undefined || req === undefined) break;
          messagePageRequests.delete(id);
          set({ messages: applyPage(get().messages, message.payload, req.beforeId) });
          break;
        }

        case 'clan.update': {
          const antes = get().clans.clan?.id ?? null;
          const clans = applyClanUpdate(get().clans, message.payload);
          const despues = clans.clan?.id ?? null;
          if (antes === despues) {
            set({ clans });
            break;
          }
          // Entrar o salir de un clan cambia qué territorios de clan son propios en
          // el mapa (SPEC-CLAN-TERRITORIES §4.8): se vuelven a proyectar.
          const deClan = new Set<number>();
          for (const t of territories.values()) if (t.ownerType === 'CLAN') deClan.add(t.id);
          set(deClan.size > 0 ? { clans, changes: changed({ territories: deClan }) } : { clans });
          break;
        }

        case 'clan.info':
          set({ clans: applyClanInfo(get().clans, message.payload) });
          break;

        case 'clan.chat.new':
          if (message.requestId !== undefined) clanSends.delete(message.requestId);
          set({ clans: applyChatNew(get().clans, message.payload.message, get().playerId) });
          break;

        case 'clan.chat.page': {
          // Sólo las páginas pedidas: una respuesta tardía de otra pestaña no pisa nada.
          const id = message.requestId;
          if (id === undefined || !clanPageRequests.has(id)) break;
          const before = clanPageRequests.get(id) ?? null;
          clanPageRequests.delete(id);
          set({ clans: applyChatPage(get().clans, message.payload, before) });
          break;
        }

        case 'unit.move.rejected':
          set({ lastError: { code: message.payload.code, message: message.payload.message } });
          break;

        case 'system.error': {
          // El rechazo de un envío al canal va a su cuadro de texto (SPEC-CLANS §4.8).
          if (message.requestId !== undefined && clanSends.has(message.requestId)) {
            clanSends.delete(message.requestId);
            set({ clans: applyChatSendError(get().clans, message.payload.code, message.payload.message) });
            break;
          }
          // El rechazo de un envío va a su conversación (SPEC-MESSAGES §4.6).
          const other = message.requestId !== undefined ? messageSends.get(message.requestId) : undefined;
          if (other !== undefined) {
            messageSends.delete(message.requestId!);
            set({ messages: applySendError(get().messages, other, message.payload.code, message.payload.message) });
            break;
          }
          set({ lastError: { code: message.payload.code, message: message.payload.message } });
          break;
        }

        default:
          // session.pong y unit.move.accepted no alteran el estado observable
          // del mundo.
          break;
      }
    },

    // La selección es estado de interfaz, pero la escena la dibuja: la unidad
    // que la pierde y la que la gana se señalan como cambiadas.
    selectUnit: (unitId) => {
      const previous = get().selectedUnitId;
      if (previous === unitId) return;
      const ids = new Set<number>();
      if (previous !== null) ids.add(previous);
      if (unitId !== null) ids.add(unitId);
      set({ selectedUnitId: unitId, changes: changed({ units: ids }) });
    },

    setHomeCity: (cityId) => {
      if (get().homeCityId !== cityId) set({ homeCityId: cityId });
    },

    expectEventLogPage: (requestId, beforeId) => {
      eventLogRequests.set(requestId, beforeId);
    },

    markEventLogSeen: (upToId) => {
      set({ eventLog: markSeenLocally(get().eventLog, upToId) });
    },

    markNoticesOpened: () => {
      set({ notices: markLogOpened(get().notices) });
    },

    setTabHidden: (hidden) => {
      set({ notices: setTabHidden(get().notices, hidden), messages: setMessagesTabHidden(get().messages, hidden) });
    },

    expectMessageSend: (requestId, otherPlayerId) => {
      messageSends.set(requestId, otherPlayerId);
    },

    expectMessagePage: (requestId, otherPlayerId, beforeId) => {
      messagePageRequests.set(requestId, { otherPlayerId, beforeId });
    },

    openConversation: (otherPlayerId, otherCityId, otherCityName) => {
      set({ messages: openConversation(get().messages, otherPlayerId, otherCityId, otherCityName) });
    },

    closeConversation: () => {
      set({ messages: closeConversation(get().messages) });
    },

    markConversationRead: (otherPlayerId) => {
      set({ messages: markConversationRead(get().messages, otherPlayerId) });
    },

    dismissMessagesWhileAway: () => {
      set({ messages: dismissWhileAway(get().messages) });
    },

    expectClanChatSend: (requestId) => {
      clanSends.add(requestId);
    },

    expectClanChatPage: (requestId, beforeId) => {
      clanPageRequests.set(requestId, beforeId);
    },

    setClanChatReading: (reading) => {
      set({ clans: setChatReading(get().clans, reading) });
    },

    closeClanInfo: () => {
      set({ clans: { ...get().clans, info: null } });
    },

    reset: () => {
      units.clear();
      cities.clear();
      ownCityHomes.clear();
      territories.clear();
      buildings.clear();
      terrain.clear();
      forests.clear();
      hills.clear();
      set({
        playerId: null,
        sessionId: null,
        world: null,
        tick: 0,
        selectedUnitId: null,
        homeCityId: null,
        lastError: null,
        treaties: [],
        tradeOffers: [],
        caravans: [],
        market: EMPTY_MARKET,
        eventLog: EMPTY_EVENT_LOG,
        notices: EMPTY_NOTICES,
        messages: EMPTY_MESSAGES,
        clans: EMPTY_CLANS,
        changes: changed({ all: true }),
      });
      eventLogRequests.clear();
      messageSends.clear();
      messagePageRequests.clear();
      clanSends.clear();
      clanPageRequests.clear();
    },
  };
};

export const useWorldStore = create<WorldState>(createWorldState);

/** Un store del mundo propio y sin React: el de cada bot (SPEC-BOTS §4.2). */
export function createWorldStore(): StoreApi<WorldState> {
  return createStore<WorldState>()(createWorldState);
}

/** Terreno de un tile concreto, o `undefined` si su chunk no está cargado. */
export function terrainAt(
  terrain: ReadonlyMap<string, ChunkTerrain>,
  chunkSize: number,
  x: number,
  y: number,
): number | undefined {
  const cx = Math.floor(x / chunkSize);
  const cy = Math.floor(y / chunkSize);
  const chunk = terrain.get(chunkKey(cx, cy));
  if (!chunk) return undefined;
  const localX = x - cx * chunkSize;
  const localY = y - cy * chunkSize;
  return chunk.tiles[localY * chunk.size + localX];
}

/** El chunk `(cx, cy)` si ya llegó su terreno. */
export function chunkAt(
  terrain: ReadonlyMap<string, ChunkTerrain>,
  cx: number,
  cy: number,
): ChunkTerrain | undefined {
  return terrain.get(chunkKey(cx, cy));
}

export { chunkKey, decodeTerrain };
