import * as THREE from "three"
import { STLExporter } from "three/examples/jsm/exporters/STLExporter.js"
import { OBJExporter } from "three/examples/jsm/exporters/OBJExporter.js"
import { SERVICE_NOT_CONFIGURED, convertWithService } from "@/lib/cad-service"
import type { CanonicalSource } from "@/lib/loaders"
import { exportThreeMf } from "./three-mf"
import { exportDxf } from "./dxf"
import { tessellate, type Tessellation } from "./mesh"

export type ExportFormat = "stp" | "dwg" | "dxf" | "stl" | "3mf" | "x_t" | "obj"

/** `tessellated` is produced in the browser, `kernel` by the FreeCAD service, `external` by neither. */
export type ExportCapability = "tessellated" | "kernel" | "external"

export type ExportFormatInfo = {
  id: ExportFormat
  label: string
  extension: string
  capability: ExportCapability
  description: string
  unavailableReason?: string
}

/** The project's canonical interchange format. Everything else is a conversion away from it. */
export const CANONICAL_FORMAT: ExportFormat = "stp"

export const EXPORT_FORMATS: ExportFormatInfo[] = [
  {
    id: "stp",
    label: "STEP",
    extension: "stp",
    capability: "kernel",
    description: "ISO 10303-21 solid. The canonical format - converted from the base model.",
  },
  {
    id: "x_t",
    label: "Parasolid",
    extension: "x_t",
    capability: "external",
    description: "Parasolid X_T solid. Not writable by FreeCAD 1.1.",
    unavailableReason:
      "FreeCAD 1.1 has no Parasolid writer, so X_T needs a licensed Parasolid translator " +
      "before it can be offered.",
  },
  {
    id: "dwg",
    label: "AutoCAD DWG",
    extension: "dwg",
    capability: "external",
    description: "AutoCAD binary drawing. Not writable by FreeCAD 1.1.",
    unavailableReason:
      "FreeCAD 1.1 cannot write DWG. Converting the DXF output with ODA File Converter " +
      "would be needed.",
  },
  {
    id: "dxf",
    label: "AutoCAD DXF",
    extension: "dxf",
    capability: "tessellated",
    description: "2D top-view linework projected onto the XY plane.",
  },
  {
    id: "stl",
    label: "STL",
    extension: "stl",
    capability: "tessellated",
    description: "Binary STL triangle mesh.",
  },
  {
    id: "3mf",
    label: "3MF",
    extension: "3mf",
    capability: "tessellated",
    description: "3MF print-ready package with a unit-aware model.",
  },
  {
    id: "obj",
    label: "Wavefront OBJ",
    extension: "obj",
    capability: "tessellated",
    description: "OBJ with per-part names and vertex normals.",
  },
]

export const EXPORT_FORMAT_BY_ID = new Map(EXPORT_FORMATS.map((format) => [format.id, format]))

export class ExportUnavailableError extends Error {
  readonly format: ExportFormat
  constructor(format: ExportFormat, message: string) {
    super(message)
    this.name = "ExportUnavailableError"
    this.format = format
  }
}

export type ExportRequest = {
  format: ExportFormat
  modelName: string
  root: THREE.Object3D
  /** Original CAD bytes, when the model was loaded from a native CAD file. */
  source?: CanonicalSource
}

/**
 * Mirror of the import-side `CadConversionBackend`. Formats that need a real geometry
 * kernel (STEP) cannot be produced from a display mesh in the browser, so they are
 * delegated to the FreeCAD / OpenCASCADE service. Formats that are pure mesh or
 * linework (STL, OBJ, 3MF, DXF) are produced locally by `TessellatedExportBackend`.
 */
export interface CadExportBackend {
  convert(request: ExportRequest): Promise<Blob>
}

export class TessellatedExportBackend implements CadExportBackend {
  private cache = new Map<ExportFormat, { key: string; blob: Blob }>()

  async convert({ format, modelName, root }: ExportRequest): Promise<Blob> {
    const mesh = tessellate(root)
    if (mesh.triangleCount === 0) {
      throw new ExportUnavailableError(
        format,
        "This model has no triangles to export. Open a model before exporting.",
      )
    }

    const key = cacheKey(mesh)
    const cached = this.cache.get(format)
    if (cached && cached.key === key) return cached.blob

    const blob = this.build(format, mesh, root, modelName)
    this.cache.set(format, { key, blob })
    return blob
  }

  private build(
    format: ExportFormat,
    mesh: Tessellation,
    root: THREE.Object3D,
    modelName: string,
  ): Blob {
    switch (format) {
      case "stl": {
        const data = new STLExporter().parse(root, { binary: true })
        return new Blob([data as unknown as ArrayBuffer], { type: "model/stl" })
      }
      case "obj": {
        const text = new OBJExporter().parse(root)
        return new Blob([text], { type: "text/plain" })
      }
      case "3mf":
        return exportThreeMf(mesh, modelName)
      case "dxf":
        return exportDxf(mesh)
      default:
        throw new ExportUnavailableError(format, `${format} is not a tessellated format.`)
    }
  }
}

export class RemoteExportBackend implements CadExportBackend {
  constructor(private readonly endpoint: string) {}

  async convert({ format, modelName, root, source }: ExportRequest): Promise<Blob> {
    const info = EXPORT_FORMAT_BY_ID.get(format)
    if (info?.capability === "external") {
      throw new ExportUnavailableError(
        format,
        info.unavailableReason ?? `${info.label} is not available.`,
      )
    }

    // Prefer the original CAD bytes: the service can then carry analytic surfaces
    // across, instead of faceting a display mesh.
    if (source) {
      const { blob } = await convertWithService(this.endpoint, {
        target: format,
        input: source.format,
        name: modelName,
        source: source.name,
        bytes: source.bytes,
      })
      return blob
    }

    const geometry = new STLExporter().parse(root, { binary: true }) as unknown as ArrayBuffer
    const { blob } = await convertWithService(this.endpoint, {
      target: format,
      input: "stl",
      name: modelName,
      bytes: geometry,
    })
    return blob
  }
}

function cacheKey(mesh: Tessellation): string {
  let hash = 2166136261
  const step = Math.max(1, Math.floor(mesh.positions.length / 3 / 64))
  for (let i = 0; i < mesh.positions.length; i += step * 3) {
    hash ^= Math.round(mesh.positions[i] * 1000)
    hash = Math.imul(hash, 16777619)
  }
  return `${mesh.triangleCount}:${mesh.objectCount}:${hash >>> 0}`
}

/** Route mesh/linework formats locally and B-rep formats to the FreeCAD service. */
export function createExportBackend(convertEndpoint: string | null): CadExportBackend {
  const local = new TessellatedExportBackend()
  const remote = convertEndpoint ? new RemoteExportBackend(convertEndpoint) : null

  return {
    async convert(request) {
      const info = EXPORT_FORMAT_BY_ID.get(request.format)

      if (info?.capability === "external") {
        throw new ExportUnavailableError(
          request.format,
          info.unavailableReason ?? `${info.label} is not available.`,
        )
      }

      if (info?.capability !== "kernel") return local.convert(request)

      if (!remote) {
        throw new ExportUnavailableError(request.format, SERVICE_NOT_CONFIGURED)
      }
      return remote.convert(request)
    },
  }
}
export function baseName(modelName: string): string {
  return modelName.replace(/\.[^.]+$/, "").replace(/[^a-z0-9._-]+/gi, "-") || "model"
}

export function suggestFilename(modelName: string, format: ExportFormat): string {
  const info = EXPORT_FORMAT_BY_ID.get(format)
  return `${baseName(modelName)}.${info?.extension ?? format}`
}

export function triggerDownload(blob: Blob, filename: string): void {
  const url = URL.createObjectURL(blob)
  const link = document.createElement("a")
  link.href = url
  link.download = filename
  document.body.appendChild(link)
  link.click()
  link.remove()
  window.setTimeout(() => URL.revokeObjectURL(url), 10_000)
}

export type { Tessellation }
