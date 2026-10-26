"use client"

import { useMemo, useState } from "react"
import { ChevronRight, Eye, EyeOff, Box, Boxes, Search, Focus } from "lucide-react"
import type { ContextMenuPayload, ThreeViewer } from "@/lib/viewer/ThreeViewer"
import type { AssemblyNode, ViewerState } from "@/lib/viewer/types"
import { cn } from "@/lib/utils"
import { Tip } from "@/components/ui/tooltip"

interface Props {
  state: ViewerState
  viewer: ThreeViewer | null
  onContextMenu: (payload: ContextMenuPayload) => void
}

function countParts(node: AssemblyNode): number {
  if (node.isPart) return 1
  return node.children.reduce((sum, c) => sum + countParts(c), 0)
}

function TreeRow({
  node,
  depth,
  state,
  viewer,
  expanded,
  toggleExpand,
  query,
  onContextMenu,
}: {
  node: AssemblyNode
  depth: number
  state: ViewerState
  viewer: ThreeViewer | null
  expanded: Set<string>
  toggleExpand: (id: string) => void
  query: string
  onContextMenu: (payload: ContextMenuPayload) => void
}) {
  const isSelected = state.selectedIds.includes(node.objectId)
  const isHidden = state.hiddenIds.includes(node.objectId)
  const hasChildren = node.children.length > 0
  const isOpen = expanded.has(node.id)

  // filter: keep node if it or a descendant matches
  const matches = useMemo(() => {
    if (!query) return true
    const q = query.toLowerCase()
    const selfMatch = node.name.toLowerCase().includes(q)
    const childMatch = (n: AssemblyNode): boolean =>
      n.name.toLowerCase().includes(q) || n.children.some(childMatch)
    return selfMatch || node.children.some(childMatch)
  }, [query, node])

  if (!matches) return null

  const forceOpen = query.length > 0 && hasChildren

  return (
    <div>
      <div
        className={cn(
          "group flex h-7 cursor-pointer items-center gap-1 rounded-md pr-1 text-xs transition-colors",
          isSelected ? "bg-primary/20 text-foreground" : "text-foreground/80 hover:bg-hover",
          isHidden && "opacity-40",
        )}
        style={{ paddingLeft: depth * 12 + 4 }}
        onClick={(e) => {
          if (e.shiftKey || e.metaKey || e.ctrlKey) viewer?.toggleSelect(node.objectId)
          else viewer?.select([node.objectId])
        }}
        onDoubleClick={() => viewer?.zoomToSelected()}
        onContextMenu={(e) => {
          e.preventDefault()
          e.stopPropagation()
          if (!viewer?.isSelected(node.objectId)) viewer?.select([node.objectId])
          onContextMenu({ partId: node.objectId, x: e.clientX, y: e.clientY })
        }}
      >
        <Tip label={isOpen ? "Collapse this group" : "Expand this group"} side="right">
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation()
              if (hasChildren) toggleExpand(node.id)
            }}
            className={cn("flex h-4 w-4 items-center justify-center text-muted-foreground", !hasChildren && "invisible")}
          >
            <ChevronRight className={cn("h-3.5 w-3.5 transition-transform", (isOpen || forceOpen) && "rotate-90")} />
          </button>
        </Tip>

        {node.isPart ? (
          <Box className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
        ) : (
          <Boxes className="h-3.5 w-3.5 shrink-0 text-accent-foreground/70" />
        )}

        <span className="flex-1 truncate">{node.name}</span>

        {isSelected && (
          <Tip label="Zoom the camera to this part" side="left">
            <button
              type="button"
              onClick={(e) => {
                e.stopPropagation()
                viewer?.zoomToSelected()
              }}
              className="hidden h-5 w-5 items-center justify-center rounded text-muted-foreground hover:text-foreground group-hover:flex"
            >
              <Focus className="h-3.5 w-3.5" />
            </button>
          </Tip>
        )}

        <Tip
          label={isHidden ? `Show ${node.name}` : `Hide ${node.name}`}
          side="left"
        >
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation()
              viewer?.toggleVisibility(node.objectId)
            }}
            className={cn(
              "flex h-5 w-5 items-center justify-center rounded text-muted-foreground hover:text-foreground",
              !isHidden && "opacity-0 group-hover:opacity-100",
            )}
          >
            {isHidden ? <EyeOff className="h-3.5 w-3.5" /> : <Eye className="h-3.5 w-3.5" />}
          </button>
        </Tip>
      </div>

      {hasChildren && (isOpen || forceOpen) && (
        <div>
          {node.children.map((child) => (
            <TreeRow
              key={child.id}
              node={child}
              depth={depth + 1}
              state={state}
              viewer={viewer}
              expanded={expanded}
              toggleExpand={toggleExpand}
              query={query}
              onContextMenu={onContextMenu}
            />
          ))}
        </div>
      )}
    </div>
  )
}

export function AssemblyTree({ state, viewer, onContextMenu }: Props) {
  const [query, setQuery] = useState("")
  const [expanded, setExpanded] = useState<Set<string>>(() => new Set())

  // auto-expand root on first load
  useMemo(() => {
    if (state.tree && expanded.size === 0) {
      setExpanded(new Set([state.tree.id]))
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [state.tree?.id])

  const toggleExpand = (id: string) => {
    setExpanded((prev) => {
      const next = new Set(prev)
      if (next.has(id)) next.delete(id)
      else next.add(id)
      return next
    })
  }

  const total = state.tree ? countParts(state.tree) : 0

  return (
    <div className="flex h-full flex-col">
      <div className="flex items-center justify-between border-b border-border px-3 py-2.5">
        <h2 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Assembly</h2>
        <div className="flex items-center gap-1.5">
          <span className="rounded bg-secondary px-1.5 py-0.5 font-mono text-[10px] text-muted-foreground">
            {total} parts
          </span>
          <span className="text-[10px] text-muted-foreground">Right-click for actions</span>
        </div>
      </div>

      <div className="border-b border-border p-2">
        <div className="relative">
          <Search className="pointer-events-none absolute left-2 top-1/2 h-3.5 w-3.5 -translate-y-1/2 text-muted-foreground" />
          <input
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Search parts..."
            className="h-8 w-full rounded-md border border-border bg-background pl-8 pr-2 text-xs text-foreground placeholder:text-muted-foreground focus:border-ring focus:outline-none"
          />
        </div>
      </div>

      <div className="flex-1 overflow-y-auto p-1.5">
        {state.tree ? (
          <TreeRow
            node={state.tree}
            depth={0}
            state={state}
            viewer={viewer}
            expanded={expanded}
            toggleExpand={toggleExpand}
            query={query}
            onContextMenu={onContextMenu}
          />
        ) : (
          <p className="px-2 py-4 text-center text-xs text-muted-foreground">No model loaded</p>
        )}
      </div>

      {state.hiddenIds.length > 0 && (
        <div className="border-t border-border p-2">
          <Tip label="Show every hidden part in the model" side="right">
            <button
              type="button"
              onClick={() => viewer?.showAll()}
              className="flex h-8 w-full items-center justify-center gap-2 rounded-md bg-secondary text-xs font-medium text-secondary-foreground transition-colors hover:bg-hover"
            >
              <Eye className="h-3.5 w-3.5" />
              Show all ({state.hiddenIds.length} hidden)
            </button>
          </Tip>
        </div>
      )}
    </div>
  )
}
