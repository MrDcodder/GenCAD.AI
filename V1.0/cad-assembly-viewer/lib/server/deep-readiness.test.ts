import assert from "node:assert/strict"
import { mkdtempSync, mkdirSync } from "node:fs"
import os from "node:os"
import path from "node:path"
import test from "node:test"

import { getDeepReadiness } from "./deep-readiness.ts"

const previousBackend = process.env.GENCAD_AUTH_BACKEND
const previousDataRoot = process.env.CAD_DATA_ROOT

test("deep readiness succeeds for the local auth store", async () => {
  const tempRoot = mkdtempSync(path.join(os.tmpdir(), "gencad-ready-"))
  mkdirSync(path.join(tempRoot, "auth"), { recursive: true })
  process.env.GENCAD_AUTH_BACKEND = "local"
  process.env.CAD_DATA_ROOT = tempRoot

  const readiness = await getDeepReadiness()
  assert.equal(readiness.ready, true)
  assert.equal(readiness.backend, "local")
  assert.deepEqual(readiness.dependencies, { authStore: "healthy", userData: "healthy" })
})

process.on("beforeExit", () => {
  if (previousBackend === undefined) delete process.env.GENCAD_AUTH_BACKEND
  else process.env.GENCAD_AUTH_BACKEND = previousBackend
  if (previousDataRoot === undefined) delete process.env.CAD_DATA_ROOT
  else process.env.CAD_DATA_ROOT = previousDataRoot
})
