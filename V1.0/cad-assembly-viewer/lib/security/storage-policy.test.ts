import assert from "node:assert/strict"
import test from "node:test"

import { calculateStoredBytes, checkStorageQuota, storageLimitBytes } from "./storage-policy.ts"

function dataWithSizes(sizes: number[]) {
  return {
    chat: null,
    usage: { messageCount: 0, loginCount: 0, sessionStartedAt: "", lastActiveAt: "" },
    models: [],
    attachments: sizes.map((size, index) => ({ id: String(index), name: "file", mimeType: "image/png", size, filename: "file", createdAt: "" })),
    voiceNotes: [],
    updatedAt: "",
  }
}

test("storage policy enforces the default 500 MB user quota", () => {
  delete process.env.GENCAD_USER_STORAGE_LIMIT_MB
  const data = dataWithSizes([100, 200])
  assert.equal(calculateStoredBytes(data), 300)

  const allowed = checkStorageQuota(data, 100)
  assert.equal(allowed.allowed, true)
  assert.equal(storageLimitBytes(), 500 * 1024 * 1024)

  const exceeded = checkStorageQuota(data, storageLimitBytes())
  assert.equal(exceeded.allowed, false)
})

test("storage policy honors a configured limit", () => {
  process.env.GENCAD_USER_STORAGE_LIMIT_MB = "1"
  const exceeded = checkStorageQuota(dataWithSizes([1024 * 1024]), 1)
  assert.equal(exceeded.allowed, false)
  assert.equal(exceeded.limitBytes, 1024 * 1024)
  delete process.env.GENCAD_USER_STORAGE_LIMIT_MB
})
