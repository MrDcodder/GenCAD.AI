import Link from "next/link"
import { AuthShell } from "@/components/auth/auth-shell"
import { PasswordResetForm } from "@/components/auth/password-reset-form"

export default function PasswordResetPage() {
  return (
    <AuthShell
      eyebrow="Account recovery"
      title="Reset your password"
      description="Request a password reset link for your account."
      footer={<>Remembered it? <Link href="/signin" className="font-medium text-primary hover:underline">Sign in</Link></>}
    >
      <PasswordResetForm />
    </AuthShell>
  )
}
