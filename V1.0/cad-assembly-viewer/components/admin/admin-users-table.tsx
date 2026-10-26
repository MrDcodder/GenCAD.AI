"use client"

import { useMemo, useState, useTransition } from "react"
import Link from "next/link"
import {
  ArrowLeft,
  Check,
  LoaderCircle,
  Search,
  ShieldCheck,
  ShieldOff,
  UserRound,
  X,
} from "lucide-react"
import { Button } from "@/components/ui/button"
import { Tip } from "@/components/ui/tooltip"
import { cn } from "@/lib/utils"
import type { AdminUserRow, UserRole } from "@/lib/auth/types"

type SortKey = keyof AdminUserRow

const COLUMNS: { key: SortKey; label: string; align?: "right"; className?: string }[] = [
  { key: "displayName", label: "Name" },
  { key: "email", label: "Email" },
  { key: "role", label: "Role" },
  { key: "dateOfBirth", label: "Date of birth" },
  { key: "createdAt", label: "Registered" },
  { key: "lastLoginAt", label: "Last login" },
  { key: "loginCount", label: "Logins", align: "right" },
  { key: "messageCount", label: "Messages", align: "right" },
  { key: "chatSessions", label: "Chats", align: "right" },
  { key: "attachmentCount", label: "Images", align: "right" },
  { key: "voiceNoteCount", label: "Voice notes", align: "right" },
  { key: "modelCount", label: "Models", align: "right" },
  { key: "storageBytes", label: "Storage", align: "right" },
  { key: "declarationAccepted", label: "Declaration" },
  { key: "id", label: "User ID", className: "font-mono text-[11px]" },
]

function formatBytes(bytes: number) {
  if (bytes < 1024) return `${bytes} B`
  const units = ["KB", "MB", "GB"]
  let value = bytes / 1024
  let unit = 0
  while (value >= 1024 && unit < units.length - 1) {
    value /= 1024
    unit += 1
  }
  return `${value.toFixed(value >= 10 ? 0 : 1)} ${units[unit]}`
}

function formatDate(value: string | null) {
  if (!value) return "—"
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return "—"
  return date.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  })
}

function formatDay(value: string) {
  if (!value) return "—"
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "2-digit" })
}

function cellValue(row: AdminUserRow, key: SortKey) {
  const value = row[key]
  if (key === "storageBytes") return value as number
  if (typeof value === "number") return value
  if (typeof value === "boolean") return value ? 1 : 0
  return String(value ?? "")
}

export function AdminUsersTable({ rows, viewerId }: { rows: AdminUserRow[]; viewerId: string }) {
  const [query, setQuery] = useState("")
  const [sortKey, setSortKey] = useState<SortKey>("createdAt")
  const [sortDir, setSortDir] = useState<"asc" | "desc">("asc")
  const [pendingId, setPendingId] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [isPending, startTransition] = useTransition()

  const filtered = useMemo(() => {
    const needle = query.trim().toLowerCase()
    const base = needle
      ? rows.filter((row) =>
          [row.displayName, row.email, row.id, row.role].some((value) =>
            String(value).toLowerCase().includes(needle),
          ),
        )
      : rows

    const factor = sortDir === "asc" ? 1 : -1
    return [...base].sort((a, b) => {
      const left = cellValue(a, sortKey)
      const right = cellValue(b, sortKey)
      if (left < right) return -1 * factor
      if (left > right) return 1 * factor
      return 0
    })
  }, [rows, query, sortKey, sortDir])

  const totals = useMemo(
    () =>
      rows.reduce(
        (acc, row) => ({
          users: acc.users + 1,
          admins: acc.admins + (row.role === "admin" ? 1 : 0),
          messages: acc.messages + row.messageCount,
          storage: acc.storage + row.storageBytes,
        }),
        { users: 0, admins: 0, messages: 0, storage: 0 },
      ),
    [rows],
  )

  function toggleSort(key: SortKey) {
    if (key === sortKey) {
      setSortDir((dir) => (dir === "asc" ? "desc" : "asc"))
      return
    }
    setSortKey(key)
    setSortDir("asc")
  }

  function changeRole(row: AdminUserRow, role: UserRole) {
    if (row.role === role) return
    setPendingId(row.id)
    setError(null)

    startTransition(async () => {
      try {
        const response = await fetch(`/api/admin/users/${row.id}/role`, {
          method: "PATCH",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ role }),
        })
        const payload = (await response.json().catch(() => null)) as { message?: string } | null

        if (!response.ok) {
          setError(payload?.message ?? "Unable to update the role")
          return
        }
        window.location.reload()
      } catch {
        setError("Network error while updating the role")
      } finally {
        setPendingId(null)
      }
    })
  }

  return (
    <div className="flex h-full min-h-0 flex-col">
      <header className="flex shrink-0 flex-wrap items-center justify-between gap-3 border-b border-border bg-panel px-5 py-3">
        <div className="flex items-center gap-3">
          <span className="flex h-9 w-9 items-center justify-center rounded-lg bg-primary/15 text-primary">
            <ShieldCheck className="h-5 w-5" />
          </span>
          <div>
            <h1 className="text-sm font-semibold">User Management</h1>
            <p className="text-xs text-muted-foreground">
              {totals.users} {totals.users === 1 ? "user" : "users"} · {totals.admins} admin
              {totals.admins === 1 ? "" : "s"} · {totals.messages} messages ·{" "}
              {formatBytes(totals.storage)} stored
            </p>
          </div>
        </div>

        <div className="flex items-center gap-2">
          <div className="relative">
            <Search className="pointer-events-none absolute left-2.5 top-1/2 h-4 w-4 -translate-y-1/2 text-muted-foreground" />
            <input
              type="text"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Filter by name, email or ID"
              aria-label="Filter users by name, email or ID"
              className="h-8 w-64 rounded-md border border-border bg-input pl-8 pr-2 text-xs outline-none focus:border-primary"
            />
          </div>
          <Tip label="Back to chat" side="bottom">
            <Button variant="outline" size="sm" nativeButton={false} render={<Link href="/chat" />}>
              <ArrowLeft />
              Chat
            </Button>
          </Tip>
        </div>
      </header>

      {error && (
        <p
          role="alert"
          className="flex shrink-0 items-center gap-2 border-b border-destructive/30 bg-destructive/10 px-5 py-2 text-xs text-destructive"
        >
          <X className="h-3.5 w-3.5" />
          {error}
        </p>
      )}

      <div className="min-h-0 flex-1 overflow-auto">
        <table className="w-full border-collapse text-xs">
          <thead className="sticky top-0 z-10 bg-muted/95 backdrop-blur">
            <tr>
              {COLUMNS.map((column) => (
                <th
                  key={column.key}
                  scope="col"
                  className={cn(
                    "border-b border-border px-3 py-2 text-left font-semibold whitespace-nowrap",
                    column.align === "right" && "text-right",
                    column.className,
                  )}
                >
                  <Tip label={`Sort by ${column.label}`} side="bottom">
                    <button
                      type="button"
                      onClick={() => toggleSort(column.key)}
                      aria-label={`Sort by ${column.label}`}
                      className={cn(
                        "inline-flex items-center gap-1 rounded transition-colors hover:text-foreground",
                        column.align === "right" && "flex-row-reverse",
                      )}
                    >
                      {column.label}
                      {sortKey === column.key && (
                        <span aria-hidden="true">{sortDir === "asc" ? "▲" : "▼"}</span>
                      )}
                    </button>
                  </Tip>
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {filtered.length === 0 ? (
              <tr>
                <td colSpan={COLUMNS.length} className="px-3 py-10 text-center text-muted-foreground">
                  No users match “{query}”.
                </td>
              </tr>
            ) : (
              filtered.map((row) => {
                const isSelf = row.id === viewerId
                const isRowBusy = pendingId === row.id
                const isAdmin = row.role === "admin"
                const nextRole: UserRole = isAdmin ? "user" : "admin"
                const isLocked = isSelf
                return (
                  <tr
                    key={row.id}
                    className={cn(
                      "border-b border-border/60 transition-colors hover:bg-muted/40",
                      isSelf && "bg-primary/5",
                    )}
                  >
                    <td className="px-3 py-2 whitespace-nowrap">
                      <span className="inline-flex items-center gap-2 font-medium">
                        <span className="relative flex h-5 w-5 items-center justify-center rounded-full bg-muted text-muted-foreground">
                          <UserRound className="h-3 w-3" />
                          {row.hasProfilePicture && (
                            <span
                              title="Has a profile picture"
                              className="absolute -right-0.5 -bottom-0.5 h-1.5 w-1.5 rounded-full bg-primary"
                            />
                          )}
                        </span>
                        {row.displayName || "—"}
                        {isSelf && (
                          <span className="rounded-full bg-muted px-1.5 py-0.5 text-[10px] font-medium text-muted-foreground">
                            You
                          </span>
                        )}
                      </span>
                    </td>
                    <td className="px-3 py-2 whitespace-nowrap">{row.email}</td>
                    <td className="px-3 py-2">
                      <span className="inline-flex items-center gap-2">
                        <span
                          className={cn(
                            "inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-[10px] font-semibold uppercase tracking-wide",
                            row.role === "admin"
                              ? "bg-primary/15 text-primary"
                              : "bg-muted text-muted-foreground",
                          )}
                        >
                          {row.role}
                        </span>
                        <Tip
                          label={
                            isSelf
                              ? "You cannot change your own admin access"
                              : nextRole === "admin"
                                ? `Grant admin access to ${row.displayName || row.email}`
                                : `Remove admin access from ${row.displayName || row.email}`
                          }
                          side="left"
                        >
                          <Button
                            variant="ghost"
                            size="icon-xs"
                            nativeButton
                            disabled={isRowBusy || isPending}
                            aria-disabled={isLocked || undefined}
                            className={cn(isLocked && "opacity-40")}
                            onClick={() => {
                              if (isLocked) return
                              changeRole(row, nextRole)
                            }}
                          >
                            {isRowBusy ? (
                              <LoaderCircle className="animate-spin" />
                            ) : nextRole === "admin" ? (
                              <ShieldCheck />
                            ) : (
                              <ShieldOff />
                            )}
                          </Button>
                        </Tip>
                      </span>
                    </td>
                    <td className="px-3 py-2 whitespace-nowrap">{formatDay(row.dateOfBirth)}</td>
                    <td className="px-3 py-2 whitespace-nowrap">{formatDate(row.createdAt)}</td>
                    <td className="px-3 py-2 whitespace-nowrap">{formatDate(row.lastLoginAt)}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{row.loginCount}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{row.messageCount}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{row.chatSessions}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{row.attachmentCount}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{row.voiceNoteCount}</td>
                    <td className="px-3 py-2 text-right tabular-nums">{row.modelCount}</td>
                    <td className="px-3 py-2 text-right tabular-nums whitespace-nowrap">
                      {formatBytes(row.storageBytes)}
                    </td>
                    <td className="px-3 py-2">
                      {row.declarationAccepted ? (
                        <span className="inline-flex items-center gap-1 text-primary">
                          <Check className="h-3.5 w-3.5" />
                          Accepted
                        </span>
                      ) : (
                        <span className="text-muted-foreground">Pending</span>
                      )}
                    </td>
                    <td className="px-3 py-2 font-mono text-[11px] text-muted-foreground">
                      {row.id}
                    </td>
                  </tr>
                )
              })
            )}
          </tbody>
        </table>
      </div>

      <footer className="flex shrink-0 items-center justify-between gap-3 border-t border-border bg-panel px-5 py-2 text-xs text-muted-foreground">
        <span>
          Showing {filtered.length} of {rows.length}
        </span>
        <span className="inline-flex items-center gap-1.5">
          <ShieldCheck className="h-3.5 w-3.5" />
          Use the role control to grant or remove admin access
        </span>
      </footer>
    </div>
  )
}
