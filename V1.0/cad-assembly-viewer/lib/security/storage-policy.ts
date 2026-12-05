import type { UserData } from "@/lib/auth/types"

export type StorageQuota = {
  limitBytes: number
  usedBytes: number
  remainingBytes: number
}

export function storageLimitBytes(): number {
  const megabytes = Number.parseInt(process.env.GENCAD_USER_STORAGE_LIMIT_MB ?? "500", 10)
  if (!Number.isFinite(megabytes) || megabytes <= 0) return 500 * 1024 * 1024
  return megabytes * 1024 * 1024
}

export function calculateStoredBytes(data: UserData): number {
  const attachments = data.attachments.reduce((total, item) => total + item.size, 0)
  const voiceNotes = data.voiceNotes.reduce((total, item) => total + item.size, 0)
  return attachments + voiceNotes
}

export function checkStorageQuota(data: UserData, incomingBytes: number): StorageQuota & { allowed: boolean } {
  const limitBytes = storageLimitBytes()
  const usedBytes = calculateStoredBytes(data)
  const remainingBytes = Math.max(0, limitBytes - usedBytes)
  return {
    limitBytes,
    usedBytes,
    remainingBytes,
    allowed: usedBytes + incomingBytes <= limitBytes,
  }
}
