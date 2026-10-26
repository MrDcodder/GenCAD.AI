import { NextResponse } from "next/server"
import { attachSessionCookie } from "@/lib/auth/session"
import { createSession, findUserByEmail, toPublicUser, touchUserLogin, verifyPassword } from "@/lib/auth/store"
import type { AuthErrorResponse } from "@/lib/auth/types"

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

    const user = await findUserByEmail(email)
    if (!user || !(await verifyPassword(password, user.passwordSalt, user.passwordHash))) {
      return errorResponse("INVALID_CREDENTIALS", "Email or password is incorrect.", 401)
    }

    const token = await createSession(user.id)
    const updatedUser = (await touchUserLogin(user.id)) ?? user
    const response = NextResponse.json({ user: toPublicUser(updatedUser) })
    return attachSessionCookie(response, token)
  } catch (error) {
    console.error("signin failed", error)
    return errorResponse("SERVER_ERROR", "Unable to sign in right now.", 500)
  }
}
