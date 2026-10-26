import * as THREE from "three"
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js"
import type { ProjectionMode, StandardView } from "./types"

const VIEW_DIRS: Record<StandardView, THREE.Vector3> = {
  front: new THREE.Vector3(0, 0, 1),
  back: new THREE.Vector3(0, 0, -1),
  left: new THREE.Vector3(-1, 0, 0),
  right: new THREE.Vector3(1, 0, 0),
  top: new THREE.Vector3(0, 1, 0),
  bottom: new THREE.Vector3(0, -1, 0),
  isometric: new THREE.Vector3(1, 0.8, 1).normalize(),
}

export class CameraManager {
  readonly perspective: THREE.PerspectiveCamera
  readonly orthographic: THREE.OrthographicCamera
  active: THREE.Camera
  controls: OrbitControls
  projection: ProjectionMode = "perspective"

  private domElement: HTMLElement
  private radius = 20
  private center = new THREE.Vector3()

  // smooth transition state
  private animating = false
  private animT = 0
  private animDur = 0.6
  private fromPos = new THREE.Vector3()
  private toPos = new THREE.Vector3()
  private fromTarget = new THREE.Vector3()
  private toTarget = new THREE.Vector3()

  constructor(domElement: HTMLElement, width: number, height: number) {
    this.domElement = domElement
    const aspect = width / height
    this.perspective = new THREE.PerspectiveCamera(45, aspect, 0.1, 2000)
    this.perspective.position.set(14, 12, 16)

    const frustum = 12
    this.orthographic = new THREE.OrthographicCamera(
      (-frustum * aspect) / 2,
      (frustum * aspect) / 2,
      frustum / 2,
      -frustum / 2,
      0.1,
      2000,
    )
    this.orthographic.position.copy(this.perspective.position)

    this.active = this.perspective
    this.controls = new OrbitControls(this.active, domElement)
    this.controls.enableDamping = true
    this.controls.dampingFactor = 0.12
    this.controls.mouseButtons = {
      LEFT: THREE.MOUSE.ROTATE,
      MIDDLE: THREE.MOUSE.PAN,
      RIGHT: THREE.MOUSE.PAN, // right handled separately for context menu suppression
    }
    this.controls.enablePan = true
  }

  setSize(width: number, height: number) {
    const aspect = width / height
    this.perspective.aspect = aspect
    this.perspective.updateProjectionMatrix()
    const frustum = this.radius * 1.4
    this.orthographic.left = (-frustum * aspect) / 2
    this.orthographic.right = (frustum * aspect) / 2
    this.orthographic.top = frustum / 2
    this.orthographic.bottom = -frustum / 2
    this.orthographic.updateProjectionMatrix()
  }

  setProjection(mode: ProjectionMode) {
    if (mode === this.projection) return
    this.projection = mode
    const pos = this.active.position.clone()
    const target = this.controls.target.clone()
    this.active = mode === "perspective" ? this.perspective : this.orthographic
    this.active.position.copy(pos)
    this.controls.object = this.active
    this.controls.target.copy(target)
    this.setSize(this.domElement.clientWidth, this.domElement.clientHeight)
    this.controls.update()
  }

  fitToBox(box: THREE.Box3, offset = 1.4) {
    box.getCenter(this.center)
    const size = box.getSize(new THREE.Vector3())
    this.radius = Math.max(size.x, size.y, size.z) * 0.5 || 10
    this.controls.target.copy(this.center)
    const dir = new THREE.Vector3(1, 0.8, 1).normalize()
    const dist = (this.radius * offset) / Math.tan((this.perspective.fov * Math.PI) / 360)
    this.active.position.copy(this.center).addScaledVector(dir, dist)
    this.setSize(this.domElement.clientWidth, this.domElement.clientHeight)
    this.controls.update()
  }

  setView(view: StandardView) {
    const dir = VIEW_DIRS[view]
    const dist = (this.radius * 3.2) / Math.tan((this.perspective.fov * Math.PI) / 360)
    const to = this.center.clone().addScaledVector(dir, Math.max(dist, this.radius * 2.2))
    this.animateTo(to, this.center.clone())
  }

  /** Focus on a bounding box (double-click / zoom to selected). */
  focusBox(box: THREE.Box3) {
    const center = box.getCenter(new THREE.Vector3())
    const size = box.getSize(new THREE.Vector3())
    const r = Math.max(size.x, size.y, size.z, 1) * 0.5
    const dir = this.active.position.clone().sub(this.controls.target).normalize()
    const dist = (r * 3.2) / Math.tan((this.perspective.fov * Math.PI) / 360)
    const to = center.clone().addScaledVector(dir, Math.max(dist, r * 2.2))
    this.animateTo(to, center)
  }

  private animateTo(pos: THREE.Vector3, target: THREE.Vector3) {
    this.fromPos.copy(this.active.position)
    this.toPos.copy(pos)
    this.fromTarget.copy(this.controls.target)
    this.toTarget.copy(target)
    this.animT = 0
    this.animating = true
  }

  update(dt: number) {
    if (this.animating) {
      this.animT += dt / this.animDur
      const t = Math.min(this.animT, 1)
      const e = t < 0.5 ? 2 * t * t : 1 - Math.pow(-2 * t + 2, 2) / 2 // easeInOutQuad
      this.active.position.lerpVectors(this.fromPos, this.toPos, e)
      this.controls.target.lerpVectors(this.fromTarget, this.toTarget, e)
      if (t >= 1) this.animating = false
    }
    this.controls.update()
  }

  dispose() {
    this.controls.dispose()
  }
}
