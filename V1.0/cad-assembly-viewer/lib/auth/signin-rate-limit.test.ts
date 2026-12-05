import assert from "node:assert/strict"
import test from "node:test"
import {
  checkSigninLimit,
  clearSigninFailures,
  normalizeAuthRateLimitKey,
  recordSigninFailure,
  resetSigninRateLimitForTests,
} from "./signin-rate-limit.ts"

test("sign-in rate limit blocks after five failures and clears after success", () => {
  resetSigninRateLimitForTests()
  const now = 1_800_000_000_000
  const key = normalizeAuthRateLimitKey(" User@Example.com ", "203.0.113.10")

  for (let attempt = 0; attempt < 4; attempt++) recordSigninFailure(key, now)
  assert.equal(checkSigninLimit(key, now).blocked, false)

  recordSigninFailure(key, now)
  const blocked = checkSigninLimit(key, now)
  assert.equal(blocked.blocked, true)
  assert.equal(blocked.retryAfterSeconds, 900)

  assert.equal(checkSigninLimit(key, now + 899_000).blocked, true)
  assert.equal(checkSigninLimit(key, now + 900_000).blocked, false)

  recordSigninFailure(key, now)
  clearSigninFailures(key)
  assert.equal(checkSigninLimit(key, now).blocked, false)

  resetSigninRateLimitForTests()
})
