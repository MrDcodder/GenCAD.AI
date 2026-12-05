"use client"

import { useState } from "react"

export function PasswordResetConfirmForm({ token }: { token: string }) {
  const [password, setPassword] = useState("")
  const [confirmPassword, setConfirmPassword] = useState("")
  const [message, setMessage] = useState("")
  const [success, setSuccess] = useState(false)

  const submitReset = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    if (password !== confirmPassword) {
      setMessage("Passwords do not match.")
      return
    }
    try {
      const response = await fetch("/api/auth/password-reset-confirm", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ token, password }),
      })
      const payload = await response.json() as { message?: string }
      setSuccess(response.ok)
      setMessage(payload.message ?? (response.ok ? "Password updated." : "Unable to reset password."))
    } catch {
      setMessage("Unable to reset password right now.")
    }
  }

  return (
    <form className="space-y-4" onSubmit={submitReset}>
      {message && <p role={success ? "status" : "alert"} className="rounded-lg border border-border bg-muted px-3 py-2 text-sm">{message}</p>}
      <div>
        <label className="text-sm font-medium" htmlFor="new-password">New password</label>
        <input id="new-password" type="password" required value={password} onChange={(event) => setPassword(event.target.value)} className="mt-2 w-full rounded-lg border border-border bg-input px-3 py-2.5" />
      </div>
      <div>
        <label className="text-sm font-medium" htmlFor="confirm-password">Confirm password</label>
        <input id="confirm-password" type="password" required value={confirmPassword} onChange={(event) => setConfirmPassword(event.target.value)} className="mt-2 w-full rounded-lg border border-border bg-input px-3 py-2.5" />
      </div>
      <button type="submit" className="h-11 w-full rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground">Update password</button>
    </form>
  )
}
