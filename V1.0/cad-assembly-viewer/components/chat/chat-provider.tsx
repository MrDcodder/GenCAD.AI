"use client"

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useReducer,
  useRef,
  useState,
} from "react"
import { useAuth } from "@/components/auth/auth-provider"
import type { PersistedChatState, StoredAttachment } from "@/lib/auth/types"

export type ChatAttachment = {
  id: string
  name: string
  url: string
  filename?: string
  mimeType?: string
  size?: number
  createdAt?: string
}

export type PendingChatAttachment = ChatAttachment & {
  file: File
}

export type ChatMessage = {
  id: string
  content: string
  role: "user" | "assistant"
  timestamp?: string
  attachments?: ChatAttachment[]
}

type ChatSession = {
  id: string
  messages: ChatMessage[]
  draft: string
  pendingAttachments: PendingChatAttachment[]
  pendingReplies: number
}

type ChatState = {
  activeSessionId: string
  sessions: Record<string, ChatSession>
}

type ChatAction =
  | { type: "set-draft"; sessionId: string; value: string }
  | { type: "add-attachments"; sessionId: string; attachments: PendingChatAttachment[] }
  | { type: "remove-attachment"; sessionId: string; attachmentId: string }
  | { type: "send"; sessionId: string; message: ChatMessage }
  | { type: "receive"; sessionId: string; message: ChatMessage }
  | { type: "hydrate"; state: PersistedChatState }

type ChatContextValue = {
  activeSession: ChatSession
  activeSessionId: string
  isResponding: boolean
  setDraft: (value: string) => void
  addAttachments: (files: File[]) => void
  removeAttachment: (attachmentId: string) => void
  sendMessage: () => void
}

const ChatContext = createContext<ChatContextValue | null>(null)
const DEFAULT_SESSION_ID = "active"

const INITIAL_STATE: ChatState = {
  activeSessionId: DEFAULT_SESSION_ID,
  sessions: {
    [DEFAULT_SESSION_ID]: {
      id: DEFAULT_SESSION_ID,
      messages: [
        {
          id: "welcome",
          content: "Hello! I'm your AI assistant. How can I help you today?",
          role: "assistant",
        },
      ],
      draft: "",
      pendingAttachments: [],
      pendingReplies: 0,
    },
  },
}

function updateSession(
  state: ChatState,
  sessionId: string,
  update: (session: ChatSession) => ChatSession,
): ChatState {
  const session = state.sessions[sessionId]
  if (!session) return state

  return {
    ...state,
    sessions: {
      ...state.sessions,
      [sessionId]: update(session),
    },
  }
}

function stateFromPersisted(persisted: PersistedChatState): ChatState {
  const sessions = Object.fromEntries(
    Object.entries(persisted.sessions).map(([key, session]) => [
      key,
      {
        ...session,
        pendingAttachments: [],
        pendingReplies: session.pendingReplies ?? 0,
      },
    ]),
  )
  if (Object.keys(sessions).length === 0) return INITIAL_STATE
  const activeSessionId = sessions[persisted.activeSessionId] ? persisted.activeSessionId : Object.keys(sessions)[0]
  return { activeSessionId, sessions }
}

function chatReducer(state: ChatState, action: ChatAction): ChatState {
  switch (action.type) {
    case "set-draft":
      return updateSession(state, action.sessionId, (session) => ({
        ...session,
        draft: action.value,
      }))
    case "add-attachments":
      return updateSession(state, action.sessionId, (session) => ({
        ...session,
        pendingAttachments: [...session.pendingAttachments, ...action.attachments],
      }))
    case "remove-attachment":
      return updateSession(state, action.sessionId, (session) => ({
        ...session,
        pendingAttachments: session.pendingAttachments.filter(
          (attachment) => attachment.id !== action.attachmentId,
        ),
      }))
    case "send":
      return updateSession(state, action.sessionId, (session) => ({
        ...session,
        messages: [...session.messages, action.message],
        draft: "",
        pendingAttachments: [],
        pendingReplies: session.pendingReplies + 1,
      }))
    case "receive":
      return updateSession(state, action.sessionId, (session) => ({
        ...session,
        messages: [...session.messages, action.message],
        pendingReplies: Math.max(0, session.pendingReplies - 1),
      }))
    case "hydrate":
      return stateFromPersisted(action.state)
  }
}

function createId(prefix: string) {
  return `${prefix}-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 9)}`
}

function formatTimestamp() {
  return new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })
}

export function ChatSessionProvider({ children }: { children: React.ReactNode }) {
  const { user, isLoading: authLoading } = useAuth()
  const [state, dispatch] = useReducer(chatReducer, INITIAL_STATE)
  const [isHydrated, setIsHydrated] = useState(false)
  const responseTimersRef = useRef(new Set<number>())
  const objectUrlsRef = useRef(new Set<string>())
  const uploadedAttachmentsRef = useRef(new Map<string, StoredAttachment>())
  const activeSession = state.sessions[state.activeSessionId]

  useEffect(() => {
    if (authLoading) return
    if (!user) {
      dispatch({ type: "hydrate", state: INITIAL_STATE })
      setIsHydrated(true)
      return
    }

    let active = true
    setIsHydrated(false)
    fetch("/api/user/data", { credentials: "include" })
      .then(async (response) => {
        if (!response.ok) return null
        return (await response.json()) as { data?: { chat?: PersistedChatState | null } }
      })
      .then((payload) => {
        if (active) dispatch({ type: "hydrate", state: payload?.data?.chat ?? INITIAL_STATE })
      })
      .catch(() => {
        if (active) dispatch({ type: "hydrate", state: INITIAL_STATE })
      })
      .finally(() => {
        if (active) setIsHydrated(true)
      })

    return () => {
      active = false
    }
  }, [authLoading, user?.id])

  useEffect(() => {
    if (!isHydrated || !user) return
    const timer = window.setTimeout(() => {
      const chat: PersistedChatState = {
        activeSessionId: state.activeSessionId,
        sessions: Object.fromEntries(
          Object.entries(state.sessions).map(([key, session]) => [
            key,
            {
              id: session.id,
              messages: session.messages,
              draft: session.draft,
              pendingReplies: session.pendingReplies,
            },
          ]),
        ),
      }
      void fetch("/api/user/data", {
        method: "PUT",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ data: { chat } }),
      })
    }, 500)
    return () => window.clearTimeout(timer)
  }, [isHydrated, state, user?.id])

  useEffect(() => {
    const responseTimers = responseTimersRef.current
    const objectUrls = objectUrlsRef.current

    return () => {
      responseTimers.forEach((timer) => window.clearTimeout(timer))
      objectUrls.forEach((url) => URL.revokeObjectURL(url))
    }
  }, [])

  const setDraft = useCallback(
    (value: string) => {
      dispatch({ type: "set-draft", sessionId: activeSession.id, value })
    },
    [activeSession.id],
  )

  const addAttachments = useCallback(
    (files: File[]) => {
      const attachments = files
        .filter((file) => file.type.startsWith("image/"))
        .map((file) => {
          const url = URL.createObjectURL(file)
          objectUrlsRef.current.add(url)
          return {
            id: createId("attachment"),
            name: file.name,
            url,
            file,
          }
        })

      if (attachments.length === 0) return
      dispatch({
        type: "add-attachments",
        sessionId: state.activeSessionId,
        attachments,
      })

      for (const attachment of attachments) {
        const body = new FormData()
        body.append("file", attachment.file)
        void fetch("/api/user/attachments", {
          method: "POST",
          credentials: "include",
          body,
        })
          .then(async (response) => {
            if (!response.ok) return
            const payload = (await response.json()) as { attachment?: StoredAttachment }
            if (payload.attachment) {
              uploadedAttachmentsRef.current.set(attachment.id, payload.attachment)
            }
          })
          .catch(() => undefined)
      }
    },
    [state.activeSessionId],
  )

  const removeAttachment = useCallback(
    (attachmentId: string) => {
      const attachment = activeSession.pendingAttachments.find(
        (item) => item.id === attachmentId,
      )
      if (attachment) {
        URL.revokeObjectURL(attachment.url)
        objectUrlsRef.current.delete(attachment.url)
      }
      dispatch({
        type: "remove-attachment",
        sessionId: activeSession.id,
        attachmentId,
      })
    },
    [activeSession.id, activeSession.pendingAttachments],
  )

  const sendMessage = useCallback(() => {
    const content = activeSession.draft.trim()
    if (!content && activeSession.pendingAttachments.length === 0) return

    const sessionId = activeSession.id
    const message: ChatMessage = {
      id: createId("message"),
      content,
      role: "user",
      timestamp: formatTimestamp(),
      attachments:
        activeSession.pendingAttachments.length > 0
          ? activeSession.pendingAttachments.map(({ id, name, url }) => {
              const stored = uploadedAttachmentsRef.current.get(id)
              return {
                id,
                name,
                url: stored ? `/api/user/attachments/${stored.filename}` : url,
                filename: stored?.filename,
                mimeType: stored?.mimeType,
                size: stored?.size,
                createdAt: stored?.createdAt,
              }
            })
          : undefined,
    }

    dispatch({ type: "send", sessionId, message })

    const requestPayload = {
      prompt: content || "User attached files for analysis.",
      sessionId,
      model: "default",
      attachments: activeSession.pendingAttachments.map(({ id, name, url }) => ({ id, name, url })),
    }

    void fetch("/api/chat", {
      method: "POST",
      credentials: "include",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(requestPayload),
    })
      .then(async (response) => {
        const payload = (await response.json().catch(() => ({}))) as {
          message?: string
          error?: string
        }

        if (!response.ok) {
          throw new Error(payload.message || payload.error || "The LLM service rejected the request.")
        }

        dispatch({
          type: "receive",
          sessionId,
          message: {
            id: createId("message"),
            content:
              typeof payload.message === "string" && payload.message.trim().length > 0
                ? payload.message
                : "The model responded without any readable text.",
            role: "assistant",
            timestamp: formatTimestamp(),
          },
        })
      })
      .catch((error) => {
        dispatch({
          type: "receive",
          sessionId,
          message: {
            id: createId("message"),
            content:
              error instanceof Error
                ? error.message
                : "Unable to reach the local LLM service. Check that the Python backend is running on http://127.0.0.1:8000.",
            role: "assistant",
            timestamp: formatTimestamp(),
          },
        })
      })
  }, [activeSession])

  const value = useMemo<ChatContextValue>(
    () => ({
      activeSession,
      activeSessionId: state.activeSessionId,
      isResponding: activeSession.pendingReplies > 0,
      setDraft,
      addAttachments,
      removeAttachment,
      sendMessage,
    }),
    [activeSession, state.activeSessionId, setDraft, addAttachments, removeAttachment, sendMessage],
  )

  return <ChatContext.Provider value={value}>{children}</ChatContext.Provider>
}

export function useActiveChatSession() {
  const context = useContext(ChatContext)
  if (!context) {
    throw new Error("useActiveChatSession must be used within ChatSessionProvider")
  }
  return context
}
