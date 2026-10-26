"use client"

import type { ThreeViewer } from "@/lib/viewer/ThreeViewer"
import type { ProjectionMode, StandardView } from "@/lib/viewer/types"
import { cn } from "@/lib/utils"
import { Tip } from "@/components/ui/tooltip"

interface Props {
  viewer: ThreeViewer | null
  projection: ProjectionMode
}

const VIEWS: { id: StandardView; label: string }[] = [
  { id: "front", label: "Front" },
  { id: "back", label: "Back" },
  { id: "top", label: "Top" },
  { id: "bottom", label: "Bottom" },
  { id: "left", label: "Left" },
  { id: "right", label: "Right" },
]

export function ViewCube({ viewer, projection }: Props) {
  return (
    <div className="w-40 overflow-hidden rounded-lg border border-border bg-panel/90 shadow-lg backdrop-blur-sm">
      <Tip label="Reset the camera to the isometric view" side="right">
        <button
          type="button"
          onClick={() => viewer?.setView("isometric")}
          className="flex w-full items-center justify-center gap-2 border-b border-border py-2 text-[11px] font-semibold text-primary transition-colors hover:bg-hover"
        >
          <span className="inline-block h-2 w-2 rotate-45 rounded-[1px] bg-primary" />
          Isometric
        </button>
      </Tip>
      <div className="grid grid-cols-3 gap-px bg-border p-px">
        {VIEWS.map((v) => (
          <Tip key={v.id} label={`Look at the model from the ${v.label.toLowerCase()}`} side="right">
            <button
              type="button"
              onClick={() => viewer?.setView(v.id)}
              className="bg-panel py-2 text-[10px] font-medium text-muted-foreground transition-colors hover:bg-hover hover:text-foreground"
            >
              {v.label}
            </button>
          </Tip>
        ))}
      </div>
      <Tip
        label={
          projection === "perspective"
            ? "Switch to orthographic projection"
            : "Switch to perspective projection"
        }
        side="right"
      >
        <button
          type="button"
          onClick={() => viewer?.setProjection(projection === "perspective" ? "orthographic" : "perspective")}
          className={cn(
            "w-full border-t border-border py-1.5 text-[10px] font-medium transition-colors hover:bg-hover",
            projection === "orthographic" ? "text-primary" : "text-muted-foreground",
          )}
        >
          {projection === "perspective" ? "Perspective" : "Orthographic"}
        </button>
      </Tip>
    </div>
  )
}
