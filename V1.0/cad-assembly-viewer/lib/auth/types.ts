export type UserRole = "user" | "admin"

export type PublicUser = {
  id: string
  firstName: string
  lastName: string
  displayName: string
  email: string
  dateOfBirth: string
  profilePictureUrl: string | null
  declarationAccepted: boolean
  createdAt: string
  lastLoginAt: string | null
  loginCount: number
  role: UserRole
  emailVerified?: boolean
}

export type StoredUser = Omit<PublicUser, "displayName" | "profilePictureUrl"> & {
  passwordHash: string
  passwordSalt: string
  profilePictureFilename: string | null
  emailVerified?: boolean
}

export type AdminUserRow = {
  id: string
  firstName: string
  lastName: string
  displayName: string
  email: string
  dateOfBirth: string
  role: UserRole
  createdAt: string
  lastLoginAt: string | null
  loginCount: number
  declarationAccepted: boolean
  hasProfilePicture: boolean
  messageCount: number
  chatSessions: number
  attachmentCount: number
  voiceNoteCount: number
  modelCount: number
  storageBytes: number
  lastActiveAt: string | null
}

export type StoredSession = {
  tokenHash: string
  userId: string
  createdAt: string
  expiresAt: string
}

export type StoredAttachment = {
  id: string
  name: string
  mimeType: string
  size: number
  filename: string
  createdAt: string
}

export type StoredVoiceNote = StoredAttachment

export type StoredModel = {
  id: string
  name: string
  source: string
  createdAt: string
}

export type PersistedChatMessage = {
  id: string
  content: string
  role: "user" | "assistant"
  timestamp?: string
  attachments?: Array<{
    id: string
    name: string
    url: string
    mimeType?: string
    size?: number
    filename?: string
    createdAt?: string
  }>
}

export type PersistedChatSession = {
  id: string
  messages: PersistedChatMessage[]
  draft: string
  pendingReplies: number
}

export type PersistedChatState = {
  activeSessionId: string
  sessions: Record<string, PersistedChatSession>
}

export type UserUsage = {
  messageCount: number
  loginCount: number
  sessionStartedAt: string
  lastActiveAt: string
}

export type UserData = {
  chat: PersistedChatState | null
  usage: UserUsage
  models: StoredModel[]
  attachments: StoredAttachment[]
  voiceNotes: StoredVoiceNote[]
  updatedAt: string
}

export type AuthErrorCode =
  | "INVALID_FIELDS"
  | "EMAIL_EXISTS"
  | "INVALID_CREDENTIALS"
  | "EMAIL_NOT_VERIFIED"
  | "RATE_LIMITED"
  | "UNAUTHORIZED"
  | "NOT_FOUND"
  | "FILE_REQUIRED"
  | "FILE_TOO_LARGE"
  | "UNSUPPORTED_FILE"
  | "SERVER_ERROR"

export type AuthErrorResponse = {
  error: AuthErrorCode
  message: string
  fields?: Record<string, string>
}
