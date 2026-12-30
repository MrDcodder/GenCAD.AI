export type CadUnit = 'mm' | 'cm' | 'in';

export type CadPrimitiveType =
  | 'box'
  | 'roundedBox'
  | 'cylinder'
  | 'tube'
  | 'sphere'
  | 'cone'
  | 'torus'
  | 'gear'
  | 'flange'
  | 'bracket'
  | 'hex';

export type NamedView =
  | 'isometric'
  | 'front'
  | 'back'
  | 'top'
  | 'bottom'
  | 'left'
  | 'right';

export type ShadingMode = 'cad' | 'metallic' | 'wireframe';

export type AssistantMode = 'Auto' | 'Precise' | 'Concept';

export interface CadParameter {
  name: string;
  value: number;
  unit: CadUnit;
  min: number;
  max: number;
  step: number;
}

export interface CadFeature {
  id: string;
  name: string;
  kind: 'plane' | 'sketch' | 'region' | 'solid' | 'pattern' | 'extrude';
  axisLabel?: 'XZ' | 'XY' | 'YZ';
  visible: boolean;
  partId?: string;
}

export interface CadPartDimensions {
  width?: number;
  height?: number;
  depth?: number;
  radius?: number;
  innerRadius?: number;
  radiusTop?: number;
  tubeRadius?: number;
  bevel?: number;
  teeth?: number;
  boltHoles?: number;
  holeRadius?: number;
  thickness?: number;
}

export interface CadPart {
  id: string;
  name: string;
  type: CadPrimitiveType;
  position: [number, number, number];
  rotation: [number, number, number]; // degrees
  dimensions: CadPartDimensions;
  color: string;
  metalness?: number;
  roughness?: number;
  visible?: boolean;
}

export interface CadProjectData {
  id: string;
  ownerId: string;
  name: string;
  activeFileName: string;
  unit: CadUnit;
  kclCode: string;
  freecadMacroCode?: string;
  parameters: CadParameter[];
  features: CadFeature[];
  parts: CadPart[];
  createdAt?: string | number | null;
  updatedAt?: string | number | null;
}

export interface ChatMessageData {
  id: string;
  ownerId: string;
  role: 'user' | 'assistant';
  text: string;
  mode: AssistantMode;
  summary: string;
  createdAt?: string | number | null;
}

export interface LibraryPreset {
  id: string;
  title: string;
  category: string;
  description: string;
  image?: string;
  unit: CadUnit;
  parameters: CadParameter[];
  parts: CadPart[];
}

export interface PlaneVisibility {
  xz: boolean;
  xy: boolean;
  yz: boolean;
}
