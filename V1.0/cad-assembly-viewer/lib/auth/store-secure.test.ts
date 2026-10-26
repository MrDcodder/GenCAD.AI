import assert from "node:assert/strict"
import { mkdtempSync, existsSync, rmSync } from "node:fs"
import os from "node:os"
import path from "node:path"
import test from "node:test"

import { createSession, createUser, findUserByEmail, findUserBySessionToken } from "./store.ts"

test("secure auth store persists users and sessions in SQLite", async () => {
  const previous = process.env.CAD_DATA_ROOT
  const tempRoot = mkdtempSync(path.join(os.tmpdir(), "gencad-auth-"))
  process.env.CAD_DATA_ROOT = tempRoot

  try {
    const created = await createUser({
      firstName: "Secure",
      lastName: "User",
      dateOfBirth: "1995-04-10",
      email: "secure.user@example.com",
      password: "StrongPass!123",
      profilePicture: null,
      declarationAccepted: true,
    })

    assert.ok(!("error" in created))
    const stored = await findUserByEmail("secure.user@example.com")
    assert.ok(stored)
    assert.equal(stored.email, "secure.user@example.com")

    const dbPath = path.join(tempRoot, "auth", "auth.sqlite")
    assert.equal(existsSync(dbPath), true)

    const token = await createSession(stored.id)
    const sessionUser = await findUserBySessionToken(token)
    assert.ok(sessionUser)
    assert.equal(sessionUser.id, stored.id)
  } finally {
    if (previous === undefined) delete process.env.CAD_DATA_ROOT
    else process.env.CAD_DATA_ROOT = previous

    rmSync(tempRoot, { recursive: true, force: true })
  }
})
