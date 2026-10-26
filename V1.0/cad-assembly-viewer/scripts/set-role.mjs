import { readFile, writeFile } from "node:fs/promises"
import path from "node:path"

const usersFile = path.join(process.cwd(), "data", "auth", "users.json")

const emailArg = (process.argv[2] ?? "").trim().toLowerCase()
const roleArg = (process.argv[3] ?? "").trim().toLowerCase()

function fail(message) {
  console.error(`[ERROR] ${message}`)
  process.exit(1)
}

if (!emailArg) {
  fail("Usage: pnpm set-role <email> <admin|user>")
}
if (roleArg !== "admin" && roleArg !== "user") {
  fail('Role must be "admin" or "user".')
}

let users
try {
  users = JSON.parse(await readFile(usersFile, "utf8"))
} catch {
  fail(`Could not read ${usersFile}`)
}

const match = Object.values(users).find(
  (user) => user && typeof user === "object" && String(user.email).toLowerCase() === emailArg,
)

if (!match) {
  fail(`No account found for ${emailArg}`)
}

const previous = match.role === "admin" ? "admin" : "user"
match.role = roleArg
await writeFile(usersFile, JSON.stringify(users, null, 2), "utf8")

console.log(`[OK] ${match.firstName} ${match.lastName} <${match.email}>`)
console.log(`     role: ${previous} -> ${roleArg}`)
