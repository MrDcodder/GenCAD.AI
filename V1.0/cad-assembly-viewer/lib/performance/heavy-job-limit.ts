import { createHash } from "node:crypto"
import path from "node:path"
import { DatabaseSync } from "node:sqlite"
import { Pool } from "pg"

const WINDOW_MS = 60_000
const LIMIT = 6

function normalizeKey(key: string) {
  return createHash("sha256").update(key).digest("hex")
}

export type HeavyJobLimit = {
  allowed: boolean
  retryAfterSeconds: number
  remaining: number
}

export async function checkHeavyJobLimit(key: string, now = Date.now()): Promise<HeavyJobLimit> {
  const keyHash = normalizeKey(key)

  if (process.env.GENCAD_AUTH_BACKEND === "postgres") {
    const pool = new Pool({ connectionString: process.env.DATABASE_URL })
    try {
      await pool.query(`
        CREATE TABLE IF NOT EXISTS gencad_heavy_job_limits (
          key_hash TEXT PRIMARY KEY,
          window_started_at TIMESTAMPTZ NOT NULL,
          request_count INTEGER NOT NULL
        );
      `)
      const client = await pool.connect()
      try {
        await client.query("BEGIN")
        const result = await client.query<{
          window_started_at: Date
          request_count: number
        }>("SELECT window_started_at, request_count FROM gencad_heavy_job_limits WHERE key_hash = $1 FOR UPDATE", [keyHash])
        const row = result.rows[0]

        if (!row) {
          await client.query(
            "INSERT INTO gencad_heavy_job_limits (key_hash, window_started_at, request_count) VALUES ($1, to_timestamp($2 / 1000.0), 1)",
            [keyHash, now],
          )
          await client.query("COMMIT")
          return { allowed: true, retryAfterSeconds: 0, remaining: LIMIT - 1 }
        }

        const startedAt = new Date(row.window_started_at).getTime()
        const elapsed = now - startedAt
        if (elapsed >= WINDOW_MS) {
          await client.query(
            "UPDATE gencad_heavy_job_limits SET window_started_at = to_timestamp($2 / 1000.0), request_count = 1 WHERE key_hash = $1",
            [keyHash, now],
          )
          await client.query("COMMIT")
          return { allowed: true, retryAfterSeconds: 0, remaining: LIMIT - 1 }
        }

        if (row.request_count >= LIMIT) {
          await client.query("COMMIT")
          return {
            allowed: false,
            retryAfterSeconds: Math.max(1, Math.ceil((WINDOW_MS - elapsed) / 1000)),
            remaining: 0,
          }
        }

        await client.query(
          "UPDATE gencad_heavy_job_limits SET request_count = request_count + 1 WHERE key_hash = $1",
          [keyHash],
        )
        await client.query("COMMIT")
        return { allowed: true, retryAfterSeconds: 0, remaining: LIMIT - row.request_count - 1 }
      } catch (error) {
        await client.query("ROLLBACK")
        throw error
      } finally {
        client.release()
      }
    } finally {
      await pool.end()
    }
  }

  const dataRoot = process.env.CAD_DATA_ROOT || path.join(process.cwd(), "data")
  const db = new DatabaseSync(path.join(dataRoot, "auth", "auth.sqlite"))
  try {
    db.exec(`CREATE TABLE IF NOT EXISTS heavy_job_limits (
      keyHash TEXT PRIMARY KEY,
      windowStartedAt INTEGER NOT NULL,
      requestCount INTEGER NOT NULL
    )`)
    const row = db.prepare("SELECT windowStartedAt, requestCount FROM heavy_job_limits WHERE keyHash = ?").get(keyHash) as
      | { windowStartedAt: number; requestCount: number }
      | undefined

    if (!row || now - row.windowStartedAt >= WINDOW_MS) {
      db.prepare(`
        INSERT INTO heavy_job_limits (keyHash, windowStartedAt, requestCount)
        VALUES (?, ?, 1)
        ON CONFLICT(keyHash) DO UPDATE SET windowStartedAt = excluded.windowStartedAt, requestCount = 1
      `).run(keyHash, now)
      return { allowed: true, retryAfterSeconds: 0, remaining: LIMIT - 1 }
    }

    if (row.requestCount >= LIMIT) {
      const retryAfterSeconds = Math.max(1, Math.ceil((WINDOW_MS - (now - row.windowStartedAt)) / 1000))
      return { allowed: false, retryAfterSeconds, remaining: 0 }
    }

    db.prepare("UPDATE heavy_job_limits SET requestCount = requestCount + 1 WHERE keyHash = ?").run(keyHash)
    return { allowed: true, retryAfterSeconds: 0, remaining: LIMIT - row.requestCount - 1 }
  } finally {
    db.close()
  }
}
