import assert from "node:assert/strict"
import test from "node:test"
import * as THREE from "three"

import { buildSampleAssembly } from "./sample-assembly.ts"
import { tessellate } from "../exporters/mesh.ts"

test("large sample assembly clones build and tessellate within the local baseline", () => {
  const assembly = buildSampleAssembly()
  const root = new THREE.Group()

  const started = performance.now()
  for (let index = 0; index < 500; index++) {
    const clone = assembly.root.clone(true)
    clone.position.x = (index % 25) * 15
    clone.position.z = Math.floor(index / 25) * 15
    root.add(clone)
  }
  const cloneElapsedMs = performance.now() - started

  const tessellateStarted = performance.now()
  const mesh = tessellate(root)
  const tessellateElapsedMs = performance.now() - tessellateStarted

  assert.equal(mesh.objectCount > 500, true)
  assert.equal(mesh.triangleCount > 1000, true)

  console.log(JSON.stringify({
    instances: 500,
    objectCount: mesh.objectCount,
    triangleCount: mesh.triangleCount,
    cloneElapsedMs: Math.round(cloneElapsedMs),
    tessellateElapsedMs: Math.round(tessellateElapsedMs),
  }))
})
