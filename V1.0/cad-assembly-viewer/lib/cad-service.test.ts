import assert from "node:assert/strict"
import test from "node:test"

test("CAD conversion client returns binary data and response metadata", async () => {
  const previousFallbacks = process.env.CAD_SERVICE_FALLBACK_URLS
  const previousPublicFallbacks = process.env.NEXT_PUBLIC_CAD_SERVICE_FALLBACK_URLS
  delete process.env.CAD_SERVICE_FALLBACK_URLS
  delete process.env.NEXT_PUBLIC_CAD_SERVICE_FALLBACK_URLS
  const originalFetch = globalThis.fetch

  try {
    const { convertWithService } = await import(new URL("./cad-service.ts", import.meta.url).href)
    const calls: Array<{ url: string; init?: RequestInit }> = []
    globalThis.fetch = async (input, init) => {
      calls.push({ url: String(input), init })
      return new Response(Buffer.from("converted geometry"), {
        status: 200,
        headers: {
          "Content-Type": "application/octet-stream",
          "X-Cad-Filename": "part.stp",
          "X-Cad-Quality": "kernel",
          "X-Cad-Detail": "Solid preserved",
        },
      })
    }

    const conversion = await convertWithService("http://127.0.0.1:8730/convert", {
      target: "stp",
      input: "stl",
      name: "part",
      bytes: new ArrayBuffer(8),
    })

    assert.equal(await conversion.blob.text(), "converted geometry")
    assert.equal(conversion.filename, "part.stp")
    assert.equal(conversion.quality, "kernel")
    assert.equal(conversion.detail, "Solid preserved")
    assert.match(calls[0].url, /\/convert\?target=stp&input=stl&name=part/)
    assert.equal(calls[0].init?.method, "POST")
  } finally {
    globalThis.fetch = originalFetch
    if (previousFallbacks === undefined) delete process.env.CAD_SERVICE_FALLBACK_URLS
    else process.env.CAD_SERVICE_FALLBACK_URLS = previousFallbacks
    if (previousPublicFallbacks === undefined) delete process.env.NEXT_PUBLIC_CAD_SERVICE_FALLBACK_URLS
    else process.env.NEXT_PUBLIC_CAD_SERVICE_FALLBACK_URLS = previousPublicFallbacks
  }
})

test("CAD conversion client reports service error details", async () => {
  const previousFallbacks = process.env.CAD_SERVICE_FALLBACK_URLS
  const previousPublicFallbacks = process.env.NEXT_PUBLIC_CAD_SERVICE_FALLBACK_URLS
  delete process.env.CAD_SERVICE_FALLBACK_URLS
  delete process.env.NEXT_PUBLIC_CAD_SERVICE_FALLBACK_URLS
  const originalFetch = globalThis.fetch

  try {
    const { CadServiceError, convertWithService } = await import(new URL("./cad-service.ts", import.meta.url).href)
    let requestCount = 0
    globalThis.fetch = async () => {
      requestCount += 1
      return requestCount === 1
        ? Response.json({ error: "Unsupported conversion target." }, { status: 422 })
        : new Response(null, { status: 503 })
    }

    await assert.rejects(
      convertWithService("http://127.0.0.1:8730/convert", {
        target: "stp",
        input: "stl",
        name: "part",
        bytes: new ArrayBuffer(8),
      }),
      (error: unknown) => {
        if (!(error instanceof CadServiceError)) return false
        return (error as Error).message === "Unsupported conversion target."
      },
    )
    assert.equal(requestCount, 1, "an HTTP conversion error must not trigger a health probe")
  } finally {
    globalThis.fetch = originalFetch
    if (previousFallbacks === undefined) delete process.env.CAD_SERVICE_FALLBACK_URLS
    else process.env.CAD_SERVICE_FALLBACK_URLS = previousFallbacks
    if (previousPublicFallbacks === undefined) delete process.env.NEXT_PUBLIC_CAD_SERVICE_FALLBACK_URLS
    else process.env.NEXT_PUBLIC_CAD_SERVICE_FALLBACK_URLS = previousPublicFallbacks
  }
})