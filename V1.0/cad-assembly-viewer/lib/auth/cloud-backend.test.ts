import assert from "node:assert/strict"
import { mkdtempSync, rmSync } from "node:fs"
import os from "node:os"
import path from "node:path"
import test from "node:test"
import type { AdminUserRow } from "./types"

test("local auth provider handles accounts, credentials, and sessions", async () => {
  const previousDataRoot = process.env.CAD_DATA_ROOT
  const previousBackend = process.env.GENCAD_AUTH_BACKEND
  const tempRoot = mkdtempSync(path.join(os.tmpdir(), "gencad-provider-"))
  process.env.CAD_DATA_ROOT = tempRoot
  process.env.GENCAD_AUTH_BACKEND = "local"

  try {
    const { getAuthBackend } = await import(new URL("./cloud-backend.ts", import.meta.url).href)
    const backend = getAuthBackend()
    const input = {
      firstName: "Local",
      lastName: "Provider",
      email: "local.provider@example.com",
      password: "StrongPass!123",
      dateOfBirth: "1990-01-01",
      declarationAccepted: true,
      profilePicture: null,
    }

    const created = await backend.createUser(input)
    assert.ok("user" in created)
    if (!("user" in created)) return

    const duplicate = await backend.createUser(input)
    assert.deepEqual(duplicate, { error: "EMAIL_EXISTS" })
    assert.equal((await backend.verifyCredentials(input.email, input.password))?.id, created.user.id)
    assert.equal(await backend.verifyCredentials(input.email, "wrong-password"), null)

    const secondUserResult = await backend.createUser({
      ...input,
      firstName: "Another",
      email: "another.user@example.com",
    })
    assert.ok("user" in secondUserResult)
    if (!("user" in secondUserResult)) return

    await backend.addModel(created.user.id, { name: "Private model" })
    assert.equal((await backend.getUserData(created.user.id)).models.length, 1)
    assert.equal((await backend.getUserData(secondUserResult.user.id)).models.length, 0)

    const privateFile = new File([Buffer.from("private attachment")], "private.png", {
      type: "image/png",
    })
    const privateFilename = await backend.saveUserFile(created.user.id, "attachments", privateFile)
    assert.equal(
      (await backend.readUserFile(created.user.id, "attachments", privateFilename)).toString(),
      "private attachment",
    )
    await assert.rejects(backend.readUserFile(secondUserResult.user.id, "attachments", privateFilename))

    const admin = await backend.setUserRole(created.user.id, "admin")
    assert.equal(admin?.role, "admin")
    assert.equal(
      (await backend.listAdminUserRows()).find((row: AdminUserRow) => row.id === created.user.id)?.role,
      "admin",
    )

    const token = await backend.createSession(created.user.id)
    const secondToken = await backend.createSession(created.user.id)
    assert.equal((await backend.getUserBySessionToken(token))?.id, created.user.id)
    assert.equal((await backend.getUserBySessionToken(secondToken))?.id, created.user.id)
    await backend.revokeAllUserSessions(created.user.id)
    assert.equal(await backend.getUserBySessionToken(token), null)
    assert.equal(await backend.getUserBySessionToken(secondToken), null)

    const resetToken = await backend.createPasswordResetToken(input.email)
    assert.ok(resetToken)
    const resetSession = await backend.createSession(created.user.id)
    assert.equal(await backend.consumePasswordResetToken(resetToken!, "UpdatedPass!123"), created.user.id)
    const resetVerifiedUser = await backend.verifyCredentials(input.email, "UpdatedPass!123")
    assert.ok(resetVerifiedUser)
    assert.equal(resetVerifiedUser.id, created.user.id)
    assert.equal(await backend.getUserBySessionToken(resetSession), null)
    assert.equal(await backend.consumePasswordResetToken(resetToken!, "AnotherPass!123"), null)

    process.env.GENCAD_AUTH_BACKEND = "cloud"
    assert.throws(() => getAuthBackend(), /Unsupported GENCAD_AUTH_BACKEND value/)
  } finally {
    const { closeAuthDatabase } = await import(new URL("./store.ts", import.meta.url).href)
    await closeAuthDatabase()
    if (previousDataRoot === undefined) delete process.env.CAD_DATA_ROOT
    else process.env.CAD_DATA_ROOT = previousDataRoot
    if (previousBackend === undefined) delete process.env.GENCAD_AUTH_BACKEND
    else process.env.GENCAD_AUTH_BACKEND = previousBackend
    rmSync(tempRoot, { recursive: true, force: true })
  }
})