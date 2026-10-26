import { AssistantChat } from "@/components/chat/assistant-chat"
import { requireUser } from "@/lib/auth/session"

export default async function Page() {
  await requireUser()
  return <AssistantChat />
}
