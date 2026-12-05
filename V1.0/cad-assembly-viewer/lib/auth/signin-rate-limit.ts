type Attempt = {
  failures: number
  retryAt: number
}

const attempts = new Map<string, Attempt>()

export function normalizeAuthRateLimitKey(email: string, ip: string) {
  return `${ip}:${email.trim().toLowerCase()}`
}

export function getAuthRateLimit(request: Request, email: string) {
  const ip = request.headers.get("x-forwarded-for")?.split(",", 1)[0]?.trim()
    || request.headers.get("x-real-ip")?.trim()
    || "unknown"
  return normalizeAuthRateLimitKey(email, ip)
}

export function checkSigninLimit(key: string, now = Date.now()) {
  const attempt = attempts.get(key)
  if (!attempt) return { blocked: false, retryAfterSeconds: 0 }

  if (attempt.retryAt > now) {
    return {
      blocked: true,
      retryAfterSeconds: Math.max(1, Math.ceil((attempt.retryAt - now) / 1000)),
    }
  }

  if (attempt.failures >= 5) {
    attempts.delete(key)
  }
  return { blocked: false, retryAfterSeconds: 0 }
}

export function recordSigninFailure(key: string, now = Date.now()) {
  const attempt = attempts.get(key)
  const failures = (attempt?.failures ?? 0) + 1

  if (failures >= 5) {
    attempts.set(key, { failures, retryAt: now + 15 * 60 * 1000 })
  } else {
    attempts.set(key, { failures, retryAt: now })
  }
}

export function clearSigninFailures(key: string) {
  attempts.delete(key)
}

export function resetSigninRateLimitForTests() {
  attempts.clear()
}
