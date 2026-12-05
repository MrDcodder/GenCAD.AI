"use client"

import { createContext, useContext, useEffect, useMemo, useState } from "react"
import type { PublicUser } from "@/lib/auth/types"

type AuthContextValue = {
  user: PublicUser | null
  isLoading: boolean
  signOut: () => Promise<void>
  signOutEverywhere: () => Promise<void>
}

const AuthContext = createContext<AuthContextValue | null>(null)

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<PublicUser | null>(null)
  const [isLoading, setIsLoading] = useState(true)

  useEffect(() => {
    let active = true

    fetch("/api/auth/me", { credentials: "include" })
      .then(async (response) => {
        if (!response.ok) return null
        return (await response.json()) as { user: PublicUser | null }
      })
      .then((payload) => {
        if (active) setUser(payload?.user ?? null)
      })
      .catch(() => {
        if (active) setUser(null)
      })
      .finally(() => {
        if (active) setIsLoading(false)
      })

    return () => {
      active = false
    }
  }, [])

  const value = useMemo<AuthContextValue>(
    () => ({
      user,
      isLoading,
      signOut: async () => {
        await fetch("/api/auth/logout", { method: "POST", credentials: "include" })
        window.location.assign("/signin")
      },
      signOutEverywhere: async () => {
        await fetch("/api/auth/logout-all", { method: "POST", credentials: "include" })
        window.location.assign("/signin")
      },
    }),
    [isLoading, user],
  )

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>
}

export function useAuth() {
  const context = useContext(AuthContext)
  if (!context) throw new Error("useAuth must be used within AuthProvider")
  return context
}
