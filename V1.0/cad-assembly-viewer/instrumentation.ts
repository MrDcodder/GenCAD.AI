type AutostartModule = typeof import("./lib/server/cad-service-autostart")

/**
 * Starts the local FreeCAD conversion service with the Next.js server, so
 * `pnpm dev` and `pnpm start` are all that is needed for STEP export.
 *
 * The autostart module uses `node:child_process`, which cannot be bundled for the
 * Edge runtime, so it is loaded with `require` inside the Node.js branch only.
 */
export async function register() {
  if (process.env.NEXT_RUNTIME === "edge") return

  const { startCadService } = require("./lib/server/cad-service-autostart") as AutostartModule
  await startCadService()
}
