"use client"

import * as React from "react"
import { Tooltip as TooltipPrimitive } from "@base-ui/react/tooltip"

import { cn } from "@/lib/utils"

function TooltipProvider({
  delay = 200,
  closeDelay = 80,
  ...props
}: React.ComponentProps<typeof TooltipPrimitive.Provider>) {
  return <TooltipPrimitive.Provider delay={delay} closeDelay={closeDelay} {...props} />
}

function Tooltip(props: React.ComponentProps<typeof TooltipPrimitive.Root>) {
  return <TooltipPrimitive.Root {...props} />
}

function TooltipTrigger(props: React.ComponentProps<typeof TooltipPrimitive.Trigger>) {
  return <TooltipPrimitive.Trigger {...props} />
}

function TooltipContent({
  className,
  side = "top",
  align = "center",
  sideOffset = 6,
  children,
  ...props
}: React.ComponentProps<typeof TooltipPrimitive.Popup> & {
  side?: React.ComponentProps<typeof TooltipPrimitive.Positioner>["side"]
  align?: React.ComponentProps<typeof TooltipPrimitive.Positioner>["align"]
  sideOffset?: number
}) {
  return (
    <TooltipPrimitive.Portal>
      <TooltipPrimitive.Positioner side={side} align={align} sideOffset={sideOffset}>
        <TooltipPrimitive.Popup
          data-slot="tooltip-content"
          className={cn(
            "z-50 max-w-64 rounded-md border border-border bg-popover px-2.5 py-1.5 text-xs leading-snug font-medium text-popover-foreground shadow-md",
            "transition-opacity duration-150",
            "data-[starting-style]:opacity-0",
            "data-[ending-style]:opacity-0",
            className,
          )}
          {...props}
        >
          {children}
        </TooltipPrimitive.Popup>
      </TooltipPrimitive.Positioner>
    </TooltipPrimitive.Portal>
  )
}

type TipProps = {
  label: React.ReactNode
  children: React.ReactElement
  side?: React.ComponentProps<typeof TooltipPrimitive.Positioner>["side"]
  align?: React.ComponentProps<typeof TooltipPrimitive.Positioner>["align"]
  sideOffset?: number
  className?: string
}

type TipChildProps = { "aria-label"?: string }

function Tip({ label, children, side, align, sideOffset, className }: TipProps) {
  if (label === null || label === undefined || label === "") {
    return children
  }

  const childProps = children.props as TipChildProps
  const ariaLabel =
    typeof childProps["aria-label"] === "string" ? childProps["aria-label"] : undefined

  const trigger = React.cloneElement(
    children as React.ReactElement<TipChildProps>,
    { "aria-label": ariaLabel ?? (typeof label === "string" ? label : undefined) },
  )

  return (
    <Tooltip>
      <TooltipTrigger render={trigger as React.ReactElement<Record<string, unknown>>} />
      <TooltipContent
        side={side ?? "top"}
        align={align ?? "center"}
        sideOffset={sideOffset}
        className={className}
      >
        {label}
      </TooltipContent>
    </Tooltip>
  )
}

export { Tip, Tooltip, TooltipContent, TooltipProvider, TooltipTrigger }
