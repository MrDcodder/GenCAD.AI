import { NextResponse } from "next/server"
import { getAuthBackend } from "@/lib/auth/cloud-backend"
import { writeAuditEvent } from "@/lib/security/audit-log"
import { deliverAccountEmail } from "@/lib/security/delivery-webhook"

export const runtime = "nodejs"

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as { email?: unknown }
    const email = typeof body.email === "string" ? body.email.trim().toLowerCase() : ""

    if (email) {
      const token = await getAuthBackend().createPasswordResetToken(email)
      if (token) {
        await deliverAccountEmail("password_reset", email, token).catch(() => false)
        await writeAuditEvent(request, { action: "auth.password_reset.request", outcome: "success" }).catch(() => undefined)
      }
    }

    return NextResponse.json({ ok: true, message: "If an account exists, password reset instructions will be sent." })
  } catch (error) {
    console.error("password reset request failed", error)
    return NextResponse.json({ ok: true, message: "If an account exists, password reset instructions will be sent." })
  }
}
