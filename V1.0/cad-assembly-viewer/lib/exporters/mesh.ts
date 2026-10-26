import * as THREE from "three"

export type Tessellation = {
  positions: Float32Array
  indices: Uint32Array
  triangleCount: number
  objectCount: number
}

export function collectMeshes(root: THREE.Object3D): THREE.Mesh[] {
  const meshes: THREE.Mesh[] = []
  root.updateWorldMatrix(true, true)
  root.traverse((child) => {
    const mesh = child as THREE.Mesh
    if (!mesh.isMesh) return
    const geometry = mesh.geometry as THREE.BufferGeometry | undefined
    if (!geometry) return
    const position = geometry.getAttribute("position")
    if (!position || position.count === 0) return
    meshes.push(mesh)
  })
  return meshes
}

/** Flatten every mesh under `root` into one world-space triangle soup. */
export function tessellate(root: THREE.Object3D): Tessellation {
  const meshes = collectMeshes(root)
  const positions: number[] = []
  const indices: number[] = []
  const vertex = new THREE.Vector3()

  for (const mesh of meshes) {
    const geometry = mesh.geometry as THREE.BufferGeometry
    const attribute = geometry.getAttribute("position") as THREE.BufferAttribute
    const base = positions.length / 3

    for (let i = 0; i < attribute.count; i += 1) {
      vertex.fromBufferAttribute(attribute, i).applyMatrix4(mesh.matrixWorld)
      positions.push(vertex.x, vertex.y, vertex.z)
    }

    const index = geometry.getIndex()
    if (index) {
      for (let i = 0; i < index.count; i += 1) indices.push(base + index.getX(i))
    } else {
      for (let i = 0; i < attribute.count; i += 1) indices.push(base + i)
    }
  }

  return {
    positions: new Float32Array(positions),
    indices: new Uint32Array(indices),
    triangleCount: Math.floor(indices.length / 3),
    objectCount: meshes.length,
  }
}
