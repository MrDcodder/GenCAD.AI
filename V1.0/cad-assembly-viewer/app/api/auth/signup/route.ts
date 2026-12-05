import { NextResponse } from "next/server"
import { attachSessionCookie } from "@/lib/auth/session"
import { getAuthBackend } from "@/lib/auth/cloud-backend"
import type { AuthErrorResponse } from "@/lib/auth/types"
import { validateUpload } from "@/lib/security/upload-validation"

export const runtime = "nodejs"

function errorResponse(
  error: AuthErrorResponse["error"],
  message: string,
  status: number,
  fields?: Record<string, string>,
) {
  return NextResponse.json<AuthErrorResponse>({ error, message, fields }, { status })
}

function isFile(value: FormDataEntryValue | null): value is File {
  return typeof value === "object" && value !== null && "arrayBuffer" in value
}

function isValidEmail(email: string) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email)
}

export async function POST(request: Request) {
  try {
    const formData = await request.formData()
    const firstName = String(formData.get("firstName") ?? "").trim()
    const lastName = String(formData.get("lastName") ?? "").trim()
    const dateOfBirth = String(formData.get("dateOfBirth") ?? "").trim()
    const email = String(formData.get("email") ?? "").trim()
    const password = String(formData.get("password") ?? "")
    const confirmPassword = String(formData.get("confirmPassword") ?? "")
    const declarationAccepted = formData.get("declaration") === "on"
    const profilePictureEntry = formData.get("profilePicture")
    const fields: Record<string, string> = {}

    if (firstName.length < 1 || firstName.length > 80) fields.firstName = "Enter your first name."
    if (lastName.length < 1 || lastName.length > 80) fields.lastName = "Enter your last name."
    if (!dateOfBirth) {
      fields.dateOfBirth = "Enter your date of birth."
    } else {
      const birthDate = new Date(`${dateOfBirth}T00:00:00.000Z`)
      if (Number.isNaN(birthDate.getTime()) || birthDate.getTime() > Date.now()) {
        fields.dateOfBirth = "Enter a valid date of birth."
      }
    }
    if (!isValidEmail(email) || email.length > 254) fields.email = "Enter a valid email address."
    if (password.length < 8 || !/[a-z]/.test(password) || !/[A-Z]/.test(password) || !/\d/.test(password)) {
      fields.password = "Use at least 8 characters with upper, lower, and numeric characters."
    }
    if (password !== confirmPassword) fields.confirmPassword = "Passwords do not match."
    if (!declarationAccepted) fields.declaration = "You must accept the declaration."
    if (!isFile(profilePictureEntry)) {
      fields.profilePicture = "Choose a profile picture."
    } else {
      const validation = await validateUpload(profilePictureEntry, "profile-image")
      if (!validation.valid) {
        fields.profilePicture = validation.code === "FILE_TOO_LARGE"
          ? "Profile picture must be 2 MB or smaller."
          : "Profile picture must be a PNG, JPEG, WebP, or GIF image."
      }
    }

    if (Object.keys(fields).length > 0) {
      return errorResponse("INVALID_FIELDS", "Check the highlighted fields.", 400, fields)
    }

    const profilePicture = profilePictureEntry as File
    const backend = getAuthBackend()
    const result = await backend.createUser({
      firstName,
      lastName,
      dateOfBirth,
      email,
      password,
      declarationAccepted,
      profilePicture: {
        filename: profilePicture.name || "profile-image",
        buffer: Buffer.from(await profilePicture.arrayBuffer()),
      },
    })

    if ("error" in result) {
      return errorResponse("EMAIL_EXISTS", "An account with this email already exists.", 409, {
        email: "An account with this email already exists.",
      })
    }

    const token = await backend.createSession(result.user.id)
    const user = (await backend.touchLogin(result.user.id)) ?? result.user
    const publicUser = await backend.getPublicUserById(user.id)
    const response = NextResponse.json({ user: publicUser }, { status: 201 })
    return attachSessionCookie(response, token)
  } catch (error) {
    console.error("signup failed", error)
    return errorResponse("SERVER_ERROR", "Unable to create your account right now.", 500)
  }
}
