"use client"

import { useRef } from "react"
import {
  PanelLeft,
  PanelRight,
  FolderOpen,
  Maximize2,
  RotateCw,
  Grid3x3,
  Box,
  SquareStack,
  ChevronLeft,
  ChevronRight,
  MessageSquare,
} from "lucide-react"
import Link from "next/link"
import type { ThreeViewer } from "@/lib/viewer/ThreeViewer"
import type { ViewerState } from "@/lib/viewer/types"
import { cn } from "@/lib/utils"
import { Tip } from "@/components/ui/tooltip"

interface Props {
  state: ViewerState
  viewer: ThreeViewer | null
  onOpenFile: (file: File) => void
  leftOpen: boolean
  rightOpen: boolean
  onToggleLeft: () => void
  onToggleRight: () => void
}

function ToolButton({
  onClick,
  active,
  title,
  children,
}: {
  onClick?: () => void
  active?: boolean
  title: string
  children: React.ReactNode
}) {
  return (
    <Tip label={title} side="bottom">
      <button
        type="button"
        onClick={onClick}
        aria-pressed={active}
        className={cn(
          "flex h-8 w-8 items-center justify-center rounded-md text-muted-foreground transition-colors hover:bg-hover hover:text-foreground",
          active && "bg-primary/15 text-primary hover:bg-primary/20",
        )}
      >
        {children}
      </button>
    </Tip>
  )
}

function Divider() {
  return <div className="mx-1 h-6 w-px bg-border" />
}

export function Toolbar({ state, viewer, onOpenFile, leftOpen, rightOpen, onToggleLeft, onToggleRight }: Props) {
  const fileRef = useRef<HTMLInputElement>(null)

  return (
    <header className="flex h-12 shrink-0 items-center gap-1 border-b border-border bg-panel px-3">
      <div className="flex items-center gap-2 pr-2">
        <div className="flex h-7 w-7 items-center justify-center rounded-md bg-primary/15 text-primary">
          <Box className="h-4 w-4" />
        </div>
        <span className="text-sm font-semibold tracking-tight">Assembly Viewer</span>
      </div>

      <Divider />

      <input
        ref={fileRef}
        type="file"
        accept=".glb,.gltf,.obj,.stl,.step,.stp,.iges,.igs"
        className="hidden"
        onChange={(e) => {
          const f = e.target.files?.[0]
          if (f) onOpenFile(f)
          e.target.value = ""
        }}
      />
      <Tip label="Open a 3D model file from your computer" side="bottom">
        <button
          type="button"
          onClick={() => fileRef.current?.click()}
          className="flex h-8 items-center gap-2 rounded-md border border-border bg-secondary px-3 text-xs font-medium text-secondary-foreground transition-colors hover:bg-hover"
        >
          <FolderOpen className="h-4 w-4" />
          Open
        </button>
      </Tip>

      <Divider />

      <ToolButton title="Fit to view (F)" onClick={() => viewer?.fit()}>
        <Maximize2 className="h-4 w-4" />
      </ToolButton>
      <ToolButton title="Reset view" onClick={() => viewer?.resetView()}>
        <RotateCw className="h-4 w-4" />
      </ToolButton>
      <ToolButton title="Toggle grid" onClick={() => viewer?.toggleGrid()}>
        <Grid3x3 className="h-4 w-4" />
      </ToolButton>
      <ToolButton
        title="Toggle projection (O)"
        active={state.projection === "orthographic"}
        onClick={() => viewer?.setProjection(state.projection === "perspective" ? "orthographic" : "perspective")}
      >
        <SquareStack className="h-4 w-4" />
      </ToolButton>

      {/* model name + pager */}
      <div className="mx-auto flex items-center gap-2">
        {state.modelCount > 1 && (
          <Tip label="Show the previous model" side="bottom">
            <button
              type="button"
              onClick={() => viewer?.prevModel()}
              className="flex h-7 w-7 items-center justify-center rounded-md text-muted-foreground hover:bg-hover hover:text-foreground"
            >
              <ChevronLeft className="h-4 w-4" />
            </button>
          </Tip>
        )}
        <span className="max-w-64 truncate font-mono text-xs text-muted-foreground" title={state.modelName}>
          {state.modelName}
        </span>
        {state.modelCount > 1 && (
          <>
            <span className="text-xs text-muted-foreground/60">
              {state.modelIndex + 1}/{state.modelCount}
            </span>
            <Tip label="Show the next model" side="bottom">
              <button
                type="button"
                onClick={() => viewer?.nextModel()}
                className="flex h-7 w-7 items-center justify-center rounded-md text-muted-foreground hover:bg-hover hover:text-foreground"
              >
                <ChevronRight className="h-4 w-4" />
              </button>
            </Tip>
          </>
        )}
      </div>

      <ToolButton title="Toggle tree panel" active={leftOpen} onClick={onToggleLeft}>
        <PanelLeft className="h-4 w-4" />
      </ToolButton>
      <ToolButton title="Toggle tools panel" active={rightOpen} onClick={onToggleRight}>
        <PanelRight className="h-4 w-4" />
      </ToolButton>
      <Tip label="Open the full chat" side="bottom">
        <Link
          href="/chat"
          className="flex h-8 items-center gap-2 rounded-md border border-border bg-secondary px-3 text-xs font-medium text-secondary-foreground transition-colors hover:bg-hover"
        >
          <MessageSquare className="h-4 w-4" />
          Chat
        </Link>
      </Tip>
    </header>
  )
}
