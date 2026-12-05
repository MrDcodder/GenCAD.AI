"use client"

import { useCallback, useMemo, useState } from "react"
import { AlertTriangle, Check, Download, Loader2 } from "lucide-react"
import { Tip } from "@/components/ui/tooltip"
import type { ThreeViewer } from "@/lib/viewer/ThreeViewer"
import {
  CANONICAL_FORMAT,
  EXPORT_FORMATS,
  baseName,
  createExportBackend,
  suggestFilename,
  triggerDownload,
  type ExportFormat,
} from "@/lib/exporters"
import { serviceEndpoint } from "@/lib/cad-service"
import { cn } from "@/lib/utils"

interface Props {
  viewer: ThreeViewer | null
  modelName: string
  hasModel: boolean
}

export function ExportPanel({ viewer, modelName, hasModel }: Props) {
  const [pending, setPending] = useState<ExportFormat | null>(null)
  const [message, setMessage] = useState<{ tone: "ok" | "error"; text: string } | null>(null)

  const backend = useMemo(() => createExportBackend(serviceEndpoint("/convert")), [])

  const run = useCallback(
    async (format: ExportFormat) => {
      if (pending) return
      const root = viewer?.getModelRoot()
      if (!root) {
        setMessage({ tone: "error", text: "Open a model before exporting." })
        return
      }
      setPending(format)
      setMessage(null)
      try {
        const source = viewer?.getCanonicalSource()
        const blob = await backend.convert({ format, modelName: baseName(modelName), root, source })
        const filename = suggestFilename(modelName, format)
        triggerDownload(blob, filename)
        setMessage({
          tone: "ok",
          text: source
            ? `Downloaded ${filename} converted from ${source.name}`
            : `Downloaded ${filename}`,
        })
      } catch (error) {
        setMessage({ tone: "error", text: error instanceof Error ? error.message : "Export failed." })
      } finally {
        setPending(null)
      }
    },
    [backend, modelName, pending, viewer],
  )

  return (
    <div className="flex flex-col gap-2.5">
      <p className="text-[11px] text-muted-foreground">
        Base model is held as <span className="font-medium text-foreground">{CANONICAL_FORMAT.toUpperCase()}</span>.
        Pick a format to convert and download it.
      </p>

      <div className="grid grid-cols-2 gap-1.5">
        {EXPORT_FORMATS.map((format) => {
          const busy = pending === format.id
          return (
              <Tip
                key={format.id}
                label={
                  format.capability === "external"
                    ? format.unavailableReason
                    : `${format.description}${
                        format.capability === "kernel" ? " Converted by the FreeCAD service." : ""
                      }`
                }
                side="top"
              >
                <button
                  type="button"
                  disabled={!hasModel || pending !== null}
                  onClick={() => void run(format.id)}
                  className={cn(
                    "flex items-center justify-between gap-1.5 rounded-md border border-border bg-secondary px-2 py-1.5 text-left transition-colors",
                    "hover:bg-hover disabled:cursor-not-allowed disabled:opacity-40",
                    format.capability !== "tessellated" && "border-dashed",
                    format.capability === "external" && "opacity-60",
                  )}
                >
                  <span className="flex min-w-0 flex-col">
                    <span className="truncate text-[11px] font-medium text-secondary-foreground">
                      {format.label}
                    </span>
                    <span className="font-mono text-[9px] text-muted-foreground">
                      .{format.extension}
                    </span>
                  </span>
                  {busy ? (
                    <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-primary" />
                  ) : format.capability === "external" ? (
                    <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
                  ) : (
                    <Download className="h-3.5 w-3.5 shrink-0 text-muted-foreground" />
                  )}
                </button>
              </Tip>
          )
        })}
      </div>

      {message && (
        <Tip label={message.text} side="top">
          <p
            className={cn(
              "flex items-start gap-1.5 rounded-md border px-2 py-1.5 text-[10px] leading-snug",
              message.tone === "ok"
                ? "border-primary/30 bg-primary/10 text-primary"
                : "border-destructive/30 bg-destructive/10 text-destructive",
            )}
          >
            {message.tone === "ok" ? (
              <Check className="mt-px h-3 w-3 shrink-0" />
            ) : (
              <AlertTriangle className="mt-px h-3 w-3 shrink-0" />
            )}
            <span className="break-words">{message.text}</span>
          </p>
        </Tip>
      )}

      <p className="text-[10px] leading-snug text-muted-foreground/80">
        Solid outline formats are written in the browser. Dashed ones need the FreeCAD
        service, and Parasolid / DWG need external tooling.
      </p>
    </div>
  )
}
