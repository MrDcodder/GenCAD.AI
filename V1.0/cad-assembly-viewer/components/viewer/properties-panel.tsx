"use client"

import { Info, X } from "lucide-react"
import type { ViewerState } from "@/lib/viewer/types"
import { Tip } from "@/components/ui/tooltip"

interface Props {
  state: ViewerState
  onClose?: () => void
}

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-center justify-between py-1">
      <span className="text-[11px] text-muted-foreground">{label}</span>
      <span className="font-mono text-[11px] text-foreground">{value}</span>
    </div>
  )
}

function Vec({ label, v }: { label: string; v: { x: number; y: number; z: number } }) {
  return (
    <div className="py-1">
      <div className="mb-1 text-[11px] text-muted-foreground">{label}</div>
      <div className="grid grid-cols-3 gap-1.5">
        {(["x", "y", "z"] as const).map((k) => (
          <div key={k} className="flex items-center gap-1 rounded bg-secondary px-1.5 py-1">
            <span className="text-[10px] uppercase text-muted-foreground/70">{k}</span>
            <span className="ml-auto font-mono text-[11px] text-foreground">{v[k].toFixed(2)}</span>
          </div>
        ))}
      </div>
    </div>
  )
}

export function PropertiesPanel({ state, onClose }: Props) {
  const p = state.properties

  return (
    <div>
      <div className="flex items-center gap-2 border-b border-border px-3 py-2.5">
        <Info className="h-4 w-4 text-muted-foreground" />
        <h2 className="flex-1 text-xs font-semibold uppercase tracking-wider text-muted-foreground">Properties</h2>
        {onClose && (
          <Tip label="Close the properties panel" side="left">
            <button
              type="button"
              onClick={onClose}
              className="flex h-6 w-6 items-center justify-center rounded text-muted-foreground hover:bg-hover hover:text-foreground"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </Tip>
        )}
      </div>

      <div className="px-3 py-3">
        {!p ? (
          <p className="py-6 text-center text-xs text-muted-foreground">
            {state.selectedIds.length > 1
              ? `${state.selectedIds.length} parts selected`
              : "Select a single part to view properties"}
          </p>
        ) : (
          <div className="space-y-3">
            <div>
              <div className="text-sm font-semibold text-foreground">{p.name}</div>
              <div className="mt-0.5 font-mono text-[11px] text-muted-foreground">
                {p.nodeType === "part" ? p.partNumber : `${p.childCount} child item${p.childCount === 1 ? "" : "s"}`}
              </div>
            </div>

            <div className="rounded-md border border-border bg-background/50 p-2.5">
              <Row label="Type" value={p.nodeType === "part" ? "Part" : p.nodeType === "model" ? "Model" : "Sub-assembly"} />
              <Row label="Material" value={p.material} />
              <Row label="Assembly" value={p.parentAssembly} />
              <Row label="Visible" value={p.visible ? "Yes" : "No"} />
            </div>

            <div className="rounded-md border border-border bg-background/50 p-2.5">
              <Vec label="Dimensions (mm)" v={p.dimensions} />
              <Vec label="Position" v={p.position} />
            </div>

            <div className="rounded-md border border-border bg-background/50 p-2.5">
              <Row label="Vertices" value={p.vertexCount.toLocaleString()} />
              <Row label="Triangles" value={p.triangleCount.toLocaleString()} />
            </div>
          </div>
        )}
      </div>
    </div>
  )
}
