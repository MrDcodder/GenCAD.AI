import { NextResponse } from "next/server"
import { clearSessionCookie, getSessionToken } from "@/lib/auth/session"
import { deleteSession } from "@/lib/auth/store"

export const runtime = "nodejs"

export async function POST() {
  try {
    const token = await getSessionToken()
    await deleteSession(token)
    return clearSessionCookie(NextResponse.json({ ok: true }))
  } catch (error) {
    console.error("logout failed", error)
    return NextResponse.json({ error: "SERVER_ERROR" }, { status: 500 })
  }
}
