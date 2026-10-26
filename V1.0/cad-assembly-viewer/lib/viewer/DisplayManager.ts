import * as THREE from "three"
import type { DisplayMode } from "./types"

/**
 * Controls render style per mesh. Original materials are captured once on setup
 * and restored for "shaded", so no display change is destructive.
 */
export class DisplayManager {
  private root: THREE.Object3D | null = null
  private meshes: THREE.Mesh[] = []
  mode: DisplayMode = "shaded"

  clear() {
    this.root = null
    this.meshes = []
  }

  setRoot(root: THREE.Object3D) {
    this.root = root
    this.meshes = []
    root.traverse((c) => {
      const mesh = c as THREE.Mesh
      if (mesh.isMesh) {
        if (!mesh.userData.__origMat) mesh.userData.__origMat = mesh.material
        this.meshes.push(mesh)
      }
    })
  }

  setMode(mode: DisplayMode) {
    this.mode = mode
    for (const mesh of this.meshes) this.applyToMesh(mesh, mode)
  }

  private removeEdges(mesh: THREE.Mesh) {
    const edges = mesh.userData.__edges as THREE.LineSegments | undefined
    if (edges) {
      mesh.remove(edges)
      edges.geometry.dispose()
      ;(edges.material as THREE.Material).dispose()
      mesh.userData.__edges = undefined
    }
  }

  private addEdges(mesh: THREE.Mesh, color: number) {
    this.removeEdges(mesh)
    const geo = new THREE.EdgesGeometry(mesh.geometry, 30)
    const line = new THREE.LineSegments(geo, new THREE.LineBasicMaterial({ color }))
    line.userData.__ignore = true // ignore in raycasts/tree
    mesh.add(line)
    mesh.userData.__edges = line
  }

  private applyToMesh(mesh: THREE.Mesh, mode: DisplayMode) {
    const orig = mesh.userData.__origMat as THREE.Material | THREE.Material[]
    // dispose any transient material we created previously (not the original)
    const disposeTransient = () => {
      const cur = mesh.material
      if (cur !== orig) {
        if (Array.isArray(cur)) cur.forEach((m) => m.dispose())
        else (cur as THREE.Material).dispose()
      }
    }
    const baseColor = () => {
      const m = (Array.isArray(orig) ? orig[0] : orig) as THREE.MeshStandardMaterial
      return (m.color?.getHex?.() ?? 0x999999) as number
    }

    switch (mode) {
      case "shaded":
        disposeTransient()
        mesh.material = orig
        this.removeEdges(mesh)
        break
      case "shaded-edges":
        disposeTransient()
        mesh.material = orig
        this.addEdges(mesh, 0x0a0a0a)
        break
      case "wireframe": {
        disposeTransient()
        mesh.material = new THREE.MeshBasicMaterial({ color: baseColor(), wireframe: true })
        this.removeEdges(mesh)
        break
      }
      case "xray": {
        disposeTransient()
        mesh.material = new THREE.MeshStandardMaterial({
          color: baseColor(),
          transparent: true,
          opacity: 0.25,
          depthWrite: false,
          metalness: 0.3,
          roughness: 0.6,
        })
        this.removeEdges(mesh)
        break
      }
      case "hidden-line": {
        disposeTransient()
        mesh.material = new THREE.MeshBasicMaterial({ color: 0x141619, polygonOffset: true, polygonOffsetFactor: 1, polygonOffsetUnits: 1 })
        this.addEdges(mesh, 0xb9c0c9)
        break
      }
    }
  }
}
