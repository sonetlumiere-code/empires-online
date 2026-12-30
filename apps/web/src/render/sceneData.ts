/**
 * Lo que la escena recibe del store, sin Pixi.
 *
 * Separado de `scene.ts` para que la proyección (`projection.ts`) y sus tests
 * no carguen PixiJS, que no existe en Node.
 *
 * Ver ../../../../docs/architecture/frontend.md §7.3
 */
import type { MarkTone } from '../state/cityFall';
import type { ActiveMovement } from '../state/interpolation';
import type { ChunkTerrain } from '../state/world';

export interface SceneUnit {
  readonly id: number;
  readonly x: number;
  readonly y: number;
  readonly movement: ActiveMovement | null;
  readonly isOwn: boolean;
  readonly isSelected: boolean;
  /** Trabaja en un bosque o en una colina (`WORKING`, SPEC-ECON-WOOD): se dibuja con su marca. */
  readonly working: boolean;
  /**
   * Qué recoge mientras trabaja, por el terreno de su tile (RN-LOOK-017); `null` si no
   * trabaja o si ese terreno no ha llegado o no da nada.
   */
  readonly workResource: 'WOOD' | 'STONE' | null;
  /** Lo que lleva encima; 0 si nada. */
  readonly carrying: number;
  /** El recurso de `carrying`, tal cual lo envió el servidor; `null` si no lo dijo. */
  readonly carryingResource: string | null;
  /**
   * Su tipo (`UnitType`): cada uno tiene su silueta. El aldeano es un círculo, el
   * guerrero un rombo, la caravana un carro (SPEC-CARAVANS) y cada unidad de
   * civilización la suya (SPEC-CIVILIZATION-UNITS Q7).
   */
  readonly unitType: string;
  /** Golpea a su objetivo (`ATTACKING`). */
  readonly attacking: boolean;
  /** Vida que le queda, de 0 a 1: por debajo de 1 lleva su barra. */
  readonly hpRatio: number;
  /** Sostiene un estandarte (`CLAIMING`), con el tono para quien mira; `null` si no (SPEC-ASSAULT-MAP §4.1). */
  readonly standard: MarkTone | null;
}

/** El hueco de un edificio: su ciudad y el desplazamiento de su ancla respecto al centro. */
export interface HouseSlot {
  readonly cityId: number;
  readonly dx: number;
  readonly dy: number;
}

export interface SceneBuilding {
  readonly id: number;
  /** El centro de su hueco, en tiles continuos: donde se apoya el dibujo (SPEC-CITY-SCALE §4.8). */
  readonly x: number;
  readonly y: number;
  /** El orden de dibujo, por la esquina delantera de su hueco. */
  readonly depth: number;
  /** El de la mitad delantera de la muralla. */
  readonly frontDepth: number;
  readonly type: string;
  /** `UNDER_CONSTRUCTION` o `COMPLETE`, tal cual lo envió el servidor. */
  readonly status: string;
  readonly isOwn: boolean;
  /** Vida que le queda frente a un asedio, de 0 a 1: por debajo de 1 lleva su barra. */
  readonly hpRatio: number;
  /** Cuándo se completa, en obras: su tramo sale de lo que falta (SPEC-WORLD-LOOK §4.5). */
  readonly completesAtMs: number;
  /** La unidad a la que apunta un castillo, o `null` (SPEC-CASTLE-AGE §4.7). */
  readonly targetUnitId: number | null;
  /** Su hueco, del que sale qué casa es (RN-LOOK-034); `null` sin su ciudad a la vista. */
  readonly slot: HouseSlot | null;
}

export interface SceneCity {
  readonly id: number;
  readonly centerX: number;
  readonly centerY: number;
  readonly name: string;
  readonly presenceState: string;
  readonly isOwn: boolean;
  /** Bajo asalto: cuándo cae y el tono para quien mira; `null` si no (SPEC-ASSAULT-MAP §4.2). */
  readonly assault: { readonly endsAtMs: number; readonly tone: MarkTone } | null;
}

export interface SceneTerritory {
  readonly id: number;
  readonly minX: number;
  readonly minY: number;
  readonly maxX: number;
  readonly maxY: number;
  /** Tal cual lo envió el servidor. El cliente NO deduce ownership. */
  readonly ownerType: string;
  readonly isOwn: boolean;
  /** Es del clan del jugador (SPEC-CLAN-TERRITORIES §4.8). */
  readonly isOwnClan: boolean;
  /** En disputa: hay una reclamación activa (SPEC-TERRITORY-CONQUEST). */
  readonly contested: boolean;
}

/** De dónde saca la escena el terreno. El mapa de chunks del store es estable, así que basta con consultarlo. */
export interface TerrainSource {
  readonly chunkSize: number;
  /** El chunk `(cx, cy)` si ya llegó su terreno. */
  chunkAt(cx: number, cy: number): ChunkTerrain | undefined;
}

/**
 * Un cambio para la escena: SÓLO lo que cambió desde el anterior.
 *
 * Con `complete`, las tres listas son el conjunto entero y la escena retira
 * lo que no esté en ellas (snapshot, reconexión, primera vez); si no, lleva
 * las entidades tocadas y los ids de las que dejan de dibujarse.
 */
export interface SceneUpdate {
  readonly complete: boolean;
  readonly units: readonly SceneUnit[];
  readonly removedUnits: readonly number[];
  /** De `removedUnits`, las que murieron: se desvanecen en vez de desaparecer (SPEC-WORLD-LOOK §4.5). */
  readonly deadUnits: readonly number[];
  readonly cities: readonly SceneCity[];
  readonly removedCities: readonly number[];
  /** De `removedCities`, las que cayeron: se desvanecen en vez de desaparecer (SPEC-ASSAULT-MAP Q5). */
  readonly fallenCities: readonly number[];
  readonly territories: readonly SceneTerritory[];
  readonly removedTerritories: readonly number[];
  readonly buildings: readonly SceneBuilding[];
  readonly removedBuildings: readonly number[];
  /** Fuente de terreno si hay chunks nuevos o es un cambio completo; `null` si el terreno no cambió. */
  readonly terrain: TerrainSource | null;
  /**
   * Todos los tiles de bosque que no están llenos, si la capa cambió; `null` si
   * no. Son pocos y cambian despacio: la escena los redibuja enteros.
   */
  readonly forests: readonly SceneForest[] | null;
  /** Igual para la colina picada (SPEC-ECON-STONE); `null` si la capa no cambió. */
  readonly hills: readonly SceneForest[] | null;
}

/** Un tile de bosque talado del todo o en parte (SPEC-ECON-FOREST). */
export interface SceneForest {
  readonly x: number;
  readonly y: number;
  readonly remaining: number;
}
