"use client"

import { useState } from "react"

export function PasswordResetForm() {
  const [email, setEmail] = useState("")
  const [message, setMessage] = useState("")
  const [isSubmitting, setIsSubmitting] = useState(false)

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    setIsSubmitting(true)
    setMessage("")
    try {
      const response = await fetch("/api/auth/password-reset-request", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ email }),
      })
      const payload = await response.json() as { message?: string }
      setMessage(payload.message ?? "If an account exists, password reset instructions will be sent.")
    } catch {
      setMessage("Unable to request a password reset right now.")
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <form className="space-y-4" onSubmit={handleSubmit}>
      {message && <p role="status" className="rounded-lg border border-border bg-muted px-3 py-2 text-sm text-foreground">{message}</p>}
      <div>
        <label className="text-sm font-medium text-foreground" htmlFor="reset-email">Email address</label>
        <input
          id="reset-email"
          name="email"
          type="email"
          required
          value={email}
          onChange={(event) => setEmail(event.target.value)}
          className="mt-2 w-full rounded-lg border border-border bg-input px-3 py-2.5 text-sm outline-none focus:border-primary focus:ring-2 focus:ring-primary/20"
        />
      </div>
      <button type="submit" disabled={isSubmitting} className="h-11 w-full rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground disabled:opacity-60">
        {isSubmitting ? "Submitting..." : "Request reset"}
      </button>
    </form>
  )
}
