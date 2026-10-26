"use client"

import { useRef } from "react"
import { Box, Upload } from "lucide-react"
import { Tip } from "@/components/ui/tooltip"

interface Props {
  onOpenFile: (file: File) => void
}

export function EmptyState({ onOpenFile }: Props) {
  const fileRef = useRef<HTMLInputElement>(null)

  return (
    <div className="pointer-events-none absolute inset-0 flex items-center justify-center">
      <div className="pointer-events-auto flex flex-col items-center gap-4 rounded-xl border border-border bg-panel/80 p-8 backdrop-blur-sm">
        <div className="flex h-14 w-14 items-center justify-center rounded-xl bg-primary/15 text-primary">
          <Box className="h-7 w-7" />
        </div>
        <div className="text-center">
          <h2 className="text-base font-semibold text-foreground">No model loaded</h2>
          <p className="mt-1 max-w-xs text-pretty text-xs text-muted-foreground">
            Drag and drop a model onto the canvas, or open a file to get started.
          </p>
        </div>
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
        <Tip label="Open a 3D model file to get started" side="bottom">
          <button
            type="button"
            onClick={() => fileRef.current?.click()}
            className="flex items-center gap-2 rounded-md bg-primary px-4 py-2 text-xs font-medium text-primary-foreground transition-colors hover:bg-primary/90"
          >
            <Upload className="h-4 w-4" />
            Open model
          </button>
        </Tip>
        <p className="font-mono text-[10px] text-muted-foreground/60">.glb · .gltf · .obj · .stl</p>
      </div>
    </div>
  )
}
