import { createHash, randomBytes, randomUUID, scrypt, timingSafeEqual } from "node:crypto"
import { promises as fs } from "node:fs"
import { DatabaseSync } from "node:sqlite"
import path from "node:path"
import { promisify } from "node:util"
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
const PROFILE_FILENAME = "profile.md"
const STATE_FILENAME = "state.json"
const PASSWORD_KEY_LENGTH = 64
const SESSION_DURATION_MS = 7 * 24 * 60 * 60 * 1000

type UserRegistry = Record<string, StoredUser>
type SessionRegistry = Record<string, StoredSession>

let writeQueue: Promise<void> = Promise.resolve()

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

async function atomicWrite(filePath: string, contents: string) {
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

function escapeMarkdown(value: string) {
  return value.replace(/[\\`*_[\]<>|]/g, "\\$&").replace(/\r?\n/g, " ")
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

async function getAuthDatabase() {
  await ensureDir(AUTH_ROOT)
  const db = new DatabaseSync(AUTH_DB_FILE)
  db.exec("PRAGMA journal_mode=WAL;")
  db.exec("CREATE TABLE IF NOT EXISTS users (id TEXT PRIMARY KEY, payload TEXT NOT NULL)")
  db.exec("CREATE TABLE IF NOT EXISTS sessions (tokenHash TEXT PRIMARY KEY, payload TEXT NOT NULL)")
  return db
}

async function migrateLegacyJsonUsersIntoSqlite(db: DatabaseSync) {
  const existing = db.prepare("SELECT COUNT(*) AS count FROM users").get() as { count: number } | undefined
  if ((existing?.count ?? 0) > 0) return

  const raw = await readJson<Record<string, unknown>>(USERS_FILE, {})
  const insert = db.prepare(
    "INSERT INTO users (id, payload) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
  )

  for (const [id, value] of Object.entries(raw)) {
    if (!isStoredUser(value)) continue
    insert.run(id, JSON.stringify(value))
  }
}

async function migrateLegacyJsonSessionsIntoSqlite(db: DatabaseSync) {
  const existing = db.prepare("SELECT COUNT(*) AS count FROM sessions").get() as { count: number } | undefined
  if ((existing?.count ?? 0) > 0) return

  const raw = await readJson<Record<string, unknown>>(SESSIONS_FILE, {})
  const insert = db.prepare(
    "INSERT INTO sessions (tokenHash, payload) VALUES (?, ?) ON CONFLICT(tokenHash) DO UPDATE SET payload=excluded.payload",
  )

  for (const [hash, value] of Object.entries(raw)) {
    if (!isStoredSession(value)) continue
    insert.run(hash, JSON.stringify(value))
  }
}

async function readUsers() {
  const db = await getAuthDatabase()
  await migrateLegacyJsonUsersIntoSqlite(db)

  const rows = db.prepare("SELECT id, payload FROM users").all() as Array<{ id: string; payload: string }>
  const users: UserRegistry = {}
  for (const row of rows) {
    try {
      const value = JSON.parse(row.payload) as unknown
      if (isStoredUser(value)) users[row.id] = value
    } catch {
      continue
    }
  }

  if (Object.keys(users).length === 0) {
    const raw = await readJson<Record<string, unknown>>(USERS_FILE, {})
    for (const [id, value] of Object.entries(raw)) {
      if (isStoredUser(value)) users[id] = value
    }
  }

  return users
}

async function readSessions() {
  const db = await getAuthDatabase()
  await migrateLegacyJsonSessionsIntoSqlite(db)

  const rows = db.prepare("SELECT tokenHash, payload FROM sessions").all() as Array<{ tokenHash: string; payload: string }>
  const sessions: SessionRegistry = {}
  for (const row of rows) {
    try {
      const value = JSON.parse(row.payload) as unknown
      if (isStoredSession(value)) sessions[row.tokenHash] = value
    } catch {
      continue
    }
  }

  if (Object.keys(sessions).length === 0) {
    const raw = await readJson<Record<string, unknown>>(SESSIONS_FILE, {})
    for (const [hash, value] of Object.entries(raw)) {
      if (isStoredSession(value)) sessions[hash] = value
    }
  }

  return sessions
}

export async function findUserByEmail(email: string) {
  const users = await readUsers()
  const normalizedEmail = normalizeEmail(email)
  return Object.values(users).find((user) => user.email === normalizedEmail) ?? null
}

export async function findUserById(userId: string) {
  const users = await readUsers()
  return users[userId] ?? null
}

async function writeUserRecord(user: StoredUser) {
  const users = await readUsers()
  users[user.id] = user
  const db = await getAuthDatabase()
  db.prepare(
    "INSERT INTO users (id, payload) VALUES (?, ?) ON CONFLICT(id) DO UPDATE SET payload=excluded.payload",
  ).run(user.id, JSON.stringify(user))
  await writeJson(USERS_FILE, users)
}

function profileMarkdown(user: StoredUser) {
  return [
    "# User profile",
    "",
    `- **User ID:** ${escapeMarkdown(user.id)}`,
    `- **Name:** ${escapeMarkdown(`${user.firstName} ${user.lastName}`)}`,
    `- **Email:** ${escapeMarkdown(user.email)}`,
    `- **Role:** ${user.role === "admin" ? "Admin" : "User"}`,
    `- **Date of birth:** ${escapeMarkdown(user.dateOfBirth)}`,
    `- **Declaration accepted:** ${user.declarationAccepted ? "Yes" : "No"}`,
    `- **Created:** ${escapeMarkdown(user.createdAt)}`,
    `- **Last login:** ${user.lastLoginAt ? escapeMarkdown(user.lastLoginAt) : "Never"}`,
    `- **Login count:** ${user.loginCount}`,
    "",
    "## Stored data",
    "",
    "- Chat history and usage memory: `state.json`",
    "- Attachments: `attachments/`",
    "- Voice notes: `voice-notes/`",
    "- Created model records: `models/`",
    "",
  ].join("\n")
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
    await fs.writeFile(path.join(folder, user.profilePictureFilename ?? PROFILE_FILENAME), profilePicture)
  }
  await writeProfileMarkdown(user)
  await writeJson(userDataFile(user.id), defaultUserData())
}

async function writeProfileMarkdown(user: StoredUser) {
  await fs.writeFile(path.join(userFolder(user.id), PROFILE_FILENAME), profileMarkdown(user), "utf8")
}

export async function createUser(input: {
  firstName: string
  lastName: string
  dateOfBirth: string
  email: string
  password: string
  profilePicture: { filename: string; buffer: Buffer } | null
  declarationAccepted: boolean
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
    await writeProfileMarkdown(updated)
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
    const sessions = await readSessions()
    sessions[session.tokenHash] = session

    const db = await getAuthDatabase()
    db.prepare(
      "INSERT INTO sessions (tokenHash, payload) VALUES (?, ?) ON CONFLICT(tokenHash) DO UPDATE SET payload=excluded.payload",
    ).run(session.tokenHash, JSON.stringify(session))

    await writeJson(SESSIONS_FILE, sessions)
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

export async function deleteSession(token: string | undefined) {
  if (!token) return
  await withWriteLock(async () => {
    const sessions = await readSessions()
    const tokenHash = hashToken(token)
    delete sessions[tokenHash]

    const db = await getAuthDatabase()
    db.prepare("DELETE FROM sessions WHERE tokenHash = ?").run(tokenHash)

    await writeJson(SESSIONS_FILE, sessions)
  })
}

export async function getUserData(userId: string) {
  return normalizeUserData(await readJson<Partial<UserData> | null>(userDataFile(userId), null))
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
    await writeJson(userDataFile(userId), next)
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
    await writeJson(userDataFile(userId), current)
    return current
  })
}

export async function saveUserFile(userId: string, kind: "attachments" | "voice-notes", file: File) {
  const extension = path.extname(file.name).toLowerCase().replace(/[^a-z0-9.]/g, "") || ".bin"
  const filename = `${randomUUID()}${extension}`
  const targetFolder = path.join(userFolder(userId), kind)
  await ensureDir(targetFolder)
  await fs.writeFile(path.join(targetFolder, filename), Buffer.from(await file.arrayBuffer()))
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
    await writeJson(userDataFile(userId), data)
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
    await writeJson(userDataFile(userId), data)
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
      await writeJson(userDataFile(userId), data)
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
    await writeJson(userDataFile(userId), data)
    return model
  })
}

export function getProfilePicturePath(user: StoredUser) {
  return user.profilePictureFilename
    ? path.join(userFolder(user.id), user.profilePictureFilename)
    : null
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
    await writeProfileMarkdown(updated)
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
  return fs.readFile(resolved)
}

export { DATA_ROOT, USERS_ROOT }
