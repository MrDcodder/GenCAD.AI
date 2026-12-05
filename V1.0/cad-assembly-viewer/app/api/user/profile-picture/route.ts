import { NextResponse } from "next/server"
import { getCurrentUserRecord } from "@/lib/auth/session"
import { getAuthBackend } from "@/lib/auth/cloud-backend"
import path from "node:path"

export const runtime = "nodejs"

const CONTENT_TYPES: Record<string, string> = {
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp",
  ".gif": "image/gif",
}

export async function GET() {
  const user = await getCurrentUserRecord()
  if (!user) return NextResponse.json({ error: "UNAUTHORIZED" }, { status: 401 })
  if (!user.profilePictureFilename) return NextResponse.json({ error: "NOT_FOUND" }, { status: 404 })

  try {
    const file = await getAuthBackend().getProfilePicture(user.id)
    if (!file) return NextResponse.json({ error: "NOT_FOUND" }, { status: 404 })
    return new Response(file, {
      headers: {
        "Content-Type": CONTENT_TYPES[path.extname(user.profilePictureFilename).toLowerCase()] ?? "application/octet-stream",
        "Cache-Control": "private, max-age=3600",
      },
    })
  } catch {
    return NextResponse.json({ error: "NOT_FOUND" }, { status: 404 })
  }
}
