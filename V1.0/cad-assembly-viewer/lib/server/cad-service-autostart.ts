import { spawn, spawnSync, type ChildProcess } from "node:child_process"
import { existsSync } from "node:fs"
import path from "node:path"

/**
 * Starts the FreeCAD conversion service alongside the Next.js server, so `pnpm dev`
 * and `pnpm start` are all that is needed.
 *
 * FreeCAD takes roughly 20 seconds to load its OpenCASCADE kernel, and `register()`
 * must finish before the server serves requests, so the child is spawned without
 * waiting for it. The client polls `/health` and retries if a conversion lands
 * during that warm-up window.
 */

const DEFAULT_SERVICE_URL = "http://127.0.0.1:8730"
const SERVER_SCRIPT = path.join("tools", "cad-service", "server.py")
const READY_LOG_LIMIT = 4000

const SYSTEM_ENV_KEYS = [
  "PATH",
  "SystemRoot",
  "SystemDrive",
  "windir",
  "COMSPEC",
  "PATHEXT",
  "TEMP",
  "TMP",
  "USERPROFILE",
  "APPDATA",
  "LOCALAPPDATA",
  "ProgramData",
  "ProgramFiles",
  "ProgramFiles(x86)",
  "ProgramW6432",
  "CommonProgramFiles",
  "HOMEDRIVE",
  "HOMEPATH",
  "NUMBER_OF_PROCESSORS",
  "PROCESSOR_ARCHITECTURE",
  "FREECAD_USER_HOME",
  "CAD_SERVICE_BIND_HOST",
  "CAD_SERVICE_ALLOWED_ORIGINS",
]

export type CadServiceState = "disabled" | "starting" | "ready" | "failed"

type Status = {
  state: CadServiceState
  managed: boolean
  detail: string
  freecad: string | null
}

let child: ChildProcess | null = null
let status: Status = { state: "disabled", managed: false, detail: "Not started yet.", freecad: null }
let shuttingDown = false

function log(message: string) {
  console.log(`[cad-service] ${message}`)
}

export function serviceBaseUrl(): string {
  const configured =
    process.env.CAD_SERVICE_URL || process.env.NEXT_PUBLIC_CAD_SERVICE_URL || DEFAULT_SERVICE_URL
  return configured.trim().replace(/\/+$/, "")
}

function servicePort(base: string): string {
  try {
    const url = new URL(base)
    if (url.port) return url.port
    return url.protocol === "https:" ? "443" : "80"
  } catch {
    return "8730"
  }
}

/** Resolve FreeCADCmd.exe from the override, the usual install locations, or PATH. */
function resolveExecutable(): string {
  const override = process.env.FREECAD_CMD?.trim()
  if (override) return override

  const roots = [
    process.env["ProgramFiles"],
    process.env["ProgramW6432"],
    process.env["ProgramFiles(x86)"],
    "C:\\Program Files",
  ].filter((root): root is string => Boolean(root))

  const versions = ["FreeCAD 1.1", "FreeCAD 1.0", "FreeCAD 0.21", "FreeCAD 0.20"]
  for (const root of roots) {
    for (const version of versions) {
      const candidate = path.join(root, version, "bin", "FreeCADCmd.exe")
      if (existsSync(candidate)) return candidate
    }
  }
  return "FreeCADCmd.exe"
}

async function probe(base: string, timeoutMs: number): Promise<{ ok: boolean; freecad: string | null }> {
  try {
    const response = await fetch(`${base}/health`, { signal: AbortSignal.timeout(timeoutMs) })
    if (!response.ok) return { ok: false, freecad: null }
    const body = (await response.json()) as { freecad?: string }
    return { ok: true, freecad: body.freecad ?? null }
  } catch {
    return { ok: false, freecad: null }
  }
}

function stopChild() {
  const pid = child?.pid
  child = null
  if (!pid) return

  if (process.platform === "win32") {
    // FreeCADCmd may hold child processes, so take the whole tree down.
    spawnSync("taskkill", ["/PID", String(pid), "/T", "/F"], { windowsHide: true, stdio: "ignore" })
  } else {
    try {
      process.kill(-pid, "SIGTERM")
    } catch {
      try {
        process.kill(pid, "SIGTERM")
      } catch {
        /* already gone */
      }
    }
  }
}

function registerShutdownHandlers() {
  if (shuttingDown) return
  shuttingDown = true

  const onExit = () => stopChild()
  process.once("exit", onExit)
  for (const signal of ["SIGINT", "SIGTERM", "SIGHUP"] as const) {
    process.once(signal, () => {
      stopChild()
      process.exit(0)
    })
  }
  if (process.platform === "win32") {
    process.once("SIGBREAK", () => {
      stopChild()
      process.exit(0)
    })
  }
}

export async function startCadService(): Promise<void> {
  if (process.env.CAD_SERVICE_AUTOSTART === "0") {
    status = { state: "disabled", managed: false, detail: "Autostart disabled by CAD_SERVICE_AUTOSTART=0.", freecad: null }
    log("autostart disabled (CAD_SERVICE_AUTOSTART=0)")
    return
  }

  if (child) return

  const base = serviceBaseUrl()
  const executable = resolveExecutable()
  const script = path.join(process.cwd(), SERVER_SCRIPT)

  if (!existsSync(script)) {
    status = { state: "failed", managed: false, detail: `Service script not found at ${script}.`, freecad: null }
    log(status.detail)
    return
  }

  const existing = await probe(base, 1500)
  if (existing.ok) {
    status = { state: "ready", managed: false, detail: "An instance was already listening.", freecad: existing.freecad }
    log(`already running on ${base} (FreeCAD ${existing.freecad ?? "unknown"}) — not starting another`)
    registerShutdownHandlers()
    return
  }

  const env: NodeJS.ProcessEnv = { NODE_ENV: process.env.NODE_ENV ?? "production", CAD_SERVICE_PORT: servicePort(base) }
  for (const key of SYSTEM_ENV_KEYS) {
    const value = process.env[key]
    if (value) env[key] = value
  }

  log(`starting FreeCAD from ${executable}`)
  let proc: ChildProcess
  try {
    proc = spawn(executable, [SERVER_SCRIPT], {
      cwd: process.cwd(),
      env,
      windowsHide: true,
      stdio: ["ignore", "pipe", "pipe"],
    })
  } catch (error) {
    status = { state: "failed", managed: false, detail: `Could not launch FreeCAD: ${(error as Error).message}`, freecad: null }
    log(status.detail)
    return
  }
  child = proc

  let recent = ""
  const collect = (chunk: Buffer) => {
    const text = chunk.toString().trim()
    if (!text) return
    recent = `${recent}\n${text}`.slice(-READY_LOG_LIMIT)
  }
  proc.stdout?.on("data", collect)
  proc.stderr?.on("data", collect)

  proc.on("error", (error) => {
    child = null
    status = {
      state: "failed",
      managed: false,
      detail: `Could not launch ${executable}: ${error.message}. Set FREECAD_CMD if FreeCAD is installed elsewhere.`,
      freecad: null,
    }
    log(status.detail)
  })

  proc.on("exit", (code) => {
    const wasManaged = status.managed
    child = null
    if (wasManaged && status.state !== "ready") {
      status = { state: "failed", managed: false, detail: `FreeCAD exited with code ${code}.${recent}`, freecad: null }
      log(status.detail)
    }
  })

  status = { state: "starting", managed: true, detail: `FreeCAD is loading its kernel on ${base}.`, freecad: null }
  registerShutdownHandlers()

  // Report readiness in the background; do not block the Next.js server.
  void (async () => {
    const deadline = Date.now() + 90_000
    while (Date.now() < deadline) {
      if (!child || child.exitCode !== null) return
      const ready = await probe(base, 2000)
      if (ready.ok) {
        status = { state: "ready", managed: true, detail: `Ready on ${base}.`, freecad: ready.freecad }
        log(`ready on ${base} (FreeCAD ${ready.freecad ?? "unknown"})`)
        return
      }
      await new Promise((resolve) => setTimeout(resolve, 1000))
    }
    if (status.state === "starting") {
      status = { state: "failed", managed: true, detail: `FreeCAD did not become ready within 90s.${recent}`, freecad: null }
      log(status.detail)
    }
  })()
}

export function getCadServiceStatus(): Status {
  return status
}
