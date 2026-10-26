import { NextResponse } from "next/server"
import { buildGoogleAuthUrl, createGoogleOAuthState, getGoogleOAuthConfig } from "@/lib/auth/google"

export const runtime = "nodejs"

export async function GET() {
  const config = getGoogleOAuthConfig()
  if (!config) {
    return NextResponse.json(
      { error: "Google OAuth is not configured." },
      { status: 500 },
    )
  }

  const state = createGoogleOAuthState()
  const response = NextResponse.redirect(buildGoogleAuthUrl(state))
  response.cookies.set("google_oauth_state", state, {
    httpOnly: true,
    sameSite: "lax",
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: 10 * 60,
  })

  return response
}
