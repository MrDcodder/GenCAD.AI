import { randomBytes } from "node:crypto"

export type GoogleOAuthConfig = {
  clientId: string
  clientSecret: string
  redirectUri: string
}

function normalizeAppOrigin(rawValue?: string) {
  const value = rawValue?.trim() || "http://localhost:3000"

  try {
    const url = new URL(value)
    return url.origin
  } catch {
    return "http://localhost:3000"
  }
}

export function assertGoogleOAuthConfig(): GoogleOAuthConfig {
  const clientId = process.env.GOOGLE_CLIENT_ID?.trim()
  const clientSecret = process.env.GOOGLE_CLIENT_SECRET?.trim()
  const redirectUri =
    process.env.GOOGLE_REDIRECT_URI?.trim() ||
    `${normalizeAppOrigin(process.env.NEXT_PUBLIC_APP_URL)}/api/auth/google/callback`

  if (!clientId || !clientSecret) {
    throw new Error("Google OAuth is not configured.")
  }

  try {
    new URL(redirectUri)
  } catch {
    throw new Error("Google OAuth redirect URL is invalid.")
  }

  return { clientId, clientSecret, redirectUri }
}

export function getGoogleOAuthConfig(): GoogleOAuthConfig | null {
  try {
    return assertGoogleOAuthConfig()
  } catch {
    return null
  }
}

export function buildGoogleAuthUrl(state: string) {
  const config = assertGoogleOAuthConfig()

  const params = new URLSearchParams({
    client_id: config.clientId,
    redirect_uri: config.redirectUri,
    response_type: "code",
    scope: "openid email profile",
    access_type: "offline",
    prompt: "consent",
    state,
  })

  return `https://accounts.google.com/o/oauth2/v2/auth?${params.toString()}`
}

export function createGoogleOAuthState() {
  return randomBytes(16).toString("hex")
}
