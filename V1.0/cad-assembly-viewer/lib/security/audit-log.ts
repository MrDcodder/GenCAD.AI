import { appendFile, mkdir } from "node:fs/promises"
import path from "node:path"

export type AuditEvent = {
  timestamp: string
  action: string
  outcome: "success" | "failure"
  actorUserId?: string
  targetUserId?: string
  requestId?: string
  ip?: string
  detail?: string
}

function getRequestId(request: Request) {
  return request.headers.get("x-request-id")?.slice(0, 128) ?? crypto.randomUUID()
}

function getClientIp(request: Request) {
  return request.headers.get("x-forwarded-for")?.split(",", 1)[0]?.trim()
    || request.headers.get("x-real-ip")?.trim()
    || "unknown"
}

export async function writeAuditEvent(request: Request, event: Omit<AuditEvent, "timestamp" | "requestId" | "ip"> & Partial<Pick<AuditEvent, "requestId" | "ip">>) {
  const entry: AuditEvent = {
    timestamp: new Date().toISOString(),
    requestId: event.requestId ?? getRequestId(request),
    ip: event.ip ?? getClientIp(request),
    action: event.action,
    outcome: event.outcome,
    actorUserId: event.actorUserId,
    targetUserId: event.targetUserId,
    detail: event.detail,
  }

  const logPath = process.env.GENCAD_AUDIT_LOG_PATH
    || path.join(process.env.CAD_DATA_ROOT || path.join(process.cwd(), "data"), "audit.jsonl")

  await mkdir(path.dirname(logPath), { recursive: true })
  await appendFile(logPath, `${JSON.stringify(entry)}\n`, { encoding: "utf8", mode: 0o600 })
}
