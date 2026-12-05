import assert from "node:assert/strict"
import test from "node:test"
import { validateUpload } from "./upload-validation.ts"

test("upload validation verifies image signatures and size limits", async () => {
  const png = new File([Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a])], "photo.png", { type: "image/png" })
  assert.deepEqual(await validateUpload(png, "image"), { valid: true, contentType: "image/png" })

  const renamed = new File([Buffer.from("not a png")], "photo.png", { type: "image/png" })
  assert.deepEqual(await validateUpload(renamed, "image"), { valid: false, code: "UNSUPPORTED_FILE" })

  const oversized = new File([Buffer.alloc(2 * 1024 * 1024 + 1)], "photo.png", { type: "image/png" })
  assert.deepEqual(await validateUpload(oversized, "profile-image"), { valid: false, code: "FILE_TOO_LARGE" })
})

test("upload validation recognizes supported voice signatures", async () => {
  const ogg = new File([Buffer.from([0x4f, 0x67, 0x67, 0x53])], "voice.ogg", { type: "audio/ogg" })
  assert.deepEqual(await validateUpload(ogg, "voice"), { valid: true, contentType: "audio/ogg" })
})
