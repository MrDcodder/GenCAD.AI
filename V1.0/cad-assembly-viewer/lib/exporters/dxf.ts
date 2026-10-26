import type { Tessellation } from "./mesh"

type Point = { x: number; y: number }

function cross(origin: Point, a: Point, b: Point): number {
  return (a.x - origin.x) * (b.y - origin.y) - (a.y - origin.y) * (b.x - origin.x)
}

/** Monotone chain convex hull, used to give the projection a real outer outline. */
function convexHull(points: Point[]): Point[] {
  if (points.length < 3) return points
  const sorted = [...points].sort((a, b) => (a.x === b.x ? a.y - b.y : a.x - b.x))
  const lower: Point[] = []
  for (const point of sorted) {
    while (lower.length >= 2 && cross(lower[lower.length - 2], lower[lower.length - 1], point) <= 0) {
      lower.pop()
    }
    lower.push(point)
  }
  const upper: Point[] = []
  for (let i = sorted.length - 1; i >= 0; i -= 1) {
    const point = sorted[i]
    while (upper.length >= 2 && cross(upper[upper.length - 2], upper[upper.length - 1], point) <= 0) {
      upper.pop()
    }
    upper.push(point)
  }
  lower.pop()
  upper.pop()
  return lower.concat(upper)
}

function coordinate(value: number): string {
  return Number.isFinite(value) ? value.toFixed(4) : "0.0000"
}

/**
 * DXF is a 2D linework format, so this writes the model's top view: every triangle
 * edge projected onto the XY plane, merged into a single polyline per triangle edge run.
 * The result is a real drawing that opens in AutoCAD and similar tools, not a 3D solid.
 */
export function exportDxf(mesh: Tessellation): Blob {
  const edges = new Set<string>()
  const points: Point[] = []
  const seen = new Set<string>()

  const vertex = (index: number): Point => {
    const o = index * 3
    return { x: mesh.positions[o], y: mesh.positions[o + 1] }
  }

  const addEdge = (a: Point, b: Point) => {
    const key = (first: Point, second: Point) => {
      const ka = `${first.x.toFixed(4)},${first.y.toFixed(4)}`
      const kb = `${second.x.toFixed(4)},${second.y.toFixed(4)}`
      return ka < kb ? `${ka}|${kb}` : `${kb}|${ka}`
    }
    edges.add(key(a, b))
  }

  for (let i = 0; i < mesh.triangleCount * 3; i += 3) {
    const a = vertex(mesh.indices[i])
    const b = vertex(mesh.indices[i + 1])
    const c = vertex(mesh.indices[i + 2])
    addEdge(a, b)
    addEdge(b, c)
    addEdge(c, a)
    for (const point of [a, b, c]) {
      const key = `${point.x.toFixed(4)},${point.y.toFixed(4)}`
      if (seen.has(key)) continue
      seen.add(key)
      points.push(point)
    }
  }

  const hull = convexHull(points)
  const out: string[] = [
    "0",
    "SECTION",
    "2",
    "HEADER",
    "9",
    "$INSUNITS",
    "70",
    "4",
    "0",
    "ENDSEC",
    "0",
    "SECTION",
    "2",
    "TABLES",
    "0",
    "TABLE",
    "2",
    "LAYER",
    "70",
    "1",
    "0",
    "LAYER",
    "2",
    "0",
    "70",
    "0",
    "62",
    "7",
    "6",
    "CONTINUOUS",
    "0",
    "ENDTAB",
    "0",
    "ENDSEC",
    "0",
    "SECTION",
    "2",
    "ENTITIES",
  ]

  for (const key of edges) {
    const [from, to] = key.split("|")
    const [ax, ay] = from.split(",").map(Number)
    const [bx, by] = to.split(",").map(Number)
    out.push("0", "LINE", "8", "0", "10", coordinate(ax), "20", coordinate(ay), "30", "0.0", "11", coordinate(bx), "21", coordinate(by), "31", "0.0")
  }

  if (hull.length >= 3) {
    out.push("0", "LWPOLYLINE", "8", "0", "90", String(hull.length), "70", "1")
    for (const point of hull) out.push("10", coordinate(point.x), "20", coordinate(point.y))
  }

  out.push("0", "ENDSEC", "0", "EOF")

  return new Blob([out.join("\r\n")], { type: "application/dxf" })
}
