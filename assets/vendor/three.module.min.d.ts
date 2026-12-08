export const SRGBColorSpace: string;
export const ACESFilmicToneMapping: number;
export const AdditiveBlending: number;
export const DoubleSide: number;

export class Color {
  constructor(color?: string | number);
  set(color: string | number): this;
}

export class FogExp2 {
  color: Color;
  density: number;
  constructor(color: string | number, density?: number);
}

export class Vector3 {
  x: number;
  y: number;
  z: number;
  constructor(x?: number, y?: number, z?: number);
  set(x: number, y: number, z: number): this;
}

export class Object3D {
  position: Vector3;
  rotation: { x: number; y: number; z: number; set(x: number, y: number, z: number): void };
  scale: Vector3;
  matrix: unknown;
  visible: boolean;
  add(...objects: Object3D[]): this;
  updateMatrix(): void;
}

export class Group extends Object3D {}

export class Scene extends Object3D {
  background: Color | null;
  fog: FogExp2 | null;
}

export class PerspectiveCamera extends Object3D {
  aspect: number;
  constructor(fov?: number, aspect?: number, near?: number, far?: number);
  lookAt(x: number, y: number, z: number): void;
  updateProjectionMatrix(): void;
}

export class AmbientLight extends Object3D {
  color: Color;
  intensity: number;
  constructor(color?: string | number, intensity?: number);
}

export class HemisphereLight extends Object3D {
  color: Color;
  groundColor: Color;
  intensity: number;
  constructor(skyColor?: string | number, groundColor?: string | number, intensity?: number);
}

export class DirectionalLight extends Object3D {
  color: Color;
  intensity: number;
  constructor(color?: string | number, intensity?: number);
}

export class PointLight extends Object3D {
  color: Color;
  intensity: number;
  distance: number;
  constructor(color?: string | number, intensity?: number, distance?: number, decay?: number);
}

export class BufferGeometry {
  dispose(): void;
}

export class BoxGeometry extends BufferGeometry {
  constructor(width?: number, height?: number, depth?: number);
}

export class PlaneGeometry extends BufferGeometry {
  constructor(width?: number, height?: number);
}

export class CylinderGeometry extends BufferGeometry {
  constructor(
    radiusTop?: number,
    radiusBottom?: number,
    height?: number,
    radialSegments?: number
  );
}

export class Material {
  color?: Color;
  emissive?: Color;
  emissiveIntensity?: number;
  opacity: number;
  transparent: boolean;
  dispose(): void;
}

export class MeshStandardMaterial extends Material {
  roughness: number;
  metalness: number;
  constructor(params?: Record<string, unknown>);
}

export class MeshBasicMaterial extends Material {
  constructor(params?: Record<string, unknown>);
}

export class Mesh extends Object3D {
  geometry: BufferGeometry;
  material: Material;
  constructor(geometry?: BufferGeometry, material?: Material);
}

export class InstancedMesh extends Mesh {
  instanceMatrix: { needsUpdate: boolean };
  instanceColor: { needsUpdate: boolean } | null;
  constructor(geometry: BufferGeometry, material: Material, count: number);
  setMatrixAt(index: number, matrix: unknown): void;
  setColorAt(index: number, color: Color): void;
}

export class Timer {
  connect(doc: Document): void;
  update(): void;
  getDelta(): number;
  getElapsed(): number;
  dispose(): void;
}

export class WebGLRenderer {
  domElement: HTMLCanvasElement;
  outputColorSpace: string;
  toneMapping: number;
  toneMappingExposure: number;
  constructor(params?: Record<string, unknown>);
  setPixelRatio(ratio: number): void;
  setSize(width: number, height: number, updateStyle?: boolean): void;
  setClearColor(color: string | number, alpha?: number): void;
  render(scene: Scene, camera: PerspectiveCamera): void;
  setAnimationLoop(callback: (() => void) | null): void;
  dispose(): void;
}
