import { NextResponse } from "next/server"
import { attachSessionCookie } from "@/lib/auth/session"
import { getAuthBackend } from "@/lib/auth/cloud-backend"
import { getAuthRateLimit } from "@/lib/auth/signin-rate-limit"
import { checkDistributedSigninLimit, clearDistributedSigninFailures, recordDistributedSigninFailure } from "@/lib/auth/distributed-lockout"
import type { AuthErrorResponse } from "@/lib/auth/types"
import { writeAuditEvent } from "@/lib/security/audit-log"

export const runtime = "nodejs"

function errorResponse(error: AuthErrorResponse["error"], message: string, status: number) {
  return NextResponse.json<AuthErrorResponse>({ error, message }, { status })
}

export async function POST(request: Request) {
  try {
    const formData = await request.formData()
    const email = String(formData.get("email") ?? "").trim()
    const password = String(formData.get("password") ?? "")
    if (!email || !password) {
      return errorResponse("INVALID_FIELDS", "Enter your email and password.", 400)
    }

    const limitKey = getAuthRateLimit(request, email)
    const limit = await checkDistributedSigninLimit(limitKey)
    if (limit.blocked) {
      const response = errorResponse("RATE_LIMITED", "Too many sign-in attempts. Try again later.", 429)
      response.headers.set("Retry-After", String(limit.retryAfterSeconds))
      return response
    }

    const backend = getAuthBackend()
    const user = await backend.verifyCredentials(email, password)
    if (!user) {
      await recordDistributedSigninFailure(limitKey)
      await writeAuditEvent(request, { action: "auth.signin", outcome: "failure", detail: "invalid_credentials" }).catch(() => undefined)
      return errorResponse("INVALID_CREDENTIALS", "Email or password is incorrect.", 401)
    }

    if (process.env.GENCAD_REQUIRE_EMAIL_VERIFIED === "1" && user.emailVerified !== true) {
      await writeAuditEvent(request, { action: "auth.signin", outcome: "failure", actorUserId: user.id, detail: "email_not_verified" }).catch(() => undefined)
      return errorResponse("EMAIL_NOT_VERIFIED", "Verify your email address before signing in.", 403)
    }

    await clearDistributedSigninFailures(limitKey)
    const token = await backend.createSession(user.id)
    await writeAuditEvent(request, { action: "auth.signin", outcome: "success", actorUserId: user.id }).catch(() => undefined)
    const updatedUser = (await backend.touchLogin(user.id)) ?? user
    const publicUser = await backend.getPublicUserById(updatedUser.id)
    const response = NextResponse.json({ user: publicUser })
    return attachSessionCookie(response, token)
  } catch (error) {
    console.error("signin failed", error)
    return errorResponse("SERVER_ERROR", "Unable to sign in right now.", 500)
  }
}
