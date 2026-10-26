"use client"

import { useState } from "react"
import Link from "next/link"
import {
  Box,
  Folder,
  History,
  LogOut,
  MessageSquare,
  PanelLeftClose,
  PanelLeftOpen,
  Search,
  Settings2,
  ShieldCheck,
  Sparkles,
  TrendingUp,
  UserRound,
} from "lucide-react"
import { ChatConversation } from "./chat-conversation"
import { useAuth } from "@/components/auth/auth-provider"
import { cn } from "@/lib/utils"
import { Tip } from "@/components/ui/tooltip"

const NAV_ITEMS = [
  { label: "Search", icon: Search },
  { label: "New Chat", icon: MessageSquare },
  { label: "Imagine", icon: Sparkles },
  { label: "Automations", icon: TrendingUp },
  { label: "Skills", icon: Settings2 },
  { label: "Projects", icon: Folder },
  { label: "History", icon: History },
]

export function ChatPage() {
  const [isSidebarOpen, setIsSidebarOpen] = useState(true)
  const { user, signOut } = useAuth()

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
            <div className="flex h-8 w-8 items-center justify-center rounded-md bg-primary/15 text-primary">
              <MessageSquare className="h-4 w-4" />
            </div>
          )}
          {isSidebarOpen && (
            <Tip label="Collapse the sidebar" side="right">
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
          aria-label="Chat navigation"
        >
          {NAV_ITEMS.map(({ label, icon: Icon }) => (
            <Tip key={label} label={label} side="right">
              <button
                type="button"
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

          {user?.role === "admin" && (
            <div className={cn(isSidebarOpen ? "px-3 pt-1" : "px-2 pt-1")}>
              <Tip label="Manage all user accounts and workspace data" side="right">
                <Link
                  href="/admin"
                  className={cn(
                    "flex w-full items-center rounded-lg border border-primary/40 bg-primary/10 text-primary transition-colors hover:bg-primary/20",
                    isSidebarOpen ? "gap-3 px-3 py-2.5" : "justify-center px-2 py-2.5",
                  )}
                >
                  <ShieldCheck className="h-4 w-4 shrink-0" />
                  {isSidebarOpen && <span className="text-sm font-medium">User Management</span>}
                </Link>
              </Tip>
            </div>
          )}

          <div className={cn("mt-auto border-t border-border", isSidebarOpen ? "pt-4" : "pt-3")}>
            <Tip label={user ? "Sign out of your account" : "Sign in to your account"} side="right">
              <button
                type="button"
                onClick={() => {
                  if (user) void signOut()
                  else window.location.assign("/signin")
                }}
                className={cn(
                  "flex w-full items-center rounded-lg border border-border text-muted-foreground transition-colors hover:bg-hover hover:text-foreground",
                  isSidebarOpen ? "gap-3 px-3 py-2.5" : "justify-center px-2 py-2.5",
                )}
              >
                {user?.profilePictureUrl ? (
                  <img src={user.profilePictureUrl} alt="" className="h-4 w-4 shrink-0 rounded-full object-cover" />
                ) : (
                  <UserRound className="h-4 w-4 shrink-0" />
                )}
                {isSidebarOpen && (
                  <>
                    <span className="text-sm font-medium">{user?.firstName ?? "User"}</span>
                    {user?.role === "admin" && (
                      <span className="rounded-full bg-primary/15 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wide text-primary">
                        Admin
                      </span>
                    )}
                    <span className="ml-auto flex items-center gap-1 text-xs text-muted-foreground">
                      {user ? "Sign out" : "Sign in"}
                      {user && <LogOut className="h-3 w-3" />}
                    </span>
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
              <Tip label="Expand the sidebar" side="right">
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
          <Link
            href="/viewer"
            className="flex shrink-0 items-center gap-2 rounded-md border border-border bg-secondary px-3 py-1.5 text-xs font-medium text-secondary-foreground transition-colors hover:bg-hover"
          >
            <Box className="h-4 w-4" />
            <span className="hidden sm:inline">Assembly Viewer</span>
          </Link>
        </header>

        <ChatConversation variant="full" />
      </div>
    </div>
  )
}
