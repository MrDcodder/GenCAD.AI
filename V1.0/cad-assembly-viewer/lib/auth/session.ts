import { cookies } from "next/headers"
import { redirect } from "next/navigation"
import type { NextResponse } from "next/server"
import { getAuthBackend } from "./cloud-backend"
import type { PublicUser, StoredUser } from "./types"

export const SESSION_COOKIE = "cad_session"
const SESSION_MAX_AGE = 7 * 24 * 60 * 60

export function sessionCookieOptions() {
  return {
    httpOnly: true,
    sameSite: "lax" as const,
    secure: process.env.NODE_ENV === "production",
    path: "/",
    maxAge: SESSION_MAX_AGE,
  }
}

export async function getSessionToken() {
  const cookieStore = await cookies()
  return cookieStore.get(SESSION_COOKIE)?.value
}

export async function getCurrentUser(): Promise<PublicUser | null> {
  const token = await getSessionToken()
  const user = await getAuthBackend().getUserBySessionToken(token)
  return user ? getAuthBackend().getPublicUserById(user.id) : null
}

export async function getCurrentUserRecord(): Promise<StoredUser | null> {
  const token = await getSessionToken()
  return getAuthBackend().getUserBySessionToken(token)
}

export async function requireUser() {
  const user = await getCurrentUser()
  if (!user) redirect("/signin")
  return user
}

export async function isAdmin() {
  const user = await getCurrentUser()
  return user?.role === "admin"
}

export async function requireAdmin() {
  const user = await requireUser()
  if (user.role !== "admin") redirect("/chat")
  return user
}

export function attachSessionCookie(response: NextResponse, token: string) {
  response.cookies.set(SESSION_COOKIE, token, sessionCookieOptions())
  return response
}

export function clearSessionCookie(response: NextResponse) {
  response.cookies.set(SESSION_COOKIE, "", { ...sessionCookieOptions(), maxAge: 0 })
  return response
}
