"use client"

import {
  EyeOff,
  GripHorizontal,
  GripVertical,
  Download,
  History as HistoryIcon,
  Layers,
  MessageSquare,
  Palette,
  Redo2,
  RotateCcw,
  Ruler,
  ScanEye,
  Scissors,
  Settings2,
  Trash2,
  Undo2,
  X,
} from "lucide-react"
import { useEffect, useRef, useState } from "react"
import { ChatConversation } from "@/components/chat/chat-conversation"
import { ExportPanel } from "@/components/viewer/export-panel"
import { Tip } from "@/components/ui/tooltip"
import type { ThreeViewer } from "@/lib/viewer/ThreeViewer"
import type { DisplayMode, MeasureMode, SectionAxis, ViewerState } from "@/lib/viewer/types"
import { cn } from "@/lib/utils"

export type DockSection = "chat" | "display" | "selection" | "explode" | "section" | "measure" | "export" | "history" | "settings"
export type DockPlacement = "bottom" | "left" | "right" | "top"
export type DockOrientation = "horizontal" | "vertical"

const DOCK_SETTINGS_KEY = "cad-assembly-viewer-dock-settings"

const PLACEMENTS: { id: DockPlacement; label: string }[] = [
  { id: "bottom", label: "Bottom" },
  { id: "left", label: "Left" },
  { id: "right", label: "Right" },
  { id: "top", label: "Top" },
]

const DEFAULT_OFFSETS: Record<DockPlacement, number> = { bottom: 0, left: 0, right: 0, top: 0 }

interface Props {
  state: ViewerState
  viewer: ThreeViewer | null
  activeSection: DockSection | null
  onSectionChange: (section: DockSection | null) => void
}

const NAV_ITEMS: { id: DockSection; label: string; icon: React.ReactNode }[] = [
  { id: "chat", label: "Chat", icon: <MessageSquare className="h-4 w-4" /> },
  { id: "display", label: "Display", icon: <Palette className="h-4 w-4" /> },
  { id: "selection", label: "Select", icon: <ScanEye className="h-4 w-4" /> },
  { id: "explode", label: "Explode", icon: <Layers className="h-4 w-4" /> },
  { id: "section", label: "Section", icon: <Scissors className="h-4 w-4" /> },
  { id: "measure", label: "Measure", icon: <Ruler className="h-4 w-4" /> },
  { id: "export", label: "Export", icon: <Download className="h-4 w-4" /> },
  { id: "history", label: "History", icon: <HistoryIcon className="h-4 w-4" /> },
  { id: "settings", label: "Settings", icon: <Settings2 className="h-4 w-4" /> },
]

const DISPLAY_MODES: { id: DisplayMode; label: string }[] = [
  { id: "shaded", label: "Shaded" },
  { id: "shaded-edges", label: "Edges" },
  { id: "wireframe", label: "Wireframe" },
  { id: "hidden-line", label: "Hidden Line" },
  { id: "xray", label: "X-Ray" },
]

const SECTION_AXES: { id: SectionAxis; label: string }[] = [
  { id: "x", label: "X" },
  { id: "y", label: "Y" },
  { id: "z", label: "Z" },
]

const MEASURE_MODES: { id: MeasureMode; label: string }[] = [
  { id: "distance", label: "Distance" },
  { id: "angle", label: "Angle" },
  { id: "radius", label: "Radius" },
  { id: "diameter", label: "Diameter" },
]

function Slider({
  value,
  min,
  max,
  step,
  onChange,
}: {
  value: number
  min: number
  max: number
  step: number
  onChange: (value: number) => void
}) {
  return (
    <input
      type="range"
      min={min}
      max={max}
      step={step}
      value={value}
      onChange={(event) => onChange(Number(event.target.value))}
      className="h-1.5 w-full cursor-pointer appearance-none rounded-full bg-secondary accent-primary [&::-webkit-slider-thumb]:h-3.5 [&::-webkit-slider-thumb]:w-3.5 [&::-webkit-slider-thumb]:appearance-none [&::-webkit-slider-thumb]:rounded-full [&::-webkit-slider-thumb]:bg-primary"
    />
  )
}

function PanelHeader({ label, onClose }: { label: string; onClose: () => void }) {
  return (
    <div className="flex shrink-0 items-center justify-between border-b border-border px-3 py-2.5">
      <h2 className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">{label}</h2>
      <Tip label={`Close ${label} panel`} side="left">
        <button
          type="button"
          onClick={onClose}
          className="flex h-6 w-6 items-center justify-center rounded text-muted-foreground hover:bg-hover hover:text-foreground"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </Tip>
    </div>
  )
}

export function ToolsPanel({ state, viewer, activeSection, onSectionChange }: Props) {
  const [placement, setPlacement] = useState<DockPlacement>("bottom")
  const [orientation, setOrientation] = useState<DockOrientation>("horizontal")
  const [draggable, setDraggable] = useState(true)
  const [offsets, setOffsets] = useState<Record<DockPlacement, number>>(DEFAULT_OFFSETS)
  const [settingsLoaded, setSettingsLoaded] = useState(false)
  const dragRef = useRef<{ pointerId: number; axis: "x" | "y"; start: number; origin: number } | null>(null)
  const selectedCount = state.selectedIds.length
  const activeItem = NAV_ITEMS.find((item) => item.id === activeSection)

  useEffect(() => {
    try {
      const stored = window.localStorage.getItem(DOCK_SETTINGS_KEY)
      if (stored) {
        const parsed = JSON.parse(stored) as {
          placement?: DockPlacement
          orientation?: DockOrientation
          draggable?: boolean
          offsets?: Partial<Record<DockPlacement, number>>
        }
        if (parsed.placement && PLACEMENTS.some((item) => item.id === parsed.placement)) setPlacement(parsed.placement)
        if (parsed.orientation === "horizontal" || parsed.orientation === "vertical") setOrientation(parsed.orientation)
        if (typeof parsed.draggable === "boolean") setDraggable(parsed.draggable)
        if (parsed.offsets) {
          setOffsets((current) => {
            const next = { ...current }
            for (const item of PLACEMENTS) {
              const value = parsed.offsets?.[item.id]
              if (typeof value === "number") next[item.id] = value
            }
            return next
          })
        }
      }
    } catch {
      setPlacement("bottom")
      setOrientation("horizontal")
      setDraggable(true)
    }
    setSettingsLoaded(true)
  }, [])

  useEffect(() => {
    if (!settingsLoaded) return
    window.localStorage.setItem(DOCK_SETTINGS_KEY, JSON.stringify({ placement, orientation, draggable, offsets }))
  }, [draggable, offsets, orientation, placement, settingsLoaded])

  const dockAxis = placement === "bottom" || placement === "top" ? "x" : "y"
  const dockOffset = offsets[placement]
  const setDockOffset = (value: number) => setOffsets((current) => ({ ...current, [placement]: value }))

  const startDockDrag = (event: React.PointerEvent<HTMLElement>) => {
    if (!draggable || (event.target as HTMLElement).closest("button")) return
    dragRef.current = { pointerId: event.pointerId, axis: dockAxis, start: dockAxis === "x" ? event.clientX : event.clientY, origin: dockOffset }
    event.currentTarget.setPointerCapture(event.pointerId)
    event.preventDefault()
  }

  const moveDockDrag = (event: React.PointerEvent<HTMLElement>) => {
    const drag = dragRef.current
    if (!drag || drag.pointerId !== event.pointerId) return
    const delta = (drag.axis === "x" ? event.clientX : event.clientY) - drag.start
    const viewportLimit = drag.axis === "x" ? Math.max(0, window.innerWidth / 2 - 190) : Math.max(0, window.innerHeight / 2 - 190)
    setDockOffset(Math.max(-viewportLimit, Math.min(viewportLimit, drag.origin + delta)))
  }

  const endDockDrag = (event: React.PointerEvent<HTMLElement>) => {
    if (dragRef.current?.pointerId !== event.pointerId) return
    dragRef.current = null
    event.currentTarget.releasePointerCapture(event.pointerId)
  }

  const nudgeDock = (event: React.KeyboardEvent<HTMLDivElement>) => {
    if (!draggable) return
    const decreaseKey = dockAxis === "x" ? "ArrowLeft" : "ArrowUp"
    const increaseKey = dockAxis === "x" ? "ArrowRight" : "ArrowDown"
    if (event.key === decreaseKey || event.key === increaseKey) {
      event.preventDefault()
      setDockOffset(dockOffset + (event.key === increaseKey ? 16 : -16))
    } else if (event.key === "Home") {
      event.preventDefault()
      setDockOffset(0)
    }
  }

  const close = () => onSectionChange(null)

  const panelContent = () => {
    switch (activeSection) {
      case "chat":
        return <ChatConversation variant="mini" />
      case "display":
        return (
          <div className="grid grid-cols-3 gap-1.5">
            {DISPLAY_MODES.map((mode) => (
              <Tip key={mode.id} label={`${mode.label} display mode`} side="top">
                <button
                  type="button"
                  onClick={() => viewer?.setDisplayMode(mode.id)}
                  className={cn(
                    "rounded-md border px-2 py-1.5 text-[11px] font-medium transition-colors",
                    state.displayMode === mode.id
                      ? "border-primary/40 bg-primary/15 text-primary"
                      : "border-border bg-secondary text-secondary-foreground hover:bg-hover",
                  )}
                >
                  {mode.label}
                </button>
              </Tip>
            ))}
          </div>
        )
      case "selection":
        return (
          <>
            <div className="mb-2 text-[11px] text-muted-foreground">
              {selectedCount === 0 ? "Nothing selected" : `${selectedCount} item${selectedCount > 1 ? "s" : ""} selected`}
            </div>
            <div className="grid grid-cols-2 gap-1.5">
              <Tip
                label={selectedCount === 0 ? "Select an item to isolate it" : "Isolate selected items"}
                side="top"
              >
                <button
                  type="button"
                  disabled={selectedCount === 0}
                  onClick={() => viewer?.isolate()}
                  className="flex items-center justify-center gap-1.5 rounded-md border border-border bg-secondary px-2 py-1.5 text-[11px] font-medium text-secondary-foreground transition-colors hover:bg-hover disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <ScanEye className="h-3.5 w-3.5" /> Isolate
                </button>
              </Tip>
              <Tip label={selectedCount === 0 ? "Select an item to hide it" : "Hide selected items"} side="top">
                <button
                  type="button"
                  disabled={selectedCount === 0}
                  onClick={() => viewer?.hideSelected()}
                  className="flex items-center justify-center gap-1.5 rounded-md border border-border bg-secondary px-2 py-1.5 text-[11px] font-medium text-secondary-foreground transition-colors hover:bg-hover disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <EyeOff className="h-3.5 w-3.5" /> Hide
                </button>
              </Tip>
            </div>
            {state.isolatedIds.length > 0 && (
              <Tip label="Exit isolation and show all parts" side="top">
                <button
                  type="button"
                  onClick={() => viewer?.showAll()}
                  className="mt-1.5 w-full rounded-md bg-primary/15 px-2 py-1.5 text-[11px] font-medium text-primary transition-colors hover:bg-primary/25"
                >
                  Exit isolation
                </button>
              </Tip>
            )}
          </>
        )
      case "explode":
        return (
          <>
            <div className="mb-1.5 flex items-center justify-between">
              <span className="text-[11px] text-muted-foreground">Amount</span>
              <span className="font-mono text-[11px] text-foreground">{Math.round(state.explode * 100)}%</span>
            </div>
            <Slider value={state.explode} min={0} max={1} step={0.01} onChange={(value) => viewer?.setExplode(value)} />
            {state.explode > 0 && (
              <Tip label="Collapse assembly back together" side="top">
                <button
                  type="button"
                  onClick={() => viewer?.resetExplode()}
                  className="mt-2 w-full rounded-md bg-secondary px-2 py-1.5 text-[11px] font-medium text-secondary-foreground transition-colors hover:bg-hover"
                >
                  Collapse
                </button>
              </Tip>
            )}
          </>
        )
      case "section":
        return (
          <>
            <label className="mb-2.5 flex cursor-pointer items-center justify-between">
              <span className="text-[11px] text-muted-foreground">Enable clipping plane</span>
              <input
                type="checkbox"
                checked={state.section.enabled}
                onChange={(event) => viewer?.setSection({ enabled: event.target.checked })}
                className="h-4 w-4 accent-primary"
              />
            </label>
            {state.section.enabled && (
              <div className="space-y-3">
                <div className="grid grid-cols-3 gap-1.5">
                  {SECTION_AXES.map((axis) => (
                    <Tip key={axis.id} label={`Section along ${axis.label} axis`} side="top">
                      <button
                        type="button"
                        onClick={() => viewer?.setSection({ axis: axis.id })}
                        className={cn(
                          "rounded-md border py-1.5 text-[11px] font-medium transition-colors",
                          state.section.axis === axis.id
                            ? "border-primary/40 bg-primary/15 text-primary"
                            : "border-border bg-secondary text-secondary-foreground hover:bg-hover",
                        )}
                      >
                        {axis.label}
                      </button>
                    </Tip>
                  ))}
                </div>
                <div>
                  <div className="mb-1.5 flex items-center justify-between">
                    <span className="text-[11px] text-muted-foreground">Position</span>
                    <span className="font-mono text-[11px] text-foreground">{Math.round(state.section.position * 100)}%</span>
                  </div>
                  <Slider
                    value={state.section.position}
                    min={0}
                    max={1}
                    step={0.005}
                    onChange={(value) => viewer?.setSection({ position: value })}
                  />
                </div>
                <div className="flex items-center gap-3">
                  <label className="flex cursor-pointer items-center gap-1.5 text-[11px] text-muted-foreground">
                    <input
                      type="checkbox"
                      checked={state.section.flip}
                      onChange={(event) => viewer?.setSection({ flip: event.target.checked })}
                      className="h-3.5 w-3.5 accent-primary"
                    />
                    Flip
                  </label>
                  <label className="flex cursor-pointer items-center gap-1.5 text-[11px] text-muted-foreground">
                    <input
                      type="checkbox"
                      checked={state.section.cap}
                      onChange={(event) => viewer?.setSection({ cap: event.target.checked })}
                      className="h-3.5 w-3.5 accent-primary"
                    />
                    Cap
                  </label>
                </div>
              </div>
            )}
          </>
        )
      case "measure":
        return (
          <>
            <label className="mb-2.5 flex cursor-pointer items-center justify-between">
              <span className="text-[11px] text-muted-foreground">Measure mode</span>
              <input
                type="checkbox"
                checked={state.measure.active}
                onChange={(event) => viewer?.setMeasureActive(event.target.checked)}
                className="h-4 w-4 accent-primary"
              />
            </label>
            {state.measure.active && (
              <div className="grid grid-cols-2 gap-1.5">
                {MEASURE_MODES.map((mode) => (
                  <Tip key={mode.id} label={`${mode.label} measurement`} side="top">
                    <button
                      type="button"
                      onClick={() => viewer?.setMeasureMode(mode.id)}
                      className={cn(
                        "rounded-md border py-1.5 text-[11px] font-medium transition-colors",
                        state.measure.mode === mode.id
                          ? "border-primary/40 bg-primary/15 text-primary"
                          : "border-border bg-secondary text-secondary-foreground hover:bg-hover",
                      )}
                    >
                      {mode.label}
                    </button>
                  </Tip>
                ))}
              </div>
            )}
            {state.measure.measurements.length > 0 && (
              <div className="mt-3 space-y-1">
                {state.measure.measurements.map((measurement) => (
                  <div
                    key={measurement.id}
                    className="flex items-center justify-between rounded-md bg-secondary px-2 py-1.5 text-[11px]"
                  >
                    <span className="text-muted-foreground">{measurement.label}</span>
                    <span className="font-mono text-foreground">
                      {measurement.value.toFixed(2)} {measurement.unit}
                    </span>
                  </div>
                ))}
                <Tip label="Clear all measurements" side="top">
                  <button
                    type="button"
                    onClick={() => viewer?.clearMeasurements()}
                    className="mt-1 flex w-full items-center justify-center gap-1.5 rounded-md bg-secondary px-2 py-1.5 text-[11px] font-medium text-secondary-foreground transition-colors hover:bg-hover"
                  >
                    <Trash2 className="h-3.5 w-3.5" /> Clear
                  </button>
                </Tip>
              </div>
            )}
          </>
        )
      case "export":
        return (
          <ExportPanel
            viewer={viewer}
            modelName={state.modelName}
            hasModel={state.modelCount > 0}
          />
        )
      case "history":
        return (
          <>
            <div className="mb-3 flex gap-1.5">
              <Tip
                label={state.history.canUndo ? "Undo the last model action" : "Nothing to undo"}
                side="top"
              >
                <button
                  type="button"
                  disabled={!state.history.canUndo}
                  onClick={() => viewer?.undoHistory()}
                  className="flex flex-1 items-center justify-center gap-1.5 rounded-md border border-border bg-secondary px-2 py-1.5 text-[11px] font-medium text-secondary-foreground transition-colors hover:bg-hover disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <Undo2 className="h-3.5 w-3.5" /> Undo
                </button>
              </Tip>
              <Tip
                label={state.history.canRedo ? "Redo the last undone action" : "Nothing to redo"}
                side="top"
              >
                <button
                  type="button"
                  disabled={!state.history.canRedo}
                  onClick={() => viewer?.redoHistory()}
                  className="flex flex-1 items-center justify-center gap-1.5 rounded-md border border-border bg-secondary px-2 py-1.5 text-[11px] font-medium text-secondary-foreground transition-colors hover:bg-hover disabled:cursor-not-allowed disabled:opacity-40"
                >
                  <Redo2 className="h-3.5 w-3.5" /> Redo
                </button>
              </Tip>
            </div>
            <div className="mb-2 flex items-center justify-between">
              <span className="text-[10px] uppercase tracking-wider text-muted-foreground">Jump points</span>
              {state.history.entries.length > 0 && (
                <Tip label="Clear all jump points" side="top">
                  <button
                    type="button"
                    onClick={() => viewer?.clearHistory()}
                    className="text-[10px] text-muted-foreground hover:text-foreground"
                  >
                    Clear
                  </button>
                </Tip>
              )}
            </div>
            {state.history.entries.length === 0 ? (
              <p className="rounded-md border border-dashed border-border px-3 py-4 text-center text-[11px] text-muted-foreground">
                Model actions will appear here as jump points.
              </p>
            ) : (
              <div className="space-y-1">
                {state.history.entries.map((entry, index) => {
                  const applied = state.history.cursor === index + 1
                  const future = index + 1 > state.history.cursor
                  return (
                    <Tip key={entry.id} label={`Jump to ${entry.label}`} side="top">
                      <button
                        type="button"
                        onClick={() => viewer?.jumpHistory(index + 1)}
                        className={cn(
                          "flex w-full items-start gap-2 rounded-md border px-2 py-2 text-left transition-colors",
                          applied
                            ? "border-primary/40 bg-primary/10"
                            : "border-transparent bg-secondary/60 hover:bg-secondary",
                          future && "opacity-50",
                        )}
                      >
                        <span className={cn("mt-1 h-2 w-2 shrink-0 rounded-full", applied ? "bg-primary" : "bg-muted-foreground/50")} />
                        <span className="min-w-0 flex-1">
                          <span className="block truncate text-[11px] font-medium text-foreground">{entry.label}</span>
                          <span className="mt-0.5 block font-mono text-[10px] text-muted-foreground">
                            {new Date(entry.timestamp).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                          </span>
                        </span>
                      </button>
                    </Tip>
                  )
                })}
              </div>
            )}
            <p className="mt-3 text-[10px] leading-relaxed text-muted-foreground">
              Click a jump point to move through recent model actions. Ctrl/Cmd+Z undoes the latest action.
            </p>
          </>
        )
      case "settings":
        return (
          <>
            <div className="mb-2 text-[11px] font-medium text-muted-foreground">Dock position</div>
            <div className="grid grid-cols-2 gap-1.5">
              {PLACEMENTS.map((item) => (
                <Tip key={item.id} label={`Dock on the ${item.label.toLowerCase()} edge`} side="top">
                  <button
                    type="button"
                    onClick={() => setPlacement(item.id)}
                    className={cn(
                      "rounded-md border py-1.5 text-[11px] font-medium transition-colors",
                      placement === item.id
                        ? "border-primary/40 bg-primary/15 text-primary"
                        : "border-border bg-secondary text-secondary-foreground hover:bg-hover",
                    )}
                  >
                    {item.label}
                  </button>
                </Tip>
              ))}
            </div>
            <div className="mb-2 mt-4 text-[11px] font-medium text-muted-foreground">Orientation</div>
            <div className="grid grid-cols-2 gap-1.5">
              {(["horizontal", "vertical"] as const).map((item) => (
                <Tip
                  key={item}
                  label={item === "horizontal" ? "Horizontal dock layout" : "Vertical dock layout"}
                  side="top"
                >
                  <button
                    type="button"
                    onClick={() => setOrientation(item)}
                    className={cn(
                      "rounded-md border py-1.5 text-[11px] font-medium capitalize transition-colors",
                      orientation === item
                        ? "border-primary/40 bg-primary/15 text-primary"
                        : "border-border bg-secondary text-secondary-foreground hover:bg-hover",
                    )}
                  >
                    {item}
                  </button>
                </Tip>
              ))}
            </div>
            <label className="mt-4 flex cursor-pointer items-center justify-between">
              <span className="text-[11px] text-muted-foreground">Draggable along edge</span>
              <input
                type="checkbox"
                checked={draggable}
                onChange={(event) => setDraggable(event.target.checked)}
                className="h-4 w-4 accent-primary"
              />
            </label>
            <Tip label="Center dock on the edge" side="top">
              <button
                type="button"
                onClick={() => setDockOffset(0)}
                className="mt-3 flex w-full items-center justify-center gap-1.5 rounded-md bg-secondary px-2 py-1.5 text-[11px] font-medium text-secondary-foreground transition-colors hover:bg-hover"
              >
                <RotateCcw className="h-3.5 w-3.5" /> Center on edge
              </button>
            </Tip>
            <p className="mt-3 text-[10px] leading-relaxed text-muted-foreground">
              Drag the grip on the dock rail to move it along the selected edge.
            </p>
          </>
        )
      default:
        return null
    }
  }

  const navDirection = orientation === "horizontal" ? "flex-row" : "flex-col"
  const dockFlexDirection =
    placement === "bottom"
      ? "flex-col-reverse"
      : placement === "top"
        ? "flex-col"
        : placement === "left"
          ? "flex-row"
          : "flex-row-reverse"
  const positionStyle: React.CSSProperties =
    placement === "bottom"
      ? { left: "50%", bottom: "12px", transform: `translateX(calc(-50% + ${dockOffset}px))` }
      : placement === "top"
        ? { left: "50%", top: "64px", transform: `translateX(calc(-50% + ${dockOffset}px))` }
        : placement === "left"
          ? { left: "12px", top: "50%", transform: `translateY(calc(-50% + ${dockOffset}px))` }
          : { right: "12px", top: "50%", transform: `translateY(calc(-50% + ${dockOffset}px))` }

  return (
    <aside style={positionStyle} className={cn("pointer-events-none absolute z-30 flex items-center gap-2", dockFlexDirection)}>
      <nav
        className={cn("pointer-events-auto flex gap-1 rounded-xl border border-border bg-panel/95 p-1.5 shadow-xl backdrop-blur", navDirection)}
        style={{ touchAction: "none" }}
        onPointerDown={startDockDrag}
        onPointerMove={moveDockDrag}
        onPointerUp={endDockDrag}
        onPointerCancel={endDockDrag}
        aria-label="Viewer dock"
      >
        {NAV_ITEMS.map((item) => {
          const active = activeSection === item.id
          return (
            <Tip
              key={item.id}
              label={active ? `Close ${item.label} panel` : `Open ${item.label} panel`}
              side="top"
            >
              <button
                type="button"
                onClick={() => onSectionChange(active ? null : item.id)}
                aria-expanded={active}
                aria-controls={`viewer-dock-${item.id}`}
                className={cn(
                  "flex h-11 w-12 shrink-0 flex-col items-center justify-center gap-0.5 rounded-lg text-muted-foreground transition-colors hover:bg-hover hover:text-foreground",
                  active && "bg-primary/15 text-primary",
                )}
              >
                {item.icon}
                <span className="text-[9px] font-medium leading-none">{item.label}</span>
              </button>
            </Tip>
          )
        })}
        <Tip label="Drag along the edge to move the dock" side="top">
          <div
            role="button"
            tabIndex={0}
            onKeyDown={nudgeDock}
            className={cn(
              "flex shrink-0 items-center justify-center rounded-lg text-muted-foreground/70 transition-colors hover:bg-hover hover:text-foreground",
              draggable ? "cursor-grab active:cursor-grabbing" : "cursor-default opacity-40",
              orientation === "horizontal" ? "h-6 w-8" : "h-8 w-6",
            )}
          >
            {orientation === "horizontal" ? <GripVertical className="h-4 w-4" /> : <GripHorizontal className="h-4 w-4" />}
          </div>
        </Tip>
      </nav>

      {activeSection && activeItem && (
        <section
          id={`viewer-dock-${activeSection}`}
          className="pointer-events-auto flex max-h-[calc(100vh-8rem)] w-80 max-w-[calc(100vw-2rem)] flex-col overflow-hidden rounded-xl border border-border bg-panel/95 shadow-2xl backdrop-blur"
        >
          <PanelHeader label={activeItem.label} onClose={close} />
          <div className="min-h-0 overflow-y-auto p-3">{panelContent()}</div>
        </section>
      )}
    </aside>
  )
}
