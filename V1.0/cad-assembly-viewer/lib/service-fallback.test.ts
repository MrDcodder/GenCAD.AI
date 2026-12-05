import assert from "node:assert/strict"
import test from "node:test"

const modulePath = new URL("./service-fallback.ts", import.meta.url).href

test("service fallback probes local-first candidates", async (context) => {
  const { buildServiceCandidateList, probeServiceHealth } = await import(modulePath)

  const list = buildServiceCandidateList(
    ["http://127.0.0.1:8730", "https://fallback.example.com/cad"],
    ["https://cloud.example.com/cad"],
  )

  assert.deepEqual(list, [
    "http://127.0.0.1:8730",
    "https://fallback.example.com/cad",
    "https://cloud.example.com/cad",
  ])

  const health = new Map([
    ["http://127.0.0.1:8730", false],
    ["https://fallback.example.com/cad", true],
  ])

  context.mock.method(globalThis, "fetch", async (input: RequestInfo | URL) => {
    const base = String(input).replace(/\/health$/, "")
    return new Response(null, { status: health.get(base) ? 200 : 503 })
  })

  assert.equal(await probeServiceHealth(list[0]), false)
  assert.equal(await probeServiceHealth(list[1]), true)
})

test("service fallback ignores blank URLs and de-dupes candidates", async () => {
  const { buildServiceCandidateList } = await import(modulePath)

  const list = buildServiceCandidateList(
    ["http://127.0.0.1:8000", "", "http://127.0.0.1:8000", "https://cloud.example.com"],
    ["https://cloud.example.com", "https://backup.example.com"],
  )

  assert.deepEqual(list, [
    "http://127.0.0.1:8000",
    "https://cloud.example.com",
    "https://backup.example.com",
  ])
})
