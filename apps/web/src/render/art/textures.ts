/**
 * Los atlas en la GPU: el pintado por código (un lienzo, una fuente y una textura por dibujo)
 * y los de imagen (SPEC-WORLD-SPRITES §4.1), que llegan después. Aquí acaba lo puro: es lo
 * único del catálogo que toca el DOM y Pixi.
 */
import { CanvasSource, ImageSource, Mesh, MeshGeometry, Rectangle, Sprite, Texture, type ImageResource } from 'pixi.js';

import { layout, paintAtlas, type Layout } from './atlas';
import type { DecorPick, MeshData, Sheet } from './chunkMesh';
import { ImageCatalog, type Crop } from './imageAtlas';
import type { ImageKind } from './imageNames';
import { imagePlace, type ImagePlace } from '../buildingPlace';
import type { ArrivedAtlas, ImageLoadDeps } from './imageLoad';

/** Píxeles del atlas por píxel de escena: nítido en pantallas de densidad 2. */
const ATLAS_RESOLUTION = 2;

export class ArtTextures {
  private readonly textures = new Map<string, Texture>();
  private readonly missing = new Set<string>();

  private constructor(
    readonly plan: Layout,
    private readonly whole: Texture,
  ) {
    for (const [name, f] of plan.frames) {
      const texture = new Texture({
        source: whole.source,
        frame: new Rectangle(f.x, f.y, f.w, f.h),
        defaultAnchor: { x: f.ax / f.w, y: f.ay / f.h },
      });
      this.textures.set(name, texture);
    }
  }

  /** El atlas, o `null` si el navegador no puede: la escena sigue con las siluetas (§5). */
  static create(): ArtTextures | null {
    try {
      const plan = layout();
      const canvas = document.createElement('canvas');
      canvas.width = plan.width * ATLAS_RESOLUTION;
      canvas.height = plan.height * ATLAS_RESOLUTION;
      const g = canvas.getContext('2d');
      if (!g) return null;
      g.scale(ATLAS_RESOLUTION, ATLAS_RESOLUTION);
      paintAtlas(g, plan);
      // Con reducciones: por debajo de zoom 1 el atlas se ve sin dientes (SPEC-WORLD-SPRITES §4.8).
      const source = new CanvasSource({ resource: canvas, resolution: ATLAS_RESOLUTION, scaleMode: 'linear', autoGenerateMipmaps: true });
      return new ArtTextures(plan, new Texture({ source }));
    } catch (err) {
      console.warn('no se pudo crear el atlas; la escena usa las siluetas', err);
      return null;
    }
  }

  /** La textura de un dibujo; si no está, se avisa una vez y quien llama usa la silueta (RN-LOOK-001). */
  get(name: string): Texture | null {
    const t = this.textures.get(name);
    if (t) return t;
    if (!this.missing.has(name)) {
      this.missing.add(name);
      console.warn(`dibujo desconocido: ${name}`);
    }
    return null;
  }

  /** Una malla con la textura entera de un atlas: el pintado por código si no se dice otro. */
  mesh(data: MeshData, texture: Texture = this.whole): Mesh {
    const geometry = new MeshGeometry({ positions: data.positions, uvs: data.uvs, indices: data.indices });
    const mesh = new Mesh({ geometry, texture });
    // Sólo se mira: el clic lo resuelve el tile (RN-LOOK-005).
    mesh.eventMode = 'none';
    return mesh;
  }

  sprite(): Sprite {
    const s = new Sprite(Texture.EMPTY);
    s.eventMode = 'none';
    return s;
  }

  /** Pone un dibujo en un sprite, con su ancla: Pixi sólo la toma al crear el sprite. */
  static dress(sprite: Sprite, texture: Texture): void {
    sprite.texture = texture;
    if (texture.defaultAnchor) sprite.anchor.set(texture.defaultAnchor.x, texture.defaultAnchor.y);
    sprite.visible = true;
  }

  destroy(): void {
    for (const t of this.textures.values()) t.destroy(false);
    this.textures.clear();
    this.whole.destroy(true);
  }
}

/** Las texturas de un nombre de imagen: el fotograma, su máscara y sus sombras. */
export interface ImageArt {
  readonly body: Texture;
  readonly mask: Texture | null;
  readonly shadow: Texture | null;
  readonly shadowFlip: Texture | null;
  /** Lo más alto que llega y dónde lleva la enseña, en píxeles de escena. */
  readonly place: ImagePlace;
}

/**
 * Los atlas de imagen que han llegado, en la GPU. Qué nombre se pinta con imagen lo decide el
 * catálogo puro (`ImageCatalog`): sólo los tipos completos (RN-LOOK-008).
 */
export class ImageTextures {
  readonly catalog = new ImageCatalog();
  private readonly sheets = new Map<string, { readonly whole: Texture; readonly sheet: Sheet }>();
  private readonly arts = new Map<string, ImageArt>();

  /** Sube un atlas que llegó y validó; devuelve los tipos que pasan a pintarse con imágenes. */
  add({ entry, atlas, image }: ArrivedAtlas<ImageResource>): ImageKind[] {
    const res = atlas.resolution;
    const source = new ImageSource({ resource: image, resolution: res, scaleMode: 'linear', autoGenerateMipmaps: true });
    const whole = new Texture({ source });
    // Los recortes van en píxeles de la imagen; Pixi los quiere en píxeles de escena.
    const cut = (c: Crop): Texture =>
      new Texture({ source, frame: new Rectangle(c.x / res, c.y / res, c.w / res, c.h / res), defaultAnchor: { x: c.ax / c.w, y: c.ay / c.h } });
    this.sheets.get(entry.id)?.whole.destroy(true);
    this.sheets.set(entry.id, { whole, sheet: { width: atlas.width, height: atlas.height, scale: res } });
    for (const [name, f] of atlas.frames) {
      this.arts.set(name, {
        body: cut(f),
        mask: f.mask ? cut(f.mask) : null,
        shadow: f.shadow ? cut(f.shadow) : null,
        shadowFlip: f.shadowFlip ? cut(f.shadowFlip) : null,
        place: imagePlace(f, res),
      });
    }
    return this.catalog.add(entry.id, atlas);
  }

  /** Las texturas de un nombre, sólo si su tipo está completo; si no, `null` y va por código (RN-LOOK-007). */
  /** Si un tipo ha llegado entero (RN-LOOK-008). */
  uses(kind: ImageKind): boolean {
    return this.catalog.uses(kind);
  }

  get(name: string): ImageArt | null {
    return this.catalog.pick(name) ? (this.arts.get(name) ?? null) : null;
  }

  /** El adorno de un nombre de imagen (`img.decor.tree.2`), si su clase está completa y se pinta con ella. */
  decor(imageName: string | null): DecorPick | null {
    const got = imageName ? this.catalog.pick(imageName) : null;
    return got ? { sheet: got.atlas, frame: got.frame, shadow: got.frame.shadow } : null;
  }

  /** Las hojas de imagen para `decorMeshes`, y la textura entera de cada una. */
  get sheetSizes(): ReadonlyMap<string, Sheet> {
    return new Map([...this.sheets].map(([id, s]) => [id, s.sheet]));
  }

  whole(id: string): Texture | null {
    return this.sheets.get(id)?.whole ?? null;
  }

  destroy(): void {
    for (const a of this.arts.values()) for (const t of [a.body, a.mask, a.shadow, a.shadowFlip]) t?.destroy(false);
    this.arts.clear();
    for (const s of this.sheets.values()) s.whole.destroy(true);
    this.sheets.clear();
  }
}

/** La red y la imagen del navegador para `ImageArtLoader`. */
export const browserImageDeps: ImageLoadDeps<ImageBitmap> = {
  async fetchJson(url) {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`${url}: ${r.status}`);
    return r.json() as Promise<unknown>;
  },
  async loadImage(url) {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`${url}: ${r.status}`);
    const image = await createImageBitmap(await r.blob());
    return { image, width: image.width, height: image.height };
  },
  warn: (message, detail) => console.warn(message, detail),
};
