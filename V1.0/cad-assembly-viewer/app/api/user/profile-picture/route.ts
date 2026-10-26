import { NextResponse } from "next/server"
import { getCurrentUserRecord } from "@/lib/auth/session"
import { getProfilePicturePath } from "@/lib/auth/store"
import { promises as fs } from "node:fs"
import path from "node:path"

export const runtime = "nodejs"

const CONTENT_TYPES: Record<string, string> = {
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp",
  ".gif": "image/gif",
  ".svg": "image/svg+xml",
}

export async function GET() {
  const user = await getCurrentUserRecord()
  if (!user) return NextResponse.json({ error: "UNAUTHORIZED" }, { status: 401 })
  const filePath = getProfilePicturePath(user)
  if (!filePath) return NextResponse.json({ error: "NOT_FOUND" }, { status: 404 })

  try {
    const file = await fs.readFile(filePath)
    return new Response(file, {
      headers: {
        "Content-Type": CONTENT_TYPES[path.extname(filePath).toLowerCase()] ?? "application/octet-stream",
        "Cache-Control": "private, max-age=3600",
      },
    })
  } catch {
    return NextResponse.json({ error: "NOT_FOUND" }, { status: 404 })
  }
}
