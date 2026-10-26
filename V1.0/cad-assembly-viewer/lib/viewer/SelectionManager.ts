import * as THREE from "three"

const SELECT_COLOR = new THREE.Color(0xff3b30)
const HOVER_COLOR = new THREE.Color(0xffa06b)

interface Stored {
  mesh: THREE.Mesh
  original: THREE.Material | THREE.Material[]
}

/**
 * Applies selection / hover highlight by swapping in cloned materials with an
 * emissive tint, so shared base materials are never mutated. Highlights sit on
 * top of whatever the DisplayManager currently assigns.
 */
export class SelectionManager {
  private selected = new Set<string>()
  private hovered: string | null = null
  private selectStore = new Map<string, Stored>()
  private hoverStore = new Map<string, Stored>()
  private root: THREE.Object3D | null = null

  setRoot(root: THREE.Object3D) {
    this.root = root
    this.reset()
  }

  getSelected(): string[] {
    return [...this.selected]
  }

  isSelected(id: string): boolean {
    return this.selected.has(id)
  }

  /** Walk up from a hit object to the nearest registered part. */
  resolvePart(object: THREE.Object3D | null): THREE.Object3D | null {
    let o: THREE.Object3D | null = object
    while (o) {
      if (o.userData?.isPart) return o
      o = o.parent
    }
    return null
  }

  findByUuid(uuid: string): THREE.Object3D | null {
    if (!this.root) return null
    return this.root.getObjectByProperty("uuid", uuid) ?? null
  }

  setSelection(ids: string[]) {
    this.clearHighlightStore(this.selectStore)
    this.selected = new Set(ids)
    for (const id of ids) {
      const obj = this.findByUuid(id)
      if (obj) this.applyEmissive(obj, SELECT_COLOR, 0.55, this.selectStore)
    }
    // hover on a selected part is redundant
    if (this.hovered && this.selected.has(this.hovered)) this.setHover(null)
  }

  toggle(id: string) {
    const next = new Set(this.selected)
    if (next.has(id)) next.delete(id)
    else next.add(id)
    this.setSelection([...next])
  }

  clear() {
    this.setSelection([])
  }

  reset() {
    this.clearHighlightStore(this.hoverStore)
    this.clearHighlightStore(this.selectStore)
    this.selected.clear()
    this.hovered = null
  }

  remove(ids: string[]) {
    const removed = new Set(ids)
    this.selected = new Set([...this.selected].filter((id) => !removed.has(id)))
    if (this.hovered && removed.has(this.hovered)) this.hovered = null
    this.refresh()
  }

  setHover(id: string | null) {
    if (id === this.hovered) return
    this.clearHighlightStore(this.hoverStore)
    this.hovered = id && !this.selected.has(id) ? id : null
    if (this.hovered) {
      const obj = this.findByUuid(this.hovered)
      if (obj) this.applyEmissive(obj, HOVER_COLOR, 0.35, this.hoverStore)
    }
  }

  /** Re-apply highlights after DisplayManager changes base materials. */
  refresh() {
    const sel = [...this.selected]
    const hov = this.hovered
    this.clearHighlightStore(this.hoverStore)
    this.clearHighlightStore(this.selectStore)
    this.selected = new Set(sel)
    for (const id of sel) {
      const obj = this.findByUuid(id)
      if (obj) this.applyEmissive(obj, SELECT_COLOR, 0.55, this.selectStore)
    }
    this.hovered = hov && !this.selected.has(hov) ? hov : null
    if (this.hovered) {
      const obj = this.findByUuid(this.hovered)
      if (obj) this.applyEmissive(obj, HOVER_COLOR, 0.35, this.hoverStore)
    }
  }

  private applyEmissive(
    partRoot: THREE.Object3D,
    color: THREE.Color,
    intensity: number,
    store: Map<string, Stored>,
  ) {
    partRoot.traverse((c) => {
      const mesh = c as THREE.Mesh
      if (!mesh.isMesh) return
      if (store.has(mesh.uuid)) return
      store.set(mesh.uuid, { mesh, original: mesh.material })
      const apply = (m: THREE.Material) => {
        const clone = m.clone() as THREE.MeshStandardMaterial
        if ("emissive" in clone) {
          clone.emissive = color.clone()
          clone.emissiveIntensity = intensity
        }
        return clone
      }
      mesh.material = Array.isArray(mesh.material) ? mesh.material.map(apply) : apply(mesh.material)
    })
  }

  private clearHighlightStore(store: Map<string, Stored>) {
    for (const { mesh, original } of store.values()) {
      // dispose the temporary clones
      const cur = mesh.material
      if (Array.isArray(cur)) cur.forEach((m) => m.dispose())
      else cur.dispose()
      mesh.material = original
    }
    store.clear()
  }
}
