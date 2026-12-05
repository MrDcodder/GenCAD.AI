export async function deliverAccountEmail(kind: "password_reset" | "email_verification", email: string, token: string) {
  const webhook = process.env.GENCAD_ACCOUNT_EMAIL_WEBHOOK_URL?.trim()
  if (!webhook) return false

  const secret = process.env.GENCAD_ACCOUNT_EMAIL_WEBHOOK_SECRET?.trim()
  const response = await fetch(webhook, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      ...(secret ? { Authorization: `Bearer ${secret}` } : {}),
    },
    body: JSON.stringify({ kind, email, token }),
    signal: AbortSignal.timeout(10_000),
  })
  return response.ok
}
