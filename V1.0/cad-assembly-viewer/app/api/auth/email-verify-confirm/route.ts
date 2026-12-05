import { NextResponse } from "next/server"
import { getAuthBackend } from "@/lib/auth/cloud-backend"
import { writeAuditEvent } from "@/lib/security/audit-log"

export const runtime = "nodejs"

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as { token?: unknown }
    const token = typeof body.token === "string" ? body.token.trim() : ""
    if (!token) return NextResponse.json({ error: "INVALID_TOKEN", message: "The verification link is invalid." }, { status: 400 })

    const userId = await getAuthBackend().verifyEmailToken(token)
    if (!userId) {
      await writeAuditEvent(request, { action: "auth.email_verify.confirm", outcome: "failure", detail: "invalid_or_expired_token" }).catch(() => undefined)
      return NextResponse.json({ error: "INVALID_TOKEN", message: "The verification link is invalid or expired." }, { status: 400 })
    }

    await writeAuditEvent(request, { action: "auth.email_verify.confirm", outcome: "success", actorUserId: userId }).catch(() => undefined)
    return NextResponse.json({ ok: true, message: "Email address verified." })
  } catch (error) {
    console.error("email verification confirm failed", error)
    return NextResponse.json({ error: "SERVER_ERROR", message: "Unable to verify the email right now." }, { status: 500 })
  }
}
