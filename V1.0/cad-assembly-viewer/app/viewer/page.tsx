import { ViewerApp } from "@/components/viewer/viewer-app"
import { requireUser } from "@/lib/auth/session"

export default async function ViewerPage() {
  await requireUser()
  return <ViewerApp />
}
