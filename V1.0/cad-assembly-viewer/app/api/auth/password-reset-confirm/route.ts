import { NextResponse } from "next/server"
import { getAuthBackend } from "@/lib/auth/cloud-backend"
import { writeAuditEvent } from "@/lib/security/audit-log"

export const runtime = "nodejs"

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as { token?: unknown; password?: unknown }
    const token = typeof body.token === "string" ? body.token.trim() : ""
    const password = typeof body.password === "string" ? body.password : ""

    if (!token || password.length < 8 || !/[a-z]/.test(password) || !/[A-Z]/.test(password) || !/\d/.test(password)) {
      return NextResponse.json({ error: "INVALID_RESET", message: "The reset link is invalid or the password does not meet requirements." }, { status: 400 })
    }

    const userId = await getAuthBackend().consumePasswordResetToken(token, password)
    if (!userId) {
      await writeAuditEvent(request, { action: "auth.password_reset.confirm", outcome: "failure", detail: "invalid_or_expired_token" }).catch(() => undefined)
      return NextResponse.json({ error: "INVALID_RESET", message: "The reset link is invalid or has expired." }, { status: 400 })
    }

    await writeAuditEvent(request, { action: "auth.password_reset.confirm", outcome: "success", actorUserId: userId }).catch(() => undefined)
    return NextResponse.json({ ok: true, message: "Password updated. Sign in again on every device." })
  } catch (error) {
    console.error("password reset confirm failed", error)
    return NextResponse.json({ error: "SERVER_ERROR", message: "Unable to reset the password right now." }, { status: 500 })
  }
}
