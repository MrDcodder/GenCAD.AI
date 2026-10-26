"use client"

import { useCallback, useEffect, useRef, useState } from "react"
import { ThreeViewer, type ContextMenuPayload } from "@/lib/viewer/ThreeViewer"
import { FreeCadBackend } from "@/lib/loaders"
import { serviceEndpoint } from "@/lib/cad-service"
import type { ViewerState } from "@/lib/viewer/types"
import { useAuth } from "@/components/auth/auth-provider"
import { Toolbar } from "./toolbar"
import { AssemblyTree } from "./assembly-tree"
import { PropertiesPanel } from "./properties-panel"
import { ToolsPanel, type DockSection } from "./tools-panel"
import { ViewCube } from "./view-cube"
import { ContextMenu } from "./context-menu"
import { StatusBar } from "./status-bar"
import { EmptyState } from "./empty-state"

const INITIAL_STATE: ViewerState = {
  tree: null,
  selectedIds: [],
  hiddenIds: [],
  isolatedIds: [],
  projection: "perspective",
  displayMode: "shaded",
  explode: 0,
  section: { enabled: false, axis: "x", position: 0.5, flip: false, cap: true, opacity: 0.6 },
  measure: { active: false, mode: "distance", measurements: [] },
  modelName: "model",
  modelIndex: 0,
  modelCount: 0,
  properties: null,
  history: { entries: [], cursor: 0, canUndo: false, canRedo: false },
}

export function ViewerApp() {
  const { user, isLoading } = useAuth()
  const containerRef = useRef<HTMLDivElement>(null)
  const viewerRef = useRef<ThreeViewer | null>(null)
  const [viewer, setViewer] = useState<ThreeViewer | null>(null)
  const [state, setState] = useState<ViewerState>(INITIAL_STATE)
  const [ready, setReady] = useState(false)
  const [leftOpen, setLeftOpen] = useState(true)
  const [rightOpen, setRightOpen] = useState(true)
  const [activeDockSection, setActiveDockSection] = useState<DockSection | null>(null)
  const [ctxMenu, setCtxMenu] = useState<ContextMenuPayload | null>(null)
  const [propertiesOpen, setPropertiesOpen] = useState(false)
  const [dragOver, setDragOver] = useState(false)

  useEffect(() => {
    if (isLoading) return
    if (!containerRef.current) return
    const convertEndpoint = serviceEndpoint("/convert")
    const viewerInstance = new ThreeViewer(
      containerRef.current,
      convertEndpoint ? new FreeCadBackend(convertEndpoint) : undefined,
      { demoModel: user?.role === "admin" },
    )
    viewerRef.current = viewerInstance
    setViewer(viewerInstance)
    viewerInstance.onStateChange(setState)
    viewerInstance.onContextMenu((p) => setCtxMenu(p))
    setReady(true)
    return () => {
      viewerInstance.dispose()
      viewerRef.current = null
      setViewer(null)
    }
  }, [isLoading, user?.role])

  const handleFile = useCallback(async (file: File) => {
    if (!viewerRef.current) return
    try {
      await viewerRef.current.loadFile(file)
      void fetch("/api/user/models", {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: file.name, source: "local-upload" }),
      }).catch(() => undefined)
    } catch (err) {
      console.error("[v0] load error", err)
      alert(`Could not load ${file.name}. Supported: .glb, .gltf, .obj, .stl (STEP/IGES require a conversion backend).`)
    }
  }, [])

  const onDrop = useCallback(
    (e: React.DragEvent) => {
      e.preventDefault()
      setDragOver(false)
      const file = e.dataTransfer.files?.[0]
      if (file) handleFile(file)
    },
    [handleFile],
  )

  const showProperties = useCallback((id: string) => {
    viewerRef.current?.select([id])
    setPropertiesOpen(true)
    setCtxMenu(null)
  }, [])

  // keyboard shortcuts
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const viewer = viewerRef.current
      if (!viewer) return
       const tag = (e.target as HTMLElement)?.tagName
       if (tag === "INPUT" || tag === "TEXTAREA") return
       const key = e.key.toLowerCase()
       if ((e.metaKey || e.ctrlKey) && key === "z") {
         e.preventDefault()
         if (e.shiftKey) viewer.redoHistory()
         else viewer.undoHistory()
         return
       }
       if ((e.metaKey || e.ctrlKey) && key === "y") {
         e.preventDefault()
         viewer.redoHistory()
         return
       }
       switch (key) {
        case "f":
          viewer.fit()
          break
        case "h":
          if (e.shiftKey) viewer.showAll()
          else viewer.hideSelected()
          break
        case "i":
          viewer.isolate()
          break
         case "escape":
           viewer.clearSelection()
           setCtxMenu(null)
           setPropertiesOpen(false)
           setActiveDockSection(null)
           break
        case "1":
          viewer.setView("front")
          break
        case "2":
          viewer.setView("back")
          break
        case "3":
          viewer.setView("top")
          break
        case "4":
          viewer.setView("isometric")
          break
        case "o":
          viewer.setProjection(viewer.getProjection() === "perspective" ? "orthographic" : "perspective")
          break
      }
    }
    window.addEventListener("keydown", onKey)
    return () => window.removeEventListener("keydown", onKey)
  }, [])

  return (
    <div className="flex h-screen w-screen flex-col overflow-hidden bg-background font-sans text-foreground">
      <Toolbar
        state={state}
        viewer={viewer}
        onOpenFile={handleFile}
        leftOpen={leftOpen}
        rightOpen={rightOpen}
        onToggleLeft={() => setLeftOpen((o) => !o)}
        onToggleRight={() => setRightOpen((o) => !o)}
      />

      <div className="relative flex flex-1 overflow-hidden">
        {/* Left: assembly tree */}
        {leftOpen && (
          <aside className="flex w-72 shrink-0 flex-col border-r border-border bg-panel">
            <AssemblyTree state={state} viewer={viewer} onContextMenu={setCtxMenu} />
          </aside>
        )}

        {/* Center: canvas */}
        <main
          className="relative flex-1"
          onDragOver={(e) => {
            e.preventDefault()
            setDragOver(true)
          }}
          onDragLeave={() => setDragOver(false)}
          onDrop={onDrop}
        >
          <div ref={containerRef} className="absolute inset-0" />

          {ready && state.tree === null && <EmptyState onOpenFile={handleFile} />}

          <div className="pointer-events-none absolute right-4 top-4">
            <div className="pointer-events-auto">
              <ViewCube viewer={viewer} projection={state.projection} />
            </div>
          </div>

          {dragOver && (
            <div className="pointer-events-none absolute inset-0 z-20 flex items-center justify-center border-2 border-dashed border-accent bg-background/70 backdrop-blur-sm">
              <p className="rounded-md bg-panel px-4 py-2 text-sm font-medium text-accent">Drop model to load</p>
            </div>
          )}

          <StatusBar state={state} />
        </main>

         {rightOpen && (
           <ToolsPanel
             state={state}
             viewer={viewer}
             activeSection={activeDockSection}
             onSectionChange={setActiveDockSection}
           />
         )}
      </div>

       {ctxMenu && (
         <ContextMenu
           payload={ctxMenu}
           viewer={viewer}
           state={state}
           onClose={() => setCtxMenu(null)}
           onShowProperties={showProperties}
         />
       )}

       {propertiesOpen && (
         <div
           className="fixed inset-0 z-40 flex items-center justify-center bg-background/60 p-4 backdrop-blur-sm"
           onMouseDown={() => setPropertiesOpen(false)}
         >
           <div
             className="w-80 max-w-full overflow-hidden rounded-xl border border-border bg-panel shadow-2xl"
             onMouseDown={(event) => event.stopPropagation()}
           >
             <PropertiesPanel state={state} onClose={() => setPropertiesOpen(false)} />
           </div>
         </div>
       )}
     </div>
  )
}
