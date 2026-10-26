import { redirect } from "next/navigation"
import { SigninForm } from "@/components/auth/signin-form"
import { getCurrentUser } from "@/lib/auth/session"

export default async function SigninPage() {
  const user = await getCurrentUser()
  if (user) redirect("/chat")
  return <SigninForm />
}
