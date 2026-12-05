import { AdminUsersTable } from "@/components/admin/admin-users-table"
import { getAuthBackend } from "@/lib/auth/cloud-backend"
import { requireAdmin } from "@/lib/auth/session"

export const runtime = "nodejs"

export default async function AdminPage() {
  const admin = await requireAdmin()
  const rows = await getAuthBackend().listAdminUserRows()

  return (
    <main className="h-screen w-full overflow-hidden bg-background text-foreground">
      <AdminUsersTable rows={rows} viewerId={admin.id} />
    </main>
  )
}
