import * as THREE from "three"
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js"
import { STLLoader } from "three/examples/jsm/loaders/STLLoader.js"
import { OBJLoader } from "three/examples/jsm/loaders/OBJLoader.js"
import { convertWithService } from "@/lib/cad-service"

export type SupportedFormat = "glb" | "gltf" | "stl" | "obj"
export type NativeCadFormat = "sldasm" | "sldprt" | "step" | "stp" | "iges" | "igs"

/**
 * The original CAD bytes a model was loaded from. Keeping them means exports can be
 * produced from the true B-rep source instead of the display mesh, which is the
 * difference between 18 analytic faces and 1024 planar triangles for one part.
 */
export type CanonicalSource = {
  name: string
  format: string
  bytes: ArrayBuffer
}

export interface LoadResult {
  root: THREE.Group
  source?: CanonicalSource
}

const defaultMaterial = () =>
  new THREE.MeshStandardMaterial({ color: 0x9aa3ad, metalness: 0.6, roughness: 0.45 })

export function extensionOf(name: string): string {
  return name.split(".").pop()?.toLowerCase() ?? ""
}

export function isNativeCad(ext: string): ext is NativeCadFormat {
  return ["sldasm", "sldprt", "step", "stp", "iges", "igs"].includes(ext)
}

/**
 * Abstraction for a real CAD tessellation backend. Native CAD formats
 * (SLDASM / SLDPRT / STEP / IGES) are converted server-side to a mesh, then loaded
 * with the standard Three.js pipeline:
 *
 *   SLDASM/SLDPRT/STEP/IGES  ->  backend tessellation  ->  GLB/GLTF/STL  ->  Three.js
 *
 * `FreeCadBackend` implements this against the local FreeCAD / OpenCASCADE
 * service. Until one is wired up, native CAD uploads report a clear, actionable
 * error instead of failing silently.
 */
export interface CadConversionBackend {
  /** Convert a native CAD file into a blob URL that Three.js can load. */
  convert(file: File): Promise<{ url: string; format?: SupportedFormat; cleanup?: () => void }>
}

export class UnconfiguredCadBackend implements CadConversionBackend {
  async convert(file: File): Promise<{ url: string }> {
    throw new Error(
      `Native CAD conversion backend not configured. "${file.name}" must be tessellated ` +
        `server-side. Set NEXT_PUBLIC_CAD_SERVICE_URL and pass a FreeCadBackend to loadModel().`,
    )
  }
}

async function loadFromUrl(url: string, ext: string): Promise<THREE.Group> {
  switch (ext) {
    case "glb":
    case "gltf": {
      const loader = new GLTFLoader()
      const gltf = await loader.loadAsync(url)
      return gltf.scene
    }
    case "stl": {
      const loader = new STLLoader()
      const geo = await loader.loadAsync(url)
      geo.computeVertexNormals()
      const mesh = new THREE.Mesh(geo, defaultMaterial())
      mesh.name = "STL Model"
      const g = new THREE.Group()
      g.add(mesh)
      return g
    }
    case "obj": {
      const loader = new OBJLoader()
      const obj = await loader.loadAsync(url)
      obj.traverse((c) => {
        const mesh = c as THREE.Mesh
        if (mesh.isMesh && !mesh.material) mesh.material = defaultMaterial()
      })
      return obj
    }
    default:
      throw new Error(`Unsupported format: .${ext}`)
  }
}

/** Load any supported model. Native CAD is routed through the conversion backend. */
export async function loadModel(
  file: File,
  backend: CadConversionBackend = new UnconfiguredCadBackend(),
): Promise<LoadResult> {
  const ext = extensionOf(file.name)

  if (isNativeCad(ext)) {
    const source: CanonicalSource = { name: file.name, format: ext, bytes: await file.arrayBuffer() }
    const { url, format, cleanup } = await backend.convert(file)
    try {
      const root = await loadFromUrl(url, format ?? "glb")
      return { root: asGroup(root), source }
    } finally {
      cleanup?.()
    }
  }

  const url = URL.createObjectURL(file)
  try {
    const root = await loadFromUrl(url, ext)
    return { root: asGroup(root) }
  } finally {
    URL.revokeObjectURL(url)
  }
}

function asGroup(o: THREE.Object3D): THREE.Group {
  if ((o as THREE.Group).isGroup) return o as THREE.Group
  const g = new THREE.Group()
  g.add(o)
  return g
}

/**
 * Tessellates native CAD through the local FreeCAD / OpenCASCADE service. FreeCAD
 * returns a mesh, which Three.js loads directly, so no intermediate GLB is needed.
 */
export class FreeCadBackend implements CadConversionBackend {
  constructor(private readonly endpoint: string) {}

  async convert(file: File): Promise<{ url: string; format: SupportedFormat; cleanup: () => void }> {
    const ext = extensionOf(file.name)
    if (ext === "sldasm" || ext === "sldprt") {
      throw new Error(
        `FreeCAD cannot read SolidWorks ${ext.toUpperCase()} files. Save the assembly as ` +
          `STEP (.stp) first, then load that.`,
      )
    }

    const { blob } = await convertWithService(this.endpoint, {
      target: "stl",
      input: ext,
      name: file.name.replace(/\.[^.]+$/, ""),
      source: file.name,
      bytes: file,
    })

    const url = URL.createObjectURL(blob)
    return { url, format: "stl", cleanup: () => URL.revokeObjectURL(url) }
  }
}

/** Build an assembly tree from an arbitrary loaded object graph. */export function buildTreeFromObject(root: THREE.Object3D) {
  let counter = 0
  const uid = () => `node-${counter++}`
  const make = (obj: THREE.Object3D): any => {
    const meshChildren = obj.children.filter((c) => !c.userData.__ignore)
    const isPart = (obj as THREE.Mesh).isMesh || meshChildren.length === 0
    if (isPart) {
      obj.userData.isPart = true
      obj.userData.originalPosition = obj.position.clone()
      obj.userData.explodeDir = obj.position.clone().normalize().multiplyScalar(1)
    }
    return {
      id: uid(),
      name: obj.name || (isPart ? "Part" : "Assembly"),
      objectId: obj.uuid,
      isPart,
      children: isPart ? [] : meshChildren.map(make),
    }
  }
  return make(root)
}
