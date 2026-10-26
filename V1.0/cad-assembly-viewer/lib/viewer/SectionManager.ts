import * as THREE from "three"
import type { SectionAxis } from "./types"

const AXIS_NORMAL: Record<SectionAxis, THREE.Vector3> = {
  x: new THREE.Vector3(1, 0, 0),
  y: new THREE.Vector3(0, 1, 0),
  z: new THREE.Vector3(0, 0, 1),
}

/** Global clipping-plane sectioning with an optional visual cap plane. */
export class SectionManager {
  readonly plane = new THREE.Plane(new THREE.Vector3(1, 0, 0), 0)
  enabled = false
  axis: SectionAxis = "x"
  position = 0.5 // normalized 0..1 across the axis range
  flip = false
  cap = true
  opacity = 0.6

  private renderer: THREE.WebGLRenderer
  private scene: THREE.Scene
  private box = new THREE.Box3()
  private capMesh: THREE.Mesh
  private capMat: THREE.MeshBasicMaterial

  constructor(renderer: THREE.WebGLRenderer, scene: THREE.Scene) {
    this.renderer = renderer
    this.scene = scene
    renderer.localClippingEnabled = true
    this.capMat = new THREE.MeshBasicMaterial({
      color: 0xff3b30,
      transparent: true,
      opacity: this.opacity,
      side: THREE.DoubleSide,
      depthWrite: false,
    })
    this.capMesh = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), this.capMat)
    this.capMesh.visible = false
    this.capMesh.renderOrder = 2
    scene.add(this.capMesh)
  }

  setBounds(box: THREE.Box3) {
    this.box.copy(box)
    this.apply()
  }

  set(opts: Partial<Pick<SectionManager, "enabled" | "axis" | "position" | "flip" | "cap" | "opacity">>) {
    Object.assign(this, opts)
    this.apply()
  }

  apply() {
    const normal = AXIS_NORMAL[this.axis].clone()
    if (this.flip) normal.negate()
    const min = this.box.min
    const max = this.box.max
    const along = (v: THREE.Vector3) => (this.axis === "x" ? v.x : this.axis === "y" ? v.y : v.z)
    const lo = along(min)
    const hi = along(max)
    const coord = THREE.MathUtils.lerp(lo, hi, this.position)
    const point = new THREE.Vector3()
    point[this.axis] = coord
    this.plane.setFromNormalAndCoplanarPoint(normal, point)

    this.renderer.clippingPlanes = this.enabled ? [this.plane] : []

    // Position the cap plane at the cut
    const size = this.box.getSize(new THREE.Vector3())
    const center = this.box.getCenter(new THREE.Vector3())
    this.capMesh.visible = this.enabled && this.cap
    this.capMat.opacity = this.opacity
    this.capMesh.position.copy(center)
    this.capMesh.position[this.axis] = coord
    // scale + orient the quad to span the cross-section
    const q = new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 0, 1), AXIS_NORMAL[this.axis])
    this.capMesh.quaternion.copy(q)
    if (this.axis === "x") this.capMesh.scale.set(size.z * 1.05, size.y * 1.05, 1)
    else if (this.axis === "y") this.capMesh.scale.set(size.x * 1.05, size.z * 1.05, 1)
    else this.capMesh.scale.set(size.x * 1.05, size.y * 1.05, 1)
  }

  dispose() {
    this.renderer.clippingPlanes = []
    this.capMesh.geometry.dispose()
    this.capMat.dispose()
    this.scene.remove(this.capMesh)
  }
}
