import { findUserByEmail, setUserRole } from "../lib/auth/store.ts"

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

let updated
try {
  const user = await findUserByEmail(emailArg)
  updated = user ? await setUserRole(user.id, roleArg) : null
} catch (error) {
  fail(`Could not update the auth database: ${error instanceof Error ? error.message : String(error)}`)
}

if (!updated) {
  fail(`No account found for ${emailArg}`)
}

console.log(`[OK] ${updated.firstName} ${updated.lastName} <${updated.email}>`)
console.log(`     role updated to ${updated.role}`)
