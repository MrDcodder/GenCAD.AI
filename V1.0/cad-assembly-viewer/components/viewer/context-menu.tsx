"use client"

import { useEffect, useRef } from "react"
import { Box, Focus, Info, ScanEye, EyeOff, Eye, Trash2, XCircle } from "lucide-react"
import type { ThreeViewer, ContextMenuPayload } from "@/lib/viewer/ThreeViewer"
import type { AssemblyNode, ViewerState } from "@/lib/viewer/types"
import { Tip } from "@/components/ui/tooltip"

interface Props {
  payload: ContextMenuPayload
  viewer: ThreeViewer | null
  state: ViewerState
  onClose: () => void
  onShowProperties: (id: string) => void
}

function findAssemblyNode(node: AssemblyNode, objectId: string): AssemblyNode | null {
  if (node.objectId === objectId) return node
  for (const child of node.children) {
    const match = findAssemblyNode(child, objectId)
    if (match) return match
  }
  return null
}

export function ContextMenu({ payload, viewer, state, onClose, onShowProperties }: Props) {
  const ref = useRef<HTMLDivElement>(null)

  useEffect(() => {
    const onDown = (e: MouseEvent) => {
      if (ref.current && !ref.current.contains(e.target as Node)) onClose()
    }
    window.addEventListener("mousedown", onDown)
    window.addEventListener("blur", onClose)
    return () => {
      window.removeEventListener("mousedown", onDown)
      window.removeEventListener("blur", onClose)
    }
  }, [onClose])

  const hasPart = payload.partId !== null
  const hasSelection = state.selectedIds.length > 0
  const target = payload.partId && state.tree ? findAssemblyNode(state.tree, payload.partId) : null
  const canDeleteSelection = state.selectedIds.some((id) => id !== state.tree?.objectId)
  const deleteLabel = state.selectedIds.length > 1
    ? "Delete selection"
    : target?.isPart
      ? "Delete part"
      : "Delete sub-assembly"

  const items: { label: string; icon: React.ReactNode; onClick: () => void; disabled?: boolean }[] = [
    {
      label: "Properties...",
      icon: <Info className="h-3.5 w-3.5" />,
      disabled: !hasPart,
      onClick: () => {
        if (payload.partId) onShowProperties(payload.partId)
      },
    },
    {
      label: "Zoom to fit",
      icon: <Focus className="h-3.5 w-3.5" />,
      disabled: !hasSelection,
      onClick: () => viewer?.zoomToSelected(),
    },
    {
      label: "Isolate",
      icon: <ScanEye className="h-3.5 w-3.5" />,
      disabled: !hasSelection,
      onClick: () => viewer?.isolate(),
    },
    {
      label: "Hide",
      icon: <EyeOff className="h-3.5 w-3.5" />,
      disabled: !hasSelection,
      onClick: () => viewer?.hideSelected(),
    },
    {
      label: deleteLabel,
      icon: <Trash2 className="h-3.5 w-3.5" />,
      disabled: !canDeleteSelection,
      onClick: () => viewer?.deleteSelected(),
    },
    {
      label: "Show all",
      icon: <Eye className="h-3.5 w-3.5" />,
      onClick: () => viewer?.showAll(),
    },
    {
      label: "Clear selection",
      icon: <XCircle className="h-3.5 w-3.5" />,
      disabled: !hasSelection,
      onClick: () => viewer?.clearSelection(),
    },
  ]

  // clamp to viewport
  const style: React.CSSProperties = {
    left: Math.min(payload.x, (typeof window !== "undefined" ? window.innerWidth : 1200) - 190),
    top: Math.min(payload.y, (typeof window !== "undefined" ? window.innerHeight : 800) - 280),
  }

  return (
    <div
      ref={ref}
      style={style}
      className="fixed z-50 w-44 overflow-hidden rounded-md border border-border bg-popover py-1 shadow-xl"
    >
      {hasPart && (
        <div className="border-b border-border px-3 py-1.5 font-mono text-[10px] text-muted-foreground">
          Assembly item selected
        </div>
      )}
      {items.map((item) => (
        <Tip key={item.label} label={item.label} side="left">
          <button
            type="button"
            disabled={item.disabled}
            onClick={() => {
              item.onClick()
              onClose()
            }}
            className="flex w-full items-center gap-2.5 px-3 py-1.5 text-left text-xs text-popover-foreground transition-colors hover:bg-hover disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent"
          >
            <span className="text-muted-foreground">{item.icon}</span>
            {item.label}
          </button>
        </Tip>
      ))}
      <Tip
        label={
          state.modelCount === 0
            ? "Delete complete model (no models loaded)"
            : "Delete the complete model and its geometry"
        }
        side="left"
      >
        <button
          type="button"
          disabled={state.modelCount === 0}
          onClick={() => {
            viewer?.deleteCurrentModel()
            onClose()
          }}
          className="flex w-full items-center gap-2.5 border-t border-border px-3 py-1.5 text-left text-xs text-destructive transition-colors hover:bg-destructive/10 disabled:cursor-not-allowed disabled:opacity-40 disabled:hover:bg-transparent"
        >
          <Box className="h-3.5 w-3.5" />
          Delete complete model
        </button>
      </Tip>
    </div>
  )
}
