import { NextResponse } from "next/server"

export const runtime = "nodejs"

const DEFAULT_LLM_BASE_URL = "http://127.0.0.1:8000"

export async function POST(request: Request) {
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

    const baseUrl = (process.env.LLM_API_URL ?? process.env.NEXT_PUBLIC_LLM_API_URL ?? DEFAULT_LLM_BASE_URL).trim()
    const response = await fetch(`${baseUrl.replace(/\/+$/, "")}/cad/task`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        prompt,
        name: body.model ?? "cad_task",
      }),
    })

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
