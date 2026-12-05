export type UploadKind = "image" | "profile-image" | "voice"

export type UploadValidation =
  | { valid: true; contentType: string }
  | { valid: false; code: "UNSUPPORTED_FILE" | "FILE_TOO_LARGE" }

const LIMITS: Record<UploadKind, number> = {
  image: 10 * 1024 * 1024,
  "profile-image": 2 * 1024 * 1024,
  voice: 10 * 1024 * 1024,
}

function signatureMatches(bytes: Uint8Array, kind: UploadKind) {
  if (kind === "image" || kind === "profile-image") {
    if (bytes[0] === 0x89 && bytes[1] === 0x50 && bytes[2] === 0x4e && bytes[3] === 0x47) return "image/png"
    if (bytes[0] === 0xff && bytes[1] === 0xd8 && bytes[2] === 0xff) return "image/jpeg"
    if (bytes[0] === 0x52 && bytes[1] === 0x49 && bytes[2] === 0x46 && bytes[3] === 0x46
      && bytes[8] === 0x57 && bytes[9] === 0x45 && bytes[10] === 0x42 && bytes[11] === 0x50) return "image/webp"
    if (bytes[0] === 0x47 && bytes[1] === 0x49 && bytes[2] === 0x46 && bytes[3] === 0x38) return "image/gif"
    return null
  }

  if (bytes[0] === 0x1a && bytes[1] === 0x45 && bytes[2] === 0xdf && bytes[3] === 0xa3) return "audio/webm"
  if (bytes[0] === 0x4f && bytes[1] === 0x67 && bytes[2] === 0x67 && bytes[3] === 0x53) return "audio/ogg"
  if (bytes[0] === 0x49 && bytes[1] === 0x44 && bytes[2] === 0x33) return "audio/mpeg"
  if (bytes[0] === 0x66 && bytes[1] === 0x74 && bytes[2] === 0x79 && bytes[3] === 0x70) return "audio/mp4"
  return null
}

export async function validateUpload(file: File, kind: UploadKind): Promise<UploadValidation> {
  if (file.size > LIMITS[kind]) return { valid: false, code: "FILE_TOO_LARGE" }
  if (file.size === 0) return { valid: false, code: "UNSUPPORTED_FILE" }

  const bytes = new Uint8Array(await file.slice(0, 12).arrayBuffer())
  const contentType = signatureMatches(bytes, kind)
  if (!contentType) return { valid: false, code: "UNSUPPORTED_FILE" }

  return { valid: true, contentType }
}
