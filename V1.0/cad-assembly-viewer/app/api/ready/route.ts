import { NextResponse } from "next/server"
import { getDeepReadiness } from "@/lib/server/deep-readiness"

export const runtime = "nodejs"

export async function GET() {
  const readiness = await getDeepReadiness()
  return NextResponse.json(readiness, { status: readiness.ready ? 200 : 503 })
}
