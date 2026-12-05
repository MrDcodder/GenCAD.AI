import { NextResponse } from "next/server"
import { getAuthBackend } from "@/lib/auth/cloud-backend"
import { writeAuditEvent } from "@/lib/security/audit-log"
import { deliverAccountEmail } from "@/lib/security/delivery-webhook"

export const runtime = "nodejs"

export async function POST(request: Request) {
  try {
    const body = (await request.json()) as { email?: unknown }
    const email = typeof body.email === "string" ? body.email.trim().toLowerCase() : ""
    let token: string | null = null
    if (email) token = await getAuthBackend().createEmailVerificationToken(email)

    if (token) {
      await deliverAccountEmail("email_verification", email, token).catch(() => false)
      await writeAuditEvent(request, { action: "auth.email_verify.request", outcome: "success" }).catch(() => undefined)
    }

    const payload: { ok: true; message: string; token?: string } = {
      ok: true,
      message: "If an account exists, verification instructions will be sent.",
    }
    if (token && process.env.NODE_ENV !== "production") payload.token = token
    return NextResponse.json(payload)
  } catch (error) {
    console.error("email verification request failed", error)
    return NextResponse.json({ ok: true, message: "If an account exists, verification instructions will be sent." })
  }
}
