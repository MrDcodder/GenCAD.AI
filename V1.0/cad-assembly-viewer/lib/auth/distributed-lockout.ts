import { createHash } from "node:crypto"
import path from "node:path"
import { mkdirSync } from "node:fs"
import { DatabaseSync } from "node:sqlite"
import { Pool } from "pg"

const LOCKOUT_FAILURES = 5
const LOCKOUT_MS = 15 * 60 * 1000

function normalizeKey(key: string) {
  return createHash("sha256").update(key).digest("hex")
}

async function usePostgres<T>(action: (pool: Pool) => Promise<T>): Promise<T> {
  const pool = new Pool({ connectionString: process.env.DATABASE_URL })
  try {
    await pool.query(`
      CREATE TABLE IF NOT EXISTS gencad_signin_attempts (
        key_hash TEXT PRIMARY KEY,
        failures INTEGER NOT NULL,
        retry_at TIMESTAMPTZ
      );
    `)
    return await action(pool)
  } finally {
    await pool.end()
  }
}

async function useSqlite<T>(action: (db: DatabaseSync) => T): Promise<T> {
  const dataRoot = process.env.CAD_DATA_ROOT || path.join(process.cwd(), "data")
  const authDirectory = path.join(dataRoot, "auth")
  mkdirSync(authDirectory, { recursive: true })
  const db = new DatabaseSync(path.join(authDirectory, "auth.sqlite"))
  try {
    db.exec(`CREATE TABLE IF NOT EXISTS signin_attempts (
      keyHash TEXT PRIMARY KEY,
      failures INTEGER NOT NULL,
      retryAt TEXT
    )`)
    return action(db)
  } finally {
    db.close()
  }
}

export async function checkDistributedSigninLimit(key: string, now = Date.now()) {
  const keyHash = normalizeKey(key)
  if (process.env.GENCAD_AUTH_BACKEND === "postgres") {
    return usePostgres(async (pool) => {
      const result = await pool.query<{ failures: number; retry_at: Date | string | null }>(
        "SELECT failures, retry_at FROM gencad_signin_attempts WHERE key_hash = $1",
        [keyHash],
      )
      const row = result.rows[0]
      if (!row) return { blocked: false, retryAfterSeconds: 0 }
      const retryAt = row.retry_at ? new Date(row.retry_at).getTime() : 0
      if (retryAt > now) return { blocked: true, retryAfterSeconds: Math.max(1, Math.ceil((retryAt - now) / 1000)) }
      if (row.failures >= LOCKOUT_FAILURES) {
        await pool.query("DELETE FROM gencad_signin_attempts WHERE key_hash = $1", [keyHash])
      }
      return { blocked: false, retryAfterSeconds: 0 }
    })
  }

  return useSqlite((db) => {
    const row = db.prepare("SELECT failures, retryAt FROM signin_attempts WHERE keyHash = ?").get(keyHash) as
      | { failures: number; retryAt: string | null }
      | undefined
    if (!row) return { blocked: false, retryAfterSeconds: 0 }
    const retryAt = row.retryAt ? new Date(row.retryAt).getTime() : 0
    if (retryAt > now) return { blocked: true, retryAfterSeconds: Math.max(1, Math.ceil((retryAt - now) / 1000)) }
    if (row.failures >= LOCKOUT_FAILURES) db.prepare("DELETE FROM signin_attempts WHERE keyHash = ?").run(keyHash)
    return { blocked: false, retryAfterSeconds: 0 }
  })
}

export async function recordDistributedSigninFailure(key: string, now = Date.now()) {
  const keyHash = normalizeKey(key)
  if (process.env.GENCAD_AUTH_BACKEND === "postgres") {
    return usePostgres(async (pool) => {
      const result = await pool.query<{ failures: number }>(
        "SELECT failures FROM gencad_signin_attempts WHERE key_hash = $1",
        [keyHash],
      )
      const failures = (result.rows[0]?.failures ?? 0) + 1
      const retryAt = failures >= LOCKOUT_FAILURES ? new Date(now + LOCKOUT_MS) : null
      await pool.query(`
        INSERT INTO gencad_signin_attempts (key_hash, failures, retry_at)
        VALUES ($1, $2, $3)
        ON CONFLICT (key_hash) DO UPDATE SET failures = EXCLUDED.failures, retry_at = EXCLUDED.retry_at
      `, [keyHash, failures, retryAt])
    })
  }

  return useSqlite((db) => {
    const row = db.prepare("SELECT failures FROM signin_attempts WHERE keyHash = ?").get(keyHash) as { failures: number } | undefined
    const failures = (row?.failures ?? 0) + 1
    const retryAt = failures >= LOCKOUT_FAILURES ? new Date(now + LOCKOUT_MS).toISOString() : null
    db.prepare(`
      INSERT INTO signin_attempts (keyHash, failures, retryAt) VALUES (?, ?, ?)
      ON CONFLICT(keyHash) DO UPDATE SET failures = excluded.failures, retryAt = excluded.retryAt
    `).run(keyHash, failures, retryAt)
  })
}

export async function clearDistributedSigninFailures(key: string) {
  const keyHash = normalizeKey(key)
  if (process.env.GENCAD_AUTH_BACKEND === "postgres") {
    return usePostgres(async (pool) => {
      await pool.query("DELETE FROM gencad_signin_attempts WHERE key_hash = $1", [keyHash])
    })
  }
  return useSqlite((db) => {
    db.prepare("DELETE FROM signin_attempts WHERE keyHash = ?").run(keyHash)
  })
}
