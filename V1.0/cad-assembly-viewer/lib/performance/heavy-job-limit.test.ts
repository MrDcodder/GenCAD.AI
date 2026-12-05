import assert from "node:assert/strict"
import { mkdtempSync, mkdirSync } from "node:fs"
import os from "node:os"
import path from "node:path"
import test from "node:test"

import { checkHeavyJobLimit } from "./heavy-job-limit.ts"

const previousBackend = process.env.GENCAD_AUTH_BACKEND
const previousDataRoot = process.env.CAD_DATA_ROOT

test("heavy job limit allows six requests and blocks the seventh", async () => {
  const tempRoot = mkdtempSync(path.join(os.tmpdir(), "gencad-heavy-limit-"))
  mkdirSync(path.join(tempRoot, "auth"), { recursive: true })
  process.env.GENCAD_AUTH_BACKEND = "local"
  process.env.CAD_DATA_ROOT = tempRoot

  const start = 1_800_000_000_000
  for (let i = 0; i < 6; i++) {
    const result = await checkHeavyJobLimit("chat:test-user", start)
    assert.equal(result.allowed, true)
  }

  const blocked = await checkHeavyJobLimit("chat:test-user", start + 10_000)
  assert.equal(blocked.allowed, false)
  assert.equal(blocked.remaining, 0)
  assert.equal(blocked.retryAfterSeconds, 50)

  const reset = await checkHeavyJobLimit("chat:test-user", start + 60_000)
  assert.equal(reset.allowed, true)
  assert.equal(reset.remaining, 5)
})

process.on("beforeExit", () => {
  if (previousBackend === undefined) delete process.env.GENCAD_AUTH_BACKEND
  else process.env.GENCAD_AUTH_BACKEND = previousBackend
  if (previousDataRoot === undefined) delete process.env.CAD_DATA_ROOT
  else process.env.CAD_DATA_ROOT = previousDataRoot
})
