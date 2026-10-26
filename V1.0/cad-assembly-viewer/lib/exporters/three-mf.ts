import type { Tessellation } from "./mesh"

const CRC_TABLE = (() => {
  const table = new Uint32Array(256)
  for (let i = 0; i < 256; i += 1) {
    let value = i
    for (let bit = 0; bit < 8; bit += 1) {
      value = value & 1 ? 0xedb88320 ^ (value >>> 1) : value >>> 1
    }
    table[i] = value >>> 0
  }
  return table
})()

function crc32(bytes: Uint8Array): number {
  let crc = 0xffffffff
  for (let i = 0; i < bytes.length; i += 1) {
    crc = CRC_TABLE[(crc ^ bytes[i]) & 0xff] ^ (crc >>> 8)
  }
  return (crc ^ 0xffffffff) >>> 0
}

type ZipEntry = { name: string; data: Uint8Array }

/** Build an uncompressed (stored) ZIP archive, which is what OPC/3MF packages require. */
function buildZip(entries: ZipEntry[]): Blob {
  const encoder = new TextEncoder()
  const now = new Date()
  const dosTime = ((now.getHours() << 11) | (now.getMinutes() << 5) | (now.getSeconds() >> 1)) & 0xffff
  const dosDate = (((now.getFullYear() - 1980) << 9) | ((now.getMonth() + 1) << 5) | now.getDate()) & 0xffff

  const parts: BlobPart[] = []
  const central: Uint8Array[] = []
  let offset = 0

  for (const entry of entries) {
    const name = encoder.encode(entry.name)
    const size = entry.data.length
    const checksum = crc32(entry.data)

    const header = new Uint8Array(30 + name.length)
    const h = new DataView(header.buffer)
    h.setUint32(0, 0x04034b50, true)
    h.setUint16(4, 20, true)
    h.setUint16(6, 0, true)
    h.setUint16(8, 0, true)
    h.setUint16(10, dosTime, true)
    h.setUint16(12, dosDate, true)
    h.setUint32(14, checksum, true)
    h.setUint32(18, size, true)
    h.setUint32(22, size, true)
    h.setUint16(26, name.length, true)
    h.setUint16(28, 0, true)
    header.set(name, 30)

    const record = new Uint8Array(46 + name.length)
    const c = new DataView(record.buffer)
    c.setUint32(0, 0x02014b50, true)
    c.setUint16(4, 20, true)
    c.setUint16(6, 20, true)
    c.setUint16(8, 0, true)
    c.setUint16(10, 0, true)
    c.setUint16(12, dosTime, true)
    c.setUint16(14, dosDate, true)
    c.setUint32(16, checksum, true)
    c.setUint32(20, size, true)
    c.setUint32(24, size, true)
    c.setUint16(28, name.length, true)
    c.setUint16(30, 0, true)
    c.setUint16(32, 0, true)
    c.setUint16(34, 0, true)
    c.setUint16(36, 0, true)
    c.setUint32(38, 0, true)
    c.setUint32(42, offset, true)
    record.set(name, 46)
    central.push(record)

    parts.push(header, entry.data)
    offset += header.length + size
  }

  const centralSize = central.reduce((sum, record) => sum + record.length, 0)
  const end = new Uint8Array(22)
  const e = new DataView(end.buffer)
  e.setUint32(0, 0x06054b50, true)
  e.setUint16(8, entries.length, true)
  e.setUint16(10, entries.length, true)
  e.setUint32(12, centralSize, true)
  e.setUint32(16, offset, true)

  return new Blob([...parts, ...central, end], { type: "application/zip" })
}

const CONTENT_TYPES = `<?xml version="1.0" encoding="UTF-8"?>
<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">
<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml" />
<Default Extension="model" ContentType="application/vnd.ms-package.3dmanufacturing-3dmodel+xml" />
</Types>`

const RELATIONSHIPS = `<?xml version="1.0" encoding="UTF-8"?>
<Relationships xmlns="http://schemas.openxmlformats.org/package/2006/relationships">
<Relationship Target="/3D/3dmodel.model" Id="rel0" Type="http://schemas.microsoft.com/3dmanufacturing/2013/01/3dmodel" />
</Relationships>`

function escapeXml(value: string): string {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&apos;")
}

function number(value: number): string {
  return Number.isFinite(value) ? value.toFixed(4) : "0"
}

export function exportThreeMf(mesh: Tessellation, name: string): Blob {
  const encoder = new TextEncoder()
  const lines: string[] = [
    `<?xml version="1.0" encoding="UTF-8"?>`,
    `<model unit="millimeter" xml:lang="en-US" name="${escapeXml(name)}" xmlns="http://schemas.microsoft.com/3dmanufacturing/core/2015/02">`,
    `<metadata name="Application">CAD Assist</metadata>`,
    `<resources>`,
    `<object id="1" type="model" name="${escapeXml(name)}">`,
    `<mesh>`,
    `<vertices>`,
  ]

  const vertexCount = Math.floor(mesh.positions.length / 3)
  for (let i = 0; i < vertexCount; i += 1) {
    const o = i * 3
    lines.push(
      `<vertex x="${number(mesh.positions[o])}" y="${number(mesh.positions[o + 1])}" z="${number(mesh.positions[o + 2])}" />`,
    )
  }

  lines.push(`</vertices>`, `<triangles>`)
  for (let i = 0; i < mesh.triangleCount * 3; i += 3) {
    lines.push(`<triangle v1="${mesh.indices[i]}" v2="${mesh.indices[i + 1]}" v3="${mesh.indices[i + 2]}" />`)
  }
  lines.push(`</triangles>`, `</mesh>`, `</object>`, `</resources>`)
  lines.push(`<build>`, `<item objectid="1" />`, `</build>`, `</model>`)

  return buildZip([
    { name: "[Content_Types].xml", data: encoder.encode(CONTENT_TYPES) },
    { name: "_rels/.rels", data: encoder.encode(RELATIONSHIPS) },
    { name: "3D/3dmodel.model", data: encoder.encode(lines.join("\n")) },
  ])
}
