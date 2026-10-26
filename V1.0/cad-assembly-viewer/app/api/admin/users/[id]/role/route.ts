import { NextResponse } from "next/server"
import { revalidatePath } from "next/cache"
import { getCurrentUser, isAdmin } from "@/lib/auth/session"
import { setUserRole } from "@/lib/auth/store"
import type { UserRole } from "@/lib/auth/types"

export const runtime = "nodejs"

const ROLES: readonly string[] = ["user", "admin"]

export async function PATCH(
  request: Request,
  context: { params: Promise<{ id: string }> },
) {
  const user = await getCurrentUser()
  if (!user) return NextResponse.json({ message: "Unauthorized" }, { status: 401 })
  if (!(await isAdmin())) {
    return NextResponse.json({ message: "Forbidden" }, { status: 403 })
  }

  const { id } = await context.params
  if (!id) return NextResponse.json({ message: "Invalid user" }, { status: 400 })

  let role: unknown
  try {
    const body = (await request.json()) as { role?: unknown }
    role = body?.role
  } catch {
    return NextResponse.json({ message: "Invalid request body" }, { status: 400 })
  }

  if (typeof role !== "string" || !ROLES.includes(role)) {
    return NextResponse.json({ message: "Invalid role" }, { status: 400 })
  }

  if (id === user.id && role !== "admin") {
    return NextResponse.json(
      { message: "You cannot remove your own admin access" },
      { status: 400 },
    )
  }

  const updated = await setUserRole(id, role as UserRole)
  if (!updated) return NextResponse.json({ message: "User not found" }, { status: 404 })

  revalidatePath("/admin")
  revalidatePath("/chat")

  return NextResponse.json({ success: true, id: updated.id, role: updated.role })
}
