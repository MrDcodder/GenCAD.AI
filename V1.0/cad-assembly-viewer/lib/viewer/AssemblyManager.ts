import * as THREE from "three"
import type { AssemblyNode, PartProperties } from "./types"

export interface RemovedAssemblyItem {
  node: AssemblyNode
  parent: AssemblyNode | null
  treeIndex: number
  object: THREE.Object3D | null
  objectParent: THREE.Object3D | null
  objectIndex: number
}

export class AssemblyManager {
  private root: THREE.Object3D | null = null
  private tree: AssemblyNode | null = null
  private partUuids: string[] = []
  hidden = new Set<string>()
  isolated = new Set<string>()

  setRoot(root: THREE.Object3D, tree: AssemblyNode) {
    this.root = root
    this.tree = tree
    this.partUuids = []
    this.hidden.clear()
    this.isolated.clear()
    const collect = (n: AssemblyNode) => {
      if (n.isPart) this.partUuids.push(n.objectId)
      n.children.forEach(collect)
    }
    collect(tree)
  }

  reset() {
    this.root = null
    this.tree = null
    this.hidden.clear()
    this.isolated.clear()
    this.partUuids = []
  }

  find(uuid: string): THREE.Object3D | null {
    return this.root?.getObjectByProperty("uuid", uuid) ?? null
  }

  /** Collect every part uuid contained within a node (for group operations). */
  partsUnder(nodeUuid: string): string[] {
    const node = this.findNode(nodeUuid)
    if (!node) return []
    const out: string[] = []
    const walk = (n: AssemblyNode) => {
      if (n.isPart) out.push(n.objectId)
      n.children.forEach(walk)
    }
    walk(node)
    return out
  }

  private findNode(uuid: string, node = this.tree): AssemblyNode | null {
    if (!node) return null
    if (node.objectId === uuid) return node
    for (const c of node.children) {
      const r = this.findNode(uuid, c)
      if (r) return r
    }
    return null
  }

  private containsNode(node: AssemblyNode, target: AssemblyNode): boolean {
    if (node === target) return true
    return node.children.some((child) => this.containsNode(child, target))
  }

  private collectParts(node: AssemblyNode, output: string[]) {
    if (node.isPart) output.push(node.objectId)
    node.children.forEach((child) => this.collectParts(child, output))
  }

  private collectNode(node: AssemblyNode, output: Set<string>) {
    output.add(node.objectId)
    node.children.forEach((child) => this.collectNode(child, output))
  }

  private findParent(uuid: string, node = this.tree): AssemblyNode | null {
    if (!node) return null
    if (node.children.some((child) => child.objectId === uuid)) return node
    for (const child of node.children) {
      const parent = this.findParent(uuid, child)
      if (parent) return parent
    }
    return null
  }

  removeWithRestore(uuids: string[]): RemovedAssemblyItem[] {
    const nodeMap = new Map<string, AssemblyNode>()
    for (const uuid of uuids) {
      const node = this.findNode(uuid)
      if (node) nodeMap.set(uuid, node)
    }
    const candidates = [...nodeMap.values()]
    const targets = candidates.filter(
      (node) => !candidates.some((candidate) => candidate !== node && this.containsNode(candidate, node)),
    )
    const items: RemovedAssemblyItem[] = []
    const removed = new Set<string>()

    for (const node of targets) {
      const parent = this.findParent(node.objectId)
      const object = this.find(node.objectId)
      items.push({
        node,
        parent,
        treeIndex: parent?.children.indexOf(node) ?? -1,
        object,
        objectParent: object?.parent ?? null,
        objectIndex: object?.parent?.children.indexOf(object) ?? -1,
      })
      this.collectNode(node, removed)
      if (parent) parent.children.splice(parent.children.indexOf(node), 1)
      object?.parent?.remove(object)
    }

    for (const uuid of removed) {
      this.hidden.delete(uuid)
      this.isolated.delete(uuid)
    }
    this.partUuids = this.partUuids.filter((uuid) => !removed.has(uuid))
    this.apply()
    return items
  }

  remove(uuids: string[]) {
    const removed = new Set<string>()
    for (const item of this.removeWithRestore(uuids)) this.collectNode(item.node, removed)
    return [...removed]
  }

  restore(items: RemovedAssemblyItem[], hidden: Iterable<string>, isolated: Iterable<string>) {
    const ordered = [...items].sort((a, b) => a.treeIndex - b.treeIndex)
    for (const item of ordered) {
      if (item.parent && !item.parent.children.includes(item.node)) {
        item.parent.children.splice(Math.min(Math.max(item.treeIndex, 0), item.parent.children.length), 0, item.node)
      }
    }
    const objects = [...items].sort((a, b) => a.objectIndex - b.objectIndex)
    for (const item of objects) {
      if (item.object && item.objectParent && !item.objectParent.children.includes(item.object)) {
        item.objectParent.children.splice(
          Math.min(Math.max(item.objectIndex, 0), item.objectParent.children.length),
          0,
          item.object,
        )
      }
    }
    this.partUuids = []
    if (this.tree) this.collectParts(this.tree, this.partUuids)
    this.restoreState(hidden, isolated)
  }

  restoreState(hidden: Iterable<string>, isolated: Iterable<string>) {
    this.hidden = new Set(hidden)
    this.isolated = new Set(isolated)
    this.apply()
  }

  hide(uuids: string[]) {
    uuids.forEach((u) => this.hidden.add(u))
    this.apply()
  }

  show(uuids: string[]) {
    uuids.forEach((u) => this.hidden.delete(u))
    this.apply()
  }

  toggleVisibility(uuid: string) {
    // expand groups to their parts
    const parts = this.partsUnder(uuid)
    const targets = parts.length ? parts : [uuid]
    const anyHidden = targets.some((t) => this.hidden.has(t))
    if (anyHidden) this.show(targets)
    else this.hide(targets)
  }

  isolate(uuids: string[]) {
    // expand groups
    const expanded = new Set<string>()
    uuids.forEach((u) => {
      const parts = this.partsUnder(u)
      ;(parts.length ? parts : [u]).forEach((p) => expanded.add(p))
    })
    this.isolated = expanded
    this.apply()
  }

  showAll() {
    this.hidden.clear()
    this.isolated.clear()
    this.apply()
  }

  isVisible(uuid: string): boolean {
    if (this.hidden.has(uuid)) return false
    if (this.isolated.size > 0 && !this.isolated.has(uuid)) return false
    return true
  }

  private apply() {
    for (const uuid of this.partUuids) {
      const obj = this.find(uuid)
      if (obj) obj.visible = this.isVisible(uuid)
    }
  }

  getBoundingBox(uuids: string[]): THREE.Box3 | null {
    const box = new THREE.Box3()
    let has = false
    for (const uuid of uuids) {
      const obj = this.find(uuid)
      if (obj && obj.visible) {
        box.expandByObject(obj)
        has = true
      }
    }
    return has ? box : null
  }

  computeProperties(uuid: string): PartProperties | null {
    const obj = this.find(uuid)
    const node = this.findNode(uuid)
    if (!obj || !node) return null
    const box = new THREE.Box3().setFromObject(obj)
    const size = box.getSize(new THREE.Vector3())
    let vertexCount = 0
    let triangleCount = 0
    obj.traverse((c) => {
      const mesh = c as THREE.Mesh
      if (mesh.isMesh && mesh.geometry) {
        const geo = mesh.geometry
        const pos = geo.getAttribute("position")
        if (pos) vertexCount += pos.count
        if (geo.index) triangleCount += geo.index.count / 3
        else if (pos) triangleCount += pos.count / 3
      }
    })
    const parent = obj.parent
    const e = obj.rotation
    return {
      name: node.name,
      nodeType: this.tree?.objectId === node.objectId ? "model" : node.isPart ? "part" : "assembly",
      childCount: node.children.length,
      partNumber: obj.userData.partNumber ?? "—",
      material: obj.userData.material ?? "—",
      dimensions: { x: size.x, y: size.y, z: size.z },
      position: { x: obj.position.x, y: obj.position.y, z: obj.position.z },
      rotation: { x: THREE.MathUtils.radToDeg(e.x), y: THREE.MathUtils.radToDeg(e.y), z: THREE.MathUtils.radToDeg(e.z) },
      scale: { x: obj.scale.x, y: obj.scale.y, z: obj.scale.z },
      vertexCount,
      triangleCount: Math.round(triangleCount),
      visible: this.isVisible(uuid),
      parentAssembly: parent && parent.name && parent !== this.root ? parent.name : this.root?.name ?? "Root",
    }
  }
}
