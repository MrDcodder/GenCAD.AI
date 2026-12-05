/**
 * Client for the local FreeCAD / OpenCASCADE conversion service.
 *
 * The service speaks raw binary: the request body is the geometry, the query
 * string carries the formats. Point `NEXT_PUBLIC_CAD_SERVICE_URL` at it, e.g.
 * `http://127.0.0.1:8730`.
 *
 * The service is started automatically with the Next.js server
 * (`instrumentation.ts` → `lib/server/cad-service-autostart.ts`). This client
 * waits out the brief FreeCAD warm-up and retries once.
 *
 * `CAD_SERVICE_FALLBACK_URLS` is optional and kept local-first: the app tries the
 * primary URL first, then each remote fallback in order only if the local service
 * does not answer health checks.
 */

import {
  buildServiceCandidateList,
  normalizeServiceBase,
  parseServiceUrls,
} from "./service-fallback.ts"

export const CAD_SERVICE_URL = (process.env.NEXT_PUBLIC_CAD_SERVICE_URL ?? "").trim()
export const CAD_SERVICE_FALLBACK_URLS = parseServiceUrls(
  process.env.NEXT_PUBLIC_CAD_SERVICE_FALLBACK_URLS ?? process.env.CAD_SERVICE_FALLBACK_URLS,
)
export const CAD_SERVICE_URLS = buildServiceCandidateList([CAD_SERVICE_URL], CAD_SERVICE_FALLBACK_URLS)

export const SERVICE_NOT_CONFIGURED =
  "The FreeCAD conversion service is not configured. Set NEXT_PUBLIC_CAD_SERVICE_URL " +
  "and restart the app."

/**
 * FreeCAD needs roughly 20 seconds to load its OpenCASCADE kernel. A conversion that
 * lands during that window is retried once the service answers /health, so the warm-up
 * is invisible to the user.
 */
const WARMUP_TIMEOUT_MS = 45_000
const POLL_INTERVAL_MS = 500

function convertPathToBase(endpoint: string): string {
  if (!endpoint) return ""
  try {
    const url = new URL(endpoint)
    const pathname = url.pathname.replace(/\/convert\/?$/, "")
    return `${url.origin}${pathname}`
  } catch {
    return endpoint.replace(/\/convert\/?$/, "").split("?")[0].replace(/\/+$/, "")
  }
}

async function waitUntilReady(base: string, timeoutMs: number): Promise<boolean> {
  const deadline = Date.now() + timeoutMs
  while (Date.now() < deadline) {
    try {
      const response = await fetch(`${base}/health`, { signal: AbortSignal.timeout(2500) })
      if (response.ok) return true
    } catch {
      /* still starting */
    }
    await new Promise((resolve) => setTimeout(resolve, POLL_INTERVAL_MS))
  }
  return false
}

export function serviceEndpoint(path: string): string | null {
  if (!CAD_SERVICE_URLS.length) return null
  return `${CAD_SERVICE_URLS[0].replace(/\/+$/, "")}${path}`
}

export class CadServiceError extends Error {
  constructor(message: string) {
    super(message)
    this.name = "CadServiceError"
  }
}

export type ServiceConversion = {
  blob: Blob
  filename: string
  quality: string
  detail: string
}

export type ServiceRequest = {
  target: string
  input: string
  name: string
  source?: string
  bytes: ArrayBuffer | Blob
}

export async function convertWithService(endpoint: string, request: ServiceRequest): Promise<ServiceConversion> {
  const params = new URLSearchParams({
    target: request.target,
    input: request.input,
    name: request.name,
  })
  if (request.source) params.set("source", request.source)

  const baseCandidates = buildServiceCandidateList([normalizeServiceBase(convertPathToBase(endpoint))], CAD_SERVICE_FALLBACK_URLS)
  const candidateEndpoints = baseCandidates.map((base) => `${normalizeServiceBase(base).replace(/\/+$/, "")}/convert?${params.toString()}`)

  let lastError: Error | null = null
  for (const candidate of candidateEndpoints) {
    const post = () =>
      fetch(candidate, {
        method: "POST",
        headers: { "Content-Type": "application/octet-stream" },
        body: request.bytes,
        signal: AbortSignal.timeout(60_000),
      })

    let response: Response
    try {
      response = await post()
    } catch (error) {
      lastError = error instanceof Error ? error : new Error("Unknown CAD conversion error")
      if (candidate === candidateEndpoints[candidateEndpoints.length - 1]) break
      const base = normalizeServiceBase(convertPathToBase(candidate))
      if (!(await waitUntilReady(base, WARMUP_TIMEOUT_MS))) {
        continue
      }
      continue
    }

    if (response.ok) {
      return {
        blob: await response.blob(),
        filename: response.headers.get("X-Cad-Filename") ?? "",
        quality: response.headers.get("X-Cad-Quality") ?? "unknown",
        detail: response.headers.get("X-Cad-Detail") ?? "",
      }
    }

    let detail = `The service returned HTTP ${response.status}.`
    try {
      const body = await response.json()
      if (body && typeof body.error === "string") detail = body.error
    } catch {
      detail = response.statusText || detail
    }
    lastError = new CadServiceError(detail)
  }

  const base = normalizeServiceBase(convertPathToBase(candidateEndpoints[0] ?? endpoint))
  throw new CadServiceError(
    lastError instanceof CadServiceError
      ? lastError.message
      : `Could not reach the FreeCAD conversion service at ${base}. It should start automatically — ` +
          `if it does not, check that FreeCAD is installed and that tools/cad-service/server.py runs.`,
  )
}
