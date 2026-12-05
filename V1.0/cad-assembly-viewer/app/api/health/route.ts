import { NextResponse } from "next/server"

import {
  buildServiceCandidateList,
  parseServiceUrls,
  probeServiceHealth,
} from "@/lib/service-fallback"

let healthCache: { expiresAt: number; value: Record<string, unknown> } | null = null

async function resolveServiceState(primary: string | undefined, envFallbacks: string | undefined) {
  const candidates = buildServiceCandidateList([primary], parseServiceUrls(envFallbacks))
  const resolved = [] as Array<{ base: string; healthy: boolean }>

  const probes = await Promise.all(
    candidates.map(async (candidate) => ({
      base: candidate,
      healthy: await probeServiceHealth(candidate, 1200),
    })),
  )
  resolved.push(...probes)

  const healthyCandidate = resolved.find((candidate) => candidate.healthy)

  return {
    candidates: resolved,
    active: healthyCandidate?.base ?? resolved[0]?.base ?? primary ?? "not-configured",
    status: healthyCandidate ? "healthy" : resolved.length ? "fallback" : "offline",
    healthy: Boolean(healthyCandidate),
  }
}

export async function GET() {
  if (healthCache && healthCache.expiresAt > Date.now()) {
    return NextResponse.json(healthCache.value)
  }

  const llm = await resolveServiceState(
    process.env.LLM_API_URL ?? process.env.NEXT_PUBLIC_LLM_API_URL ?? "http://127.0.0.1:8000",
    process.env.LLM_API_FALLBACK_URLS ?? process.env.NEXT_PUBLIC_LLM_API_FALLBACK_URLS,
  )

  const cad = await resolveServiceState(
    process.env.NEXT_PUBLIC_CAD_SERVICE_URL ?? process.env.CAD_SERVICE_URL ?? "http://127.0.0.1:8730",
    process.env.NEXT_PUBLIC_CAD_SERVICE_FALLBACK_URLS ?? process.env.CAD_SERVICE_FALLBACK_URLS,
  )

  const value = {
    ok: llm.healthy || cad.healthy,
    llm,
    cad,
    activeMode: llm.healthy ? "llm" : cad.healthy ? "cad" : "offline",
  }
  healthCache = { expiresAt: Date.now() + 5_000, value }
  return NextResponse.json(value)
}
