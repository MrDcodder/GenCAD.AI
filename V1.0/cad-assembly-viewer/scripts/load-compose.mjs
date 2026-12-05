import process from "node:process"

const baseUrl = (process.env.LOAD_BASE_URL ?? "http://127.0.0.1:3000").replace(/\/$/, "")
const route = process.env.LOAD_ROUTE ?? "/api/health"
const requests = Number.parseInt(process.env.LOAD_REQUESTS ?? "100", 10)
const concurrency = Number.parseInt(process.env.LOAD_CONURRENCY ?? "10", 10)
const timeoutMs = Number.parseInt(process.env.LOAD_TIMEOUT_MS ?? "10000", 10)

if (!Number.isInteger(requests) || requests < 1) throw new Error("LOAD_REQUESTS must be a positive integer")
if (!Number.isInteger(concurrency) || concurrency < 1) throw new Error("LOAD_CONURRENCY must be a positive integer")

const latencies = []
const statuses = new Map()
let completed = 0
let inFlight = 0
let index = 0

async function probe() {
  const started = performance.now()
  try {
    const response = await fetch(`${baseUrl}${route}`, {
      signal: AbortSignal.timeout(timeoutMs),
      headers: { "Cache-Control": "no-store" },
    })
    await response.arrayBuffer()
    statuses.set(response.status, (statuses.get(response.status) ?? 0) + 1)
  } catch (error) {
    const name = error instanceof Error ? error.name : "Error"
    statuses.set(name, (statuses.get(name) ?? 0) + 1)
  } finally {
    latencies.push(performance.now() - started)
  }
}

async function worker() {
  while (true) {
    const current = index++
    if (current >= requests) return
    inFlight++
    await probe()
    inFlight--
    completed++
  }
}

const startedAt = performance.now()
await Promise.all(Array.from({ length: Math.min(concurrency, requests) }, () => worker()))
const elapsedMs = performance.now() - startedAt
latencies.sort((a, b) => a - b)

function percentile(p) {
  if (latencies.length === 0) return 0
  return latencies[Math.min(latencies.length - 1, Math.ceil(latencies.length * p) - 1)]
}

const statusText = [...statuses.entries()].map(([key, value]) => `${key}:${value}`).join(", ")
const successful = [...statuses.entries()].filter(([key]) => Number(key) >= 200 && Number(key) < 400).reduce((sum, [, value]) => sum + value, 0)

console.log(JSON.stringify({
  baseUrl,
  route,
  requests,
  concurrency,
  completed,
  elapsedMs: Math.round(elapsedMs),
  throughputPerSecond: Math.round((completed / elapsedMs) * 1000 * 100) / 100,
  successRate: Math.round((successful / completed) * 10000) / 100,
  p50Ms: Math.round(percentile(0.50)),
  p95Ms: Math.round(percentile(0.95)),
  p99Ms: Math.round(percentile(0.99)),
  statuses: statusText,
}, null, 2))
