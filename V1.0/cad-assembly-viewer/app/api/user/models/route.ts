import { NextResponse } from "next/server"
import { getCurrentUser } from "@/lib/auth/session"
import { addModel } from "@/lib/auth/store"

export const runtime = "nodejs"

export async function POST(request: Request) {
  const user = await getCurrentUser()
  if (!user) return NextResponse.json({ error: "UNAUTHORIZED" }, { status: 401 })

  try {
    const body = (await request.json()) as { name?: unknown; source?: unknown }
    const name = typeof body.name === "string" ? body.name.trim() : ""
    if (!name || name.length > 200) {
      return NextResponse.json({ error: "INVALID_MODEL" }, { status: 400 })
    }
    const model = await addModel(user.id, {
      name,
      source: typeof body.source === "string" ? body.source : "local",
    })
    return NextResponse.json({ model }, { status: 201 })
  } catch (error) {
    console.error("model record failed", error)
    return NextResponse.json({ error: "SERVER_ERROR" }, { status: 500 })
  }
}
