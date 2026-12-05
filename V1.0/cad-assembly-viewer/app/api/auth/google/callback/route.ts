import { randomUUID } from "node:crypto"
import { cookies } from "next/headers"
import { NextResponse } from "next/server"
import { attachSessionCookie } from "@/lib/auth/session"
import { getAuthBackend } from "@/lib/auth/cloud-backend"
import { getGoogleOAuthConfig } from "@/lib/auth/google"

export const runtime = "nodejs"

function getGoogleStateFromRequest(request: Request) {
  const rawCookie = request.headers.get("cookie") ?? ""
  const cookieValue = rawCookie
    .split(";")
    .map((entry) => entry.trim())
    .find((entry) => entry.startsWith("google_oauth_state="))
    ?.split("=")
    .slice(1)
    .join("=")

  if (cookieValue) return cookieValue

  return null
}

export async function GET(request: Request) {
  const url = new URL(request.url)
  const code = url.searchParams.get("code")
  const state = url.searchParams.get("state")
  const cookieState = (await cookies()).get("google_oauth_state")?.value ?? getGoogleStateFromRequest(request)

  if (!code || !state || !cookieState || state !== cookieState) {
    console.warn("Google OAuth state mismatch", {
      receivedState: state ?? null,
      cookieState: cookieState ?? null,
      hasCode: Boolean(code),
      hasCookieHeader: Boolean(request.headers.get("cookie")),
    })
    return NextResponse.redirect(new URL("/signin?error=oauth_invalid_state", url.origin))
  }

  const config = getGoogleOAuthConfig()
  if (!config) {
    return NextResponse.redirect(new URL("/signin?error=oauth_not_configured", url.origin))
  }

  try {
    const tokenResponse = await fetch("https://oauth2.googleapis.com/token", {
      method: "POST",
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
      body: new URLSearchParams({
        code,
        client_id: config.clientId,
        client_secret: config.clientSecret,
        redirect_uri: config.redirectUri,
        grant_type: "authorization_code",
      }),
    })

    if (!tokenResponse.ok) {
      const text = await tokenResponse.text()
      console.error("Google token exchange failed", text)
      return NextResponse.redirect(new URL("/signin?error=oauth_token_failed", url.origin))
    }

    const tokenPayload = (await tokenResponse.json()) as {
      access_token?: string
      id_token?: string
    }
    const accessToken = tokenPayload.access_token

    if (!accessToken) {
      return NextResponse.redirect(new URL("/signin?error=oauth_no_token", url.origin))
    }

    const profileResponse = await fetch("https://openidconnect.googleapis.com/v1/userinfo", {
      headers: { Authorization: `Bearer ${accessToken}` },
    })

    if (!profileResponse.ok) {
      const text = await profileResponse.text()
      console.error("Google profile fetch failed", text)
      return NextResponse.redirect(new URL("/signin?error=oauth_profile_failed", url.origin))
    }

    const profile = (await profileResponse.json()) as {
      email?: string
      given_name?: string
      family_name?: string
      picture?: string
      name?: string
    }

    const email = profile.email?.trim().toLowerCase()
    if (!email) {
      return NextResponse.redirect(new URL("/signin?error=oauth_no_email", url.origin))
    }

    const backend = getAuthBackend()
    let user = await backend.getUserByEmail(email)
    if (!user) {
      const created = await backend.createUser({
        firstName: profile.given_name?.trim() || profile.name?.split(" ")[0]?.trim() || "Google",
        lastName: profile.family_name?.trim() || profile.name?.split(" ").slice(1).join(" ") || "User",
        dateOfBirth: "2000-01-01",
        email,
        password: `${randomUUID()}Aa1!`,
        declarationAccepted: true,
        emailVerified: true,
        profilePicture: null,
      })

      if ("error" in created) {
        return NextResponse.redirect(new URL("/signin?error=oauth_user_create_failed", url.origin))
      }

      user = created.user
    }

    const sessionToken = await backend.createSession(user.id)
    await backend.touchLogin(user.id)
    const response = NextResponse.redirect(new URL("/chat", url.origin))
    response.cookies.set("google_oauth_state", "", {
      httpOnly: true,
      sameSite: "lax",
      secure: process.env.NODE_ENV === "production",
      path: "/",
      maxAge: 0,
    })
    return attachSessionCookie(response, sessionToken)
  } catch (error) {
    console.error("Google OAuth callback failed", error)
    return NextResponse.redirect(new URL("/signin?error=oauth_callback_failed", url.origin))
  }
}
