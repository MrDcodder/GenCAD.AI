import type * as THREE from "three"

export type StandardView = "front" | "back" | "left" | "right" | "top" | "bottom" | "isometric"

export type ProjectionMode = "perspective" | "orthographic"

export type DisplayMode = "shaded" | "shaded-edges" | "wireframe" | "xray" | "hidden-line"

export type SectionAxis = "x" | "y" | "z"

export type MeasureMode = "distance" | "angle" | "radius" | "diameter"

/** A node in the assembly tree. `objectId` maps to a THREE.Object3D.uuid in the scene. */
export interface AssemblyNode {
  id: string
  name: string
  objectId: string
  isPart: boolean
  children: AssemblyNode[]
  meta?: PartMeta
}

export interface PartMeta {
  partNumber: string
  material: string
}

/** Properties surfaced in the Properties panel for a selected part. */
export interface PartProperties {
  name: string
  nodeType: "part" | "assembly" | "model"
  childCount: number
  partNumber: string
  material: string
  dimensions: { x: number; y: number; z: number }
  position: { x: number; y: number; z: number }
  rotation: { x: number; y: number; z: number }
  scale: { x: number; y: number; z: number }
  vertexCount: number
  triangleCount: number
  visible: boolean
  parentAssembly: string
}

export interface Measurement {
  id: string
  mode: MeasureMode
  label: string
  value: number
  unit: string
}

export interface HistoryEntryState {
  id: string
  label: string
  timestamp: number
}

export interface HistoryState {
  entries: HistoryEntryState[]
  cursor: number
  canUndo: boolean
  canRedo: boolean
}

/** Snapshot emitted to React so the UI can render without touching Three.js every frame. */
export interface ViewerState {
  tree: AssemblyNode | null
  selectedIds: string[]
  hiddenIds: string[]
  isolatedIds: string[]
  projection: ProjectionMode
  displayMode: DisplayMode
  explode: number
  section: {
    enabled: boolean
    axis: SectionAxis
    position: number
    flip: boolean
    cap: boolean
    opacity: number
  }
  measure: {
    active: boolean
    mode: MeasureMode
    measurements: Measurement[]
  }
  modelName: string
  modelIndex: number
  modelCount: number
  properties: PartProperties | null
  history: HistoryState
}

export type ViewerEvent = "state" | "ready"
