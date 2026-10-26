"use client"

import type { ViewerState } from "@/lib/viewer/types"

interface Props {
  state: ViewerState
}

function Chip({ label, value }: { label: string; value: string }) {
  return (
    <span className="flex items-center gap-1">
      <span className="text-muted-foreground/60">{label}</span>
      <span className="font-mono text-foreground/80">{value}</span>
    </span>
  )
}

export function StatusBar({ state }: Props) {
  const active: string[] = []
  if (state.explode > 0) active.push("Explode")
  if (state.section.enabled) active.push(`Section ${state.section.axis.toUpperCase()}`)
  if (state.measure.active) active.push("Measure")
  if (state.isolatedIds.length) active.push("Isolated")

  return (
    <div className="pointer-events-none absolute bottom-0 left-0 right-0 flex items-center justify-between gap-4 border-t border-border/60 bg-panel/80 px-3 py-1.5 text-[11px] backdrop-blur-sm">
      <div className="flex items-center gap-4">
        <Chip label="Mode" value={state.displayMode} />
        <Chip label="Proj" value={state.projection === "perspective" ? "persp" : "ortho"} />
        <Chip label="Selected" value={String(state.selectedIds.length)} />
        {state.hiddenIds.length > 0 && <Chip label="Hidden" value={String(state.hiddenIds.length)} />}
      </div>
      <div className="flex items-center gap-2">
        {active.map((a) => (
          <span key={a} className="rounded bg-primary/15 px-1.5 py-0.5 font-medium text-primary">
            {a}
          </span>
        ))}
        <span className="hidden text-muted-foreground/50 md:inline">
          LMB rotate · RMB pan · scroll zoom · click select
        </span>
      </div>
    </div>
  )
}
