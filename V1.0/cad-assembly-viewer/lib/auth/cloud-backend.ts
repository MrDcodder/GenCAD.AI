import {
  addAttachment,
  addModel,
  addVoiceNote,
  buildAdminUserRows,
  createSession as createLocalSession,
  createUser as createLocalUser,
  deleteSession as deleteLocalSession,
  deleteAllUserSessions as deleteAllLocalUserSessions,
  findUserByEmail as findLocalUserByEmail,
  findUserById as findLocalUserById,
  findUserBySessionToken,
  getProfilePicturePath,
  getUserData,
  listUserRecords,
  readProfilePicture,
  readUserFile,
  saveUserData,
  saveUserFile,
  setUserRole,
  touchUserLogin,
  toPublicUser,
  verifyPassword,
} from "./store.ts"
import { createPostgresAuthProvider } from "./postgres-backend.ts"
import type {
  AdminUserRow,
  PublicUser,
  StoredAttachment,
  StoredModel,
  StoredUser,
  UserData,
  UserRole,
} from "./types"

export type AuthBackendMode = "local" | "postgres"

export type CloudUserCreateInput = {
  firstName: string
  lastName: string
  email: string
  password: string
  dateOfBirth: string
  declarationAccepted: boolean
  profilePicture?: { filename: string; buffer: Buffer } | null
  role?: UserRole
  emailVerified?: boolean
}

export type CloudAuthProvider = {
  initialize(): Promise<void>
  createUser(input: CloudUserCreateInput): Promise<{ user: StoredUser } | { error: "EMAIL_EXISTS" }>
  getUserByEmail(email: string): Promise<StoredUser | null>
  getUserById(id: string): Promise<StoredUser | null>
  getPublicUserById(id: string): Promise<PublicUser | null>
  verifyCredentials(email: string, password: string): Promise<StoredUser | null>
  createSession(userId: string): Promise<string>
  getUserBySessionToken(token: string | undefined): Promise<StoredUser | null>
  revokeSession(token: string | undefined): Promise<void>
  revokeAllUserSessions(userId: string): Promise<void>
  createEmailVerificationToken(email: string): Promise<string | null>
  verifyEmailToken(token: string): Promise<string | null>
  createPasswordResetToken(email: string): Promise<string | null>
  consumePasswordResetToken(token: string, password: string): Promise<string | null>
  touchLogin(userId: string): Promise<StoredUser | null>
  getUserData(userId: string): Promise<UserData>
  saveUserData(userId: string, data: Partial<UserData>): Promise<UserData>
  listUsers(): Promise<StoredUser[]>
  listAdminUserRows(): Promise<AdminUserRow[]>
  setUserRole(userId: string, role: UserRole): Promise<StoredUser | null>
  saveUserFile(userId: string, kind: "attachments" | "voice-notes", file: File): Promise<string>
  addAttachment(userId: string, file: File, filename: string): Promise<StoredAttachment>
  addVoiceNote(userId: string, file: File, filename: string): Promise<StoredAttachment>
  addModel(userId: string, input: { name: string; source?: string }): Promise<StoredModel>
  getProfilePicture(userId: string): Promise<Buffer | null>
  readUserFile(userId: string, kind: "attachments" | "voice-notes" | "models", filename: string): Promise<Buffer>
}

export const CLOUD_BACKEND_CONFIG = {
  provider: "local-or-postgres",
  mode: "local" as AuthBackendMode,
  requirements: [
    "local: encrypted SQLite and local files",
    "postgres: encrypted PostgreSQL payloads and MinIO objects",
    "shared storage required for multiple application instances",
  ],
} as const

export function getAuthBackendMode(): AuthBackendMode {
  const configured = process.env.GENCAD_AUTH_BACKEND ?? "local"
  if (configured !== "local" && configured !== "postgres") {
    throw new Error(`Unsupported GENCAD_AUTH_BACKEND value: ${configured}`)
  }
  return configured
}

export function createLocalAuthProvider(): CloudAuthProvider {
  return {
    async initialize() {
      return
    },

    async createUser(input) {
      const result = await createLocalUser({
        firstName: input.firstName,
        lastName: input.lastName,
        dateOfBirth: input.dateOfBirth,
        email: input.email,
        password: input.password,
        profilePicture: input.profilePicture ?? null,
        declarationAccepted: input.declarationAccepted,
        emailVerified: input.emailVerified,
      })

      if ("error" in result) return result

      if (input.role && input.role !== "user") {
        const updated = await setUserRole(result.user.id, input.role)
        if (updated) return { user: updated }
      }

      return { user: result.user }
    },

    async getUserByEmail(email) {
      return findLocalUserByEmail(email)
    },

    async getUserById(id) {
      return findLocalUserById(id)
    },

    async getPublicUserById(id) {
      const user = await findLocalUserById(id)
      return user ? toPublicUser(user) : null
    },

    async verifyCredentials(email, password) {
      const user = await findLocalUserByEmail(email)
      if (!user) return null

      const valid = await verifyPassword(password, user.passwordSalt, user.passwordHash)
      return valid ? user : null
    },

    async createSession(userId) {
      return createLocalSession(userId)
    },

    async getUserBySessionToken(token) {
      return findUserBySessionToken(token)
    },

    async revokeSession(token) {
      await deleteLocalSession(token)
    },

    async revokeAllUserSessions(userId) {
      await deleteAllLocalUserSessions(userId)
    },

    async createPasswordResetToken(email) {
      const user = await findLocalUserByEmail(email)
      if (!user) return null
      const store = await import("./store.ts")
      return store.createPasswordResetToken(user.id)
    },

    async createEmailVerificationToken(email) {
      const user = await findLocalUserByEmail(email)
      if (!user) return null
      const store = await import("./store.ts")
      return store.createEmailVerificationToken(user.id)
    },

    async verifyEmailToken(token) {
      const store = await import("./store.ts")
      return store.verifyEmailToken(token)
    },

    async consumePasswordResetToken(token, password) {
      const store = await import("./store.ts")
      return store.consumePasswordResetToken(token, password)
    },

    async touchLogin(userId) {
      return touchUserLogin(userId)
    },

    async getUserData(userId) {
      return getUserData(userId)
    },

    async saveUserData(userId, data) {
      return saveUserData(userId, data)
    },

    async listUsers() {
      return listUserRecords()
    },

    async listAdminUserRows() {
      return buildAdminUserRows()
    },

    async setUserRole(userId, role) {
      return setUserRole(userId, role)
    },

    async saveUserFile(userId, kind, file) {
      return saveUserFile(userId, kind, file)
    },

    async addAttachment(userId, file, filename) {
      return addAttachment(userId, file, filename)
    },

    async addVoiceNote(userId, file, filename) {
      return addVoiceNote(userId, file, filename)
    },

    async addModel(userId, input) {
      return addModel(userId, input)
    },

    async getProfilePicture(userId) {
      const user = await findLocalUserById(userId)
      if (!user) return null

      const filePath = getProfilePicturePath(user)
      if (!filePath) return null

      return readProfilePicture(user)
    },

    async readUserFile(userId, kind, filename) {
      return readUserFile(userId, kind, filename)
    },
  }
}

let localAuthBackend: CloudAuthProvider | undefined
let postgresAuthBackend: CloudAuthProvider | undefined

export function getAuthBackend(): CloudAuthProvider {
  const mode = getAuthBackendMode()
  if (mode === "postgres") {
    postgresAuthBackend ??= createPostgresAuthProvider()
    return postgresAuthBackend
  }
  localAuthBackend ??= createLocalAuthProvider()
  return localAuthBackend
}
