import { NextResponse } from "next/server"
import { getCurrentUser, clearSessionCookie } from "@/lib/auth/session"
import { getAuthBackend } from "@/lib/auth/cloud-backend"
import { writeAuditEvent } from "@/lib/security/audit-log"

export const runtime = "nodejs"

export async function POST(request: Request) {
  const user = await getCurrentUser()
  if (!user) return NextResponse.json({ error: "UNAUTHORIZED" }, { status: 401 })

  try {
    await getAuthBackend().revokeAllUserSessions(user.id)
    await writeAuditEvent(request, {
      action: "auth.logout_all",
      outcome: "success",
      actorUserId: user.id,
    }).catch(() => undefined)
    return clearSessionCookie(NextResponse.json({ ok: true }))
  } catch (error) {
    console.error("logout-all failed", error)
    return NextResponse.json({ error: "SERVER_ERROR" }, { status: 500 })
  }
}
