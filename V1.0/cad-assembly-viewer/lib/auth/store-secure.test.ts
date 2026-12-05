import assert from "node:assert/strict"
import { mkdtempSync, existsSync, mkdirSync, rmSync, writeFileSync } from "node:fs"
import { DatabaseSync } from "node:sqlite"
import os from "node:os"
import path from "node:path"
import test from "node:test"

test("SQLite auth store persists users and sessions", async () => {
  const previous = process.env.CAD_DATA_ROOT
  const tempRoot = mkdtempSync(path.join(os.tmpdir(), "gencad-auth-"))
  const authRoot = path.join(tempRoot, "auth")
  mkdirSync(authRoot, { recursive: true })
  const legacyUser = {
    id: "legacy-user",
    email: "legacy.user@example.com",
    passwordHash: "legacy-hash",
    passwordSalt: "legacy-salt",
  }
  const legacyToken = "legacy-session-token"
  const { createHash } = await import("node:crypto")
  const legacyTokenHash = createHash("sha256").update(legacyToken).digest("hex")
  writeFileSync(path.join(authRoot, "users.json"), JSON.stringify({ [legacyUser.id]: legacyUser }))
  writeFileSync(
    path.join(authRoot, "sessions.json"),
    JSON.stringify({
      [legacyTokenHash]: {
        tokenHash: legacyTokenHash,
        userId: legacyUser.id,
        createdAt: new Date().toISOString(),
        expiresAt: new Date(Date.now() + 60_000).toISOString(),
      },
    }),
  )
  const legacyStatePath = path.join(tempRoot, "users", legacyUser.id, "state.json")
  mkdirSync(path.dirname(legacyStatePath), { recursive: true })
  writeFileSync(
    legacyStatePath,
    JSON.stringify({ models: [{ id: "legacy-model", name: "Imported model", source: "local" }] }),
  )
  const legacyAttachmentPath = path.join(tempRoot, "users", legacyUser.id, "attachments", "legacy.bin")
  mkdirSync(path.dirname(legacyAttachmentPath), { recursive: true })
  writeFileSync(legacyAttachmentPath, Buffer.from("legacy attachment bytes"))
  process.env.CAD_DATA_ROOT = tempRoot

  try {
    const {
      closeAuthDatabase,
      createSession,
      createUser,
      findUserByEmail,
      findUserBySessionToken,
      getProfilePicturePath,
      getUserData,
      readUserFile,
      readProfilePicture,
      saveUserFile,
    } = await import(new URL("./store.ts", import.meta.url).href)
    const { isEncryptedPayload } = await import(new URL("./storage-crypto.ts", import.meta.url).href)
    const migratedUser = await findUserByEmail(legacyUser.email)
    assert.equal(migratedUser?.id, legacyUser.id)
    const migratedSessionUser = await findUserBySessionToken(legacyToken)
    assert.equal(migratedSessionUser?.id, legacyUser.id)
    const migratedUserData = await getUserData(legacyUser.id)
    assert.equal(migratedUserData.models[0]?.name, "Imported model")
    assert.equal(existsSync(legacyStatePath), false)
    assert.equal(isEncryptedPayload(await import("node:fs/promises").then(({ readFile }) => readFile(legacyAttachmentPath))), true)
    assert.equal((await readUserFile(legacyUser.id, "attachments", "legacy.bin")).toString(), "legacy attachment bytes")

    const created = await createUser({
      firstName: "Secure",
      lastName: "User",
      dateOfBirth: "1995-04-10",
      email: "secure.user@example.com",
      password: "StrongPass!123",
      profilePicture: { filename: "profile.png", buffer: Buffer.from("new profile image bytes") },
      declarationAccepted: true,
    })

    assert.ok(!("error" in created))
    const stored = await findUserByEmail("secure.user@example.com")
    assert.ok(stored)
    assert.equal(stored.email, "secure.user@example.com")
    const profilePicturePath = getProfilePicturePath(stored)
    assert.ok(profilePicturePath)
    assert.equal(isEncryptedPayload(await import("node:fs/promises").then(({ readFile }) => readFile(profilePicturePath))), true)
    assert.equal((await readProfilePicture(stored))?.toString(), "new profile image bytes")

    const newUpload = new File([Buffer.from("new encrypted upload")], "new.png", { type: "image/png" })
    const newUploadFilename = await saveUserFile(stored.id, "attachments", newUpload)
    const newUploadPath = path.join(tempRoot, "users", stored.id, "attachments", newUploadFilename)
    assert.equal(isEncryptedPayload(await import("node:fs/promises").then(({ readFile }) => readFile(newUploadPath))), true)
    assert.equal((await readUserFile(stored.id, "attachments", newUploadFilename)).toString(), "new encrypted upload")

    const dbPath = path.join(tempRoot, "auth", "auth.sqlite")
    assert.equal(existsSync(dbPath), true)
    assert.equal(existsSync(path.join(tempRoot, "auth", "users.json")), false)
    assert.equal(existsSync(path.join(tempRoot, "auth", "sessions.json")), false)

    const token = await createSession(stored.id)
    const sessionUser = await findUserBySessionToken(token)
    assert.ok(sessionUser)
    assert.equal(sessionUser.id, stored.id)
    const db = new DatabaseSync(dbPath, { readOnly: true })
    const userRow = db.prepare("SELECT payload FROM users WHERE id = ?").get(stored.id) as { payload: string }
    assert.equal(isEncryptedPayload(userRow.payload), true)
    const sessionTokenHash = createHash("sha256").update(token).digest("hex")
    const sessionRow = db.prepare("SELECT payload FROM sessions WHERE tokenHash = ?").get(sessionTokenHash) as { payload: string }
    assert.equal(isEncryptedPayload(sessionRow.payload), true)
    const userDataRow = db.prepare("SELECT payload FROM user_data WHERE userId = ?").get(stored.id) as { payload: string }
    assert.equal(isEncryptedPayload(userDataRow.payload), true)
    db.close()
  } finally {
    const store = await import(new URL("./store.ts", import.meta.url).href)
    await store.closeAuthDatabase()
    if (previous === undefined) delete process.env.CAD_DATA_ROOT
    else process.env.CAD_DATA_ROOT = previous

    rmSync(tempRoot, { recursive: true, force: true })
  }
})
