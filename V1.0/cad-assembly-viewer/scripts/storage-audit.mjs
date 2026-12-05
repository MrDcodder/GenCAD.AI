import { getAuthBackend } from "../lib/auth/cloud-backend.ts"
import { calculateStoredBytes, storageLimitBytes } from "../lib/security/storage-policy.ts"

const limitBytes = storageLimitBytes()
const backend = getAuthBackend()
await backend.initialize()

const users = await backend.listUsers()
let totalBytes = 0
let overQuota = 0

for (const user of users) {
  const data = await backend.getUserData(user.id)
  const usedBytes = calculateStoredBytes(data)
  totalBytes += usedBytes
  if (usedBytes > limitBytes) overQuota++

  console.log(JSON.stringify({
    userId: user.id,
    email: user.email,
    attachments: data.attachments.length,
    voiceNotes: data.voiceNotes.length,
    models: data.models.length,
    storedBytes: usedBytes,
    limitBytes,
    overQuota: usedBytes > limitBytes,
  }))
}

console.log(JSON.stringify({
  users: users.length,
  totalBytes,
  limitBytes,
  overQuota,
}, null, 2))
