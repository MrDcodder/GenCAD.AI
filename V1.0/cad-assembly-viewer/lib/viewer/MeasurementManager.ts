import * as THREE from "three"
import type { Measurement, MeasureMode } from "./types"

export interface MeasurementSnapshot {
  measurements: Measurement[]
  points: Map<string, THREE.Vector3[]>
  pickedObjects: Map<string, THREE.Object3D>
}

let mid = 0

/** Interactive geometry measurement rendered directly in the scene via sprites + lines. */
export class MeasurementManager {
  private scene: THREE.Scene
  private group = new THREE.Group()
  active = false
  mode: MeasureMode = "distance"
  private pending: THREE.Vector3[] = []
  private pendingMarkers: THREE.Object3D[] = []
  measurements: Measurement[] = []
  private records = new Map<string, { points: THREE.Vector3[]; pickedObject: THREE.Object3D | null }>()
  private unit = "mm"

  constructor(scene: THREE.Scene) {
    this.scene = scene
    this.group.name = "__measurements"
    scene.add(this.group)
  }

  setActive(active: boolean) {
    this.active = active
    if (!active) this.cancelPending()
  }

  setMode(mode: MeasureMode) {
    this.mode = mode
    this.cancelPending()
  }

  private cancelPending() {
    this.pendingMarkers.forEach((m) => this.group.remove(m))
    this.pendingMarkers = []
    this.pending = []
  }

  /** Called with a world-space hit point + the picked object (for radius/diameter). */
  addPoint(point: THREE.Vector3, picked: THREE.Object3D | null): Measurement | null {
    if (!this.active) return null

    if (this.mode === "radius" || this.mode === "diameter") {
      if (!picked) return null
      const mesh = this.firstMesh(picked)
      if (!mesh) return null
      mesh.geometry.computeBoundingSphere()
      const sphere = mesh.geometry.boundingSphere
      if (!sphere) return null
      const scale = new THREE.Vector3()
      mesh.getWorldScale(scale)
      const radius = sphere.radius * Math.max(scale.x, scale.y, scale.z)
      const value = this.mode === "radius" ? radius : radius * 2
      this.drawPointMarker(point, true)
      const label = `${this.mode === "radius" ? "R" : "\u2300"} ${value.toFixed(2)} ${this.unit}`
      this.drawLabel(point.clone().add(new THREE.Vector3(0, radius * 0.6 + 0.3, 0)), label)
      const m: Measurement = { id: `m-${mid++}`, mode: this.mode, label, value, unit: this.unit }
      this.measurements.push(m)
      this.records.set(m.id, { points: [point.clone()], pickedObject: mesh })
      this.cancelPending()
      return m
    }

    this.pending.push(point.clone())
    this.drawPointMarker(point, false)

    if (this.mode === "distance" && this.pending.length === 2) {
      const [a, b] = this.pending
      const value = a.distanceTo(b)
      this.drawLine([a, b])
      const label = `${value.toFixed(2)} ${this.unit}`
      this.drawLabel(a.clone().lerp(b, 0.5), label)
      const m: Measurement = { id: `m-${mid++}`, mode: "distance", label: `Distance ${label}`, value, unit: this.unit }
      this.measurements.push(m)
      this.records.set(m.id, { points: [a.clone(), b.clone()], pickedObject: null })
      this.commitPending()
      return m
    }

    if (this.mode === "angle" && this.pending.length === 3) {
      const [a, b, c] = this.pending
      const v1 = a.clone().sub(b)
      const v2 = c.clone().sub(b)
      const value = THREE.MathUtils.radToDeg(v1.angleTo(v2))
      this.drawLine([a, b, c])
      const label = `${value.toFixed(1)}\u00b0`
      this.drawLabel(b.clone(), label)
      const m: Measurement = { id: `m-${mid++}`, mode: "angle", label: `Angle ${label}`, value, unit: "deg" }
      this.measurements.push(m)
      this.records.set(m.id, { points: [a.clone(), b.clone(), c.clone()], pickedObject: null })
      this.commitPending()
      return m
    }
    return null
  }

  private commitPending() {
    // keep markers/line permanently; just reset pending point list
    this.pendingMarkers = []
    this.pending = []
  }

  private firstMesh(obj: THREE.Object3D): THREE.Mesh | null {
    let found: THREE.Mesh | null = null
    obj.traverse((c) => {
      const m = c as THREE.Mesh
      if (!found && m.isMesh && !m.userData.__ignore) found = m
    })
    return found
  }

  private drawPointMarker(p: THREE.Vector3, permanent: boolean) {
    const geo = new THREE.SphereGeometry(0.12, 12, 12)
    const mat = new THREE.MeshBasicMaterial({ color: 0xffd23f, depthTest: false })
    const dot = new THREE.Mesh(geo, mat)
    dot.position.copy(p)
    dot.renderOrder = 5
    this.group.add(dot)
    if (!permanent) this.pendingMarkers.push(dot)
  }

  private drawLine(points: THREE.Vector3[]) {
    const geo = new THREE.BufferGeometry().setFromPoints(points)
    const mat = new THREE.LineBasicMaterial({ color: 0xffd23f, depthTest: false })
    const line = new THREE.Line(geo, mat)
    line.renderOrder = 5
    this.group.add(line)
  }

  private drawLabel(position: THREE.Vector3, text: string) {
    const canvas = document.createElement("canvas")
    const ctx = canvas.getContext("2d")!
    const font = 48
    canvas.width = 512
    canvas.height = 128
    ctx.font = `bold ${font}px ui-sans-serif, system-ui, sans-serif`
    const w = ctx.measureText(text).width
    ctx.fillStyle = "rgba(15,17,20,0.85)"
    roundRect(ctx, 256 - w / 2 - 24, 30, w + 48, 68, 16)
    ctx.fill()
    ctx.fillStyle = "#ffd23f"
    ctx.textAlign = "center"
    ctx.textBaseline = "middle"
    ctx.fillText(text, 256, 66)
    const texture = new THREE.CanvasTexture(canvas)
    texture.minFilter = THREE.LinearFilter
    const mat = new THREE.SpriteMaterial({ map: texture, depthTest: false, transparent: true })
    const sprite = new THREE.Sprite(mat)
    sprite.position.copy(position)
    sprite.scale.set(3, 0.75, 1)
    sprite.renderOrder = 6
    this.group.add(sprite)
  }

  getSnapshot(): MeasurementSnapshot {
    const points = new Map<string, THREE.Vector3[]>()
    const pickedObjects = new Map<string, THREE.Object3D>()
    for (const [id, record] of this.records) {
      points.set(id, record.points.map((point) => point.clone()))
      if (record.pickedObject) pickedObjects.set(id, record.pickedObject)
    }
    return { measurements: this.measurements.map((measurement) => ({ ...measurement })), points, pickedObjects }
  }

  restoreSnapshot(snapshot: MeasurementSnapshot) {
    this.clear()
    for (const measurement of snapshot.measurements) {
      const points = snapshot.points.get(measurement.id) ?? []
      const picked = snapshot.pickedObjects.get(measurement.id) ?? null
      this.measurements.push({ ...measurement })
      this.records.set(measurement.id, { points: points.map((point) => point.clone()), pickedObject: picked })
      if (measurement.mode === "radius" || measurement.mode === "diameter") {
        const point = points[0]
        const mesh = picked ? this.firstMesh(picked) : null
        if (!point || !mesh) continue
        mesh.geometry.computeBoundingSphere()
        const radius = mesh.geometry.boundingSphere?.radius ?? 0
        this.drawPointMarker(point, true)
        this.drawLabel(point.clone().add(new THREE.Vector3(0, radius * 0.6 + 0.3, 0)), measurement.label)
      } else if (measurement.mode === "distance") {
        const [a, b] = points
        if (!a || !b) continue
        this.drawPointMarker(a, true)
        this.drawPointMarker(b, true)
        this.drawLine([a, b])
        this.drawLabel(a.clone().lerp(b, 0.5), `${measurement.value.toFixed(2)} ${measurement.unit}`)
      } else {
        const [a, b, c] = points
        if (!a || !b || !c) continue
        this.drawPointMarker(a, true)
        this.drawPointMarker(b, true)
        this.drawPointMarker(c, true)
        this.drawLine([a, b, c])
        this.drawLabel(b.clone(), `${measurement.value.toFixed(1)}°`)
      }
    }
  }

  clear() {
    this.cancelPending()
    const toRemove = [...this.group.children]
    toRemove.forEach((c) => {
      this.group.remove(c)
      const any = c as THREE.Mesh
      any.geometry?.dispose?.()
      const mat = (any as THREE.Mesh).material
      if (Array.isArray(mat)) mat.forEach((m) => m.dispose())
      else (mat as THREE.Material)?.dispose?.()
    })
    this.measurements = []
    this.records.clear()
  }
}

function roundRect(ctx: CanvasRenderingContext2D, x: number, y: number, w: number, h: number, r: number) {
  ctx.beginPath()
  ctx.moveTo(x + r, y)
  ctx.arcTo(x + w, y, x + w, y + h, r)
  ctx.arcTo(x + w, y + h, x, y + h, r)
  ctx.arcTo(x, y + h, x, y, r)
  ctx.arcTo(x, y, x + w, y, r)
  ctx.closePath()
}
