import { NextResponse } from "next/server"
import { getCurrentUser } from "@/lib/auth/session"
import { getAuthBackend } from "@/lib/auth/cloud-backend"
import { validateUpload } from "@/lib/security/upload-validation"
import { checkStorageQuota } from "@/lib/security/storage-policy"

export const runtime = "nodejs"

function isFile(value: FormDataEntryValue | null): value is File {
  return typeof value === "object" && value !== null && "arrayBuffer" in value
}

export async function POST(request: Request) {
  const user = await getCurrentUser()
  if (!user) return NextResponse.json({ error: "UNAUTHORIZED" }, { status: 401 })

  try {
    const formData = await request.formData()
    const file = formData.get("file")
    if (!isFile(file)) return NextResponse.json({ error: "FILE_REQUIRED" }, { status: 400 })
    const validation = await validateUpload(file, "image")
    if (!validation.valid) {
      return NextResponse.json(
        { error: validation.code },
        { status: validation.code === "FILE_TOO_LARGE" ? 413 : 415 },
      )
    }

    const backend = getAuthBackend()
    const data = await backend.getUserData(user.id)
    const quota = checkStorageQuota(data, file.size)
    if (!quota.allowed) {
      return NextResponse.json(
        {
          error: "STORAGE_QUOTA_EXCEEDED",
          usedBytes: quota.usedBytes,
          limitBytes: quota.limitBytes,
          remainingBytes: quota.remainingBytes,
        },
        { status: 413 },
      )
    }

    const filename = await backend.saveUserFile(user.id, "attachments", file)
    const attachment = await backend.addAttachment(user.id, file, filename)
    return NextResponse.json({ attachment }, { status: 201 })
  } catch (error) {
    console.error("attachment upload failed", error)
    return NextResponse.json({ error: "SERVER_ERROR" }, { status: 500 })
  }
}
