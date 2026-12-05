import { NextResponse } from "next/server"
import { clearSessionCookie, getSessionToken } from "@/lib/auth/session"
import { getAuthBackend } from "@/lib/auth/cloud-backend"
import { getCurrentUser } from "@/lib/auth/session"
import { writeAuditEvent } from "@/lib/security/audit-log"

export const runtime = "nodejs"

export async function POST(request: Request) {
  try {
    const token = await getSessionToken()
    const user = await getCurrentUser()
    await getAuthBackend().revokeSession(token)
    await writeAuditEvent(request, { action: "auth.logout", outcome: "success", actorUserId: user?.id }).catch(() => undefined)
    return clearSessionCookie(NextResponse.json({ ok: true }))
  } catch (error) {
    console.error("logout failed", error)
    return NextResponse.json({ error: "SERVER_ERROR" }, { status: 500 })
  }
}
