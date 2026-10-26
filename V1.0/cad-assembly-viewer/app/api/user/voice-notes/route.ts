import { NextResponse } from "next/server"
import { getCurrentUser } from "@/lib/auth/session"
import { addVoiceNote, saveUserFile } from "@/lib/auth/store"

export const runtime = "nodejs"

const MAX_VOICE_NOTE_BYTES = 10 * 1024 * 1024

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
    if (!file.type.startsWith("audio/")) {
      return NextResponse.json({ error: "UNSUPPORTED_FILE" }, { status: 415 })
    }
    if (file.size > MAX_VOICE_NOTE_BYTES) {
      return NextResponse.json({ error: "FILE_TOO_LARGE" }, { status: 413 })
    }

    const filename = await saveUserFile(user.id, "voice-notes", file)
    const voiceNote = await addVoiceNote(user.id, file, filename)
    return NextResponse.json({ voiceNote }, { status: 201 })
  } catch (error) {
    console.error("voice note upload failed", error)
    return NextResponse.json({ error: "SERVER_ERROR" }, { status: 500 })
  }
}
