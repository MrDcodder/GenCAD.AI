import { ChatPage } from "@/components/chat/chat-page"
import { requireUser } from "@/lib/auth/session"

export default async function Page() {
  await requireUser()
  return <ChatPage />
}
