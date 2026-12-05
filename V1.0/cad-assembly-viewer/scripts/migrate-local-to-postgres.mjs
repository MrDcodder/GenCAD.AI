import { migrateLocalStoreToPostgres } from "../lib/auth/postgres-backend.ts"

try {
  const result = await migrateLocalStoreToPostgres()
  console.log(`[OK] Migrated ${result.users} user records and their data/files.`)
  console.log("     Active sessions were not migrated; users must sign in again.")
  console.log("     The original local data was not deleted.")
} catch (error) {
  console.error(`[ERROR] Migration stopped: ${error instanceof Error ? error.message : String(error)}`)
  process.exitCode = 1
}