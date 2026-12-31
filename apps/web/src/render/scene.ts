/**
 * Escena isométrica en PixiJS.
 *
 * Vive FUERA del árbol de React a propósito: React gestiona el HUD y los menús,
 * PixiJS gestiona el mundo. Reconciliar cada frame del mundo a través del
 * renderizado de React sería tirar el rendimiento por una comodidad que no
 * necesitamos.
 *
 * La escena recibe del store sólo lo que CAMBIÓ (`apply(SceneUpdate)`): crea,
 * actualiza o retira esos sprites y nada más. Por frame sólo trabaja sobre las
 * unidades activas —en movimiento, recién cambiadas o con un desfase por
 * corregir—; una unidad quieta no cuesta nada hasta que llega su delta.
 *
 * Ver ../../../../docs/architecture/frontend.md
 */
import { AlphaFilter, Application, ColorMatrixFilter, Container, Graphics, Rectangle, Text, type Sprite } from 'pixi.js';

import { TILE_H, TILE_W, rootTransform, screenToTile, worldToIso, type Camera, type Point, type Tile } from './iso';
import type { CameraController } from './camera';
import {
  chunkRectOf,
  expandRect,
  rectContains,
  rectEquals,
  visibleIsoRect,
  visibleWorldRect,
  type Rect,
} from './culling';
import {
  CITY_IMAGE,
  CITY_IMAGE_KIND,
  CODE_SCALE,
  buildingArt,
  buildingFrontImage,
  buildingImage,
  buildingImageKinds,
  cityArt,
  codeScaleOf,
} from './art/buildingArt';
import { buildingBarTop, pennantOf, shotHeight, topWithPennant, wallBar, type ImagePlace } from './buildingPlace';
import { URBAN_SIDE, assaultOutline, cityDepth, clearedByCity, frontTiles, urbanTiles } from './cityGeometry';
import { CODE_SHEET, decorDepth, decorOf, decorRows, planFrame, terrainMesh, waveMesh, type Sheet } from './art/chunkMesh';
import { CODE_TREE_COVER, IMAGE_TREE_COVER, ghostArea, hiddenByTree } from './occlusion';
import {
  AMBIENT_FRAMES,
  DEATH_MS,
  DEFAULT_FACING,
  FLASH_MS,
  ambientFrame,
  animOf,
  facingOf,
  frameOf,
  isAnimated,
  siteStage,
  type Facing,
} from './art/frames';
import {
  Corpses,
  DEFAULT_DIR8,
  facing8Of,
  imageAnimOf,
  imageFrameOf,
  leavesCorpse,
  loadApart,
  ownerTint,
  unitImage,
} from './art/imageFrames';
import {
  BASE_LOOK, BORDER_LOOK, DRY_LOOK, EARTH_LOOK, FOAM_LOOK, GRASS_BORDER_LOOK, SAND_LOOK, SHALLOW_LOOK, WATER_EDGE_LOOK,
  baseLayers, borderLayers, cityEarth, dryLayer, groundOf, neighboursKnown, shoreLayer, type GroundAt,
} from './art/ground';
import { GroundTextures } from './art/groundTextures';
import { startImageArt, type ArrivedAtlas, type ArrivedGround, type ImageArtLoader } from './art/imageLoad';
import { IMAGE_DECOR, decorKind, unitKind, type Dir8, type ImageKind } from './art/imageNames';
import { ArtTextures, ImageTextures, browserImageDeps, type ImageArt } from './art/textures';
import { LOAD_NAME, standardName, unitName } from './art/units';
import { RenderReconciler } from './reconciler';
import type {
  SceneBuilding,
  SceneCity,
  SceneForest,
  SceneTerritory,
  SceneUnit,
  SceneUpdate,
  TerrainSource,
} from './sceneData';
import { standardLift, unitAtTile, unitDepth, unitFootprint, unitTop } from './unitPlace';
import { assaultCountdownText, type MarkTone } from '../state/cityFall';
import type { ChunkTerrain } from '../state/world';

export type {
  SceneBuilding,
  SceneCity,
  SceneForest,
  SceneTerritory,
  SceneUnit,
  SceneUpdate,
  TerrainSource,
} from './sceneData';

/** Capacidad de un tile de bosque (forest.Capacity del servidor): sólo para dosificar el dibujo. */
const FOREST_CAPACITY = 100;
/** Bosque talado del todo: tierra con tocones. */
const FOREST_DEPLETED_COLOR = 0x8a6d43;
/** Capacidad de un tile de colina (deposit.Hill.Capacity del servidor): sólo para dosificar el dibujo. */
const HILL_CAPACITY = 100;
/** Colina picada del todo: roca clara con cascotes. */
const HILL_DEPLETED_COLOR = 0xb9b2a0;

/** Colores por tipo de terreno (índice = valor del byte de TerrainType). */
const TERRAIN_COLORS = [
  0x6a9a3b, // 0 GRASSLAND
  0x2f6b33, // 1 FOREST
  0x8a7f5c, // 2 HILL
  0x6b6b6b, // 3 MOUNTAIN
  0x2f6f9f, // 4 WATER
  0xb59b66, // 5 ROAD
] as const;

/**
 * Holgura del recorte de entidades, en píxeles de escena: más que media
 * muralla (3,5 tiles y su torre) y que el centro urbano de imagen con su enseña y su
 * nombre encima, lo que más se aleja de su punto.
 */
const ENTITY_CULL_MARGIN_PX = 4.5 * TILE_W;

export interface SceneCallbacks {
  /** El jugador hizo clic sobre un tile del mundo. */
  onTileClick?: (tile: Tile) => void;
  /** El jugador hizo clic sobre una unidad. */
  onUnitClick?: (unitId: number) => void;
  /**
   * Cada frame, tras mover la cámara, con su centro en tiles continuos. Es por
   * donde la página decide si enviar session.view: la escena nunca envía nada.
   */
  onCameraFrame?: (center: Point) => void;
}

export interface SceneOptions {
  /**
   * Las imágenes de `public/art/` (SPEC-WORLD-SPRITES §4.9): apagadas, la escena es la de
   * siempre y no se pide nada (RN-LOOK-014).
   */
  readonly images?: boolean;
}

/** Un dibujo de imagen en la escena: el cuerpo y su máscara en el sprite de la entidad, la sombra en su capa. */
interface ImageSprites {
  readonly body: Sprite;
  readonly mask: Sprite;
  readonly shadow: Sprite;
  /** Si el dibujo puesto lleva sombra. */
  hasShadow: boolean;
}

/** Un cadáver (RN-LOOK-011): el sprite de la unidad muerta, que ya no es una entidad. */
interface Corpse {
  readonly sprite: Container;
  readonly img: ImageSprites;
  readonly unitType: string;
  readonly dir: Dir8;
  shown: string;
}

/**
 * La opacidad de la capa de sombras de las imágenes, puesta una vez en la capa (§4.5). Desde
 * SPEC-FOREST-DECOR (Q6) es algo mayor que la de las sombras pintadas por código (`PALETTE.shadow`).
 */
const SHADOW_ALPHA = 0.45;
/** La silueta de una unidad tapada (SPEC-FOREST-DECOR Q7): el color de su dueño, clareado para que se lea sobre el verde, y su opacidad. */
const GHOST_OWN = [0.5, 0.76, 1] as const;
const GHOST_OTHER = [1, 0.5, 0.42] as const;
const GHOST_ALPHA = 0.62;

interface UnitEntry {
  readonly sprite: Container;
  readonly body: Graphics;
  /** El estandarte de quien lo sostiene (SPEC-ASSAULT-MAP §4.1); vacío si no. */
  readonly standard: Graphics;
  /** Su dibujo, su carga y su estandarte; `null` si no hay atlas y se pinta la silueta. */
  readonly art: { readonly body: Sprite; readonly load: Sprite; readonly standard: Sprite } | null;
  /** Su dibujo de imagen, si su tipo lo tiene (SPEC-WORLD-SPRITES); se crea la primera vez. */
  img: ImageSprites | null;
  /** Hacia dónde mira, y el dibujo puesto: sólo se cambia cuando es otro. */
  facing: Facing;
  /** Hacia dónde mira con imágenes: una de ocho (RN-LOOK-010). */
  dir8: Dir8;
  shown: string;
  /** Lo que le queda del destello del último golpe. */
  flashMs: number;
  /** Si un árbol le tapa el cuerpo, y la silueta que se pinta entonces encima (RN-LOOK-033); se crea la primera vez. */
  hidden: boolean;
  ghost: Sprite | null;
  unit: SceneUnit;
}

interface CityEntry {
  readonly sprite: Container;
  readonly body: Graphics;
  readonly label: Text;
  /** El contorno y la cuenta atrás de la ciudad bajo asalto (SPEC-ASSAULT-MAP §4.2). */
  readonly outline: Graphics;
  readonly countdown: Text;
  /** El dibujo del catálogo; `null` si no hay atlas y se pinta la silueta. */
  readonly art: Sprite | null;
  /** El texto que enseña la cuenta atrás: sólo se reescribe cuando cambia. */
  shown: string;
  /** Su imagen, si ha llegado (SPEC-CITY-SCALE §4.8); se crea la primera vez. */
  img: ImageSprites | null;
  /** Lo alto de lo pintado sobre el centro: encima van la cuenta atrás y el nombre. */
  top: number;
  /** La tierra pisada bajo su bloque (SPEC-GROUND §4.5); `null` sin el suelo continuo. */
  earth: Container | null;
  city: SceneCity;
}

/** Los tonos de las marcas del asalto (SPEC-ASSAULT-MAP §4.3): el rojo de `--danger`, el dorado de lo propio, el naranja de la disputa. */
const TONE_COLORS: Readonly<Record<MarkTone, number>> = { loss: 0xff6b6b, own: 0xffd23f, other: 0xe0a030 };

/** Lo alto del centro urbano dibujado por código sobre su centro, con su enseña. */
const CITY_TOP_PX = 48 * CODE_SCALE.city;

/** De dónde sale el disparo de un castillo dibujado por código. */
const CODE_SHOT_PX = -TILE_H * 1.1 * CODE_SCALE.castle;

/** Lo que tarda en desvanecerse una ciudad que cae a la vista (SPEC-ASSAULT-MAP Q5). */
const FALL_FADE_MS = 1_000;

/** El tinte del golpe recibido. */
const FLASH_TINT = 0xff7a6a;

/** La mitad del frente de la muralla: su dibujo por código, su imagen y, encima, la enseña y la barra. */
interface FrontHalf {
  readonly sprite: Container;
  readonly art: Sprite;
  readonly body: Graphics;
  img: ImageSprites | null;
}

interface BuildingEntry {
  readonly sprite: Container;
  readonly body: Graphics;
  /** El dibujo del catálogo; `null` si no hay atlas y se pinta la silueta. */
  readonly art: Sprite | null;
  /** Lo que va por delante de la ciudad (media muralla), con su propio orden. */
  readonly front: FrontHalf | null;
  /** Su dibujo de imagen, si su tipo lo tiene (SPEC-WORLD-SPRITES); se crea la primera vez. */
  img: ImageSprites | null;
  /** El tramo de la obra pintado, para repintar cuando cambia. */
  stage: string;
  /** La altura de la que sale su disparo, si es un castillo: la da lo pintado. */
  shotY: number;
  building: SceneBuilding;
}

interface ChunkEntry {
  readonly cx: number;
  readonly cy: number;
  readonly ground: Container;
  /** Las fronteras y la orilla del suelo continuo, dentro de `ground`; `null` sin él. */
  edges: Container | null;
  /** Qué chunks vecinos habían llegado al pintar `edges`: si cambia, se rehacen (ADR-056 §3). */
  known: number;
  /** Árboles y rocas, una fila por diagonal, entre las entidades y con su orden (RN-LOOK-032); vacío si no tiene. */
  decor: Container[];
  /** Las sombras de sus adornos de imagen, en la capa de sombras; `null` si no tiene. */
  decorShadow: Container | null;
  /** Las olas, una malla por fotograma: sólo se ve la que toca; vacío sin agua o sin atlas. */
  readonly waves: readonly Container[];
}

/** Clave única de un chunk, también con coordenadas negativas (los bordes del mundo). */
const chunkKeyOf = (cx: number, cy: number): number => (cx + 32_768) * 65_536 + (cy + 32_768);
/** Clave de un tile en los mapas de lo que queda; los tiles del mundo no son negativos. */
const tileKeyOf = chunkKeyOf;

/** Bosque o colina llenos: los que no vienen en la capa de lo talado o picado. */
const FULL = 100;

export class IsoScene {
  private app: Application | null = null;
  /** Los dibujos del catálogo (SPEC-WORLD-LOOK); `null` si el navegador no pudo: siluetas. */
  private art: ArtTextures | null = null;
  /** Los atlas de imagen que han llegado (SPEC-WORLD-SPRITES); `null` con el interruptor apagado. */
  private images: ImageTextures | null = null;
  /** El suelo continuo (SPEC-GROUND); `null` si el motor no puede: el suelo de antes. */
  private ground: GroundTextures | null = null;
  /** Quien pide los atlas: los de un tipo de unidad, cuando entra la primera (RN-LOOK-019). */
  private imageLoader: ImageArtLoader<ImageBitmap> | null = null;
  /** Las sombras de las imágenes, bajo los adornos y las entidades, con la opacidad en la capa (§4.5). */
  private readonly shadowLayer = new Container();
  private readonly corpses = new Corpses<Corpse>();
  /** Lo que queda en los tiles de bosque y de colina que no están llenos. */
  private remaining = new Map<number, number>();
  /** Los tiles de la zona urbana de las ciudades que se dibujan. */
  private readonly urban = new Set<number>();
  /** Los de delante de esas ciudades, donde el bosque no se pinta (RN-LOOK-037). */
  private readonly cityFront = new Set<number>();
  private forestsLeft: readonly SceneForest[] = [];
  private hillsLeft: readonly SceneForest[] = [];
  private readonly root = new Container();
  private readonly terrainLayer = new Container();
  /** La tierra pisada de las ciudades, sobre el suelo de los chunks. */
  private readonly earthLayer = new Container();
  /** La madera del bosque, encima del terreno, que no cambia (SPEC-ECON-FOREST). */
  private readonly forestLayer = new Graphics();
  private readonly hillLayer = new Graphics();
  private readonly territoryLayer = new Container();
  /** Las siluetas de las unidades tapadas por un árbol, encima de todo lo que se levanta, por dueño (RN-LOOK-033). */
  private readonly ghostLayers = { own: new Container(), other: new Container() };
  /** Cambiaron los árboles en pie: hay que volver a mirar qué unidades quedan tapadas. */
  private ghostDirty = false;
  private readonly waveLayer = new Container();
  /** El fotograma de las olas que se ve. */
  private waveFrame = 0;
  private readonly entityLayer = new Container();
  /** La línea de cada castillo hacia su objetivo, encima de todo (SPEC-CASTLE-AGE §4.7). */
  private readonly shotLayer = new Graphics();
  /** Un `Graphics` por chunk de terreno a la vista (con un chunk de holgura al retirarlos). */
  private readonly chunks = new Map<number, ChunkEntry>();
  private readonly units = new Map<number, UnitEntry>();
  private readonly cities = new Map<number, CityEntry>();
  private readonly buildings = new Map<number, BuildingEntry>();
  /** Las ciudades bajo asalto: sólo ellas refrescan su cuenta atrás por frame. */
  private readonly assaulted = new Set<number>();
  /** Las ciudades que cayeron a la vista y se están desvaneciendo. */
  private readonly fading: { sprite: Container; elapsedMs: number; totalMs: number }[] = [];
  /** Las unidades con algo que animar: las demás no cuestan nada por frame. */
  private readonly animated = new Set<number>();
  /** Los edificios en obras: los únicos que miran su plazo. */
  private readonly sites = new Set<number>();
  /** El jugador pide menos movimiento (RN-LOOK-006); se mira en cada frame, puede cambiar. */
  private readonly lessMotion: Pick<MediaQueryList, 'matches'> =
    typeof window !== 'undefined' && window.matchMedia ? window.matchMedia('(prefers-reduced-motion: reduce)') : { matches: false };
  /** Los castillos que apuntan a alguien: los únicos que dibujan su línea. */
  private readonly aiming = new Set<number>();
  // La clave incluye el dueño: cambiar de dueño obliga a redibujar, y comparar
  // la firma es más barato que reconstruir el gráfico.
  private readonly territoryShapes = new Map<number, { signature: string; graphic: Graphics }>();
  /** Unidades que hay que reconciliar este frame: en movimiento, recién cambiadas o con desfase pendiente. */
  private readonly active = new Set<number>();
  /** Algún `zIndex` cambió o entró un sprite desde la última ordenación. */
  private sortDirty = false;
  private terrain: TerrainSource | null = null;
  /** Llegaron chunks nuevos desde la última sincronización del terreno. */
  private terrainDirty = false;
  /** Rectángulo de tiles que cubría la cámara en el último frame: si no cambia, no se recalcula nada. */
  private worldRect: Rect | null = null;
  /** Viewport en píxeles de escena con la holgura de las entidades; `null` antes del primer frame. */
  private isoRect: Rect | null = null;
  // Posición dibujada de cada unidad: la interpolación más la corrección
  // gradual de las discontinuidades que traen los deltas (frontend.md §5.3).
  private reconciler = new RenderReconciler();

  // La cámara de este frame: la usan el dibujo y el picking (frontend.md §7.4.1).
  private camera: Camera | null = null;
  /** El zoom del último recorte: cambiarlo recalcula lo que se ve y la escala de los nombres. */
  private lastZoom = 0;

  constructor(
    private readonly cameraController: CameraController,
    private readonly callbacks: SceneCallbacks,
    /** Instante del SERVIDOR, ya corregido por el desfase de reloj. Se evalúa en cada frame. */
    private readonly serverTimeMs: () => number,
    private readonly options: SceneOptions = {},
  ) {}

  /** Inicializa PixiJS sobre un canvas ya montado. */
  async mount(canvas: HTMLCanvasElement, width: number, height: number): Promise<void> {
    const app = new Application();
    await app.init({
      canvas,
      width,
      height,
      antialias: true,
      background: 0x1a1a1f,
      resolution: window.devicePixelRatio || 1,
      autoDensity: true,
    });

    this.app = app;
    this.art = ArtTextures.create();
    this.ground = this.art ? GroundTextures.create(app.renderer) : null;
    this.root.addChild(this.terrainLayer);
    this.root.addChild(this.earthLayer);
    this.root.addChild(this.waveLayer);
    this.root.addChild(this.forestLayer);
    this.root.addChild(this.hillLayer);
    // Entre el terreno y las entidades: el overlay tiñe el suelo sin tapar
    // unidades ni ciudades, que es lo que el jugador necesita poder pulsar.
    this.root.addChild(this.territoryLayer);
    if (this.options.images && this.art) {
      // Las sombras van en el suelo: debajo de los árboles y de las entidades. Se pintan
      // opacas y la capa entera se funde una vez (un solo filtro para toda la capa, no uno
      // por sprite): dos sombras que se cruzan no oscurecen el doble (§4.5).
      this.shadowLayer.eventMode = 'none';
      // A la resolución de la pantalla: con la de por defecto (1) se emborronaría a zoom 2 en
      // pantallas de densidad 2.
      this.shadowLayer.filters = [new AlphaFilter({ alpha: SHADOW_ALPHA, resolution: 'inherit' })];
      this.root.addChild(this.shadowLayer);
      const images = new ImageTextures();
      this.images = images;
      this.imageLoader = startImageArt(true, browserImageDeps, (a) => this.onImageAtlas(images, a), (g) => this.onGroundImage(images, g));
    }
    this.root.addChild(this.entityLayer);
    // La silueta: el dibujo de la unidad en un solo color, el de su dueño, con un filtro por capa.
    for (const [layer, [r, g, b]] of [[this.ghostLayers.own, GHOST_OWN], [this.ghostLayers.other, GHOST_OTHER]] as const) {
      const flat = new ColorMatrixFilter({ resolution: 'inherit' });
      flat.matrix = [0, 0, 0, 0, r, 0, 0, 0, 0, g, 0, 0, 0, 0, b, 0, 0, 0, GHOST_ALPHA, 0];
      layer.eventMode = 'none';
      layer.filters = [flat];
      this.root.addChild(layer);
    }
    this.root.addChild(this.shotLayer);
    app.stage.addChild(this.root);

    app.stage.eventMode = 'static';
    app.stage.hitArea = app.screen;
    app.stage.on('pointerdown', (event) => {
      // Sólo el botón izquierdo selecciona y ordena: el derecho y el central
      // arrastran la cámara (los gestiona GameCanvas).
      if (event.button !== 0) return;
      if (!this.camera) return;
      const tile = screenToTile(event.global.x, event.global.y, this.camera);

      // El picking de unidades tiene prioridad: seleccionar una unidad es más
      // frecuente que ordenar un movimiento a su tile exacto.
      const hit = this.unitAt(tile);
      if (hit !== null && this.callbacks.onUnitClick) {
        this.callbacks.onUnitClick(hit);
        return;
      }
      this.callbacks.onTileClick?.(tile);
    });

    app.ticker.add(() => this.draw());
  }

  /**
   * Llegó un atlas de imagen (SPEC-WORLD-SPRITES §4.1). Si deja algún tipo completo, lo que ya
   * se ve de ese tipo pasa a pintarse con imágenes; si no, nada cambia (RN-LOOK-008).
   */
  private onImageAtlas(images: ImageTextures, arrived: ArrivedAtlas<ImageBitmap>): void {
    // La escena se destruyó (o se rehízo) mientras llegaba: la imagen no se usa.
    if (this.images !== images) {
      arrived.image.close();
      return;
    }
    const kinds = new Set<ImageKind>(images.add(arrived));
    if (kinds.size === 0) return;
    for (const entry of this.units.values()) {
      if (!kinds.has(unitKind(entry.unit.unitType))) continue;
      entry.shown = '';
      this.paintUnit(entry, entry.unit);
    }
    for (const entry of this.buildings.values()) {
      if (buildingImageKinds(entry.building.type).some((k) => kinds.has(k))) this.paintBuilding(entry, entry.building);
    }
    if (kinds.has(CITY_IMAGE_KIND)) {
      for (const entry of this.cities.values()) {
        this.paintCity(entry, entry.city);
        this.paintAssault(entry, entry.city);
      }
    }
    if (IMAGE_DECOR.some((d) => kinds.has(decorKind(d)))) this.rebuildDecor(new Set(this.chunks.keys()));
  }

  /** Llegó una textura del suelo: sustituye a la pintada por código en lo que ya se ve (RN-LOOK-028). */
  private onGroundImage(images: ImageTextures, arrived: ArrivedGround<ImageBitmap>): void {
    if (this.images !== images || !this.ground) {
      arrived.image.close();
      return;
    }
    this.ground.setImage(arrived.entry.kind, arrived.image);
  }

  /** El suelo de un chunk por capas (ADR-056): la base de cada textura y, encima, el pasto seco. */
  private buildGround(ground: GroundTextures, chunk: ChunkTerrain, chunkSize: number): Container {
    const out = new Container();
    for (const [kind, data] of baseLayers(chunk, chunkSize)) out.addChild(ground.mesh(kind, data, BASE_LOOK));
    const dry = dryLayer(chunk, chunkSize);
    if (dry) out.addChild(ground.mesh('dry', dry, DRY_LOOK));
    return out;
  }

  /** El suelo de un tile del mundo, o `undefined` si su chunk no ha llegado. */
  private readonly groundAt: GroundAt = (x, y) => {
    const source = this.terrain;
    if (!source) return undefined;
    const size = source.chunkSize;
    const chunk = source.chunkAt(Math.floor(x / size), Math.floor(y / size));
    if (!chunk) return undefined;
    const lx = x - chunk.cx * size;
    const ly = y - chunk.cy * size;
    if (lx < 0 || ly < 0 || lx >= chunk.size || ly >= chunk.size) return undefined;
    return groundOf(chunk.tiles[ly * chunk.size + lx]);
  };

  /**
   * Las fronteras y la orilla de un chunk (SPEC-GROUND §4.3, §4.4): cada terreno sobre sus
   * vecinos de menor prioridad, de menos a más, y sobre la tierra que toca el agua, la arena, el
   * agua que entra, el agua clara y la espuma, todas con la misma malla.
   */
  private buildEdges(ground: GroundTextures, chunk: ChunkTerrain, chunkSize: number): Container {
    const out = new Container();
    for (const [kind, data] of borderLayers(chunk, chunkSize, this.groundAt)) out.addChild(ground.mesh(kind, data, kind === 'grass' ? GRASS_BORDER_LOOK : BORDER_LOOK));
    const shore = shoreLayer(chunk, chunkSize, this.groundAt);
    if (shore) {
      out.addChild(ground.mesh('sand', shore, SAND_LOOK));
      out.addChild(ground.mesh('water', shore, WATER_EDGE_LOOK));
      out.addChild(ground.mesh('water', shore, SHALLOW_LOOK));
      out.addChild(ground.mesh('water', shore, FOAM_LOOK));
    }
    return out;
  }

  /** Los bordes de los chunks a la vista cuyos vecinos han cambiado: llegó uno que faltaba. */
  private refreshEdges(): void {
    const source = this.terrain;
    if (!this.ground || !source) return;
    for (const entry of this.chunks.values()) {
      const known = neighboursKnown(entry.cx, entry.cy, (cx, cy) => source.chunkAt(cx, cy) !== undefined);
      if (known === entry.known) continue;
      const chunk = source.chunkAt(entry.cx, entry.cy);
      if (!chunk) continue;
      entry.edges?.destroy({ children: true });
      entry.edges = this.buildEdges(this.ground, chunk, source.chunkSize);
      entry.known = known;
      entry.ground.addChild(entry.edges);
    }
  }

  /** La tierra pisada de una ciudad, salvo donde hay agua. */
  private buildEarth(city: Pick<SceneCity, 'centerX' | 'centerY'>): Container | null {
    if (!this.ground) return null;
    const isWater = (x: number, y: number): boolean => this.groundAt(x, y) === 'water';
    const mesh = this.ground.mesh('earth', cityEarth({ x: city.centerX, y: city.centerY }, URBAN_SIDE, isWater), EARTH_LOOK);
    this.earthLayer.addChild(mesh);
    return mesh;
  }

  /** Libera todos los recursos de PixiJS. */
  destroy(): void {
    this.app?.destroy(true, { children: true });
    this.app = null;
    this.ground?.destroy();
    this.ground = null;
    this.art?.destroy();
    this.art = null;
    this.corpses.clear();
    this.images?.destroy();
    this.images = null;
    this.imageLoader = null;
    this.remaining.clear();
    this.urban.clear();
    this.cityFront.clear();
    this.forestsLeft = [];
    this.hillsLeft = [];
    this.chunks.clear();
    this.units.clear();
    this.cities.clear();
    this.assaulted.clear();
    this.fading.length = 0;
    this.territoryShapes.clear();
    this.aiming.clear();
    this.active.clear();
    this.animated.clear();
    this.sites.clear();
    this.terrain = null;
    this.terrainDirty = false;
    this.worldRect = null;
    this.isoRect = null;
    this.reconciler = new RenderReconciler();
  }

  resize(width: number, height: number): void {
    this.app?.renderer.resize(width, height);
  }

  /**
   * Entrega lo que cambió en el store. Se llama por cambio, no por frame, y
   * sólo toca los sprites de las entidades que vienen en el cambio.
   */
  apply(update: SceneUpdate): void {
    if (update.terrain) {
      this.terrain = update.terrain;
      this.terrainDirty = true;
    }
    if (update.forests || update.hills) this.applyResources(update.forests ?? this.forestsLeft, update.hills ?? this.hillsLeft);

    if (update.complete) {
      this.pruneAbsent(this.units, update.units, (id) => this.removeUnit(id));
      this.pruneAbsent(this.cities, update.cities, (id) => this.removeCity(id));
      this.pruneAbsent(this.territoryShapes, update.territories, (id) => this.removeTerritory(id));
      this.pruneAbsent(this.buildings, update.buildings, (id) => this.removeBuilding(id));
    } else {
      const dead = new Set(update.deadUnits);
      for (const id of update.removedUnits) this.removeUnit(id, dead.has(id));
      const fallen = new Set(update.fallenCities);
      for (const id of update.removedCities) this.removeCity(id, fallen.has(id));
      for (const id of update.removedTerritories) this.removeTerritory(id);
      for (const id of update.removedBuildings) this.removeBuilding(id);
    }

    for (const unit of update.units) this.upsertUnit(unit);
    for (const city of update.cities) this.upsertCity(city);
    for (const territory of update.territories) this.upsertTerritory(territory);
    for (const building of update.buildings) this.upsertBuilding(building);
  }

  private draw(): void {
    const app = this.app;
    if (!app) return;

    // La cámara avanza con el dt del ticker: el desplazamiento por teclado no
    // depende de los FPS.
    this.cameraController.step(app.ticker.deltaMS);
    const camera = this.cameraController.camera(app.screen.width, app.screen.height);
    this.camera = camera;
    if (!camera) return;
    const center = this.cameraController.centerWorld();
    if (center) this.callbacks.onCameraFrame?.(center);
    const root = rootTransform(camera);
    this.root.position.set(root.x, root.y);
    this.root.scale.set(root.scale);

    // Un instante del servidor por frame, el mismo para todas las unidades; el
    // dt del ticker es lo que mide la continuidad (frontend.md §5.3).
    this.reconciler.frame(this.serverTimeMs(), app.ticker.deltaMS);

    // Culling: cuatro proyecciones por frame y nada más mientras la cámara no
    // cambie de tile. Cuando cambia (o llega terreno), se sincronizan los
    // chunks dibujados y qué entidades se ven (frontend.md §7.4).
    const worldRect = visibleWorldRect(camera);
    const zoomed = camera.zoom !== this.lastZoom;
    const moved = zoomed || !rectEquals(this.worldRect, worldRect);
    if (zoomed) {
      this.lastZoom = camera.zoom;
      for (const entry of this.cities.values()) this.scaleLabels(entry);
    }
    if (moved || this.terrainDirty) {
      this.syncTerrain(worldRect);
      this.terrainDirty = false;
    }
    if (moved) {
      this.worldRect = worldRect;
      this.isoRect = visibleIsoRect(camera, ENTITY_CULL_MARGIN_PX);
      this.cullEntities();
      // El filtro de la capa de sombras, sólo sobre lo que se ve: sin medir sus hijos cada frame.
      if (this.images) {
        const r = this.isoRect;
        this.shadowLayer.filterArea = new Rectangle(r.minX, r.minY, r.maxX - r.minX, r.maxY - r.minY);
      }
    }
    if (this.ghostDirty) {
      this.ghostDirty = false;
      for (const [id, entry] of this.units) this.hideBehindTrees(entry, this.reconciler.drawn(id) ?? entry.unit);
    }

    this.stepUnits();
    this.stepAnimations(app.ticker.deltaMS);
    this.stepSites();
    this.fitGhosts();
    this.stepWaves();
    this.drawShots();
    this.stepAssaults();
    this.stepFading(app.ticker.deltaMS);
    this.stepCorpses(app.ticker.deltaMS);

    // Orden de dibujado isométrico: lo que está más "al fondo" (menor x+y) se
    // pinta antes. Sin esto, una unidad delante de un edificio se dibujaría
    // detrás de él. Sólo se reordena si algún zIndex cambió.
    if (this.sortDirty) {
      this.entityLayer.children.sort((a, b) => (a.zIndex ?? 0) - (b.zIndex ?? 0));
      this.sortDirty = false;
    }
  }

  /**
   * La cuenta atrás de las ciudades bajo asalto, con la hora del servidor: sólo se
   * reescribe el texto cuando cambia el segundo que enseña (SPEC-ASSAULT-MAP §4.5).
   */
  private stepAssaults(): void {
    if (this.assaulted.size === 0) return;
    const now = this.serverTimeMs();
    for (const id of this.assaulted) {
      const entry = this.cities.get(id);
      const assault = entry?.city.assault;
      if (!entry || !assault) continue;
      const text = assaultCountdownText(assault.endsAtMs, now);
      if (text !== entry.shown) {
        entry.countdown.text = text;
        entry.shown = text;
      }
    }
  }

  /** Las ciudades caídas a la vista se desvanecen en `FALL_FADE_MS` y se retiran. */
  private stepFading(deltaMs: number): void {
    for (let i = this.fading.length - 1; i >= 0; i--) {
      const f = this.fading[i] as { sprite: Container; elapsedMs: number; totalMs: number };
      f.elapsedMs += deltaMs;
      if (f.elapsedMs >= f.totalMs) {
        this.entityLayer.removeChild(f.sprite);
        f.sprite.destroy({ children: true });
        this.fading.splice(i, 1);
      } else {
        f.sprite.alpha = 1 - f.elapsedMs / f.totalMs;
      }
    }
  }

  /**
   * Los cadáveres de las unidades con imágenes (RN-LOOK-011): caen en `FALL_MS` y se
   * desvanecen; al irse, se retiran con su sombra.
   */
  private stepCorpses(deltaMs: number): void {
    if (this.corpses.size === 0) return;
    const gone = this.corpses.step(deltaMs, (c, frame, alpha) => {
      const { name, mirror } = unitImage(c.unitType, c.dir, 'die', frame);
      if (name !== c.shown) {
        c.shown = name;
        const art = this.images?.get(name);
        if (art) this.dressImage(c.img, art, mirror, c.sprite.visible);
      }
      c.sprite.alpha = alpha;
      c.img.shadow.alpha = alpha;
    });
    for (const c of gone) this.dropCorpse(c);
  }

  private dropCorpse(c: Corpse): void {
    this.entityLayer.removeChild(c.sprite);
    c.sprite.destroy({ children: true });
    c.img.shadow.destroy();
  }

  /** La sombra de una imagen, donde está su entidad y visible cuando ella. */
  private followShadow(img: ImageSprites, sprite: Container): void {
    img.shadow.position.set(sprite.position.x, sprite.position.y);
    img.shadow.visible = sprite.visible && img.hasShadow && img.body.visible;
  }

  /**
   * Mueve las unidades activas a su posición de este frame. Una unidad quieta
   * y ya en su sitio deja de ser activa hasta su próximo delta: no se le pide
   * nada al reconciliador ni se toca su sprite.
   */
  private stepUnits(): void {
    for (const id of this.active) {
      const entry = this.units.get(id);
      if (!entry) {
        this.active.delete(id);
        continue;
      }
      const unit = entry.unit;
      // La posición dibujada es la INTERPOLADA, no la autoritativa: por eso el
      // movimiento se ve continuo aunque el servidor sólo avance un tile cada
      // 600 ms. Cuando un delta la hace saltar, el reconciliador reparte el
      // salto en unos frames en lugar de dibujarlo de golpe.
      const pos = this.reconciler.position(id, unit);
      const iso = worldToIso(pos.x, pos.y);
      entry.sprite.position.set(iso.x, iso.y);
      entry.sprite.visible = this.isVisible(iso.x, iso.y);
      if (entry.img) this.followShadow(entry.img, entry.sprite);
      this.setDepth(entry.sprite, unitDepth(pos));
      this.hideBehindTrees(entry, pos);
      // Quieta y sin desfase que corregir: hasta el próximo delta no hay nada que hacer.
      if (unit.movement === null && pos.x === unit.x && pos.y === unit.y) this.active.delete(id);
    }
  }

  /** El fotograma de cada unidad con algo que animar, y el destello de las golpeadas. */
  private stepAnimations(deltaMs: number): void {
    const now = this.serverTimeMs();
    for (const id of this.animated) {
      const entry = this.units.get(id);
      if (!entry?.art) {
        this.animated.delete(id);
        continue;
      }
      if (!entry.sprite.visible) continue;
      this.dressUnit(entry, now);
      if (entry.flashMs > 0) {
        entry.flashMs = Math.max(0, entry.flashMs - deltaMs);
        entry.art.body.tint = entry.flashMs > 0 ? FLASH_TINT : 0xffffff;
        if (entry.img) entry.img.body.tint = entry.art.body.tint;
      }
      const ended = entry.unit.movement !== null && now >= entry.unit.movement.arrivalTimeMs;
      if (entry.flashMs === 0 && entry.unit.standard === null && (!isAnimated(entry.unit) || (ended && !entry.unit.attacking && !entry.unit.working))) {
        this.animated.delete(id);
      }
    }
  }

  /** Las obras cambian de dibujo al pasar de tramo, sin mensaje del servidor. */
  private stepSites(): void {
    if (this.sites.size === 0) return;
    const now = this.serverTimeMs();
    for (const id of this.sites) {
      const entry = this.buildings.get(id);
      if (!entry || entry.building.status === 'COMPLETE') {
        this.sites.delete(id);
        continue;
      }
      if (entry.stage !== siteStage(entry.building, now)) this.paintBuilding(entry, entry.building);
    }
  }

  private stepWaves(): void {
    if (!this.art) return;
    const frame = ambientFrame(this.serverTimeMs(), this.lessMotion.matches);
    if (frame === this.waveFrame) return;
    this.waveFrame = frame;
    for (const chunk of this.chunks.values()) chunk.waves.forEach((w, k) => (w.visible = k === frame));
  }

  /** El dibujo que toca a una unidad ahora: animación, fotograma y hacia dónde mira. */
  private dressUnit(entry: UnitEntry, now: number): void {
    this.dressUnitArt(entry, now);
    this.syncGhost(entry);
  }

  /** El pie de lo que tapa en un tile, si lo hay: el árbol en pie que pinta `decorOf`, o el peñasco de una montaña con imagen. */
  private readonly treeAt = (x: number, y: number): Point | null => {
    const ground = this.groundAt(x, y);
    if (ground === 'mountain' && this.images?.catalog.uses(decorKind('peak'))) return worldToIso(x, y);
    if (ground !== 'forest' || this.isCleared(x, y)) return null;
    const tree = decorOf('forest', x, y, this.remaining.get(tileKeyOf(x, y)) ?? FULL).find((d) => d.name?.startsWith('decor.tree.'));
    return tree ? { x: tree.x, y: tree.y } : null;
  };

  /** RN-LOOK-033: mira si un árbol tapa el cuerpo de la unidad en `pos` y pone o quita su silueta. */
  private hideBehindTrees(entry: UnitEntry, pos: Point): void {
    const tall = this.images?.catalog.uses(decorKind('tree')) ?? false;
    entry.hidden = hiddenByTree(pos, this.treeAt, tall ? IMAGE_TREE_COVER : CODE_TREE_COVER);
    this.syncGhost(entry);
  }

  /** La silueta de una unidad tapada: su mismo dibujo, en su sitio, en la capa de su dueño. */
  private syncGhost(entry: UnitEntry): void {
    const source = entry.img?.body.visible ? entry.img.body : entry.art?.body.visible ? entry.art.body : null;
    if (!entry.hidden || !source || !entry.sprite.visible || !this.art) {
      if (entry.ghost) entry.ghost.visible = false;
      return;
    }
    if (!entry.ghost) {
      entry.ghost = this.art.sprite();
      (entry.unit.isOwn ? this.ghostLayers.own : this.ghostLayers.other).addChild(entry.ghost);
    }
    const ghost = entry.ghost;
    ghost.texture = source.texture;
    ghost.anchor.copyFrom(source.anchor);
    ghost.scale.copyFrom(source.scale);
    ghost.position.set(entry.sprite.position.x + source.position.x, entry.sprite.position.y + source.position.y);
    ghost.visible = true;
  }

  /** El filtro de cada capa de siluetas, sólo sobre las que se ven; sin ninguna, la capa no se pinta. */
  private fitGhosts(): void {
    for (const layer of Object.values(this.ghostLayers)) {
      const area = ghostArea(layer.children as Sprite[]);
      layer.visible = area !== null;
      if (area) layer.filterArea = new Rectangle(area.minX, area.minY, area.maxX - area.minX, area.maxY - area.minY);
    }
  }

  private dressUnitArt(entry: UnitEntry, now: number): void {
    if (!entry.art || !this.art) return;
    const unit = entry.unit;
    const less = this.lessMotion.matches;
    if (entry.img && this.unitUsesImages(unit)) {
      // Con imágenes: ocho direcciones, la última al parar (RN-LOOK-010).
      entry.dir8 = facing8Of(unit.movement, now, entry.dir8);
      const anim = imageAnimOf(unit, now);
      const { name, mirror } = unitImage(unit.unitType, entry.dir8, anim, imageFrameOf(unit.unitType, anim, now, unit.id, less));
      const key = mirror ? `${name}~` : name;
      if (key !== entry.shown) {
        entry.shown = key;
        const art = this.images?.get(name);
        if (art) this.dressImage(entry.img, art, mirror, entry.sprite.visible);
      }
      // El botín, a la espalda, como en el dibujo por código.
      if (loadApart(unit)) entry.art.load.position.set(entry.dir8.includes('w') ? 6 : -6, -20);
      if (unit.standard !== null) {
        const flag = this.art.get(standardName(unit.standard, ambientFrame(now, less)));
        if (flag) ArtTextures.dress(entry.art.standard, flag);
      }
      return;
    }
    entry.facing = facingOf(unit.movement, now, entry.facing);
    const anim = animOf(unit, now);
    const name = unitName(unit.unitType, unit.isOwn ? 'own' : 'other', entry.facing.dir, anim, frameOf(unit.unitType, anim, now, unit.id, less));
    if (name !== entry.shown) {
      const texture = this.art.get(name);
      entry.shown = name;
      entry.art.body.visible = texture !== null;
      if (texture) ArtTextures.dress(entry.art.body, texture);
    }
    entry.art.body.scale.x = entry.facing.left ? -1 : 1;
    // La carga, a la espalda.
    entry.art.load.position.set(entry.facing.left ? 6 : -6, -20);
    if (unit.standard !== null) {
      const flag = this.art.get(standardName(unit.standard, ambientFrame(now, less)));
      if (flag) ArtTextures.dress(entry.art.standard, flag);
    }
  }

  /** Si el tipo de una unidad se pinta con imágenes (RN-LOOK-008). */
  private unitUsesImages(unit: Pick<SceneUnit, 'unitType'>): boolean {
    return this.images?.catalog.uses(unitKind(unit.unitType)) ?? false;
  }

  /** Los sprites de imagen de una entidad: el cuerpo y la máscara antes de `before`, la sombra en su capa. */
  private imageSprites(parent: Container, before: Container): ImageSprites | null {
    if (!this.art) return null;
    const body = this.art.sprite();
    const mask = this.art.sprite();
    const shadow = this.art.sprite();
    body.visible = mask.visible = shadow.visible = false;
    const at = parent.getChildIndex(before);
    parent.addChildAt(mask, at);
    parent.addChildAt(body, at);
    this.shadowLayer.addChild(shadow);
    // Una imagen que llega con su entidad quieta no espera a que se mueva nada para tener sitio.
    shadow.position.set(parent.position.x, parent.position.y);
    return { body, mask, shadow, hasShadow: false };
  }

  /**
   * Pone una imagen con su máscara y su sombra (§4.4, §4.5). La máscara se tiñe con el color
   * del dueño (`tint`, sin filtros: no rompe el lote). En espejo, la sombra es la suya
   * (`shadowFlip`, sin espejar) o, si no la trae, la de siempre espejada.
   */
  private dressImage(img: ImageSprites, art: ImageArt, mirror: boolean, visible: boolean): void {
    const flip = mirror ? -1 : 1;
    ArtTextures.dress(img.body, art.body);
    img.body.scale.x = flip;
    if (art.mask) {
      ArtTextures.dress(img.mask, art.mask);
      img.mask.scale.x = flip;
    } else {
      img.mask.visible = false;
    }
    const shadow = mirror && art.shadowFlip ? art.shadowFlip : art.shadow;
    img.hasShadow = shadow !== null;
    if (shadow) {
      ArtTextures.dress(img.shadow, shadow);
      img.shadow.scale.x = mirror && !art.shadowFlip ? -1 : 1;
    }
    img.shadow.visible = visible && img.hasShadow;
  }

  /** Esconde los sprites de imagen: el tipo vuelve a pintarse por código. */
  private hideImage(img: ImageSprites | null): void {
    if (!img) return;
    img.body.visible = img.mask.visible = img.shadow.visible = false;
    img.hasShadow = false;
  }

  /**
   * La unidad con imágenes: la peana, que dice el dueño sin el color (RN-LOOK-004), la
   * máscara teñida (RN-LOOK-009), su sombra, el anillo de la selección, la barra y el
   * estandarte. La peana y el anillo son del tamaño de su tipo, y la barra y el estandarte
   * van según lo alto que es (RN-LOOK-018).
   */
  private paintUnitImage(entry: UnitEntry & { art: NonNullable<UnitEntry['art']> }, unit: SceneUnit): void {
    entry.img ??= this.imageSprites(entry.sprite, entry.art.load);
    const img = entry.img;
    if (!img || !this.images) return;
    entry.art.body.visible = false;
    // El aldeano lleva la carga en su imagen; el botín de las demás, con el fardo por código.
    const load = loadApart(unit) ? (this.art?.get(LOAD_NAME) ?? null) : null;
    entry.art.load.visible = load !== null;
    if (load) ArtTextures.dress(entry.art.load, load);
    entry.body.clear();
    entry.standard.clear();
    const { base, ring } = unitFootprint(unit.unitType);
    paintPeana(entry.body, unit.isOwn, base[0] / 2, base[1] / 2);
    if (unit.isSelected) entry.body.ellipse(0, 0, ring[0] / 2, ring[1] / 2).stroke({ color: 0xfff2c0, width: 2, alpha: 0.95 });
    const top = unitTop(this.images.catalog, unit.unitType);
    entry.art.standard.visible = unit.standard !== null;
    entry.art.standard.position.set(0, -standardLift(top));
    img.mask.tint = ownerTint(unit.isOwn);
    this.dressUnit(entry, this.serverTimeMs());
    if (unit.hpRatio < 1) paintHpBar(entry.standard, unit.hpRatio, -top - 2, 18);
  }

  /** La unidad con su dibujo, su carga y su barra; sin dibujo, con su silueta (RN-LOOK-001). */
  private paintUnit(entry: UnitEntry, unit: SceneUnit): void {
    if (entry.art && this.unitUsesImages(unit)) {
      this.paintUnitImage(entry as UnitEntry & { art: NonNullable<UnitEntry['art']> }, unit);
      return;
    }
    this.hideImage(entry.img);
    if (!entry.art || !this.art || !this.art.get(unitName(unit.unitType, 'own', 'front', 'idle', 0))) {
      if (entry.art) for (const part of Object.values(entry.art)) part.visible = false;
      paintUnitBody(entry.body, unit);
      paintStandard(entry.standard, unit.standard);
      return;
    }
    entry.body.clear();
    entry.standard.clear();
    const load = this.art.get(LOAD_NAME);
    if (load && unit.carrying > 0) ArtTextures.dress(entry.art.load, load);
    entry.art.load.visible = unit.carrying > 0;
    entry.art.standard.visible = unit.standard !== null;
    entry.art.standard.position.set(0, 0);
    if (unit.isSelected) entry.body.ellipse(0, 0, 15, 7.5).stroke({ color: 0xfff2c0, width: 2, alpha: 0.95 });
    this.dressUnit(entry, this.serverTimeMs());
    // La barra, encima de todo: la altura la da el dibujo que se acaba de poner.
    if (unit.hpRatio < 1) paintHpBar(entry.standard, unit.hpRatio, -entry.art.body.texture.frame.height * entry.art.body.anchor.y - 2, 18);
  }

  /**
   * La línea de cada castillo completo hacia la unidad a la que apunta, con la
   * posición interpolada de la unidad (SPEC-CASTLE-AGE §4.7). Sin castillos que
   * apunten, no cuesta nada por frame.
   */
  private drawShots(): void {
    this.shotLayer.clear();
    for (const id of this.aiming) {
      const entry = this.buildings.get(id);
      const target = entry?.building.targetUnitId;
      if (!entry || target === null || target === undefined) {
        this.aiming.delete(id);
        continue;
      }
      const unit = this.units.get(target);
      if (!unit || !unit.sprite.visible) continue;
      const from = entry.sprite.position;
      const to = unit.sprite.position;
      this.shotLayer
        .moveTo(from.x, from.y + entry.shotY)
        .lineTo(to.x, to.y - TILE_H * 0.4)
        .stroke({ color: entry.building.isOwn ? 0xf2e2a0 : 0xe05a3a, width: 1.5, alpha: 0.85 });
    }
  }

  private setDepth(sprite: Container, z: number): void {
    if (sprite.zIndex === z) return;
    sprite.zIndex = z;
    this.sortDirty = true;
  }

  /** Si un anclaje en píxeles de escena cae en el viewport con holgura. Antes del primer frame, todo se ve. */
  private isVisible(isoX: number, isoY: number): boolean {
    return this.isoRect === null || rectContains(this.isoRect, isoX, isoY);
  }

  /**
   * Lo talado y lo picado. Con dibujos, se rehacen los adornos de los chunks que cambiaron;
   * sin ellos, se pintan las capas de antes.
   */
  private applyResources(forests: readonly SceneForest[], hills: readonly SceneForest[]): void {
    this.forestsLeft = forests;
    this.hillsLeft = hills;
    const source = this.terrain;
    const before = this.remaining;
    const now = new Map<number, number>();
    const touched = new Set<number>();
    for (const t of [...forests, ...hills]) {
      const key = tileKeyOf(t.x, t.y);
      now.set(key, t.remaining);
      if (before.get(key) !== t.remaining && source) {
        touched.add(chunkKeyOf(Math.floor(t.x / source.chunkSize), Math.floor(t.y / source.chunkSize)));
      }
    }
    for (const key of before.keys()) {
      if (now.has(key) || !source) continue;
      const x = Math.floor(key / 65_536) - 32_768;
      const y = (key % 65_536) - 32_768;
      touched.add(chunkKeyOf(Math.floor(x / source.chunkSize), Math.floor(y / source.chunkSize)));
    }
    this.remaining = now;
    if (!this.art) {
      paintForests(this.forestLayer, forests);
      paintHills(this.hillLayer, hills);
      return;
    }
    this.rebuildDecor(touched);
  }

  /** Si una ciudad deja ese tile sin adornos: es de su bloque, o bosque de su frente (RN-LOOK-037). */
  private isCleared(x: number, y: number): boolean {
    const key = tileKeyOf(x, y);
    return clearedByCity(this.urban.has(key), this.cityFront.has(key), this.groundAt(x, y));
  }

  /** La zona urbana de una ciudad y el bosque de su frente se despejan (o se repueblan, al irse): se rehacen sus chunks. */
  private clearUrban(city: Pick<SceneCity, 'centerX' | 'centerY'>, present: boolean): void {
    const source = this.terrain;
    const touched = new Set<number>();
    const center = { x: city.centerX, y: city.centerY };
    for (const [set, tiles] of [[this.urban, urbanTiles(center)], [this.cityFront, frontTiles(center)]] as const) {
      for (const { x, y } of tiles) {
        if (present) set.add(tileKeyOf(x, y));
        else set.delete(tileKeyOf(x, y));
        if (source) touched.add(chunkKeyOf(Math.floor(x / source.chunkSize), Math.floor(y / source.chunkSize)));
      }
    }
    this.rebuildDecor(touched);
  }

  private rebuildDecor(keys: ReadonlySet<number>): void {
    const source = this.terrain;
    if (!this.art || !source) return;
    for (const key of keys) {
      const entry = this.chunks.get(key);
      const chunk = entry && source.chunkAt(entry.cx, entry.cy);
      if (!entry || !chunk) continue;
      for (const row of entry.decor) row.destroy({ children: true });
      entry.decorShadow?.destroy({ children: true });
      ({ decor: entry.decor, shadow: entry.decorShadow } = this.buildDecor(chunk, source.chunkSize));
    }
  }

  private buildWaves(chunk: ChunkTerrain, chunkSize: number): Container[] {
    const out: Container[] = [];
    if (!this.art) return out;
    for (let k = 0; k < AMBIENT_FRAMES; k++) {
      const data = waveMesh(chunk, chunkSize, this.art.plan, k);
      if (!data) return out;
      const mesh = this.art.mesh(data);
      mesh.visible = k === this.waveFrame;
      out.push(mesh);
    }
    return out;
  }

  /** Si algún adorno se pinta ya con imágenes. */
  private decorUsesImages(): boolean {
    return this.images !== null && IMAGE_DECOR.some((d) => this.images?.catalog.uses(decorKind(d)));
  }

  /**
   * Los adornos de un chunk. Con imágenes, una malla por atlas (cada malla, una textura) en un
   * contenedor, y sus sombras en la capa de sombras (SPEC-WORLD-SPRITES §4.1, §4.5).
   */
  /**
   * Los adornos de un chunk, fila a fila (RN-LOOK-032): cada fila es un contenedor entre las
   * entidades, con el orden de su diagonal, así que un árbol tapa lo que tiene detrás y queda
   * detrás de lo que tiene delante. Las sombras van en su capa, en el suelo.
   */
  private buildDecor(chunk: ChunkTerrain, chunkSize: number): { decor: Container[]; shadow: Container | null } {
    const art = this.art;
    if (!art) return { decor: [], shadow: null };
    const images = this.decorUsesImages() ? this.images : null;
    const plan = art.plan;
    const sheets = new Map<string, Sheet>([[CODE_SHEET, { width: plan.width, height: plan.height, scale: 1 }], ...(images?.sheetSizes ?? [])]);
    const built = decorRows(
      chunk,
      chunkSize,
      sheets,
      (p) => images?.decor(p.img) ?? (p.name === null ? null : { sheet: CODE_SHEET, frame: planFrame(plan, p.name), shadow: null }),
      (x, y) => this.remaining.get(tileKeyOf(x, y)) ?? FULL,
      (x, y) => this.isCleared(x, y),
    );
    const box = (meshes: ReadonlyMap<string, { positions: Float32Array; uvs: Float32Array; indices: Uint32Array }>): Container | null => {
      if (meshes.size === 0) return null;
      const c = new Container();
      c.eventMode = 'none';
      for (const [sheet, data] of meshes) {
        const texture = sheet === CODE_SHEET ? undefined : images?.whole(sheet);
        if (texture !== null) c.addChild(art.mesh(data, texture));
      }
      return c;
    };
    const decor: Container[] = [];
    for (const [diagonal, meshes] of built.rows) {
      const row = box(meshes);
      if (!row) continue;
      row.zIndex = decorDepth(diagonal);
      this.entityLayer.addChild(row);
      decor.push(row);
    }
    if (decor.length > 0) this.sortDirty = true;
    this.ghostDirty = true;
    const shadow = box(built.shadows);
    if (shadow) this.shadowLayer.addChild(shadow);
    return { decor, shadow };
  }

  /** Recorte de entidades: se decide por su anclaje actual y sólo cuando la cámara cambia de tile. */
  private cullEntities(): void {
    for (const entry of this.units.values()) {
      entry.sprite.visible = this.isVisible(entry.sprite.position.x, entry.sprite.position.y);
      if (entry.img) this.followShadow(entry.img, entry.sprite);
      this.syncGhost(entry);
    }
    for (const entry of this.cities.values()) {
      entry.sprite.visible = this.isVisible(entry.sprite.position.x, entry.sprite.position.y);
      if (entry.img) this.followShadow(entry.img, entry.sprite);
    }
    for (const entry of this.buildings.values()) {
      entry.sprite.visible = this.isVisible(entry.sprite.position.x, entry.sprite.position.y);
      if (entry.front) {
        entry.front.sprite.visible = entry.sprite.visible;
        if (entry.front.img) this.followShadow(entry.front.img, entry.front.sprite);
      }
      if (entry.img) this.followShadow(entry.img, entry.sprite);
    }
    // Un cadáver que sale de la vista no vuelve (§4.7).
    for (const c of this.corpses.drop((c) => !this.isVisible(c.sprite.position.x, c.sprite.position.y))) this.dropCorpse(c);
  }

  /**
   * Terreno por chunk: una malla con los rombos de sus `size × size` tiles y otra con sus
   * adornos (sin atlas, un `Graphics` de color liso), construidas una vez cuando el chunk entra en la caja de tiles visible y
   * retirado cuando queda a más de un chunk de ella. Entre medias no cuesta
   * nada por frame: ni recorrer tiles ni crear claves.
   */
  private syncTerrain(worldRect: Rect): void {
    const source = this.terrain;
    if (!source) return;

    const wanted = chunkRectOf(worldRect, source.chunkSize);
    for (let cy = wanted.minY; cy <= wanted.maxY; cy++) {
      for (let cx = wanted.minX; cx <= wanted.maxX; cx++) {
        const key = chunkKeyOf(cx, cy);
        if (this.chunks.has(key)) continue;
        // Un chunk que todavía no llegó se intentará de nuevo cuando llegue
        // terreno (`terrainDirty`).
        const chunk = source.chunkAt(cx, cy);
        if (!chunk) continue;
        const ground = this.ground
          ? this.buildGround(this.ground, chunk, source.chunkSize)
          : this.art
            ? this.art.mesh(terrainMesh(chunk, source.chunkSize, this.art.plan))
            : buildChunkGraphics(chunk, source.chunkSize);
        const waves = this.buildWaves(chunk, source.chunkSize);
        const { decor, shadow } = this.buildDecor(chunk, source.chunkSize);
        // Los bordes se pintan después, con los vecinos que haya (`refreshEdges`).
        this.chunks.set(key, { cx, cy, ground, edges: null, known: -1, decor, decorShadow: shadow, waves });
        this.terrainLayer.addChild(ground);
        for (const w of waves) this.waveLayer.addChild(w);
      }
    }

    this.refreshEdges();

    // Un chunk de holgura: ir y venir por un borde no reconstruye nada.
    const keep = expandRect(wanted, 1);
    for (const [key, entry] of this.chunks) {
      if (rectContains(keep, entry.cx, entry.cy)) continue;
      entry.ground.destroy({ children: true });
      for (const row of entry.decor) row.destroy({ children: true });
      entry.decorShadow?.destroy({ children: true });
      for (const w of entry.waves) w.destroy();
      this.chunks.delete(key);
    }
  }

  /** La unidad que se DIBUJA en ese tile, si la hay: la posición que el jugador ve, no la autoritativa. */
  private unitAt(tile: Tile): number | null {
    return unitAtTile(this.units, tile, (id, entry) => this.reconciler.drawn(id) ?? entry.unit);
  }

  private pruneAbsent<T>(map: Map<number, T>, present: readonly { readonly id: number }[], remove: (id: number) => void): void {
    const seen = new Set<number>();
    for (const p of present) seen.add(p.id);
    for (const id of map.keys()) {
      if (!seen.has(id)) remove(id);
    }
  }

  private upsertUnit(unit: SceneUnit): void {
    // RN-LOOK-019: la primera de su tipo pide sus imágenes; hasta que llegan, va por código.
    void this.imageLoader?.needUnit(unit.unitType);
    let entry = this.units.get(unit.id);
    if (!entry) {
      const sprite = new Container();
      const body = new Graphics();
      const standard = new Graphics();
      const art = this.art ? { body: this.art.sprite(), load: this.art.sprite(), standard: this.art.sprite() } : null;
      // La peana y la selección van debajo del cuerpo; sin atlas, `body` es la silueta entera.
      sprite.addChild(body);
      if (art) sprite.addChild(art.standard, art.body, art.load);
      sprite.addChild(standard);
      // Aparece donde dice el servidor; el primer frame la lleva a la posición
      // interpolada por el reconciliador.
      const iso = worldToIso(unit.x, unit.y);
      sprite.position.set(iso.x, iso.y);
      sprite.visible = this.isVisible(iso.x, iso.y);
      entry = { sprite, body, standard, art, img: null, facing: DEFAULT_FACING, dir8: DEFAULT_DIR8, shown: '', flashMs: 0, hidden: false, ghost: null, unit };
      this.paintUnit(entry, unit);
      this.hideBehindTrees(entry, unit);
      this.units.set(unit.id, entry);
      this.entityLayer.addChild(sprite);
      this.sortDirty = true;
    } else {
      const before = entry.unit;
      entry.unit = unit;
      if (entry.art && unit.hpRatio < before.hpRatio) entry.flashMs = FLASH_MS;
      if (
        before.isOwn !== unit.isOwn ||
        before.isSelected !== unit.isSelected ||
        before.working !== unit.working ||
        before.workResource !== unit.workResource ||
        (before.carrying > 0) !== (unit.carrying > 0) ||
        before.carryingResource !== unit.carryingResource ||
        before.unitType !== unit.unitType ||
        before.attacking !== unit.attacking ||
        before.hpRatio !== unit.hpRatio ||
        before.standard !== unit.standard ||
        before.movement !== unit.movement
      ) {
        this.paintUnit(entry, unit);
      }
    }
    entry.sprite.alpha = entry.art || unit.isSelected ? 1 : 0.9;
    // Con dibujo, la selección es un anillo; la silueta crece, como antes.
    entry.sprite.scale.set(!entry.art && unit.isSelected ? 1.25 : 1);
    if (entry.art && (isAnimated(unit) || entry.flashMs > 0 || unit.standard !== null)) this.animated.add(unit.id);
    this.active.add(unit.id);
  }

  /**
   * Retira una unidad; la que murió a la vista se desvanece antes (SPEC-WORLD-LOOK §4.5) o, con
   * imágenes, cae y deja su cadáver (RN-LOOK-011), que ya no está en `units`: no se selecciona.
   */
  private removeUnit(id: number, dead = false): void {
    const entry = this.units.get(id);
    if (!entry) return;
    this.units.delete(id);
    this.active.delete(id);
    this.animated.delete(id);
    entry.ghost?.destroy();
    entry.ghost = null;
    const img = entry.img;
    if (dead && entry.sprite.visible && img?.body.visible && leavesCorpse(entry.unit.unitType)) {
      entry.body.clear(); // sin peana, anillo, barra ni botín: ya no es de nadie
      entry.standard.clear();
      if (entry.art) entry.art.standard.visible = entry.art.load.visible = false;
      entry.sprite.alpha = 1;
      this.corpses.add({ sprite: entry.sprite, img, unitType: entry.unit.unitType, dir: entry.dir8, shown: '' }, entry.unit.unitType);
    } else if (dead && entry.sprite.visible) {
      img?.shadow.destroy();
      this.fading.push({ sprite: entry.sprite, elapsedMs: 0, totalMs: DEATH_MS });
    } else {
      img?.shadow.destroy();
      this.entityLayer.removeChild(entry.sprite);
      entry.sprite.destroy({ children: true });
    }
    // Si vuelve, reaparece donde diga el servidor, sin deslizarse desde donde estaba.
    this.reconciler.forget(id);
  }

  /**
   * Los nombres y la cuenta atrás de una ciudad conservan su tamaño en pantalla con
   * cualquier zoom: a 0,5 se encogerían hasta no leerse (SPEC-WORLD-SPRITES §4.8).
   */
  private scaleLabels(entry: CityEntry): void {
    const k = this.lastZoom > 0 ? 1 / this.lastZoom : 1;
    entry.label.scale.set(k);
    entry.countdown.scale.set(k);
    // Con cuenta atrás, el nombre sube una línea: una línea de pantalla.
    entry.countdown.position.set(0, -entry.top - 2);
    entry.label.position.set(0, -entry.top - 2 - (entry.countdown.visible ? 13 * k : 0));
  }

  private upsertCity(city: SceneCity): void {
    let entry = this.cities.get(city.id);
    if (!entry) {
      const sprite = new Container();
      const body = new Graphics();
      const art = this.art?.sprite() ?? null;
      sprite.addChild(body);
      if (art) sprite.addChild(art);

      const label = new Text({
        text: city.name,
        style: { fontSize: 11, fill: 0xffffff, fontFamily: 'monospace' },
      });
      label.anchor.set(0.5, 1);
      sprite.addChild(label);

      const outline = new Graphics();
      sprite.addChild(outline);
      const countdown = new Text({ text: '', style: { fontSize: 11, fill: 0xffffff, fontFamily: 'monospace', fontWeight: 'bold' } });
      countdown.anchor.set(0.5, 1);
      countdown.visible = false;
      sprite.addChild(countdown);

      entry = { sprite, body, label, outline, countdown, art, shown: '', img: null, top: CITY_TOP_PX, earth: this.buildEarth(city), city };
      this.paintCity(entry, city);
      this.paintAssault(entry, city);
      this.cities.set(city.id, entry);
      this.clearUrban(city, true);
      this.entityLayer.addChild(sprite);
      this.sortDirty = true;
    } else {
      // La etiqueta y el color se fijan al crear el sprite; si un `city.update`
      // cambia el nombre, o cambia quién es el dueño para esta sesión, se
      // redibujan. Comparar con lo último aplicado es más barato que rehacerlos.
      if (entry.city.name !== city.name) entry.label.text = city.name;
      if (entry.city.isOwn !== city.isOwn) this.paintCity(entry, city);
      if (entry.city.assault?.endsAtMs !== city.assault?.endsAtMs || entry.city.assault?.tone !== city.assault?.tone) {
        this.paintAssault(entry, city);
      }
    }
    entry.city = city;

    const iso = worldToIso(city.centerX, city.centerY);
    entry.sprite.position.set(iso.x, iso.y);
    entry.sprite.visible = this.isVisible(iso.x, iso.y);
    this.setDepth(entry.sprite, cityDepth({ x: city.centerX, y: city.centerY }));
    // Una ciudad protegida se distingue de un vistazo.
    entry.sprite.alpha = city.presenceState === 'PROTECTED' ? 0.65 : 1;
    if (entry.img) {
      this.followShadow(entry.img, entry.sprite);
      entry.img.shadow.alpha = entry.sprite.alpha;
    }
  }

  /** La ciudad con su imagen (SPEC-CITY-SCALE §4.8), con su dibujo o con su silueta (RN-LOOK-001). */
  private paintCity(entry: CityEntry, city: SceneCity): void {
    entry.body.clear();
    entry.body.scale.set(1);
    const image = entry.art ? (this.images?.get(CITY_IMAGE) ?? null) : null;
    if (image) entry.img ??= this.imageSprites(entry.sprite, entry.body); // la enseña, en `body`, por delante
    if (image && entry.img) {
      if (entry.art) entry.art.visible = false;
      this.dressImage(entry.img, image, false, entry.sprite.visible);
      entry.img.mask.tint = ownerTint(city.isOwn);
      paintPennant(entry.body, image.place, city.isOwn);
      entry.top = 1 - topWithPennant(image.place);
      return;
    }
    entry.top = CITY_TOP_PX;
    const texture = entry.art ? (this.art?.get(cityArt(city)) ?? null) : null;
    if (entry.art && texture) {
      ArtTextures.dress(entry.art, texture);
      entry.art.scale.set(CODE_SCALE.city);
    } else {
      paintCityBody(entry.body, city.isOwn);
      entry.body.scale.set(CODE_SCALE.city);
    }
  }

  /** El dibujo de imagen de un edificio, si su tipo lo tiene completo (RN-LOOK-008); si no, `null`. */
  private buildingImage(name: string | null): ImageArt | null {
    return name === null ? null : (this.images?.get(name) ?? null);
  }

  /** El edificio con su dibujo y su barra de vida o, sin él, con su silueta (RN-LOOK-001). */
  private paintBuilding(entry: BuildingEntry, building: SceneBuilding): void {
    const now = this.serverTimeMs();
    // Sólo la silueta se amplía entera; con dibujo, `body` lleva la barra y la enseña.
    const scale = codeScaleOf(building.type);
    entry.body.scale.set(1);
    entry.stage = building.status === 'COMPLETE' ? '' : siteStage(building, now);
    if (entry.stage !== '') this.sites.add(building.id);
    const image = entry.art ? this.buildingImage(buildingImage(building, now, (k) => this.images?.uses(k) ?? false)) : null;
    if (image) {
      // Con imagen (§4.9): máscara teñida, sombra en su capa, la enseña que dice el dueño
      // sin el color (RN-LOOK-004) y la barra.
      entry.img ??= this.imageSprites(entry.sprite, entry.body);
      if (entry.img) {
        if (entry.art) entry.art.visible = false;
        this.dressImage(entry.img, image, false, entry.sprite.visible);
        entry.img.mask.tint = ownerTint(building.isOwn);
        entry.shotY = shotHeight(image.place);
        entry.body.clear();
        if (entry.front) {
          this.paintWallFront(entry.front, building, now);
          return;
        }
        paintPennant(entry.body, image.place, building.isOwn);
        if (building.hpRatio < 1) paintHpBar(entry.body, building.hpRatio, buildingBarTop(image.place), 36);
        return;
      }
    }
    this.hideImage(entry.img);
    if (entry.front) {
      this.hideImage(entry.front.img);
      entry.front.body.clear();
    }
    entry.shotY = CODE_SHOT_PX;
    const names = entry.art ? buildingArt(building, now) : null;
    const texture = names ? (this.art?.get(names.name) ?? null) : null;
    if (!entry.art || !names || !texture) {
      if (entry.art) entry.art.visible = false;
      if (entry.front) entry.front.art.visible = false;
      paintBuildingBody(entry.body, building);
      entry.body.scale.set(scale);
      return;
    }
    ArtTextures.dress(entry.art, texture);
    entry.art.scale.set(scale);
    const front = names.front === null ? null : (this.art?.get(names.front) ?? null);
    if (entry.front && front) {
      ArtTextures.dress(entry.front.art, front);
      entry.front.art.scale.set(scale);
    }
    entry.body.clear();
    if (building.hpRatio < 1) paintHpBar(entry.body, building.hpRatio, -texture.frame.height * (texture.defaultAnchor?.y ?? 1) * scale - 2, 36);
  }

  /**
   * La mitad del frente de la muralla con imagen (RN-LOOK-021): su máscara y su sombra, y las
   * únicas enseña y barra de las dos mitades, sobre la puerta.
   */
  private paintWallFront(front: FrontHalf, building: SceneBuilding, now: number): void {
    front.art.visible = false;
    front.body.clear();
    const image = this.buildingImage(buildingFrontImage(building, now));
    front.img ??= this.imageSprites(front.sprite, front.body);
    if (!image || !front.img) return;
    this.dressImage(front.img, image, false, front.sprite.visible);
    front.img.mask.tint = ownerTint(building.isOwn);
    paintPennant(front.body, image.place, building.isOwn);
    const bar = wallBar(image.place);
    if (building.hpRatio < 1) paintHpBar(front.body, building.hpRatio, bar.y, 36, bar.x);
  }

  /**
   * Un edificio de la zona urbana: su dibujo del catálogo (frontend.md §7.1). En obras,
   * el andamio; con daño, agrietado.
   */
  private upsertBuilding(building: SceneBuilding): void {
    let entry = this.buildings.get(building.id);
    if (!entry) {
      const sprite = new Container();
      const body = new Graphics();
      const art = this.art?.sprite() ?? null;
      if (art) sprite.addChild(art);
      sprite.addChild(body);
      const front = this.art && building.type === 'WALL' ? { sprite: new Container(), art: this.art.sprite(), body: new Graphics(), img: null } : null;
      if (front) front.sprite.addChild(front.art, front.body);
      entry = { sprite, body, art, front, img: null, stage: '', shotY: CODE_SHOT_PX, building };
      this.paintBuilding(entry, building);
      this.buildings.set(building.id, entry);
      this.entityLayer.addChild(sprite);
      if (front) this.entityLayer.addChild(front.sprite);
      this.sortDirty = true;
    } else if (
      entry.building.status !== building.status ||
      entry.building.isOwn !== building.isOwn ||
      entry.building.hpRatio !== building.hpRatio ||
      // Llegó su ciudad: ya se sabe su hueco, y con él qué casa es (RN-LOOK-034).
      (entry.building.slot === null) !== (building.slot === null)
    ) {
      this.paintBuilding(entry, building);
    }
    entry.building = building;
    if (building.targetUnitId !== null) this.aiming.add(building.id);
    const iso = worldToIso(building.x, building.y);
    entry.sprite.position.set(iso.x, iso.y);
    entry.sprite.visible = this.isVisible(iso.x, iso.y);
    if (entry.img) this.followShadow(entry.img, entry.sprite);
    // La muralla rodea el bloque: media por detrás de lo que guarda y media por delante.
    this.setDepth(entry.sprite, building.depth);
    if (entry.front) {
      entry.front.sprite.position.set(iso.x, iso.y);
      entry.front.sprite.visible = entry.sprite.visible;
      if (entry.front.img) this.followShadow(entry.front.img, entry.front.sprite);
      this.setDepth(entry.front.sprite, building.frontDepth);
    }
  }

  private removeBuilding(id: number): void {
    const entry = this.buildings.get(id);
    if (!entry) return;
    this.entityLayer.removeChild(entry.sprite);
    entry.sprite.destroy({ children: true });
    entry.front?.img?.shadow.destroy();
    entry.front?.sprite.destroy({ children: true });
    entry.img?.shadow.destroy();
    this.buildings.delete(id);
    this.sites.delete(id);
    this.aiming.delete(id);
  }

  /**
   * La ciudad bajo asalto: contorno y cuenta atrás del tono de quien mira, con el nombre
   * encima; sin asalto, como siempre (RN-SIEGE-012, RN-SIEGE-014).
   */
  private paintAssault(entry: CityEntry, city: SceneCity): void {
    const a = city.assault;
    entry.outline.clear();
    if (!a) {
      entry.countdown.visible = false;
      entry.shown = '';
      this.scaleLabels(entry);
      this.assaulted.delete(city.id);
      return;
    }
    const color = TONE_COLORS[a.tone];
    const o = assaultOutline(entry.top);
    entry.outline.rect(o.x, o.y, o.w, o.h).stroke({ color, width: 3 });
    entry.countdown.style.fill = color;
    entry.countdown.visible = true;
    entry.shown = assaultCountdownText(a.endsAtMs, this.serverTimeMs());
    entry.countdown.text = entry.shown;
    // La cuenta atrás va justo encima del bloque y el nombre sube una línea.
    this.scaleLabels(entry);
    this.assaulted.add(city.id);
  }

  /** Retira una ciudad; la que cayó a la vista se desvanece antes (SPEC-ASSAULT-MAP Q5). */
  private removeCity(id: number, fell = false): void {
    const entry = this.cities.get(id);
    if (!entry) return;
    this.cities.delete(id);
    this.assaulted.delete(id);
    this.clearUrban(entry.city, false);
    entry.earth?.destroy();
    entry.img?.shadow.destroy();
    if (fell && entry.sprite.visible) {
      entry.countdown.visible = false;
      this.fading.push({ sprite: entry.sprite, elapsedMs: 0, totalMs: FALL_FADE_MS });
      return;
    }
    this.entityLayer.removeChild(entry.sprite);
    entry.sprite.destroy({ children: true });
  }

  /**
   * Overlay de territorios: el contorno del rectángulo, proyectado.
   *
   * Un rectángulo del mundo se ve como un ROMBO en isométrico, no como un
   * rectángulo. Sus cuatro vértices son los extremos de las cuatro esquinas del
   * área, no los centros de esos tiles: por eso cada uno lleva el desplazamiento
   * de medio tile que lo lleva al borde de su diamante.
   *
   * El color sale ÚNICAMENTE de `ownerType` y de si el dueño es el jugador de
   * esta sesión, ambos enviados por el servidor. El cliente no deduce ownership
   * de ninguna otra cosa (ADR-002).
   */
  private upsertTerritory(t: SceneTerritory): void {
    const signature = `${t.ownerType}:${t.isOwn}:${t.isOwnClan}:${t.contested}:${t.minX},${t.minY},${t.maxX},${t.maxY}`;
    const cached = this.territoryShapes.get(t.id);
    if (cached && cached.signature === signature) return;
    if (cached) this.removeTerritory(t.id);

    const north = worldToIso(t.minX, t.minY);
    const east = worldToIso(t.maxX, t.minY);
    const south = worldToIso(t.maxX, t.maxY);
    const west = worldToIso(t.minX, t.maxY);

    const { color, alpha, width } = territoryStyle(t);
    const g = new Graphics();
    g.moveTo(north.x, north.y - TILE_H / 2)
      .lineTo(east.x + TILE_W / 2, east.y)
      .lineTo(south.x, south.y + TILE_H / 2)
      .lineTo(west.x - TILE_W / 2, west.y)
      .closePath()
      .fill({ color, alpha })
      .stroke({ color, width, alpha: Math.min(1, alpha * 6) });

    this.territoryLayer.addChild(g);
    this.territoryShapes.set(t.id, { signature, graphic: g });
  }

  private removeTerritory(id: number): void {
    const entry = this.territoryShapes.get(id);
    if (!entry) return;
    this.territoryLayer.removeChild(entry.graphic);
    entry.graphic.destroy();
    this.territoryShapes.delete(id);
  }

}

/**
 * El bosque talado, encima de su tile: del todo, tierra con tocones; a medias,
 * el mismo tono tanto más opaco cuanta menos madera queda. Son pocos tiles y
 * cambian despacio, así que se redibujan enteros.
 */
function paintForests(g: Graphics, forests: readonly SceneForest[]): void {
  g.clear();
  for (const f of forests) {
    const cut = 1 - Math.max(0, Math.min(FOREST_CAPACITY, f.remaining)) / FOREST_CAPACITY;
    if (cut <= 0) continue;
    const iso = worldToIso(f.x, f.y);
    g.moveTo(iso.x, iso.y - TILE_H / 2)
      .lineTo(iso.x + TILE_W / 2, iso.y)
      .lineTo(iso.x, iso.y + TILE_H / 2)
      .lineTo(iso.x - TILE_W / 2, iso.y)
      .closePath()
      .fill({ color: FOREST_DEPLETED_COLOR, alpha: f.remaining === 0 ? 1 : 0.25 + 0.6 * cut });
    if (f.remaining === 0) {
      // Tres tocones: que se lea como bosque talado y no como otro terreno.
      for (const [dx, dy] of [[-8, -2], [6, -4], [0, 5]] as const) {
        g.circle(iso.x + dx, iso.y + dy, 2.5).fill({ color: 0x4a3420 });
      }
    }
  }
}

/**
 * La colina picada (SPEC-ECON-STONE), encima de su tile: del todo, roca clara con
 * cascotes; a medias, el mismo tono tanto más opaco cuanta menos piedra queda.
 */
function paintHills(g: Graphics, hills: readonly SceneForest[]): void {
  g.clear();
  for (const h of hills) {
    const cut = 1 - Math.max(0, Math.min(HILL_CAPACITY, h.remaining)) / HILL_CAPACITY;
    if (cut <= 0) continue;
    const iso = worldToIso(h.x, h.y);
    g.moveTo(iso.x, iso.y - TILE_H / 2)
      .lineTo(iso.x + TILE_W / 2, iso.y)
      .lineTo(iso.x, iso.y + TILE_H / 2)
      .lineTo(iso.x - TILE_W / 2, iso.y)
      .closePath()
      .fill({ color: HILL_DEPLETED_COLOR, alpha: h.remaining === 0 ? 1 : 0.25 + 0.6 * cut });
    if (h.remaining === 0) {
      // Cascotes: que se lea como cantera agotada y no como otro terreno.
      for (const [dx, dy] of [[-7, -3], [5, -2], [-1, 4]] as const) {
        g.rect(iso.x + dx - 2, iso.y + dy - 2, 4, 3).fill({ color: 0x6e6858 });
      }
    }
  }
}

/**
 * Los rombos de un chunk en un solo `Graphics`, en coordenadas isométricas
 * absolutas: las mismas órdenes de dibujo que tenía cada tile por separado,
 * en un único objeto de escena en lugar de `size × size`.
 */
function buildChunkGraphics(chunk: ChunkTerrain, chunkSize: number): Graphics {
  const g = new Graphics();
  const baseX = chunk.cx * chunkSize;
  const baseY = chunk.cy * chunkSize;
  for (let ly = 0; ly < chunk.size; ly++) {
    for (let lx = 0; lx < chunk.size; lx++) {
      const terrain = chunk.tiles[ly * chunk.size + lx];
      const color = terrain === undefined ? 0xff00ff : (TERRAIN_COLORS[terrain] ?? 0xff00ff);
      const iso = worldToIso(baseX + lx, baseY + ly);
      g.moveTo(iso.x, iso.y - TILE_H / 2)
        .lineTo(iso.x + TILE_W / 2, iso.y)
        .lineTo(iso.x, iso.y + TILE_H / 2)
        .lineTo(iso.x - TILE_W / 2, iso.y)
        .closePath()
        .fill({ color })
        .stroke({ color: 0x000000, width: 0.5, alpha: 0.15 });
    }
  }
  return g;
}

function paintUnitBody(
  body: Graphics,
  unit: Pick<SceneUnit, 'isOwn' | 'working' | 'carrying' | 'unitType' | 'attacking' | 'hpRatio'>,
): void {
  const fill = unit.isOwn ? 0x4ea3ff : 0xff6b6b;
  const stroke = unit.attacking ? 0xffd23f : unit.working ? 0x7a4a1e : 0x0b1a2a;
  const width = unit.attacking || unit.working ? 3 : 1.5;
  const cy = -TILE_H / 3;
  body.clear();
  const mark = 0xf4e6c8; // el color de los distintivos de las unidades de civilización
  if (unit.unitType === 'CARAVAN') {
    // La caravana es un carro: una caja con su carga encima y dos ruedas.
    body
      .rect(-10, cy - 5, 20, 10)
      .fill({ color: fill })
      .stroke({ color: stroke, width })
      .rect(-7, cy - 10, 14, 5)
      .fill({ color: 0xc89b5a })
      .stroke({ color: 0x3b2410, width: 1 })
      .circle(-6, cy + 6, 3)
      .fill({ color: 0x2a1a0a })
      .circle(6, cy + 6, 3)
      .fill({ color: 0x2a1a0a });
  } else if (unit.unitType === 'RAM') {
    // El ariete (SPEC-SIEGE-ENGINES §4.5): un tejadillo de madera sobre cuatro
    // ruedas, con el tronco asomando por delante y su punta de hierro.
    body
      .rect(-10, cy - 2, 20, 8)
      .fill({ color: 0x7a5230 })
      .stroke({ color: stroke, width })
      .moveTo(-12, cy - 2)
      .lineTo(0, cy - 11)
      .lineTo(12, cy - 2)
      .closePath()
      .fill({ color: fill })
      .stroke({ color: stroke, width })
      .rect(8, cy + 1, 8, 3)
      .fill({ color: 0x8b5a2b })
      .rect(15, cy, 3, 5)
      .fill({ color: 0x555a60 });
    for (const x of [-8, -3, 3, 8]) body.circle(x, cy + 7, 2).fill({ color: 0x2a1a0a });
  } else if (unit.unitType === 'CATAPHRACT' || unit.unitType === 'HORSE_ARCHER') {
    // Las dos montadas (SPEC-CIVILIZATION-UNITS Q7): el caballo, un cuerpo
    // alargado con patas, y el jinete encima; el catafracto con su lanza, el
    // arquero con su arco.
    body
      .rect(-10, cy - 1, 20, 7)
      .fill({ color: fill })
      .stroke({ color: stroke, width })
      .rect(-9, cy + 6, 2, 4)
      .fill({ color: stroke })
      .rect(7, cy + 6, 2, 4)
      .fill({ color: stroke })
      .moveTo(0, cy - 12)
      .lineTo(5, cy - 5)
      .lineTo(0, cy + 1)
      .lineTo(-5, cy - 5)
      .closePath()
      .fill({ color: fill })
      .stroke({ color: stroke, width });
    if (unit.unitType === 'CATAPHRACT') {
      body.moveTo(-4, cy - 2).lineTo(15, cy - 13).stroke({ color: mark, width: 2 });
    } else {
      body.arc(6, cy - 6, 6, -Math.PI / 2, Math.PI / 2).stroke({ color: mark, width: 1.5 });
    }
  } else if (unit.unitType !== 'VILLAGER' && unit.unitType !== '') {
    // El guerrero es un rombo: se distingue del aldeano de un vistazo. El
    // legionario y el berserker lo son también, con su distintivo.
    body
      .moveTo(0, cy - 9)
      .lineTo(8, cy)
      .lineTo(0, cy + 9)
      .lineTo(-8, cy)
      .closePath()
      .fill({ color: fill })
      .stroke({ color: stroke, width });
    if (unit.unitType === 'LEGIONARY') {
      // Un escudo grande delante.
      body.rect(-11, cy - 5, 7, 11).fill({ color: mark }).stroke({ color: stroke, width: 1 });
    } else if (unit.unitType === 'BERSERKER') {
      // Dos hachas cruzadas sobre la cabeza.
      body
        .moveTo(-7, cy - 13)
        .lineTo(7, cy - 3)
        .moveTo(7, cy - 13)
        .lineTo(-7, cy - 3)
        .stroke({ color: mark, width: 2 })
        .circle(-7, cy - 13, 2.5)
        .fill({ color: mark })
        .circle(7, cy - 13, 2.5)
        .fill({ color: mark });
    }
  } else {
    body.circle(0, cy, 7).fill({ color: fill }).stroke({ color: stroke, width });
  }
  if (unit.hpRatio < 1) {
    // Barra de vida sobre la cabeza: sólo para los heridos.
    const w = 16;
    body.rect(-w / 2, cy - 15, w, 3).fill({ color: 0x222222 });
    body.rect(-w / 2, cy - 15, w * unit.hpRatio, 3).fill({ color: unit.hpRatio > 0.5 ? 0x5bd15b : unit.hpRatio > 0.25 ? 0xf0c040 : 0xe04848 });
  }
  if (unit.carrying > 0) {
    // Un tronco a la espalda: lleva madera de vuelta a la ciudad.
    body.rect(4, -TILE_H / 3 - 9, 6, 4).fill({ color: 0x8b5a2b }).stroke({ color: 0x3b2410, width: 1 });
  }
}

/**
 * La peana de una unidad con imágenes, como la del dibujo por código: redonda la propia, en
 * rombo la ajena (RN-LOOK-004). La sombra ya la trae la imagen.
 */
function paintPeana(g: Graphics, isOwn: boolean, rx: number, ry: number): void {
  if (isOwn) g.ellipse(0, 0, rx, ry).fill({ color: ownerTint(true), alpha: 0.45 });
  else g.poly([-rx * 1.1, 0, 0, -ry * 1.15, rx * 1.1, 0, 0, ry * 1.15]).fill({ color: ownerTint(false), alpha: 0.5 });
}

/** La enseña de un edificio con imagen, donde y como diga `pennantOf` (RN-LOOK-022). */
function paintPennant(g: Graphics, image: ImagePlace, isOwn: boolean): void {
  const { pole, cloth } = pennantOf(image, isOwn);
  if (pole) g.moveTo(pole[0].x, pole[0].y).lineTo(pole[1].x, pole[1].y).stroke({ color: 0x4d3826, width: 1.2 });
  g.poly([...cloth]).fill({ color: ownerTint(isOwn) }).stroke({ color: 0x000000, width: 0.8, alpha: 0.5 });
}

/** La barra de vida: sólo para lo herido. */
function paintHpBar(g: Graphics, ratio: number, top: number, width: number, x = 0): void {
  g.rect(x - width / 2, top, width, 3).fill({ color: 0x222222 });
  g.rect(x - width / 2, top, width * ratio, 3).fill({ color: ratio > 0.5 ? 0x5bd15b : ratio > 0.25 ? 0xf0c040 : 0xe04848 });
}

function paintBuildingBody(body: Graphics, building: Pick<SceneBuilding, 'type' | 'status' | 'isOwn' | 'hpRatio'>): void {
  if (building.type === 'CASTLE') {
    paintCastleBody(body, building);
    return;
  }
  if (building.type === 'MARKET') {
    paintMarketBody(body, building);
    return;
  }
  if (building.type === 'WALL') {
    paintWallBody(body, building);
    return;
  }
  const color = building.isOwn ? 0xd8b36a : 0x9c7a55;
  const w = TILE_W * 0.45;
  const h = TILE_H * 0.7;
  body.clear();
  if (building.status === 'COMPLETE') {
    body
      .rect(-w / 2, -h, w, h)
      .fill({ color })
      .stroke({ color: 0x000000, width: 1, alpha: 0.4 })
      .moveTo(-w / 2 - 2, -h)
      .lineTo(0, -h - TILE_H * 0.45)
      .lineTo(w / 2 + 2, -h)
      .closePath()
      .fill({ color: 0x8b3a2b })
      .stroke({ color: 0x000000, width: 1, alpha: 0.4 });
  } else {
    // En obras: el andamio, sin relleno.
    body.rect(-w / 2, -h, w, h).stroke({ color, width: 1.5, alpha: 0.9 });
  }
  if (building.hpRatio < 1) {
    // Una casa asediada lleva su barra de vida, como una unidad herida (SPEC-COMBAT-SIEGE).
    const bw = 18;
    const top = -h - TILE_H * 0.45 - 6;
    body.rect(-bw / 2, top, bw, 3).fill({ color: 0x222222 });
    body
      .rect(-bw / 2, top, bw * building.hpRatio, 3)
      .fill({ color: building.hpRatio > 0.5 ? 0x5bd15b : building.hpRatio > 0.25 ? 0xf0c040 : 0xe04848 });
  }
}

/**
 * El castillo (SPEC-CASTLE-AGE §4.7): un cuerpo de piedra con almenas y dos
 * torres más altas, del color de propio o ajeno; en obras, sólo el contorno.
 */
function paintCastleBody(body: Graphics, building: Pick<SceneBuilding, 'status' | 'isOwn' | 'hpRatio'>): void {
  const stone = building.isOwn ? 0xb8b0a0 : 0x8a8478;
  const trim = building.isOwn ? 0xd8b36a : 0x9c7a55;
  const w = TILE_W * 0.6;
  const h = TILE_H * 0.8;
  const tw = w * 0.28;
  const th = h * 1.45;
  body.clear();
  if (building.status !== 'COMPLETE') {
    body.rect(-w / 2, -h, w, h).stroke({ color: stone, width: 1.5, alpha: 0.9 });
    body.rect(-w / 2 - tw / 2, -th, tw, th).stroke({ color: stone, width: 1.5, alpha: 0.9 });
    body.rect(w / 2 - tw / 2, -th, tw, th).stroke({ color: stone, width: 1.5, alpha: 0.9 });
  } else {
    body.rect(-w / 2, -h, w, h).fill({ color: stone }).stroke({ color: 0x000000, width: 1, alpha: 0.4 });
    // Las almenas del muro.
    const merlon = w / 7;
    for (let i = 0; i < 7; i += 2) {
      body.rect(-w / 2 + i * merlon, -h - 3, merlon, 3).fill({ color: stone }).stroke({ color: 0x000000, width: 1, alpha: 0.3 });
    }
    // Las dos torres, con su remate y una franja del color del dueño.
    for (const x of [-w / 2 - tw / 2, w / 2 - tw / 2]) {
      body.rect(x, -th, tw, th).fill({ color: stone }).stroke({ color: 0x000000, width: 1, alpha: 0.4 });
      body.rect(x - 1, -th - 3, tw + 2, 3).fill({ color: trim }).stroke({ color: 0x000000, width: 1, alpha: 0.4 });
    }
    // La puerta.
    body.rect(-3, -6, 6, 6).fill({ color: 0x3b2a1a });
  }
  if (building.hpRatio < 1) {
    const bw = 22;
    const top = -th - 9;
    body.rect(-bw / 2, top, bw, 3).fill({ color: 0x222222 });
    body
      .rect(-bw / 2, top, bw * building.hpRatio, 3)
      .fill({ color: building.hpRatio > 0.5 ? 0x5bd15b : building.hpRatio > 0.25 ? 0xf0c040 : 0xe04848 });
  }
}

/**
 * El mercado (SPEC-MARKETS §4.8): un puesto con mostrador y un toldo a rayas del
 * color de propio o ajeno; en obras, sólo el contorno.
 */
function paintMarketBody(body: Graphics, building: Pick<SceneBuilding, 'status' | 'isOwn' | 'hpRatio'>): void {
  const wood = building.isOwn ? 0xd8b36a : 0x9c7a55;
  const stripe = building.isOwn ? 0x2f7d4f : 0x6e4a7a;
  const w = TILE_W * 0.55;
  const h = TILE_H * 0.45;
  const awning = TILE_H * 0.35;
  const top = -h - TILE_H * 0.35 - awning;
  body.clear();
  if (building.status !== 'COMPLETE') {
    body.rect(-w / 2, -h, w, h).stroke({ color: wood, width: 1.5, alpha: 0.9 });
    body.rect(-w / 2, top, w, awning).stroke({ color: wood, width: 1.5, alpha: 0.9 });
  } else {
    // El mostrador y los dos postes.
    body.rect(-w / 2, -h, w, h).fill({ color: wood }).stroke({ color: 0x000000, width: 1, alpha: 0.4 });
    body.rect(-w / 2, top + awning, 2, -top - awning - h).fill({ color: 0x6b4a2b });
    body.rect(w / 2 - 2, top + awning, 2, -top - awning - h).fill({ color: 0x6b4a2b });
    // El toldo, a rayas.
    const stripes = 5;
    for (let i = 0; i < stripes; i++) {
      body
        .rect(-w / 2 + (i * w) / stripes, top, w / stripes, awning)
        .fill({ color: i % 2 === 0 ? stripe : 0xf2ead8 });
    }
    body.rect(-w / 2, top, w, awning).stroke({ color: 0x000000, width: 1, alpha: 0.4 });
    // Unos sacos sobre el mostrador.
    body.circle(-w / 5, -h - 2, 2.5).fill({ color: 0xc89b5a });
    body.circle(w / 6, -h - 2, 2.5).fill({ color: 0x8aa04a });
  }
  if (building.hpRatio < 1) {
    const bw = 18;
    body.rect(-bw / 2, top - 6, bw, 3).fill({ color: 0x222222 });
    body
      .rect(-bw / 2, top - 6, bw * building.hpRatio, 3)
      .fill({ color: building.hpRatio > 0.5 ? 0x5bd15b : building.hpRatio > 0.25 ? 0xf0c040 : 0xe04848 });
  }
}

/**
 * La muralla (SPEC-SIEGE-ENGINES §4.5): su fila está en el centro, pero se pinta
 * como un anillo de piedra con almenas alrededor de 3 × 3 tiles, que quien la llama amplía al bloque, más claro el
 * propio; agrietada según su vida y, en obras, sólo el trazo.
 */
function paintWallBody(body: Graphics, building: Pick<SceneBuilding, 'status' | 'isOwn' | 'hpRatio'>): void {
  const stone = building.isOwn ? 0xc8c0b0 : 0x8a8478;
  const hw = TILE_W * 1.5;
  const hh = TILE_H * 1.5;
  const lift = 6; // la altura del muro
  const xs = [0, hw, 0, -hw];
  const ys = [-hh, 0, hh, 0];
  const corner = (i: number): [number, number] => [xs[i % 4] ?? 0, ys[i % 4] ?? 0];
  body.clear();
  if (building.status !== 'COMPLETE') {
    body.poly([0, -hh, hw, 0, 0, hh, -hw, 0], true).stroke({ color: stone, width: 1.5, alpha: 0.8 });
  } else {
    // El muro: el anillo de abajo, el de arriba y la cara entre los dos.
    for (let i = 0; i < 4; i++) {
      const [x1, y1] = corner(i);
      const [x2, y2] = corner(i + 1);
      body
        .poly([x1, y1, x2, y2, x2, y2 - lift, x1, y1 - lift], true)
        .fill({ color: stone, alpha: 0.95 })
        .stroke({ color: 0x000000, width: 1, alpha: 0.35 });
      // Las almenas, tres por lado.
      for (let k = 1; k <= 3; k++) {
        const t = k / 4;
        const mx = x1 + (x2 - x1) * t;
        const my = y1 + (y2 - y1) * t - lift;
        body.rect(mx - 2, my - 3, 4, 3).fill({ color: stone }).stroke({ color: 0x000000, width: 1, alpha: 0.3 });
      }
    }
    // Las grietas: una por cada cuarto de vida perdido.
    const cracks = Math.min(3, Math.floor((1 - building.hpRatio) * 4));
    for (let i = 0; i < cracks; i++) {
      const [x1, y1] = corner(i);
      const [x2, y2] = corner(i + 1);
      const mx = (x1 + x2) / 2;
      const my = (y1 + y2) / 2;
      body
        .moveTo(mx - 2, my - lift)
        .lineTo(mx + 1, my - lift / 2)
        .lineTo(mx - 1, my)
        .stroke({ color: 0x2a2a2a, width: 1.2 });
    }
  }
  if (building.hpRatio < 1) {
    const bw = 28;
    const top = -hh - lift - 8;
    body.rect(-bw / 2, top, bw, 3).fill({ color: 0x222222 });
    body
      .rect(-bw / 2, top, bw * building.hpRatio, 3)
      .fill({ color: building.hpRatio > 0.5 ? 0x5bd15b : building.hpRatio > 0.25 ? 0xf0c040 : 0xe04848 });
  }
}

/**
 * El estandarte de quien lo sostiene (`CLAIMING`, RN-SIEGE-013): un mástil sobre la
 * silueta con un banderín del tono de quien mira; nada si no lo sostiene.
 */
function paintStandard(g: Graphics, tone: MarkTone | null): void {
  g.clear();
  if (tone === null) return;
  const x = TILE_W * 0.18;
  const top = -TILE_H * 2.1;
  g.moveTo(x, -TILE_H * 0.4).lineTo(x, top).stroke({ color: 0x3b2a18, width: 2 });
  g.poly([x, top, x + TILE_W * 0.42, top + TILE_H * 0.3, x, top + TILE_H * 0.6])
    .fill({ color: TONE_COLORS[tone] })
    .stroke({ color: 0x000000, width: 1, alpha: 0.5 });
}

function paintCityBody(body: Graphics, isOwn: boolean): void {
  body
    .clear()
    .rect(-TILE_W / 2, -TILE_H * 1.5, TILE_W, TILE_H * 1.5)
    .fill({ color: isOwn ? 0xc9a227 : 0x8a5a2b })
    .stroke({ color: 0x000000, width: 1, alpha: 0.4 });
}

/**
 * Color y opacidad del overlay según el dueño.
 *
 * Sin dueño se pinta muy tenue: la frontera tiene que leerse sin competir con el
 * terreno, porque en el MVP la mayoría del mapa está sin reclamar y un overlay
 * saturado convertiría el mundo en una rejilla ilegible.
 */
function territoryStyle(t: SceneTerritory): { color: number; alpha: number; width: number } {
  // En disputa, ámbar y con el borde grueso, sea de quien sea (SPEC-TERRITORY-CONQUEST §6).
  if (t.contested) return { color: 0xe0a030, alpha: 0.18, width: 4 };
  if (t.ownerType === 'NONE') return { color: 0x8a8a8a, alpha: 0.05, width: 2 };
  if (t.isOwn) return { color: 0x4ec27a, alpha: 0.13, width: 2 };
  // Un territorio de clan (SPEC-CLAN-TERRITORIES §4.8): azul el del propio clan,
  // violeta el de otro.
  if (t.isOwnClan) return { color: 0x4e9ac2, alpha: 0.13, width: 2 };
  if (t.ownerType === 'CLAN') return { color: 0x9a5ec2, alpha: 0.13, width: 2 };
  return { color: 0xc2544e, alpha: 0.13, width: 2 };
}
