/**
 * El atlas en la GPU: un lienzo, una fuente y una textura por dibujo. Aquí acaba lo puro:
 * es lo único del catálogo que toca el DOM y Pixi.
 */
import { CanvasSource, Mesh, MeshGeometry, Rectangle, Sprite, Texture } from 'pixi.js';

import { layout, paintAtlas, type Layout } from './atlas';
import type { MeshData } from './chunkMesh';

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
      const source = new CanvasSource({ resource: canvas, resolution: ATLAS_RESOLUTION, scaleMode: 'linear' });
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

  mesh(data: MeshData): Mesh {
    const geometry = new MeshGeometry({ positions: data.positions, uvs: data.uvs, indices: data.indices });
    const mesh = new Mesh({ geometry, texture: this.whole });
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
