import assert from "node:assert/strict"
import { mkdtempSync, readFileSync, rmSync } from "node:fs"
import os from "node:os"
import path from "node:path"
import test from "node:test"
import { writeAuditEvent } from "./audit-log.ts"

test("audit log writes a structured JSONL event without payload secrets", async () => {
  const previous = process.env.GENCAD_AUDIT_LOG_PATH
  const temp = mkdtempSync(path.join(os.tmpdir(), "gencad-audit-"))
  const logPath = path.join(temp, "audit.jsonl")
  process.env.GENCAD_AUDIT_LOG_PATH = logPath

  try {
    const request = new Request("https://example.com/api/auth/signin", {
      method: "POST",
      headers: { "x-forwarded-for": "203.0.113.10", "x-request-id": "request-123" },
      body: JSON.stringify({ password: "do-not-log-me" }),
    })

    await writeAuditEvent(request, {
      action: "auth.signin",
      outcome: "failure",
      detail: "invalid_credentials",
    })

    const line = readFileSync(logPath, "utf8").trim()
    const event = JSON.parse(line)
    assert.equal(event.action, "auth.signin")
    assert.equal(event.outcome, "failure")
    assert.equal(event.requestId, "request-123")
    assert.equal(event.ip, "203.0.113.10")
    assert.equal(event.detail, "invalid_credentials")
    assert.equal(typeof event.timestamp, "string")
    assert.equal(line.includes("do-not-log-me"), false)
  } finally {
    if (previous === undefined) delete process.env.GENCAD_AUDIT_LOG_PATH
    else process.env.GENCAD_AUDIT_LOG_PATH = previous
    rmSync(temp, { recursive: true, force: true })
  }
})
