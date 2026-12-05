import Link from "next/link"
import { AuthShell } from "@/components/auth/auth-shell"
import { PasswordResetConfirmForm } from "@/components/auth/password-reset-confirm-form"

export default async function PasswordResetConfirmPage({ searchParams }: { searchParams: Promise<{ token?: string }> }) {
  const params = await searchParams
  const token = params.token?.trim() ?? ""

  return (
    <AuthShell
      eyebrow="Account recovery"
      title="Choose a new password"
      description="This reset link expires after 30 minutes and can only be used once."
      footer={<>Return to <Link href="/signin" className="font-medium text-primary hover:underline">sign in</Link></>}
    >
      {token ? <PasswordResetConfirmForm token={token} /> : <p role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">The reset link is missing or invalid.</p>}
    </AuthShell>
  )
}
