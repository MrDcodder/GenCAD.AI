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
 */

export const CAD_SERVICE_URL = (process.env.NEXT_PUBLIC_CAD_SERVICE_URL ?? "").trim()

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
  return endpoint.replace(/\/convert\/?$/, "")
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
  if (!CAD_SERVICE_URL) return null
  return `${CAD_SERVICE_URL.replace(/\/+$/, "")}${path}`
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

  const url = `${endpoint}?${params.toString()}`
  const post = () =>
    fetch(url, {
      method: "POST",
      headers: { "Content-Type": "application/octet-stream" },
      body: request.bytes,
    })

  let response: Response
  try {
    response = await post()
  } catch {
    const base = convertPathToBase(endpoint)
    if (!(await waitUntilReady(base, WARMUP_TIMEOUT_MS))) {
      throw new CadServiceError(
        `Could not reach the FreeCAD conversion service at ${base}. It should start automatically — ` +
          `if it does not, check that FreeCAD is installed and that tools/cad-service/server.py runs.`,
      )
    }
    try {
      response = await post()
    } catch {
      throw new CadServiceError(`Lost contact with the FreeCAD service at ${base} during conversion.`)
    }
  }

  if (!response.ok) {
    let detail = `The service returned HTTP ${response.status}.`
    try {
      const body = await response.json()
      if (body && typeof body.error === "string") detail = body.error
    } catch {
      detail = response.statusText || detail
    }
    throw new CadServiceError(detail)
  }

  return {
    blob: await response.blob(),
    filename: response.headers.get("X-Cad-Filename") ?? "",
    quality: response.headers.get("X-Cad-Quality") ?? "unknown",
    detail: response.headers.get("X-Cad-Detail") ?? "",
  }
}
