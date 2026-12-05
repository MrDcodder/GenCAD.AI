import { createHash, randomBytes, randomUUID, scrypt, timingSafeEqual } from "node:crypto"
import type { Dirent } from "node:fs"
import { promises as fs } from "node:fs"
import { DatabaseSync } from "node:sqlite"
import path from "node:path"
import { promisify } from "node:util"
import {
  decryptBuffer,
  decryptPayload,
  encryptBuffer,
  encryptPayload,
  initializeStorageCrypto,
  isEncryptedPayload,
} from "./storage-crypto.ts"
import type {
  AdminUserRow,
  PersistedChatState,
  PublicUser,
  StoredAttachment,
  StoredModel,
  StoredSession,
  StoredUser,
  StoredVoiceNote,
  UserData,
  UserRole,
} from "./types"

const scryptAsync = promisify(scrypt)
const DATA_ROOT = process.env.CAD_DATA_ROOT ? path.resolve(process.env.CAD_DATA_ROOT) : path.resolve(process.cwd(), "data")
const AUTH_ROOT = path.join(DATA_ROOT, "auth")
const USERS_ROOT = path.join(DATA_ROOT, "users")
const USERS_FILE = path.join(AUTH_ROOT, "users.json")
const SESSIONS_FILE = path.join(AUTH_ROOT, "sessions.json")
const AUTH_DB_FILE = path.join(AUTH_ROOT, "auth.sqlite")
const STATE_FILENAME = "state.json"
const PASSWORD_KEY_LENGTH = 64
const SESSION_DURATION_MS = 7 * 24 * 60 * 60 * 1000

type UserRegistry = Record<string, StoredUser>
type SessionRegistry = Record<string, StoredSession>

let writeQueue: Promise<void> = Promise.resolve()
let authDatabasePromise: Promise<DatabaseSync> | undefined

function withWriteLock<T>(operation: () => Promise<T>): Promise<T> {
  const result = writeQueue.then(operation, operation)
  writeQueue = result.then(
    () => undefined,
    () => undefined,
  )
  return result
}

function now() {
  return new Date().toISOString()
}

function ensureDir(directory: string) {
  return fs.mkdir(directory, { recursive: true })
}

async function readJson<T>(filePath: string, fallback: T): Promise<T> {
  try {
    const contents = await fs.readFile(filePath, "utf8")
    const stripped = contents.replace(/^\uFEFF/, "")
    return JSON.parse(stripped) as T
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") return fallback
    throw error
  }
}

async function atomicWrite(filePath: string, contents: string | Buffer) {
  await ensureDir(path.dirname(filePath))
  const temporaryPath = `${filePath}.${randomUUID()}.tmp`
  await fs.writeFile(temporaryPath, contents, "utf8")
  await fs.rename(temporaryPath, filePath)
}

async function writeJson(filePath: string, value: unknown) {
  await atomicWrite(filePath, JSON.stringify(value, null, 2))
}

export function normalizeEmail(email: string) {
  return email.trim().toLowerCase()
}

function publicUserFromRecord(record: StoredUser): PublicUser {
  return {
    id: record.id,
    firstName: record.firstName,
    lastName: record.lastName,
    displayName: `${record.firstName} ${record.lastName}`.trim(),
    email: record.email,
    dateOfBirth: record.dateOfBirth,
    profilePictureUrl: record.profilePictureFilename ? "/api/user/profile-picture" : null,
    declarationAccepted: record.declarationAccepted,
    createdAt: record.createdAt,
    lastLoginAt: record.lastLoginAt,
    loginCount: record.loginCount,
    role: record.role === "admin" ? "admin" : "user",
  }
}

export function toPublicUser(record: StoredUser) {
  return publicUserFromRecord(record)
}

export async function hashPassword(password: string) {
  const passwordSalt = randomBytes(16).toString("hex")
  const derivedKey = (await scryptAsync(password, passwordSalt, PASSWORD_KEY_LENGTH)) as Buffer
  return {
    passwordSalt,
    passwordHash: derivedKey.toString("hex"),
  }
}

export async function verifyPassword(password: string, salt: string, expectedHash: string) {
  const derivedKey = (await scryptAsync(password, salt, PASSWORD_KEY_LENGTH)) as Buffer
  const expected = Buffer.from(expectedHash, "hex")
  return derivedKey.length === expected.length && timingSafeEqual(derivedKey, expected)
}

function userFolder(userId: string) {
  return path.join(USERS_ROOT, userId)
}

function userDataFile(userId: string) {
  return path.join(userFolder(userId), STATE_FILENAME)
}

function safeSegment(value: string) {
  const segment = value.trim().replace(/[^a-zA-Z0-9._-]+/g, "-")
  return segment.replace(/^-+|-+$/g, "").slice(0, 120) || "file"
}

function defaultChatState(): PersistedChatState {
  return {
    activeSessionId: "active",
    sessions: {
      active: {
        id: "active",
        messages: [
          {
            id: "welcome",
            content: "Hello! I'm your AI assistant. How can I help you today?",
            role: "assistant",
          },
        ],
        draft: "",
        pendingReplies: 0,
      },
    },
  }
}

export function defaultUserData(): UserData {
  const timestamp = now()
  return {
    chat: defaultChatState(),
    usage: {
      messageCount: 0,
      loginCount: 0,
      sessionStartedAt: timestamp,
      lastActiveAt: timestamp,
    },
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
    usage: {
      ...fallback.usage,
      ...(value.usage && typeof value.usage === "object" ? value.usage : {}),
    },
    models: Array.isArray(value.models) ? value.models.slice(0, 500) : [],
    attachments: Array.isArray(value.attachments) ? value.attachments.slice(0, 1000) : [],
    voiceNotes: Array.isArray(value.voiceNotes) ? value.voiceNotes.slice(0, 1000) : [],
    updatedAt: now(),
  }
}

function isStoredUser(value: unknown): value is StoredUser {
  if (!value || typeof value !== "object") return false
  const record = value as Record<string, unknown>
  return (
    typeof record.id === "string" &&
    typeof record.email === "string" &&
    typeof record.passwordHash === "string" &&
    typeof record.passwordSalt === "string"
  )
}

function isStoredSession(value: unknown): value is StoredSession {
  if (!value || typeof value !== "object") return false
  const record = value as Record<string, unknown>
  return (
    typeof record.tokenHash === "string" &&
    typeof record.userId === "string" &&
    typeof record.expiresAt === "string"
  )
}

async function migrateDatabasePayloads(db: DatabaseSync) {
  const completed = db.prepare("SELECT name FROM migrations WHERE name = ?").get("payload-encryption-v1")
  if (completed) return

  db.exec("BEGIN IMMEDIATE")
  try {
    for (const table of ["users", "sessions", "user_data"] as const) {
      const keyColumn = table === "users" ? "id" : table === "sessions" ? "tokenHash" : "userId"
      const rows = db.prepare(`SELECT ${keyColumn}, payload FROM ${table}`).all() as Array<{
        [key: string]: string
      }>
      const update = db.prepare(`UPDATE ${table} SET payload = ? WHERE ${keyColumn} = ?`)
      for (const row of rows) {
        if (isEncryptedPayload(row.payload)) continue
        update.run(await encryptPayload(row.payload), row[keyColumn])
      }
    }
    db.prepare("INSERT INTO migrations (name, completedAt) VALUES (?, ?)").run("payload-encryption-v1", now())
    db.exec("COMMIT")
    db.exec("PRAGMA wal_checkpoint(TRUNCATE); VACUUM; PRAGMA wal_checkpoint(TRUNCATE);")
  } catch (error) {
    db.exec("ROLLBACK")
    throw error
  }
}

async function migrateUserFolderFiles(db: DatabaseSync) {
  const migrationName = "user-files-encryption-v1"
  const completed = db.prepare("SELECT name FROM migrations WHERE name = ?").get(migrationName)
  if (completed) return

  let userEntries: Dirent[] = []
  try {
    userEntries = await fs.readdir(USERS_ROOT, { withFileTypes: true })
  } catch (error) {
    if ((error as NodeJS.ErrnoException).code === "ENOENT") userEntries = []
    else throw error
  }

  const insertUserData = db.prepare(
    "INSERT OR IGNORE INTO user_data (userId, payload) VALUES (?, ?)",
  )

  for (const userEntry of userEntries) {
    if (!userEntry.isDirectory()) continue
    const userId = userEntry.name
    const folder = userFolder(userId)
    const statePath = userDataFile(userId)
    const legacyData = await readJson<Partial<UserData> | null>(statePath, null)
    if (legacyData) {
      insertUserData.run(userId, await encryptPayload(JSON.stringify(normalizeUserData(legacyData))))
      await fs.unlink(statePath).catch((error: NodeJS.ErrnoException) => {
        if (error.code !== "ENOENT") throw error
      })
    }

    const encryptDirectory = async (directory: string): Promise<void> => {
      let entries
      try {
        entries = await fs.readdir(directory, { withFileTypes: true })
      } catch (error) {
        if ((error as NodeJS.ErrnoException).code === "ENOENT") return
        throw error
      }
      for (const entry of entries) {
        const filePath = path.join(directory, entry.name)
        if (entry.isDirectory()) {
          await encryptDirectory(filePath)
          continue
        }
        if (!entry.isFile()) continue
        if (entry.name === "profile.md") {
          await fs.unlink(filePath)
          continue
        }
        const contents = await fs.readFile(filePath)
        if (!isEncryptedPayload(contents)) {
          await atomicWrite(filePath, await encryptBuffer(contents))
        }
      }
    }
    await encryptDirectory(folder)
  }

  db.prepare("INSERT INTO migrations (name, completedAt) VALUES (?, ?)").run(migrationName, now())
}

async function getAuthDatabase() {
  authDatabasePromise ??= (async () => {
    await ensureDir(AUTH_ROOT)
    await initializeStorageCrypto(AUTH_ROOT)
    const db = new DatabaseSync(AUTH_DB_FILE)
    db.exec("PRAGMA journal_mode=WAL;")
    db.exec("PRAGMA busy_timeout=5000;")
    db.exec("CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
    db.exec("CREATE TABLE IF NOT EXISTS sessions (tokenHash TEXT PRIMARY KEY, payload TEXT NOT NULL)")
    db.exec("CREATE TABLE IF NOT EXISTS user_data (userId TEXT PRIMARY KEY, payload TEXT NOT NULL)")
    db.exec("CREATE TABLE IF NOT EXISTS password_reset_tokens (tokenHash TEXT PRIMARY KEY, userId TEXT NOT NULL, expiresAt TEXT NOT NULL)")
    db.exec("CREATE TABLE IF NOT EXISTS email_verification_tokens (tokenHash TEXT PRIMARY KEY, userId TEXT NOT NULL, expiresAt TEXT NOT NULL)")
    db.exec("CREATE TABLE IF NOT EXISTS migrations (name TEXT PRIMARY KEY, completedAt TEXT NOT NULL)")
    await migrateDatabasePayloads(db)
    await migrateUserFolderFiles(db)
    return db
  })()
  return authDatabasePromise
}

async function migrateLegacyJsonFile(db: DatabaseSync, filePath: string, migrationName: string) {
  const completed = db.prepare("SELECT name FROM migrations WHERE name = ?").get(migrationName)
  if (completed) return

  const raw = await readJson<Record<string, unknown>>(filePath, {})
  db.exec("BEGIN IMMEDIATE")
  try {
    if (migrationName === "legacy-users-json") {
      const insert = db.prepare("INSERT OR IGNORE INTO users (id, payload) VALUES (?, ?)")
      for (const [id, value] of Object.entries(raw)) {
        if (isStoredUser(value)) insert.run(id, await encryptPayload(JSON.stringify(value)))
      }
    } else {
      const insert = db.prepare("INSERT OR IGNORE INTO sessions (tokenHash, payload) VALUES (?, ?)")
      for (const [hash, value] of Object.entries(raw)) {
        if (isStoredSession(value)) insert.run(hash, await encryptPayload(JSON.stringify(value)))
      }
    }
    db.prepare("INSERT INTO migrations (name, completedAt) VALUES (?, ?)").run(migrationName, now())
    db.exec("COMMIT")
  } catch (error) {
    db.exec("ROLLBACK")
    throw error
  }

  await fs.unlink(filePath).catch((error: NodeJS.ErrnoException) => {
    if (error.code !== "ENOENT") throw error
  })
}

async function readUsers() {
  const db = await getAuthDatabase()
  await migrateLegacyJsonFile(db, USERS_FILE, "legacy-users-json")

  const rows = db.prepare("SELECT id, payload FROM users").all() as Array<{ id: string; payload: string }>
  const users: UserRegistry = {}
  for (const row of rows) {
    try {
      const value = JSON.parse(await decryptPayload(row.payload)) as unknown
      if (isStoredUser(value)) users[row.id] = value
    } catch {
      continue
    }
  }

  return users
}

async function readSessions() {
  const db = await getAuthDatabase()
  await migrateLegacyJsonFile(db, SESSIONS_FILE, "legacy-sessions-json")

  const rows = db.prepare("SELECT tokenHash, payload FROM sessions").all() as Array<{ tokenHash: string; payload: string }>
  const sessions: SessionRegistry = {}
  for (const row of rows) {
    try {
      const value = JSON.parse(await decryptPayload(row.payload)) as unknown
      if (isStoredSession(value)) sessions[row.tokenHash] = value
    } catch {
      continue
    }
  }

  return sessions
}

export async function createPasswordResetToken(userId: string) {
  const token = randomBytes(32).toString("hex")
  const db = await getAuthDatabase()
  db.prepare("DELETE FROM password_reset_tokens WHERE userId = ?").run(userId)
  db.prepare(
    "INSERT INTO password_reset_tokens (tokenHash, userId, expiresAt) VALUES (?, ?, ?)",
  ).run(hashToken(token), userId, new Date(Date.now() + 30 * 60 * 1000).toISOString())
  return token
}

export async function consumePasswordResetToken(token: string, password: string) {
  const db = await getAuthDatabase()
  const tokenHash = hashToken(token)
  const row = db.prepare(
    "SELECT userId, expiresAt FROM password_reset_tokens WHERE tokenHash = ?",
  ).get(tokenHash) as { userId: string; expiresAt: string } | undefined
  if (!row || new Date(row.expiresAt).getTime() <= Date.now()) {
    if (row) db.prepare("DELETE FROM password_reset_tokens WHERE tokenHash = ?").run(tokenHash)
    return null
  }

  const user = await findUserById(row.userId)
  if (!user) {
    db.prepare("DELETE FROM password_reset_tokens WHERE tokenHash = ?").run(tokenHash)
    return null
  }

  const { passwordHash, passwordSalt } = await hashPassword(password)
  await writeUserRecord({ ...user, passwordHash, passwordSalt })
  db.prepare("DELETE FROM password_reset_tokens WHERE userId = ?").run(row.userId)
  await deleteAllUserSessions(row.userId)
  return row.userId
}

export async function createEmailVerificationToken(userId: string) {
  const token = randomBytes(32).toString("hex")
  const db = await getAuthDatabase()
  db.prepare("DELETE FROM email_verification_tokens WHERE userId = ?").run(userId)
  db.prepare("INSERT INTO email_verification_tokens (tokenHash, userId, expiresAt) VALUES (?, ?, ?)").run(
    hashToken(token), userId, new Date(Date.now() + 24 * 60 * 60 * 1000).toISOString(),
  )
  return token
}

export async function verifyEmailToken(token: string) {
  const db = await getAuthDatabase()
  const tokenHash = hashToken(token)
  const row = db.prepare("SELECT userId, expiresAt FROM email_verification_tokens WHERE tokenHash = ?").get(tokenHash) as
    | { userId: string; expiresAt: string }
    | undefined
  if (!row || new Date(row.expiresAt).getTime() <= Date.now()) {
    if (row) db.prepare("DELETE FROM email_verification_tokens WHERE tokenHash = ?").run(tokenHash)
    return null
  }
  const user = await findUserById(row.userId)
  if (!user) {
    db.prepare("DELETE FROM email_verification_tokens WHERE tokenHash = ?").run(tokenHash)
    return null
  }
  await writeUserRecord({ ...user, emailVerified: true })
  db.prepare("DELETE FROM email_verification_tokens WHERE userId = ?").run(row.userId)
  return row.userId
}

export async function findUserByEmail(email: string) {
  const users = await readUsers()
  const normalizedEmail = normalizeEmail(email)
  return Object.values(users).find((user) => user.email === normalizedEmail) ?? null
}

export async function closeAuthDatabase() {
  if (!authDatabasePromise) return
  const db = await authDatabasePromise
  db.close()
  authDatabasePromise = undefined
}

export async function findUserById(userId: string) {
  const users = await readUsers()
  return users[userId] ?? null
}

async function writeUserRecord(user: StoredUser) {
  const db = await getAuthDatabase()
  db.prepare(
    "INSERT INTO users (id, payload) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
  ).run(user.id, await encryptPayload(JSON.stringify(user)))
}

export async function createUserFolder(user: StoredUser, profilePicture?: Buffer) {
  const folder = userFolder(user.id)
  await ensureDir(folder)
  await Promise.all([
    ensureDir(path.join(folder, "attachments")),
    ensureDir(path.join(folder, "voice-notes")),
    ensureDir(path.join(folder, "models")),
  ])

  if (profilePicture) {
    await fs.writeFile(
      path.join(folder, user.profilePictureFilename!),
      await encryptBuffer(profilePicture),
    )
  }
  await writeUserDataRecord(user.id, defaultUserData())
}

async function writeUserDataRecord(userId: string, data: UserData) {
  const db = await getAuthDatabase()
  db.prepare(
    "INSERT INTO user_data (userId, payload) VALUES (?, ?) ON CONFLICT(userId) DO UPDATE SET payload=excluded.payload",
  ).run(userId, await encryptPayload(JSON.stringify(data)))
}

export async function createUser(input: {
  firstName: string
  lastName: string
  dateOfBirth: string
  email: string
  password: string
  profilePicture: { filename: string; buffer: Buffer } | null
  declarationAccepted: boolean
  emailVerified?: boolean
}) {
  return withWriteLock(async () => {
    const existing = await findUserByEmail(input.email)
    if (existing) return { error: "EMAIL_EXISTS" as const }

    const id = randomUUID()
    const { passwordHash, passwordSalt } = await hashPassword(input.password)
    const profilePictureFilename = input.profilePicture
      ? `profile-${id}${path.extname(input.profilePicture.filename).toLowerCase() || ".img"}`
      : null
    const user: StoredUser = {
      id,
      firstName: input.firstName.trim(),
      lastName: input.lastName.trim(),
      dateOfBirth: input.dateOfBirth,
      email: normalizeEmail(input.email),
      passwordHash,
      passwordSalt,
      profilePictureFilename,
      declarationAccepted: input.declarationAccepted,
      createdAt: now(),
      lastLoginAt: null,
      loginCount: 0,
      role: "user",
      emailVerified: input.emailVerified === true,
    }

    await ensureDir(AUTH_ROOT)
    await writeUserRecord(user)
    await createUserFolder(user, input.profilePicture?.buffer)
    return { user }
  })
}

export async function touchUserLogin(userId: string) {
  return withWriteLock(async () => {
    const user = await findUserById(userId)
    if (!user) return null
    const updated: StoredUser = {
      ...user,
      lastLoginAt: now(),
      loginCount: user.loginCount + 1,
    }
    await writeUserRecord(updated)
    return updated
  })
}

function hashToken(token: string) {
  return createHash("sha256").update(token).digest("hex")
}

export async function createSession(userId: string) {
  return withWriteLock(async () => {
    const token = randomBytes(32).toString("hex")
    const createdAt = new Date()
    const session: StoredSession = {
      tokenHash: hashToken(token),
      userId,
      createdAt: createdAt.toISOString(),
      expiresAt: new Date(createdAt.getTime() + SESSION_DURATION_MS).toISOString(),
    }
    const db = await getAuthDatabase()
    await migrateLegacyJsonFile(db, SESSIONS_FILE, "legacy-sessions-json")
    db.prepare(
      "INSERT INTO sessions (tokenHash, payload) VALUES (?, ?)",
    ).run(session.tokenHash, await encryptPayload(JSON.stringify(session)))
    return token
  })
}

export async function findUserBySessionToken(token: string | undefined) {
  if (!token) return null
  const sessions = await readSessions()
  const session = sessions[hashToken(token)]
  if (!session) return null
  if (new Date(session.expiresAt).getTime() <= Date.now()) {
    await deleteSession(token)
    return null
  }
  return findUserById(session.userId)
}

export async function deleteAllUserSessions(userId: string) {
  await withWriteLock(async () => {
    const db = await getAuthDatabase()
    await migrateLegacyJsonFile(db, SESSIONS_FILE, "legacy-sessions-json")
    const rows = db.prepare("SELECT tokenHash, payload FROM sessions").all() as Array<{ tokenHash: string; payload: string }>
    const remove = db.prepare("DELETE FROM sessions WHERE tokenHash = ?")
    for (const row of rows) {
      try {
        const session = JSON.parse(await decryptPayload(row.payload)) as StoredSession
        if (session.userId === userId) remove.run(row.tokenHash)
      } catch {
        continue
      }
    }
  })
}

export async function deleteSession(token: string | undefined) {
  if (!token) return
  await withWriteLock(async () => {
    const tokenHash = hashToken(token)
    const db = await getAuthDatabase()
    db.prepare("DELETE FROM sessions WHERE tokenHash = ?").run(tokenHash)
  })
}

export async function getUserData(userId: string) {
  const db = await getAuthDatabase()
  const row = db.prepare("SELECT payload FROM user_data WHERE userId = ?").get(userId) as
    | { payload: string }
    | undefined
  if (row) {
    try {
          return normalizeUserData(JSON.parse(await decryptPayload(row.payload)) as Partial<UserData>)
    } catch {
      return normalizeUserData(null)
    }
  }

  const statePath = userDataFile(userId)
  const legacyData = await readJson<Partial<UserData> | null>(statePath, null)
  const data = normalizeUserData(legacyData)
  await writeUserDataRecord(userId, data)
  await fs.unlink(statePath).catch((error: NodeJS.ErrnoException) => {
    if (error.code !== "ENOENT") throw error
  })
  return data
}

function countChatMessages(chat: PersistedChatState | null) {
  if (!chat) return 0
  return Object.values(chat.sessions).reduce(
    (total, session) =>
      total + (session.messages ?? []).filter((message) => message.role === "user").length,
    0,
  )
}

export async function saveUserData(userId: string, value: Partial<UserData>) {
  return withWriteLock(async () => {
    const current = await getUserData(userId)
    const next = normalizeUserData({ ...current, ...value, updatedAt: now() })
    next.usage.messageCount = countChatMessages(next.chat)
    next.usage.lastActiveAt = now()
      await writeUserDataRecord(userId, next)
    return next
  })
}

export async function incrementMessageCount(userId: string) {
  return withWriteLock(async () => {
    const current = await getUserData(userId)
    const nextCount = countChatMessages(current.chat) + 1
    current.usage.messageCount = nextCount
    current.usage.lastActiveAt = now()
    current.updatedAt = now()
    await writeUserDataRecord(userId, current)
    return current
  })
}

export async function saveUserFile(userId: string, kind: "attachments" | "voice-notes", file: File) {
  const extension = path.extname(file.name).toLowerCase().replace(/[^a-z0-9.]/g, "") || ".bin"
  const filename = `${randomUUID()}${extension}`
  const targetFolder = path.join(userFolder(userId), kind)
  await ensureDir(targetFolder)
  await fs.writeFile(
    path.join(targetFolder, filename),
    await encryptBuffer(Buffer.from(await file.arrayBuffer())),
  )
  return filename
}

export async function addAttachment(userId: string, file: File, filename: string) {
  return withWriteLock(async () => {
    const data = await getUserData(userId)
    const attachment: StoredAttachment = {
      id: randomUUID(),
      name: file.name.slice(0, 200),
      mimeType: file.type || "application/octet-stream",
      size: file.size,
      filename,
      createdAt: now(),
    }
    data.attachments.push(attachment)
    data.updatedAt = now()
    await writeUserDataRecord(userId, data)
    return attachment
  })
}

export async function addVoiceNote(userId: string, file: File, filename: string) {
  return withWriteLock(async () => {
    const data = await getUserData(userId)
    const voiceNote: StoredVoiceNote = {
      id: randomUUID(),
      name: file.name.slice(0, 200) || "voice-note.webm",
      mimeType: file.type || "audio/webm",
      size: file.size,
      filename,
      createdAt: now(),
    }
    data.voiceNotes.push(voiceNote)
    data.updatedAt = now()
    await writeUserDataRecord(userId, data)
    return voiceNote
  })
}

export async function addModel(userId: string, input: { name: string; source?: string }) {
  return withWriteLock(async () => {
    const data = await getUserData(userId)
    const existing = data.models.find((model) => model.name === input.name)
    if (existing) {
      existing.source = input.source ?? existing.source
      existing.createdAt = now()
      data.updatedAt = now()
      await writeUserDataRecord(userId, data)
      return existing
    }
    const model: StoredModel = {
      id: randomUUID(),
      name: input.name.slice(0, 200),
      source: (input.source ?? "local").slice(0, 500),
      createdAt: now(),
    }
    data.models.push(model)
    data.updatedAt = now()
    await writeUserDataRecord(userId, data)
    return model
  })
}

export function getProfilePicturePath(user: StoredUser) {
  return user.profilePictureFilename
    ? path.join(userFolder(user.id), user.profilePictureFilename)
    : null
}

export async function readProfilePicture(user: StoredUser) {
  const filePath = getProfilePicturePath(user)
  if (!filePath) return null
  const stored = await fs.readFile(filePath)
  if (!isEncryptedPayload(stored)) {
    await atomicWrite(filePath, await encryptBuffer(stored))
  }
  return decryptBuffer(stored)
}

export function getUserFolderPath(userId: string) {
  return userFolder(userId)
}

async function directorySize(directory: string): Promise<number> {
  let total = 0
  let entries
  try {
    entries = await fs.readdir(directory, { withFileTypes: true })
  } catch {
    return 0
  }
  for (const entry of entries) {
    const full = path.join(directory, entry.name)
    if (entry.isDirectory()) {
      total += await directorySize(full)
      continue
    }
    try {
      total += (await fs.stat(full)).size
    } catch {
      continue
    }
  }
  return total
}

export async function listUserRecords() {
  const users = await readUsers()
  return Object.values(users).sort((a, b) => a.createdAt.localeCompare(b.createdAt))
}

export async function buildAdminUserRows(): Promise<AdminUserRow[]> {
  const records = await listUserRecords()
  const rows: AdminUserRow[] = []
  for (const record of records) {
    const data = await getUserData(record.id)
    rows.push({
      id: record.id,
      firstName: record.firstName,
      lastName: record.lastName,
      displayName: `${record.firstName} ${record.lastName}`.trim(),
      email: record.email,
      dateOfBirth: record.dateOfBirth,
      role: record.role === "admin" ? "admin" : "user",
      createdAt: record.createdAt,
      lastLoginAt: record.lastLoginAt,
      loginCount: record.loginCount,
      declarationAccepted: record.declarationAccepted,
      hasProfilePicture: Boolean(record.profilePictureFilename),
      messageCount: countChatMessages(data.chat),
      chatSessions: data.chat ? Object.keys(data.chat.sessions).length : 0,
      attachmentCount: data.attachments.length,
      voiceNoteCount: data.voiceNotes.length,
      modelCount: data.models.length,
      storageBytes: await directorySize(userFolder(record.id)),
      lastActiveAt: data.usage?.lastActiveAt ?? null,
    })
  }
  return rows
}

export async function setUserRole(userId: string, role: UserRole) {
  return withWriteLock(async () => {
    const user = await findUserById(userId)
    if (!user) return null
    const updated: StoredUser = { ...user, role }
    await writeUserRecord(updated)
    return updated
  })
}

export function getUserFolderFile(userId: string, filename: string) {
  return path.join(userFolder(userId), safeSegment(filename))
}

export async function readUserFile(
  userId: string,
  kind: "attachments" | "voice-notes" | "models",
  filename: string,
) {
  const safe = safeSegment(filename)
  const target = path.join(userFolder(userId), kind, safe)
  const resolved = path.resolve(target)
  const root = path.resolve(userFolder(userId))
  if (resolved !== root && !resolved.startsWith(`${root}${path.sep}`)) {
    throw new Error("INVALID_PATH")
  }
  const stored = await fs.readFile(resolved)
  if (!isEncryptedPayload(stored)) {
    await atomicWrite(resolved, await encryptBuffer(stored))
  }
  return decryptBuffer(stored)
}

export { DATA_ROOT, USERS_ROOT }
