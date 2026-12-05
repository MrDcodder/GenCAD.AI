import { NextResponse } from "next/server"
import {
  buildServiceCandidateList,
  fetchWithTimeout,
  parseServiceUrls,
  probeServiceHealth,
} from "@/lib/service-fallback"
import { getCurrentUser } from "@/lib/auth/session"
import { checkHeavyJobLimit } from "@/lib/performance/heavy-job-limit"

export const runtime = "nodejs"

const DEFAULT_LLM_BASE_URL = "http://127.0.0.1:8000"

export async function POST(request: Request) {
  const user = await getCurrentUser()
  if (!user) return NextResponse.json({ error: "UNAUTHORIZED", message: "Sign in to use the CAD assistant." }, { status: 401 })

  const jobLimit = await checkHeavyJobLimit(`chat:${user.id}`)
  if (!jobLimit.allowed) {
    return NextResponse.json(
      { error: "TOO_MANY_CAD_JOBS", message: "Too many CAD generation requests. Try again shortly." },
      { status: 429, headers: { "Retry-After": String(jobLimit.retryAfterSeconds) } },
    )
  }

  try {
    const body = (await request.json()) as {
      prompt?: string
      sessionId?: string
      model?: string
      attachments?: Array<{ name?: string; url?: string }>
    }

    const prompt = typeof body.prompt === "string" ? body.prompt.trim() : ""
    if (!prompt) {
      return NextResponse.json(
        { error: "EMPTY_PROMPT", message: "Please enter a message before sending it to the assistant." },
        { status: 400 },
      )
    }

    const candidateBases = buildServiceCandidateList(
      [process.env.LLM_API_URL ?? process.env.NEXT_PUBLIC_LLM_API_URL ?? DEFAULT_LLM_BASE_URL],
      parseServiceUrls(
        process.env.LLM_API_FALLBACK_URLS ?? process.env.NEXT_PUBLIC_LLM_API_FALLBACK_URLS,
      ),
    )

    let selectedBase = candidateBases[0] ?? DEFAULT_LLM_BASE_URL
    for (const base of candidateBases) {
      if (await probeServiceHealth(base, 1500)) {
        selectedBase = base
        break
      }
    }

    const response = await fetchWithTimeout(`${selectedBase.replace(/\/+$/, "")}/cad/task`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        prompt,
        name: body.model ?? "cad_task",
      }),
    }, 60_000)

    const payload = (await response.json().catch(() => ({}))) as {
      status?: string
      message?: string
      prompt?: string
      model_name?: string
      stl_path?: string
      detail?: string
      error?: string
    }

    if (!response.ok) {
      const detail = typeof payload?.detail === "string" ? payload.detail : typeof payload?.error === "string" ? payload.error : "The CAD backend could not complete the request."
      return NextResponse.json({ error: "CAD_TASK_FAILED", message: detail }, { status: 502 })
    }

    const message =
      payload?.status === "success"
        ? `CAD task completed successfully. ${payload?.stl_path ? `Model exported to: ${payload.stl_path}` : ""}`
        : payload?.message ?? "The CAD backend responded without a final result."

    return NextResponse.json({
      ok: true,
      message,
      sessionId: body.sessionId ?? "active",
      cad: {
        status: payload?.status ?? "success",
        modelName: payload?.model_name ?? null,
        stlPath: payload?.stl_path ?? null,
      },
    })
  } catch (error) {
    const message =
      error instanceof Error && error.message
        ? error.message
        : "Unable to reach the local LLM service. Check that the Python backend is running on http://127.0.0.1:8000."

    return NextResponse.json({ error: "LLM_UNAVAILABLE", message }, { status: 503 })
  }
}
