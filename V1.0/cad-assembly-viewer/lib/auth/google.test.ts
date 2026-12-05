import test from "node:test"
import assert from "node:assert/strict"

test("assertGoogleOAuthConfig rejects malformed OAuth setup", async () => {
  const previous = {
    clientId: process.env.GOOGLE_CLIENT_ID,
    clientSecret: process.env.GOOGLE_CLIENT_SECRET,
    appUrl: process.env.NEXT_PUBLIC_APP_URL,
  }

  try {
    const { assertGoogleOAuthConfig, getGoogleOAuthConfig } = await import(
      new URL("./google.ts", import.meta.url).href
    )
    process.env.GOOGLE_CLIENT_ID = "test-client-id"
    process.env.GOOGLE_CLIENT_SECRET = ""
    process.env.NEXT_PUBLIC_APP_URL = "not-a-valid-url"

    assert.throws(() => assertGoogleOAuthConfig(), /Google OAuth is not configured/i)
    assert.equal(getGoogleOAuthConfig(), null)
  } finally {
    process.env.GOOGLE_CLIENT_ID = previous.clientId
    process.env.GOOGLE_CLIENT_SECRET = previous.clientSecret
    process.env.NEXT_PUBLIC_APP_URL = previous.appUrl
  }
})
