import { NextResponse } from "next/server"
import { getCurrentUser } from "@/lib/auth/session"
import { addAttachment, saveUserFile } from "@/lib/auth/store"

export const runtime = "nodejs"

const MAX_ATTACHMENT_BYTES = 10 * 1024 * 1024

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
    if (!file.type.startsWith("image/")) {
      return NextResponse.json({ error: "UNSUPPORTED_FILE" }, { status: 415 })
    }
    if (file.size > MAX_ATTACHMENT_BYTES) {
      return NextResponse.json({ error: "FILE_TOO_LARGE" }, { status: 413 })
    }

    const filename = await saveUserFile(user.id, "attachments", file)
    const attachment = await addAttachment(user.id, file, filename)
    return NextResponse.json({ attachment }, { status: 201 })
  } catch (error) {
    console.error("attachment upload failed", error)
    return NextResponse.json({ error: "SERVER_ERROR" }, { status: 500 })
  }
}
