import assert from "node:assert/strict"
import * as THREE from "three"
import test from "node:test"
import { exportDxf } from "./dxf.ts"
import { tessellate } from "./mesh.ts"

test("tessellate flattens mesh geometry into world coordinates", () => {
  const geometry = new THREE.BufferGeometry()
  geometry.setAttribute(
    "position",
    new THREE.Float32BufferAttribute([0, 0, 0, 1, 0, 0, 0, 1, 0], 3),
  )
  const mesh = new THREE.Mesh(geometry, new THREE.MeshBasicMaterial())
  mesh.position.set(2, 3, 4)

  const root = new THREE.Group()
  root.add(mesh)

  const result = tessellate(root)
  assert.equal(result.triangleCount, 1)
  assert.equal(result.objectCount, 1)
  assert.deepEqual(Array.from(result.indices), [0, 1, 2])
  assert.deepEqual(Array.from(result.positions), [2, 3, 4, 3, 3, 4, 2, 4, 4])
})

test("DXF export contains a valid section and projected triangle linework", async () => {
  const blob = exportDxf({
    positions: new Float32Array([0, 0, 0, 2, 0, 0, 0, 3, 1]),
    indices: new Uint32Array([0, 1, 2]),
    triangleCount: 1,
    objectCount: 1,
  })
  const dxf = await blob.text()

  assert.equal(blob.type, "application/dxf")
  assert.match(dxf, /\$INSUNITS\r\n70\r\n4/)
  assert.match(dxf, /0\r\nSECTION\r\n2\r\nENTITIES/)
  assert.equal((dxf.match(/\r\nLINE\r\n/g) ?? []).length, 3)
  assert.match(dxf, /0\r\nLWPOLYLINE\r\n/)
  assert.match(dxf, /0\r\nEOF\s*$/)
})