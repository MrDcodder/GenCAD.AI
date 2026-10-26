"use client"

import Link from "next/link"
import { useState } from "react"
import { CircleUserRound, Eye, EyeOff, LoaderCircle } from "lucide-react"
import { Tip } from "@/components/ui/tooltip"
import { AuthShell } from "./auth-shell"

const inputClass =
  "mt-2 w-full rounded-lg border border-border bg-input px-3 py-2.5 text-sm outline-none transition-colors placeholder:text-muted-foreground focus:border-primary focus:ring-2 focus:ring-primary/20"

export function SigninForm() {
  const [error, setError] = useState("")
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [showPassword, setShowPassword] = useState(false)

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = event.currentTarget
    const formData = new FormData(form)
    setError("")
    setIsSubmitting(true)

    try {
      const response = await fetch("/api/auth/signin", {
        method: "POST",
        body: formData,
        credentials: "include",
      })
      const payload = (await response.json()) as { message?: string }
      if (!response.ok) {
        setError(payload.message ?? "Unable to sign in.")
        return
      }
      window.location.assign("/chat")
    } catch {
      setError("Unable to sign in right now.")
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <AuthShell
      eyebrow="Welcome back"
      title="Sign in to continue"
      description="Your workspace is ready when you are."
      footer={
        <>
          New here?{" "}
          <Link href="/signup" className="font-medium text-primary hover:underline">
            Create an account
          </Link>
        </>
      }
    >
      <form className="space-y-4" onSubmit={handleSubmit} noValidate>
        {error && (
          <p role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
            {error}
          </p>
        )}
        <div>
          <label className="text-sm font-medium text-foreground" htmlFor="email">Email address</label>
          <input id="email" name="email" type="email" autoComplete="email" required className={inputClass} />
        </div>
        <div>
          <label className="text-sm font-medium text-foreground" htmlFor="password">Password</label>
          <div className="relative">
            <input id="password" name="password" type={showPassword ? "text" : "password"} autoComplete="current-password" required className={`${inputClass} pr-10`} />
            <Tip label={showPassword ? "Hide password" : "Show password"} side="left">
              <button type="button" onClick={() => setShowPassword((value) => !value)} className="absolute right-2 top-1/2 mt-1 -translate-y-1/2 rounded p-1 text-muted-foreground hover:text-foreground">
                {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
              </button>
            </Tip>
          </div>
        </div>
        <div className="space-y-3 pt-1">
          <Tip label="Sign in to your workspace" side="top">
            <button type="submit" disabled={isSubmitting} className="flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 disabled:cursor-not-allowed disabled:opacity-60">
              {isSubmitting && <LoaderCircle className="h-4 w-4 animate-spin" />}
              {isSubmitting ? "Signing in..." : "Sign in"}
            </button>
          </Tip>

          <button
            type="button"
            onClick={() => window.location.assign("/api/auth/google/start")}
            className="flex h-11 w-full items-center justify-center gap-2 rounded-lg border border-border bg-background px-4 text-sm font-semibold text-foreground transition-colors hover:bg-accent"
          >
            <CircleUserRound className="h-4 w-4" />
            Continue with Google
          </button>
        </div>
      </form>
    </AuthShell>
  )
}
