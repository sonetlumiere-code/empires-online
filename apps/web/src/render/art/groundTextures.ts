/**
 * El suelo en la GPU (ADR-056): una textura que se repite por cada clase de suelo, la textura
 * de ruido y el sombreador que decide dónde se ve cada capa. Aquí acaba lo puro.
 */
import {
  Buffer, BufferUsage, CanvasSource, Geometry, GlProgram, ImageSource, Mesh, RendererType, Shader, Texture, TextureSource,
  type ImageResource, type Renderer, type WebGLRenderer,
} from 'pixi.js';

import { GROUND_KINDS, GROUND_TEXTURE_PX, type GroundKind, type GroundMesh, type LayerLook } from './ground';
import { NOISE_PX, noisePixels, paintGround } from './groundPaint';

const VERTEX = `#version 300 es
in vec2 aPosition;
in vec2 aUV;
in vec2 aBlend;
out vec2 vUV;
out vec2 vBlend;
uniform mat3 uProjectionMatrix;
uniform mat3 uWorldTransformMatrix;
uniform mat3 uTransformMatrix;
void main() {
  mat3 mvp = uProjectionMatrix * uWorldTransformMatrix * uTransformMatrix;
  gl_Position = vec4((mvp * vec3(aPosition, 1.0)).xy, 0.0, 1.0);
  vUV = aUV;
  vBlend = aBlend;
}
`;

// La capa se ve donde su peso, movido por el ruido y por el brillo de su textura, pasa del
// umbral. El ruido se lee a múltiplos enteros de la textura: un desplazamiento entero de las
// coordenadas (ground.ts) no lo cambia. El color sale premultiplicado, como lo quiere Pixi.
const FRAGMENT = `#version 300 es
in vec2 vUV;
in vec2 vBlend;
out vec4 finalColor;
uniform sampler2D uTexture;
uniform sampler2D uNoise;
uniform vec4 uLook;
uniform float uOpacity;
uniform vec4 uTint;
uniform vec4 uBand;
const vec3 LUMA = vec3(0.299, 0.587, 0.114);
void main() {
  vec3 color = texture(uTexture, vUV).rgb;
  float noise = 0.6 * texture(uNoise, vUV * 2.0).r + 0.4 * texture(uNoise, vUV * 5.0).g;
  float grain = dot(color, LUMA) - dot(textureLod(uTexture, vUV, 5.0).rgb, LUMA);
  float seen = vBlend.x + uLook.y * (noise - 0.5) + uLook.w * grain;
  float past = seen - uLook.x;
  float alpha = smoothstep(-uLook.z, uLook.z, past) * uOpacity;
  // Una banda: se apaga pasado su ancho. Rota: sólo donde otro ruido lo deja.
  if (uBand.x > 0.0) alpha *= 1.0 - smoothstep(uBand.x, uBand.x + uBand.y, past);
  if (uBand.z > 0.0) alpha *= smoothstep(uBand.z - 0.1, uBand.z + 0.1, texture(uNoise, vUV * 7.0).g);
  color = mix(color * vBlend.y, uTint.rgb, uTint.a);
  finalColor = vec4(color * alpha, alpha);
}
`;

/** Si este motor puede con el sombreador del suelo: WebGL 2. Si no, la escena usa el suelo de antes. */
export function groundSupported(renderer: Renderer): boolean {
  return renderer.type === RendererType.WEBGL && (renderer as WebGLRenderer).context.webGLVersion === 2;
}

const REPEAT = { addressMode: 'repeat', scaleMode: 'linear', mipmapFilter: 'linear', autoGenerateMipmaps: true } as const;

export class GroundTextures {
  private readonly sources = new Map<GroundKind, TextureSource>();
  private readonly noise: TextureSource;
  private readonly program = new GlProgram({ vertex: VERTEX, fragment: FRAGMENT, name: 'ground', preferredFragmentPrecision: 'highp' });
  /** Los sombreadores vivos de cada clase: al llegar su imagen cambian de textura sin rehacer mallas. */
  private readonly shaders = new Map<GroundKind, Set<Shader>>();

  private constructor() {
    for (const kind of GROUND_KINDS) {
      const canvas = document.createElement('canvas');
      canvas.width = canvas.height = GROUND_TEXTURE_PX;
      const g = canvas.getContext('2d');
      if (!g) throw new Error('sin contexto 2D para el suelo');
      paintGround(g, kind);
      this.sources.set(kind, new CanvasSource({ resource: canvas, ...REPEAT }));
      this.shaders.set(kind, new Set());
    }
    const canvas = document.createElement('canvas');
    canvas.width = canvas.height = NOISE_PX;
    const g = canvas.getContext('2d');
    if (!g) throw new Error('sin contexto 2D para el ruido');
    const data = g.createImageData(NOISE_PX, NOISE_PX);
    data.data.set(noisePixels());
    g.putImageData(data, 0, 0);
    this.noise = new CanvasSource({ resource: canvas, addressMode: 'repeat', scaleMode: 'linear' });
  }

  /** Las texturas por código, o `null` si el motor o el navegador no pueden (ADR-056 §5). */
  static create(renderer: Renderer): GroundTextures | null {
    if (!groundSupported(renderer)) return null;
    try {
      return new GroundTextures();
    } catch (err) {
      console.warn('no se pudo preparar el suelo continuo; se pinta el de antes', err);
      return null;
    }
  }

  /** Llegó la imagen de una textura: sustituye a la pintada por código en todo lo que ya se ve. */
  setImage(kind: GroundKind, image: ImageResource): void {
    const source = new ImageSource({ resource: image, ...REPEAT });
    this.sources.get(kind)?.destroy();
    this.sources.set(kind, source);
    for (const shader of this.shaders.get(kind) ?? []) shader.resources.uTexture = source;
  }

  /** Una capa del suelo: su malla con la textura de `kind` y el aspecto de `look`. */
  mesh(kind: GroundKind, data: GroundMesh, look: LayerLook): Mesh<Geometry, Shader> {
    const geometry = new Geometry({
      attributes: {
        aPosition: { buffer: new Buffer({ data: data.positions, usage: BufferUsage.VERTEX }), format: 'float32x2' },
        aUV: { buffer: new Buffer({ data: data.uvs, usage: BufferUsage.VERTEX }), format: 'float32x2' },
        aBlend: { buffer: new Buffer({ data: data.blend, usage: BufferUsage.VERTEX }), format: 'float32x2' },
      },
      indexBuffer: new Buffer({ data: data.indices, usage: BufferUsage.INDEX }),
    });
    const shader = new Shader({
      glProgram: this.program,
      resources: {
        uTexture: this.sources.get(kind) as TextureSource,
        uNoise: this.noise,
        ground: {
          uLook: { value: new Float32Array([look.threshold, look.noise, look.soft, look.grain]), type: 'vec4<f32>' },
          uOpacity: { value: look.opacity, type: 'f32' },
          uTint: { value: new Float32Array(look.tint ?? [0, 0, 0, 0]), type: 'vec4<f32>' },
          uBand: { value: new Float32Array([look.band ?? 0, look.fade ?? 0.0001, look.broken ?? 0, 0]), type: 'vec4<f32>' },
        },
      },
    });
    const live = this.shaders.get(kind) as Set<Shader>;
    live.add(shader);
    const mesh = new Mesh({ geometry, shader, texture: Texture.WHITE });
    // Sólo se mira: el clic lo resuelve el tile (RN-LOOK-005).
    mesh.eventMode = 'none';
    mesh.once('destroyed', () => {
      live.delete(shader);
      geometry.destroy(true);
      shader.destroy();
    });
    return mesh;
  }

  destroy(): void {
    for (const s of this.sources.values()) s.destroy();
    this.sources.clear();
    this.noise.destroy();
    this.program.destroy();
  }
}
