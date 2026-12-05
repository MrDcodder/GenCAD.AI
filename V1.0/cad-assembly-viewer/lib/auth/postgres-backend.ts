import { createCipheriv, createDecipheriv, createHash, randomBytes, randomUUID, scrypt, timingSafeEqual } from "node:crypto"
import path from "node:path"
import { promisify } from "node:util"
import { Client as MinioClient } from "minio"
import { Pool, type PoolClient } from "pg"
import type {
  AdminUserRow,
  PublicUser,
  StoredAttachment,
  StoredModel,
  StoredUser,
  UserData,
  UserRole,
} from "./types"
import type { CloudAuthProvider, CloudUserCreateInput } from "./cloud-backend"

const scryptAsync = promisify(scrypt)
const DATA_KEY_BYTES = 32
const ENCRYPTED_PREFIX = "gencad:aes256gcm:v1:"
const SESSION_DURATION_MS = 7 * 24 * 60 * 60 * 1000

type UserRow = { id: string; email: string; payload: Buffer }
type SessionRow = { user_id: string; expires_at: Date | string }
type UserDataRow = { payload: Buffer }
type LegacyUserFile = {
  kind: "attachments" | "voice-notes" | "profile"
  filename: string
  bytes: Buffer
  contentType: string
}
type PostgresAuthProvider = CloudAuthProvider & {
  importLegacyUser(user: StoredUser, data: UserData, files: LegacyUserFile[]): Promise<void>
  close(): Promise<void>
}

function requiredEnv(name: string) {
  const value = process.env[name]?.trim()
  if (!value) throw new Error(`${name} must be configured for the PostgreSQL auth backend.`)
  return value
}

function loadDataKey() {
  const encoded = requiredEnv("GENCAD_DATA_ENCRYPTION_KEY")
  const key = Buffer.from(encoded, "base64")
  if (key.length !== DATA_KEY_BYTES) {
    throw new Error("GENCAD_DATA_ENCRYPTION_KEY must be a base64-encoded 32-byte key.")
  }
  return key
}

function normalizeEmail(email: string) {
  return email.trim().toLowerCase()
}

function toPublicUser(user: StoredUser): PublicUser {
  return {
    id: user.id,
    firstName: user.firstName,
    lastName: user.lastName,
    displayName: `${user.firstName} ${user.lastName}`.trim(),
    email: user.email,
    dateOfBirth: user.dateOfBirth,
    profilePictureUrl: user.profilePictureFilename ? "/api/user/profile-picture" : null,
    declarationAccepted: user.declarationAccepted,
    createdAt: user.createdAt,
    lastLoginAt: user.lastLoginAt,
    loginCount: user.loginCount,
    role: user.role === "admin" ? "admin" : "user",
    emailVerified: user.emailVerified === true,
  }
}

function encrypt(value: string, key: Buffer) {
  const iv = randomBytes(12)
  const cipher = createCipheriv("aes-256-gcm", key, iv)
  const ciphertext = Buffer.concat([cipher.update(value, "utf8"), cipher.final()])
  const tag = cipher.getAuthTag()
  return Buffer.from(
    `${ENCRYPTED_PREFIX}${iv.toString("base64")}:${tag.toString("base64")}:${ciphertext.toString("base64")}`,
    "utf8",
  )
}

function decrypt(value: Buffer, key: Buffer) {
  const text = value.toString("utf8")
  if (!text.startsWith(ENCRYPTED_PREFIX)) throw new Error("Unsupported encrypted backend payload.")
  const [ivValue, tagValue, ciphertextValue] = text.slice(ENCRYPTED_PREFIX.length).split(":")
  if (!ivValue || !tagValue || ciphertextValue === undefined) throw new Error("Invalid encrypted backend payload.")
  const decipher = createDecipheriv("aes-256-gcm", key, Buffer.from(ivValue, "base64"))
  decipher.setAuthTag(Buffer.from(tagValue, "base64"))
  return Buffer.concat([
    decipher.update(Buffer.from(ciphertextValue, "base64")),
    decipher.final(),
  ]).toString("utf8")
}

function encryptFile(bytes: Buffer, key: Buffer) {
  return encrypt(bytes.toString("base64"), key)
}

function decryptFile(bytes: Buffer, key: Buffer) {
  return Buffer.from(decrypt(bytes, key), "base64")
}

function defaultUserData(): UserData {
  const timestamp = new Date().toISOString()
  return {
    chat: {
      activeSessionId: "active",
      sessions: {
        active: {
          id: "active",
          messages: [{ id: "welcome", content: "Hello! I'm your AI assistant. How can I help you today?", role: "assistant" }],
          draft: "",
          pendingReplies: 0,
        },
      },
    },
    usage: { messageCount: 0, loginCount: 0, sessionStartedAt: timestamp, lastActiveAt: timestamp },
    models: [],
    attachments: [],
    voiceNotes: [],
    updatedAt: timestamp,
  }
}

function normalizeUserData(value: Partial<UserData> | null | undefined): UserData {
  const fallback = defaultUserData()
  if (!value || typeof value !== "object") return fallback
  return {
    chat: value.chat && typeof value.chat === "object" ? value.chat : fallback.chat,
    usage: { ...fallback.usage, ...(value.usage && typeof value.usage === "object" ? value.usage : {}) },
    models: Array.isArray(value.models) ? value.models.slice(0, 500) : [],
    attachments: Array.isArray(value.attachments) ? value.attachments.slice(0, 1000) : [],
    voiceNotes: Array.isArray(value.voiceNotes) ? value.voiceNotes.slice(0, 1000) : [],
    updatedAt: new Date().toISOString(),
  }
}

function countMessages(data: UserData) {
  if (!data.chat) return 0
  return Object.values(data.chat.sessions).reduce(
    (total, session) => total + session.messages.filter((message) => message.role === "user").length,
    0,
  )
}

function safeFilename(filename: string) {
  const safe = path.basename(filename).replace(/[^a-zA-Z0-9._-]/g, "-")
  if (!safe || safe === "." || safe === "..") throw new Error("INVALID_PATH")
  return safe
}

async function streamToBuffer(stream: NodeJS.ReadableStream) {
  const chunks: Buffer[] = []
  for await (const chunk of stream) chunks.push(Buffer.isBuffer(chunk) ? chunk : Buffer.from(chunk))
  return Buffer.concat(chunks)
}

function storedUser(row: UserRow, key: Buffer): StoredUser {
  return JSON.parse(decrypt(row.payload, key)) as StoredUser
}

function hashToken(token: string) {
  return createHash("sha256").update(token).digest("hex")
}

export function createPostgresAuthProvider(): PostgresAuthProvider {
  const pool = new Pool({ connectionString: requiredEnv("DATABASE_URL") })
  const endpoint = requiredEnv("MINIO_ENDPOINT")
  const endpointUrl = new URL(endpoint.includes("://") ? endpoint : `http://${endpoint}`)
  const objectStore = new MinioClient({
    endPoint: endpointUrl.hostname,
    port: endpointUrl.port ? Number(endpointUrl.port) : endpointUrl.protocol === "https:" ? 443 : 80,
    useSSL: endpointUrl.protocol === "https:",
    accessKey: requiredEnv("MINIO_ACCESS_KEY"),
    secretKey: requiredEnv("MINIO_SECRET_KEY"),
  })
  const bucket = process.env.MINIO_BUCKET?.trim() || "gencad-user-files"
  const dataKey = loadDataKey()
  let initializePromise: Promise<void> | undefined

  const initialize = () => {
    initializePromise ??= (async () => {
      await pool.query(`
        CREATE TABLE IF NOT EXISTS gencad_users (
          id UUID PRIMARY KEY,
          email TEXT NOT NULL UNIQUE,
          payload BYTEA NOT NULL
        );
        CREATE TABLE IF NOT EXISTS gencad_sessions (
          token_hash TEXT PRIMARY KEY,
          user_id UUID NOT NULL REFERENCES gencad_users(id) ON DELETE CASCADE,
          created_at TIMESTAMPTZ NOT NULL,
          expires_at TIMESTAMPTZ NOT NULL
        );
        CREATE INDEX IF NOT EXISTS gencad_sessions_user_id_idx ON gencad_sessions(user_id);
        CREATE TABLE IF NOT EXISTS gencad_email_verification_tokens (
          token_hash TEXT PRIMARY KEY,
          user_id UUID NOT NULL REFERENCES gencad_users(id) ON DELETE CASCADE,
          expires_at TIMESTAMPTZ NOT NULL
        );
        CREATE TABLE IF NOT EXISTS gencad_password_reset_tokens (
          token_hash TEXT PRIMARY KEY,
          user_id UUID NOT NULL REFERENCES gencad_users(id) ON DELETE CASCADE,
          expires_at TIMESTAMPTZ NOT NULL
        );
        CREATE TABLE IF NOT EXISTS gencad_user_data (
          user_id UUID PRIMARY KEY REFERENCES gencad_users(id) ON DELETE CASCADE,
          payload BYTEA NOT NULL
        );
      `)
      if (!(await objectStore.bucketExists(bucket))) {
        try {
          await objectStore.makeBucket(bucket)
        } catch (error) {
          if (!(await objectStore.bucketExists(bucket))) throw error
          }
      }
    })()
    return initializePromise
  }

  const getUserById = async (id: string) => {
    await initialize()
    const result = await pool.query<UserRow>("SELECT id, email, payload FROM gencad_users WHERE id = $1", [id])
    return result.rows[0] ? storedUser(result.rows[0], dataKey) : null
  }

  const getUserByEmail = async (email: string) => {
    await initialize()
    const result = await pool.query<UserRow>("SELECT id, email, payload FROM gencad_users WHERE email = $1", [normalizeEmail(email)])
    return result.rows[0] ? storedUser(result.rows[0], dataKey) : null
  }

  const updateUser = async (id: string, update: (user: StoredUser) => StoredUser) => {
    await initialize()
    const client = await pool.connect()
    try {
      await client.query("BEGIN")
      const result = await client.query<UserRow>("SELECT id, email, payload FROM gencad_users WHERE id = $1 FOR UPDATE", [id])
      if (!result.rows[0]) {
        await client.query("COMMIT")
        return null
      }
      const current = storedUser(result.rows[0], dataKey)
      const updated = update(current)
      await client.query("UPDATE gencad_users SET email = $2, payload = $3 WHERE id = $1", [
        id,
        updated.email,
        encrypt(JSON.stringify(updated), dataKey),
      ])
      await client.query("COMMIT")
      return updated
    } catch (error) {
      await client.query("ROLLBACK")
      throw error
    } finally {
      client.release()
    }
  }

  const getUserDataWithClient = async (client: PoolClient, userId: string) => {
    const result = await client.query<UserDataRow>("SELECT payload FROM gencad_user_data WHERE user_id = $1 FOR UPDATE", [userId])
    return result.rows[0]
      ? normalizeUserData(JSON.parse(decrypt(result.rows[0].payload, dataKey)) as Partial<UserData>)
      : defaultUserData()
  }

  const updateUserData = async (userId: string, update: (data: UserData) => UserData) => {
    await initialize()
    const client = await pool.connect()
    try {
      await client.query("BEGIN")
      await client.query(
        "INSERT INTO gencad_user_data (user_id, payload) VALUES ($1, $2) ON CONFLICT (user_id) DO NOTHING",
        [userId, encrypt(JSON.stringify(defaultUserData()), dataKey)],
      )
      const current = await getUserDataWithClient(client, userId)
      const updated = update(current)
      updated.updatedAt = new Date().toISOString()
      updated.usage.lastActiveAt = updated.updatedAt
      updated.usage.messageCount = countMessages(updated)
      await client.query("UPDATE gencad_user_data SET payload = $2 WHERE user_id = $1", [
        userId,
        encrypt(JSON.stringify(updated), dataKey),
      ])
      await client.query("COMMIT")
      return updated
    } catch (error) {
      await client.query("ROLLBACK")
      throw error
    } finally {
      client.release()
    }
  }

  const putUserObject = async (userId: string, kind: string, filename: string, bytes: Buffer, contentType: string) => {
    await initialize()
    const objectName = `${userId}/${kind}/${safeFilename(filename)}`
    await objectStore.putObject(bucket, objectName, encryptFile(bytes, dataKey), undefined, { "Content-Type": contentType })
    return filename
  }

  const readUserObject = async (userId: string, kind: string, filename: string) => {
    await initialize()
    const objectName = `${userId}/${kind}/${safeFilename(filename)}`
    return decryptFile(await streamToBuffer(await objectStore.getObject(bucket, objectName)), dataKey)
  }

  return {
    initialize,

    async close() {
      await pool.end()
    },

    async importLegacyUser(user, data, files) {
      await initialize()
      if (await getUserById(user.id)) throw new Error(`User ${user.id} is already present in PostgreSQL.`)
      for (const file of files) {
        await putUserObject(user.id, file.kind, file.filename, file.bytes, file.contentType)
      }
      const client = await pool.connect()
      try {
        await client.query("BEGIN")
        await client.query("INSERT INTO gencad_users (id, email, payload) VALUES ($1, $2, $3)", [
          user.id,
          normalizeEmail(user.email),
          encrypt(JSON.stringify(user), dataKey),
        ])
        await client.query("INSERT INTO gencad_user_data (user_id, payload) VALUES ($1, $2)", [
          user.id,
          encrypt(JSON.stringify(data), dataKey),
        ])
        await client.query("COMMIT")
      } catch (error) {
        await client.query("ROLLBACK")
        throw error
      } finally {
        client.release()
      }
    },

    async createUser(input: CloudUserCreateInput) {
      await initialize()
      const id = randomUUID()
      const email = normalizeEmail(input.email)
      const salt = randomBytes(16).toString("hex")
      const passwordHash = ((await scryptAsync(input.password, salt, 64)) as Buffer).toString("hex")
      const profilePictureFilename = input.profilePicture
        ? `profile-${id}${path.extname(input.profilePicture.filename).toLowerCase() || ".img"}`
        : null
      const user: StoredUser = {
        id,
        firstName: input.firstName.trim(),
        lastName: input.lastName.trim(),
        email,
        dateOfBirth: input.dateOfBirth,
        passwordHash,
        passwordSalt: salt,
        profilePictureFilename,
        declarationAccepted: input.declarationAccepted,
        createdAt: new Date().toISOString(),
        lastLoginAt: null,
        loginCount: 0,
        role: input.role === "admin" ? "admin" : "user",
        emailVerified: input.emailVerified === true,
      }
      try {
        await pool.query("INSERT INTO gencad_users (id, email, payload) VALUES ($1, $2, $3)", [
          id,
          email,
          encrypt(JSON.stringify(user), dataKey),
        ])
      } catch (error) {
        if ((error as { code?: string }).code === "23505") return { error: "EMAIL_EXISTS" as const }
        throw error
      }
      try {
        if (input.profilePicture && profilePictureFilename) {
          await putUserObject(id, "profile", profilePictureFilename, input.profilePicture.buffer, "application/octet-stream")
        }
        await pool.query("INSERT INTO gencad_user_data (user_id, payload) VALUES ($1, $2)", [
          id,
          encrypt(JSON.stringify(defaultUserData()), dataKey),
        ])
      } catch (error) {
        await pool.query("DELETE FROM gencad_users WHERE id = $1", [id])
        throw error
      }
      return { user }
    },

    getUserByEmail,
    getUserById,

    async getPublicUserById(id) {
      const user = await getUserById(id)
      return user ? toPublicUser(user) : null
    },

    async verifyCredentials(email, password) {
      const user = await getUserByEmail(email)
      if (!user) return null
      const actual = (await scryptAsync(password, user.passwordSalt, 64)) as Buffer
      const expected = Buffer.from(user.passwordHash, "hex")
      return actual.length === expected.length && timingSafeEqual(actual, expected) ? user : null
    },

    async createSession(userId) {
      await initialize()
      const token = randomBytes(32).toString("hex")
      const createdAt = new Date()
      await pool.query(
        "INSERT INTO gencad_sessions (token_hash, user_id, created_at, expires_at) VALUES ($1, $2, $3, $4)",
        [hashToken(token), userId, createdAt, new Date(createdAt.getTime() + SESSION_DURATION_MS)],
      )
      return token
    },

    async getUserBySessionToken(token) {
      if (!token) return null
      await initialize()
      const result = await pool.query<SessionRow>(
        "SELECT user_id, expires_at FROM gencad_sessions WHERE token_hash = $1",
        [hashToken(token)],
      )
      const session = result.rows[0]
      if (!session) return null
      if (new Date(session.expires_at).getTime() <= Date.now()) {
        await pool.query("DELETE FROM gencad_sessions WHERE token_hash = $1", [hashToken(token)])
        return null
      }
      return getUserById(session.user_id)
    },

    async revokeSession(token) {
      if (!token) return
      await initialize()
      await pool.query("DELETE FROM gencad_sessions WHERE token_hash = $1", [hashToken(token)])
    },

    async createEmailVerificationToken(email) {
      await initialize()
      const user = await getUserByEmail(email)
      if (!user) return null
      const token = randomBytes(32).toString("hex")
      await pool.query("DELETE FROM gencad_email_verification_tokens WHERE user_id = $1", [user.id])
      await pool.query(
        "INSERT INTO gencad_email_verification_tokens (token_hash, user_id, expires_at) VALUES ($1, $2, $3)",
        [hashToken(token), user.id, new Date(Date.now() + 24 * 60 * 60 * 1000)],
      )
      return token
    },

    async verifyEmailToken(token) {
      await initialize()
      const tokenHash = hashToken(token)
      const result = await pool.query<{ user_id: string; expires_at: Date | string }>(
        "SELECT user_id, expires_at FROM gencad_email_verification_tokens WHERE token_hash = $1",
        [tokenHash],
      )
      const row = result.rows[0]
      if (!row || new Date(row.expires_at).getTime() <= Date.now()) {
        if (row) await pool.query("DELETE FROM gencad_email_verification_tokens WHERE token_hash = $1", [tokenHash])
        return null
      }
      await updateUser(row.user_id, (user) => ({ ...user, emailVerified: true }))
      await pool.query("DELETE FROM gencad_email_verification_tokens WHERE user_id = $1", [row.user_id])
      return row.user_id
    },

    async createPasswordResetToken(email) {
      await initialize()
      const user = await getUserByEmail(email)
      if (!user) return null
      const token = randomBytes(32).toString("hex")
      await pool.query("DELETE FROM gencad_password_reset_tokens WHERE user_id = $1", [user.id])
      await pool.query(
        "INSERT INTO gencad_password_reset_tokens (token_hash, user_id, expires_at) VALUES ($1, $2, $3)",
        [hashToken(token), user.id, new Date(Date.now() + 30 * 60 * 1000)],
      )
      return token
    },

    async consumePasswordResetToken(token, password) {
      await initialize()
      const tokenHash = hashToken(token)
      const result = await pool.query<{ user_id: string; expires_at: Date | string }>(
        "SELECT user_id, expires_at FROM gencad_password_reset_tokens WHERE token_hash = $1",
        [tokenHash],
      )
      const row = result.rows[0]
      if (!row || new Date(row.expires_at).getTime() <= Date.now()) {
        if (row) await pool.query("DELETE FROM gencad_password_reset_tokens WHERE token_hash = $1", [tokenHash])
        return null
      }
      const user = await getUserById(row.user_id)
      if (!user) {
        await pool.query("DELETE FROM gencad_password_reset_tokens WHERE token_hash = $1", [tokenHash])
        return null
      }
      const salt = randomBytes(16).toString("hex")
      const passwordHash = ((await scryptAsync(password, salt, 64)) as Buffer).toString("hex")
      await updateUser(row.user_id, (value) => ({ ...value, passwordSalt: salt, passwordHash }))
      await pool.query("DELETE FROM gencad_password_reset_tokens WHERE user_id = $1", [row.user_id])
      await pool.query("DELETE FROM gencad_sessions WHERE user_id = $1", [row.user_id])
      return row.user_id
    },

    async revokeAllUserSessions(userId) {
      await initialize()
      await pool.query("DELETE FROM gencad_sessions WHERE user_id = $1", [userId])
    },

    async touchLogin(userId) {
      return updateUser(userId, (user) => ({
        ...user,
        lastLoginAt: new Date().toISOString(),
        loginCount: user.loginCount + 1,
      }))
    },

    async getUserData(userId) {
      await initialize()
      const result = await pool.query<UserDataRow>("SELECT payload FROM gencad_user_data WHERE user_id = $1", [userId])
      return result.rows[0]
        ? normalizeUserData(JSON.parse(decrypt(result.rows[0].payload, dataKey)) as Partial<UserData>)
        : defaultUserData()
    },

    async saveUserData(userId, value) {
      return updateUserData(userId, (data) => normalizeUserData({ ...data, ...value }))
    },

    async listUsers() {
      await initialize()
      const result = await pool.query<UserRow>("SELECT id, email, payload FROM gencad_users ORDER BY email")
      return result.rows.map((row) => storedUser(row, dataKey))
    },

    async listAdminUserRows(): Promise<AdminUserRow[]> {
      const users = await this.listUsers()
      const rows: AdminUserRow[] = []
      for (const user of users) {
        const data = await this.getUserData(user.id)
        rows.push({
          id: user.id,
          firstName: user.firstName,
          lastName: user.lastName,
          displayName: `${user.firstName} ${user.lastName}`.trim(),
          email: user.email,
          dateOfBirth: user.dateOfBirth,
          role: user.role,
          createdAt: user.createdAt,
          lastLoginAt: user.lastLoginAt,
          loginCount: user.loginCount,
          declarationAccepted: user.declarationAccepted,
          hasProfilePicture: Boolean(user.profilePictureFilename),
          messageCount: countMessages(data),
          chatSessions: data.chat ? Object.keys(data.chat.sessions).length : 0,
          attachmentCount: data.attachments.length,
          voiceNoteCount: data.voiceNotes.length,
          modelCount: data.models.length,
          storageBytes: [...data.attachments, ...data.voiceNotes].reduce((total, file) => total + file.size, 0),
          lastActiveAt: data.usage.lastActiveAt,
        })
      }
      return rows
    },

    async setUserRole(userId, role) {
      return updateUser(userId, (user) => ({ ...user, role }))
    },

    async saveUserFile(userId, kind, file) {
      const extension = path.extname(file.name).toLowerCase().replace(/[^a-z0-9.]/g, "") || ".bin"
      const filename = `${randomUUID()}${extension}`
      await putUserObject(userId, kind, filename, Buffer.from(await file.arrayBuffer()), file.type || "application/octet-stream")
      return filename
    },

    async addAttachment(userId, file, filename) {
      const attachment: StoredAttachment = {
        id: randomUUID(),
        name: file.name.slice(0, 200),
        mimeType: file.type || "application/octet-stream",
        size: file.size,
        filename,
        createdAt: new Date().toISOString(),
      }
      await updateUserData(userId, (data) => ({ ...data, attachments: [...data.attachments, attachment] }))
      return attachment
    },

    async addVoiceNote(userId, file, filename) {
      const note: StoredAttachment = {
        id: randomUUID(),
        name: file.name.slice(0, 200) || "voice-note.webm",
        mimeType: file.type || "audio/webm",
        size: file.size,
        filename,
        createdAt: new Date().toISOString(),
      }
      await updateUserData(userId, (data) => ({ ...data, voiceNotes: [...data.voiceNotes, note] }))
      return note
    },

    async addModel(userId, input) {
      let updatedModel: StoredModel | undefined
      await updateUserData(userId, (data) => {
        const existing = data.models.find((model) => model.name === input.name)
        if (existing) {
          updatedModel = { ...existing, source: input.source ?? existing.source, createdAt: new Date().toISOString() }
          return { ...data, models: data.models.map((model) => model.id === existing.id ? updatedModel! : model) }
        }
        updatedModel = {
          id: randomUUID(),
          name: input.name.slice(0, 200),
          source: (input.source ?? "local").slice(0, 500),
          createdAt: new Date().toISOString(),
        }
        return { ...data, models: [...data.models, updatedModel] }
      })
      return updatedModel!
    },

    async getProfilePicture(userId) {
      const user = await getUserById(userId)
      if (!user?.profilePictureFilename) return null
      return readUserObject(userId, "profile", user.profilePictureFilename)
    },

    async readUserFile(userId, kind, filename) {
      return readUserObject(userId, kind, filename)
    },
  }
}

export async function migrateLocalStoreToPostgres() {
  const { createLocalAuthProvider } = await import("./cloud-backend.ts")
  const { closeAuthDatabase } = await import("./store.ts")
  const local = createLocalAuthProvider()
  const postgres = createPostgresAuthProvider()
  try {
    await postgres.initialize()
    if ((await postgres.listUsers()).length > 0) {
      throw new Error("PostgreSQL target is not empty. Migration only runs against an empty target.")
    }

    const users = await local.listUsers()
    for (const user of users) {
      const data = await local.getUserData(user.id)
      const files: LegacyUserFile[] = []
      if (user.profilePictureFilename) {
        const bytes = await local.getProfilePicture(user.id)
        if (bytes) {
          files.push({ kind: "profile", filename: user.profilePictureFilename, bytes, contentType: "application/octet-stream" })
        }
      }
      for (const attachment of data.attachments) {
        files.push({
          kind: "attachments",
          filename: attachment.filename,
          bytes: await local.readUserFile(user.id, "attachments", attachment.filename),
          contentType: attachment.mimeType,
        })
      }
      for (const voiceNote of data.voiceNotes) {
        files.push({
          kind: "voice-notes",
          filename: voiceNote.filename,
          bytes: await local.readUserFile(user.id, "voice-notes", voiceNote.filename),
          contentType: voiceNote.mimeType,
        })
      }
      await postgres.importLegacyUser(user, data, files)
    }
    return { users: users.length, sessionsMigrated: 0 }
  } finally {
    await postgres.close()
    await closeAuthDatabase()
  }
}