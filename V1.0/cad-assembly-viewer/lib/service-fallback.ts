export function parseServiceUrls(value?: string | null): string[] {
  if (!value) return []

  return Array.from(
    new Set(
      value
        .split(",")
        .map((entry) => entry.trim())
        .filter(Boolean)
        .map((entry) => entry.replace(/\/+$/, "")),
    ),
  )
}

export function buildServiceCandidateList(primary: Array<string | undefined | null>, fallback: string[] = []): string[] {
  const ordered = [...primary.filter((value): value is string => Boolean(value && value.trim())), fallback]

  const unique = new Set<string>()
  const result: string[] = []

  for (const item of ordered.flat()) {
    const trimmed = item.trim().replace(/\/+$/, "")
    if (!trimmed || unique.has(trimmed)) continue
    unique.add(trimmed)
    result.push(trimmed)
  }

  return result
}

export async function fetchWithTimeout(input: string | URL | Request, init: RequestInit = {}, timeoutMs = 30_000): Promise<Response> {
  return fetch(input, {
    ...init,
    signal: AbortSignal.timeout(timeoutMs),
  })
}

export async function probeServiceHealth(base: string, timeoutMs = 1500): Promise<boolean> {
  const url = normalizeServiceBase(base)
  if (!url) return false

  try {
    const response = await fetch(`${url}/health`, {
      method: "GET",
      cache: "no-store",
      signal: AbortSignal.timeout(timeoutMs),
    })
    return response.ok
  } catch {
    return false
  }
}

export function normalizeServiceBase(base: string): string {
  if (!base) return ""
  const raw = base.trim().replace(/\/+$/, "")
  if (!raw) return ""
  try {
    const url = new URL(raw)
    return `${url.origin}${url.pathname.replace(/\/+$/, "")}`
  } catch {
    return raw
  }
}
