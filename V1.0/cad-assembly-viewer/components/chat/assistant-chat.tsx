"use client"

import { useEffect, useState, type KeyboardEvent } from "react"
import {
  ArrowDown,
  ArrowUp,
  Folder,
  History,
  LogOut,
  MessageSquare,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  Search,
  Send,
  Settings,
  Sparkles,
  TrendingUp,
  User,
  X,
} from "lucide-react"
import { useAuth } from "@/components/auth/auth-provider"
import { Tip } from "@/components/ui/tooltip"
import { cn } from "@/lib/utils"

type ChatMessage = {
  id: number
  content: string
  isUser: boolean
  timestamp: string
}

const NAV_ITEMS = [
  { label: "Search", icon: Search },
  { label: "New chat", icon: Plus },
  { label: "Imagine", icon: Sparkles },
  { label: "Automations", icon: TrendingUp },
  { label: "Skills", icon: Settings },
  { label: "Projects", icon: Folder },
  { label: "History", icon: History },
]

const getTimestamp = () =>
  new Date().toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })

export function AssistantChat() {
  const { user, signOut, signOutEverywhere } = useAuth()
  const [isSidebarOpen, setIsSidebarOpen] = useState(true)
  const [isSearchOpen, setIsSearchOpen] = useState(false)
  const [isUserMenuOpen, setIsUserMenuOpen] = useState(false)
  const [isModelMenuOpen, setIsModelMenuOpen] = useState(false)
  const [serviceState, setServiceState] = useState<{
    activeMode: string
    llm: { active: string; status: string }
    cad: { active: string; status: string }
  } | null>(null)
  const [inputValue, setInputValue] = useState("")
  const [messages, setMessages] = useState<ChatMessage[]>([
    {
      id: 1,
      content: "Hello! I'm your assistant. How can I help you today?",
      isUser: false,
      timestamp: getTimestamp(),
    },
  ])

  useEffect(() => {
    const refreshStatus = async () => {
      try {
        const response = await fetch("/api/health", { cache: "no-store" })
        if (!response.ok) return
        const payload = (await response.json()) as {
          activeMode?: string
          llm?: { active?: string; status?: string }
          cad?: { active?: string; status?: string }
        }
        setServiceState({
          activeMode: payload.activeMode ?? "offline",
          llm: {
            active: payload.llm?.active ?? "unknown",
            status: payload.llm?.status ?? "offline",
          },
          cad: {
            active: payload.cad?.active ?? "unknown",
            status: payload.cad?.status ?? "offline",
          },
        })
      } catch {
        setServiceState({
          activeMode: "offline",
          llm: { active: "unknown", status: "offline" },
          cad: { active: "unknown", status: "offline" },
        })
      }
    }

    void refreshStatus()
    const timer = window.setInterval(() => {
      void refreshStatus()
    }, 15000)

    return () => window.clearInterval(timer)
  }, [])

  const handleSendMessage = () => {
    if (!inputValue.trim()) return

    const userMessage: ChatMessage = {
      id: Date.now(),
      content: inputValue,
      isUser: true,
      timestamp: getTimestamp(),
    }

    setMessages((current) => [...current, userMessage])
    setInputValue("")

    window.setTimeout(() => {
      const assistantMessage: ChatMessage = {
        id: Date.now() + 1,
        content: `I received your message: "${inputValue}". How else can I assist you?`,
        isUser: false,
        timestamp: getTimestamp(),
      }

      setMessages((current) => [...current, assistantMessage])
    }, 1000)
  }

  const handleKeyDown = (event: KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault()
      handleSendMessage()
    }
  }

  return (
    <div className="flex h-screen w-full overflow-hidden bg-background text-foreground">
      <aside
        className="flex min-w-0 shrink-0 flex-col overflow-hidden border-r border-border bg-background transition-[width] duration-200"
        style={{
          width: isSidebarOpen ? 256 : 64,
          flexBasis: isSidebarOpen ? "256px" : "64px",
        }}
      >
        <div
          className={cn(
            "flex h-14 shrink-0 items-center border-b border-border",
            isSidebarOpen ? "justify-between px-4" : "justify-center px-2",
          )}
        >
          {isSidebarOpen && (
            <div className="flex items-center gap-3">
              <div className="flex h-8 w-8 items-center justify-center rounded-md bg-primary/15 text-primary">
                <MessageSquare className="h-4 w-4" />
              </div>
              <span className="text-xl font-bold">Assistant</span>
            </div>
          )}
          {isSidebarOpen && (
            <Tip label="Collapse sidebar" side="right">
              <button
                type="button"
                onClick={() => setIsSidebarOpen(false)}
                className="rounded-md p-2 text-muted-foreground transition-colors hover:bg-hover hover:text-foreground"
              >
                <PanelLeftClose className="h-4 w-4" />
              </button>
            </Tip>
          )}
        </div>

        <nav
          className={cn(
            "flex flex-1 flex-col overflow-y-auto py-4",
            isSidebarOpen ? "space-y-1 px-3" : "space-y-1 px-2",
          )}
          aria-label="Assistant navigation"
        >
          {NAV_ITEMS.map(({ label, icon: Icon }) => (
            <Tip key={label} label={label} side="right">
              <button
                type="button"
                onClick={label === "Search" ? () => setIsSearchOpen(true) : undefined}
                className={cn(
                  "flex w-full items-center rounded-lg border border-border text-muted-foreground transition-colors hover:bg-hover hover:text-foreground",
                  isSidebarOpen ? "gap-3 px-3 py-2.5" : "justify-center px-2 py-2.5",
                )}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {isSidebarOpen && <span className="text-sm font-medium">{label}</span>}
              </button>
            </Tip>
          ))}

          <div className={cn("mt-auto border-t border-border", isSidebarOpen ? "pt-4" : "pt-3")}>
            <Tip label={user ? "Account" : "Sign in"} side="right">
              <button
                type="button"
                onClick={() => {
                  if (!user) window.location.assign("/signin")
                  else setIsUserMenuOpen((current) => !current)
                }}
                className={cn(
                  "flex w-full items-center rounded-lg border border-border text-muted-foreground transition-colors hover:bg-hover hover:text-foreground",
                  isSidebarOpen ? "gap-3 px-3 py-2.5" : "justify-center px-2 py-2.5",
                )}
              >
                {user?.profilePictureUrl ? (
                  <img src={user.profilePictureUrl} alt="" className="h-4 w-4 shrink-0 rounded-full object-cover" />
                ) : (
                  <User className="h-4 w-4 shrink-0" />
                )}
                {isSidebarOpen && (
                  <>
                    <span className="text-sm font-medium">{user?.firstName ?? "User"}</span>
                    <span className="ml-auto text-xs text-muted-foreground">{user ? "Account" : "Sign in"}</span>
                  </>
                )}
              </button>
            </Tip>
          </div>
        </nav>
      </aside>

      <div className="flex min-w-0 flex-1 flex-col overflow-hidden">
        <header className="flex h-14 shrink-0 items-center justify-between gap-4 border-b border-border px-4">
          <div className="flex min-w-0 flex-1 items-center gap-3">
            {!isSidebarOpen && (
              <Tip label="Expand sidebar" side="right">
                <button
                  type="button"
                  onClick={() => setIsSidebarOpen(true)}
                  className="shrink-0 rounded-md p-2 text-muted-foreground transition-colors hover:bg-hover hover:text-foreground"
                >
                  <PanelLeftOpen className="h-4 w-4" />
                </button>
              </Tip>
            )}
            <div className="relative min-w-0 max-w-md flex-1">
              <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
              <input
                type="text"
                placeholder="Search or ask..."
                className="w-full border-none bg-transparent py-2 pl-10 pr-4 text-sm outline-none"
              />
            </div>
          </div>
          <div className="flex shrink-0 items-center gap-2">
            <div className="flex items-center gap-2 rounded-full border border-border bg-muted/30 px-2.5 py-1 text-[11px] font-medium text-muted-foreground">
              <span
                className={cn(
                  "h-2 w-2 rounded-full",
                  serviceState?.activeMode === "offline" ? "bg-red-500" : "bg-emerald-500",
                )}
              />
              <span>
                {serviceState?.activeMode === "offline"
                  ? "Offline"
                  : serviceState?.activeMode === "llm"
                    ? "LLM local"
                    : "CAD local"}
              </span>
            </div>
            <Tip label="Select model" side="top">
              <button
                type="button"
                onClick={() => setIsModelMenuOpen((current) => !current)}
                className="flex items-center gap-1 rounded-md px-2 py-1.5 text-sm font-medium transition-colors hover:bg-hover"
              >
                Model 2
                <ArrowDown className="h-3 w-3" />
              </button>
            </Tip>
            <Tip label="Close model menu" side="top">
              <button
                type="button"
                onClick={() => setIsModelMenuOpen(false)}
                className="rounded-md p-2 text-muted-foreground transition-colors hover:bg-hover hover:text-foreground"
              >
                <X className="h-4 w-4" />
              </button>
            </Tip>
          </div>
        </header>

        <main className="flex-1 overflow-y-auto p-4">
          <div className="mx-auto mb-6 max-w-2xl text-center">
            <p className="whitespace-pre-line italic text-muted-foreground">
              {"In the quiet moments between thoughts,\nwe find the echoes of our deepest questions."}
            </p>
          </div>

          <div className="space-y-4">
            {messages.map((message) => (
              <div
                key={message.id}
                className={cn(
                  "flex max-w-2xl",
                  message.isUser ? "justify-end" : "justify-start",
                )}
              >
                <div className={cn("flex items-end gap-2", message.isUser && "text-right")}>
                  {!message.isUser && (
                    <div className="flex h-9 w-9 items-center justify-center rounded-full bg-primary/20">
                      <div className="h-5 w-5 rounded-full bg-primary" />
                    </div>
                  )}
                  <div
                    className={cn(
                      "max-w-xs rounded-lg p-3",
                      message.isUser ? "bg-primary/20" : "bg-border/50",
                    )}
                  >
                    <p className="whitespace-pre-wrap text-sm">{message.content}</p>
                    <span className="mt-1 block text-xs text-muted-foreground">{message.timestamp}</span>
                  </div>
                  {message.isUser && (
                    <div className="flex h-9 w-9 items-center justify-center rounded-full bg-primary/20">
                      <div className="h-5 w-5 rounded-full bg-primary" />
                    </div>
                  )}
                </div>
              </div>
            ))}
          </div>
        </main>

        <div className="flex items-center gap-2 border-t border-border p-4">
          <Tip label="Open model menu" side="top">
            <button
              type="button"
              onClick={() => setIsModelMenuOpen((current) => !current)}
              className="rounded-md p-2 transition-colors hover:bg-hover"
            >
              <ArrowUp className="h-4 w-4" />
            </button>
          </Tip>
          <div className="flex-1">
            <textarea
              placeholder="Ask assistant..."
              value={inputValue}
              onChange={(event) => setInputValue(event.target.value)}
              onKeyDown={handleKeyDown}
              className="min-h-[44px] w-full resize-none border-none bg-transparent p-0 text-sm focus:outline-none"
              rows={1}
            />
          </div>
          <Tip label={inputValue.trim() ? "Send message" : "Type a message to send"} side="left">
            <button
              type="button"
              onClick={handleSendMessage}
              disabled={!inputValue.trim()}
              className="rounded-md p-2 transition-colors hover:bg-hover disabled:opacity-50"
            >
              <Send className="h-4 w-4" />
            </button>
          </Tip>
        </div>
      </div>

      {isSearchOpen && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-background/80 backdrop-blur-sm">
          <div className="w-full max-w-md rounded-lg bg-card p-6">
            <h2 className="mb-4 text-lg font-semibold">Search</h2>
            <input
              type="text"
              placeholder="Search chats..."
              className="w-full rounded-lg border border-border p-3 focus:outline-none focus:ring-2 focus:ring-primary"
            />
            <Tip label="Cancel search" side="top">
              <button
                type="button"
                onClick={() => setIsSearchOpen(false)}
                className="mt-4 w-full rounded border border-border p-2 transition-colors hover:bg-hover"
              >
                Cancel
              </button>
            </Tip>
          </div>
        </div>
      )}

      {isUserMenuOpen && (
        <div className="fixed inset-0 z-50 flex items-end justify-end bg-background/80 p-4 backdrop-blur-sm">
          <div className="w-48 rounded-lg bg-card p-4">
            <Tip label="Sign out everywhere" side="top">
              <button type="button" onClick={() => void signOutEverywhere()} className="flex w-full items-center px-3 py-2 text-sm text-muted-foreground hover:bg-accent hover:text-foreground">
                <LogOut className="mr-3 h-4 w-4" />
                <span>Sign out everywhere</span>
              </button>
            </Tip>
            <Tip label="Sign out of your account" side="top">
              <button
                type="button"
                onClick={() => {
                  setIsUserMenuOpen(false)
                  void signOut()
                }}
                className="mb-2 flex w-full items-center rounded px-2 py-2 text-left transition-colors hover:bg-hover"
              >
                <LogOut className="mr-3 h-4 w-4" />
                <span>Sign out</span>
              </button>
            </Tip>
            <Tip label="Open settings" side="top">
              <button
                type="button"
                onClick={() => setIsUserMenuOpen(false)}
                className="flex w-full items-center rounded px-2 py-2 text-left transition-colors hover:bg-hover"
              >
                <Settings className="mr-3 h-4 w-4" />
                <span>Settings</span>
              </button>
            </Tip>
          </div>
        </div>
      )}

      {isModelMenuOpen && (
        <div className="fixed inset-0 z-50 flex items-start justify-start bg-background/80 p-4 backdrop-blur-sm">
          <div className="w-48 rounded-lg bg-card p-4">
            <Tip label="Use Model 2" side="top">
              <button
                type="button"
                onClick={() => setIsModelMenuOpen(false)}
                className="flex w-full items-center rounded px-2 py-2 text-left transition-colors hover:bg-hover"
              >
                <span className="mr-3">Model 2</span>
                <span className="ml-auto">✓</span>
              </button>
            </Tip>
            <Tip label="Use Model 1" side="top">
              <button
                type="button"
                onClick={() => setIsModelMenuOpen(false)}
                className="flex w-full items-center rounded px-2 py-2 text-left transition-colors hover:bg-hover"
              >
                <span className="mr-3">Model 1</span>
              </button>
            </Tip>
          </div>
        </div>
      )}
    </div>
  )
}

export default AssistantChat
