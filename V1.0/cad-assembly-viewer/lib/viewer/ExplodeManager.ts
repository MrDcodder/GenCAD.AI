import * as THREE from "three"

interface ExplodePart {
  object: THREE.Object3D
  origin: THREE.Vector3
  dir: THREE.Vector3
}

/** Moves each part along its explosion vector: position = origin + dir * amount. */
export class ExplodeManager {
  private parts: ExplodePart[] = []
  private current = 0
  private target = 0
  private readonly scale = 3.5

  setRoot(root: THREE.Object3D) {
    this.clear()
    root.traverse((o) => {
      if (o.userData?.isPart && o.userData.explodeDir && o.userData.originalPosition) {
        this.parts.push({
          object: o,
          origin: (o.userData.originalPosition as THREE.Vector3).clone(),
          dir: (o.userData.explodeDir as THREE.Vector3).clone(),
        })
      }
    })
  }

  clear() {
    this.parts = []
    this.current = 0
    this.target = 0
  }

  setAmount(amount: number) {
    this.target = THREE.MathUtils.clamp(amount, 0, 1)
  }

  getAmount(): number {
    return this.target
  }

  update(dt: number) {
    if (Math.abs(this.current - this.target) < 0.001) {
      if (this.current !== this.target) {
        this.current = this.target
        this.applyAt(this.current)
      }
      return
    }
    // exponential smoothing toward target
    this.current += (this.target - this.current) * Math.min(1, dt * 8)
    this.applyAt(this.current)
  }

  private applyAt(amount: number) {
    for (const p of this.parts) {
      p.object.position.set(
        p.origin.x + p.dir.x * amount * this.scale,
        p.origin.y + p.dir.y * amount * this.scale,
        p.origin.z + p.dir.z * amount * this.scale,
      )
    }
  }
}
