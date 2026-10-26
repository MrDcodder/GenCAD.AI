"use client"

import Link from "next/link"
import { useEffect, useState } from "react"
import { CircleUserRound, Eye, EyeOff, ImagePlus, LoaderCircle } from "lucide-react"
import { Tip } from "@/components/ui/tooltip"
import { AuthShell } from "./auth-shell"

const inputClass =
  "mt-2 w-full rounded-lg border border-border bg-input px-3 py-2.5 text-sm outline-none transition-colors placeholder:text-muted-foreground focus:border-primary focus:ring-2 focus:ring-primary/20"
const labelClass = "text-sm font-medium text-foreground"
const today = new Date().toISOString().slice(0, 10)

type FormErrors = Record<string, string>

export function SignupForm() {
  const [errors, setErrors] = useState<FormErrors>({})
  const [formError, setFormError] = useState("")
  const [isSubmitting, setIsSubmitting] = useState(false)
  const [showPassword, setShowPassword] = useState(false)
  const [profilePicture, setProfilePicture] = useState<File | null>(null)
  const [previewUrl, setPreviewUrl] = useState("")

  useEffect(() => {
    if (!profilePicture) {
      setPreviewUrl("")
      return
    }
    const url = URL.createObjectURL(profilePicture)
    setPreviewUrl(url)
    return () => URL.revokeObjectURL(url)
  }, [profilePicture])

  const handleSubmit = async (event: React.FormEvent<HTMLFormElement>) => {
    event.preventDefault()
    const form = event.currentTarget
    const formData = new FormData(form)
    const firstName = String(formData.get("firstName") ?? "").trim()
    const lastName = String(formData.get("lastName") ?? "").trim()
    const dateOfBirth = String(formData.get("dateOfBirth") ?? "")
    const email = String(formData.get("email") ?? "").trim()
    const password = String(formData.get("password") ?? "")
    const confirmPassword = String(formData.get("confirmPassword") ?? "")
    const declaration = formData.get("declaration") === "on"
    const nextErrors: FormErrors = {}

    if (!firstName) nextErrors.firstName = "First name is required."
    if (!lastName) nextErrors.lastName = "Last name is required."
    if (!dateOfBirth) nextErrors.dateOfBirth = "Date of birth is required."
    if (!email) nextErrors.email = "Email is required."
    if (password.length < 8) nextErrors.password = "Use at least 8 characters."
    if (password !== confirmPassword) nextErrors.confirmPassword = "Passwords do not match."
    if (!declaration) nextErrors.declaration = "Accept the declaration to continue."
    if (!profilePicture) nextErrors.profilePicture = "Choose a profile picture."

    setErrors(nextErrors)
    setFormError("")
    if (Object.keys(nextErrors).length > 0 || !profilePicture) return

    formData.set("profilePicture", profilePicture)
    setIsSubmitting(true)

    try {
      const response = await fetch("/api/auth/signup", {
        method: "POST",
        body: formData,
        credentials: "include",
      })
      const payload = (await response.json()) as {
        error?: string
        message?: string
        fields?: FormErrors
      }
      if (!response.ok) {
        setErrors(payload.fields ?? {})
        setFormError(payload.message ?? "Unable to create your account.")
        return
      }
      window.location.assign("/chat")
    } catch {
      setFormError("Unable to create your account right now.")
    } finally {
      setIsSubmitting(false)
    }
  }

  return (
    <AuthShell
      eyebrow="Create account"
      title="Start your workspace"
      description="Create a private account to keep your work together."
      footer={
        <>
          Already have an account?{" "}
          <Link href="/signin" className="font-medium text-primary hover:underline">
            Sign in
          </Link>
        </>
      }
    >
      <form className="space-y-4" onSubmit={handleSubmit} encType="multipart/form-data" noValidate>
        {formError && (
          <p role="alert" className="rounded-lg border border-destructive/30 bg-destructive/10 px-3 py-2 text-sm text-destructive">
            {formError}
          </p>
        )}

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className={labelClass} htmlFor="firstName">First name</label>
            <input id="firstName" name="firstName" autoComplete="given-name" className={inputClass} aria-invalid={Boolean(errors.firstName)} />
            {errors.firstName && <p className="mt-1 text-xs text-destructive">{errors.firstName}</p>}
          </div>
          <div>
            <label className={labelClass} htmlFor="lastName">Last name</label>
            <input id="lastName" name="lastName" autoComplete="family-name" className={inputClass} aria-invalid={Boolean(errors.lastName)} />
            {errors.lastName && <p className="mt-1 text-xs text-destructive">{errors.lastName}</p>}
          </div>
        </div>

        <div>
          <label className={labelClass} htmlFor="dateOfBirth">Date of birth</label>
          <input id="dateOfBirth" name="dateOfBirth" type="date" max={today} autoComplete="bday" className={inputClass} aria-invalid={Boolean(errors.dateOfBirth)} />
          {errors.dateOfBirth && <p className="mt-1 text-xs text-destructive">{errors.dateOfBirth}</p>}
        </div>

        <div>
          <label className={labelClass} htmlFor="email">Email address</label>
          <input id="email" name="email" type="email" autoComplete="email" className={inputClass} aria-invalid={Boolean(errors.email)} />
          {errors.email && <p className="mt-1 text-xs text-destructive">{errors.email}</p>}
        </div>

        <div className="grid gap-4 sm:grid-cols-2">
          <div>
            <label className={labelClass} htmlFor="password">Password</label>
            <div className="relative">
              <input id="password" name="password" type={showPassword ? "text" : "password"} autoComplete="new-password" className={`${inputClass} pr-10`} aria-invalid={Boolean(errors.password)} />
              <Tip label={showPassword ? "Hide password" : "Show password"} side="left">
                <button type="button" onClick={() => setShowPassword((value) => !value)} className="absolute right-2 top-1/2 mt-1 -translate-y-1/2 rounded p-1 text-muted-foreground hover:text-foreground">
                  {showPassword ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                </button>
              </Tip>
            </div>
            {errors.password && <p className="mt-1 text-xs text-destructive">{errors.password}</p>}
          </div>
          <div>
            <label className={labelClass} htmlFor="confirmPassword">Retype password</label>
            <input id="confirmPassword" name="confirmPassword" type={showPassword ? "text" : "password"} autoComplete="new-password" className={inputClass} aria-invalid={Boolean(errors.confirmPassword)} />
            {errors.confirmPassword && <p className="mt-1 text-xs text-destructive">{errors.confirmPassword}</p>}
          </div>
        </div>

        <div>
          <label className={labelClass} htmlFor="profilePicture">Profile picture</label>
          <label htmlFor="profilePicture" className="mt-2 flex cursor-pointer items-center gap-3 rounded-lg border border-dashed border-border bg-input px-3 py-3 transition-colors hover:border-primary/60">
            <span className="flex h-10 w-10 items-center justify-center overflow-hidden rounded-full bg-primary/15 text-primary">
              {previewUrl ? <img src={previewUrl} alt="Profile preview" className="h-full w-full object-cover" /> : <ImagePlus className="h-5 w-5" />}
            </span>
            <span className="min-w-0 text-xs text-muted-foreground">
              <span className="block font-medium text-foreground">Choose an image</span>
              JPG, PNG, or WebP up to 2 MB
            </span>
            <input id="profilePicture" name="profilePicture" type="file" accept="image/*" className="sr-only" onChange={(event) => setProfilePicture(event.target.files?.[0] ?? null)} />
          </label>
          {errors.profilePicture && <p className="mt-1 text-xs text-destructive">{errors.profilePicture}</p>}
        </div>

        <label className="flex items-start gap-3 rounded-lg border border-border bg-background px-3 py-3 text-xs leading-5 text-muted-foreground">
          <input type="checkbox" name="declaration" className="mt-0.5 h-4 w-4 accent-primary" />
          <span>I confirm that the information I provide is accurate and I agree to use this workspace responsibly.</span>
        </label>
        {errors.declaration && <p className="text-xs text-destructive">{errors.declaration}</p>}

        <div className="space-y-3">
          <Tip label="Create your account and private data folder" side="top">
            <button type="submit" disabled={isSubmitting} className="flex h-11 w-full items-center justify-center gap-2 rounded-lg bg-primary px-4 text-sm font-semibold text-primary-foreground transition-colors hover:bg-primary/90 disabled:cursor-not-allowed disabled:opacity-60">
              {isSubmitting && <LoaderCircle className="h-4 w-4 animate-spin" />}
              {isSubmitting ? "Creating account..." : "Create account"}
            </button>
          </Tip>

          <button
            type="button"
            onClick={() => window.location.assign("/api/auth/google/start")}
            className="flex h-11 w-full items-center justify-center gap-2 rounded-lg border border-border bg-background px-4 text-sm font-semibold text-foreground transition-colors hover:bg-accent"
          >
            <CircleUserRound className="h-4 w-4" />
            Continue with Google
          </button>
        </div>
      </form>
    </AuthShell>
  )
}
