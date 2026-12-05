import { cp, mkdir, readdir, rm, stat } from "node:fs/promises"
import { existsSync } from "node:fs"
import path from "node:path"
import { fileURLToPath } from "node:url"

const projectRoot = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..")
const standaloneRoot = path.join(projectRoot, ".next", "standalone")
const requiredServer = path.join(standaloneRoot, "server.js")

try {
  await stat(requiredServer)
} catch {
  throw new Error("Next standalone output is missing. Run `pnpm build` before staging the desktop app.")
}

await mkdir(path.join(standaloneRoot, ".next"), { recursive: true })
await cp(path.join(projectRoot, ".next", "static"), path.join(standaloneRoot, ".next", "static"), {
  recursive: true,
  force: true,
})
await cp(path.join(projectRoot, "public"), path.join(standaloneRoot, "public"), {
  recursive: true,
  force: true,
})
await cp(path.join(projectRoot, "tools", "cad-service"), path.join(standaloneRoot, "tools", "cad-service"), {
  recursive: true,
  force: true,
})
await Promise.all([
  rm(path.join(standaloneRoot, "data"), { recursive: true, force: true }),
  rm(path.join(standaloneRoot, "release"), { recursive: true, force: true }),
])

const forbiddenFiles = new Set([
  ".env.local",
  "auth.sqlite",
  "sessions.json",
  "users.json",
  "state.json",
  "profile.md",
])

async function assertSafePackageFiles(directory) {
  for (const entry of await readdir(directory, { withFileTypes: true })) {
    const entryPath = path.join(directory, entry.name)
    if (entry.isDirectory()) {
      await assertSafePackageFiles(entryPath)
    } else if (
      entry.name.toLowerCase().endsWith(".gguf") ||
      entry.name.toLowerCase().startsWith(".env") ||
      forbiddenFiles.has(entry.name.toLowerCase())
    ) {
      throw new Error(`Private or external runtime data must not be staged in the desktop app: ${entryPath}`)
    }
  }
}

if (existsSync(path.join(standaloneRoot, "data")) || existsSync(path.join(standaloneRoot, "release"))) {
  throw new Error("Runtime data or prior installer output remains in the desktop staging directory.")
}
await assertSafePackageFiles(standaloneRoot)
console.log(`Desktop resources staged at ${standaloneRoot}`)