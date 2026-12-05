import { NextRequest, NextResponse } from "next/server"
import { getAuthBackend } from "@/lib/auth/cloud-backend"
import { getCurrentUser } from "@/lib/auth/session"

export const runtime = "nodejs"

function isSafeSegment(value: string) {
  return /^[a-zA-Z0-9._-]+$/.test(value) && !value.includes("..")
}

export async function GET(
  _request: NextRequest,
  context: { params: Promise<{ filename: string }> },
) {
  const user = await getCurrentUser()
  if (!user) return NextResponse.json({ message: "Unauthorized" }, { status: 401 })

  const { filename } = await context.params
  if (!filename || !isSafeSegment(filename)) {
    return NextResponse.json({ message: "Invalid file" }, { status: 400 })
  }

  const backend = getAuthBackend()
  const data = await backend.getUserData(user.id)
  const attachment = data.attachments.find((item) => item.filename === filename)
  if (!attachment) {
    return NextResponse.json({ message: "File not found" }, { status: 404 })
  }

  try {
    const buffer = await backend.readUserFile(user.id, "attachments", attachment.filename)
    return new NextResponse(new Uint8Array(buffer), {
      headers: {
        "Content-Type": attachment.mimeType || "application/octet-stream",
        "Content-Length": String(buffer.byteLength),
        "Cache-Control": "private, max-age=31536000, immutable",
      },
    })
  } catch {
    return NextResponse.json({ message: "File not found" }, { status: 404 })
  }
}
