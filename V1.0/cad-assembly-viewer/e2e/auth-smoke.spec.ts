import { spawnSync } from "node:child_process"
import os from "node:os"
import path from "node:path"
import { expect, test } from "@playwright/test"

test("lower-end CPU profile remains usable", async ({ page, browserName }) => {
  test.skip(browserName !== "chromium", "CPU throttling is verified through Chromium")
  const session = await page.context().newCDPSession(page)
  await session.send("Emulation.setCPUThrottlingRate", { rate: 4 })

  await page.goto("/signin")
  await expect(page.getByLabel("Email address")).toBeVisible({ timeout: 15_000 })
  await expect(page.getByRole("button", { name: "Sign in" })).toBeEnabled()

  const signup = await page.request.post("/api/auth/signup", {
    multipart: {
      firstName: "Low",
      lastName: "End",
      dateOfBirth: "1990-01-01",
      email: `low-end-${Date.now()}@example.com`,
      password: "StrongPass!123",
      confirmPassword: "StrongPass!123",
      declaration: "on",
      profilePicture: {
        name: "profile.png",
        mimeType: "image/png",
        buffer: Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
      },
    },
  })
  expect(signup.status()).toBe(201)

  await page.goto("/viewer")
  await expect(page.locator("canvas").first()).toBeVisible({ timeout: 30_000 })

  await session.send("Emulation.setCPUThrottlingRate", { rate: 1 })
})

test("responsive pages do not overflow horizontally", async ({ page }) => {
  for (const route of ["/signin", "/viewer"]) {
    await page.goto(route)
    const dimensions = await page.evaluate(() => ({
      viewportWidth: window.innerWidth,
      documentWidth: document.documentElement.scrollWidth,
      bodyWidth: document.body.scrollWidth,
    }))
    expect(dimensions.documentWidth).toBeLessThanOrEqual(dimensions.viewportWidth + 1)
    expect(dimensions.bodyWidth).toBeLessThanOrEqual(dimensions.viewportWidth + 1)
  }
})

test("sign-in page renders its credential fields", async ({ page }) => {
  await page.goto("/signin")

  await expect(page.getByRole("heading", { name: "Sign in to continue" })).toBeVisible()
  await expect(page.getByLabel("Email address")).toBeVisible()
  await expect(page.getByLabel("Password", { exact: true })).toBeVisible()
})

test("invalid credentials show an accessible error", async ({ page }) => {
  await page.goto("/signin")
  await page.getByLabel("Email address").fill(`missing-${Date.now()}@example.com`)
  await page.getByLabel("Password", { exact: true }).fill("NotAValidPassword123!")
  await page.locator('button[type="submit"]').click()

  await expect(page.locator('p[role="alert"]')).toHaveText("Email or password is incorrect.")
})

test("password reset request is enumeration-safe", async ({ page }) => {
  await page.goto("/password-reset")
  await expect(page.getByRole("heading", { name: "Reset your password" })).toBeVisible()
  await page.getByLabel("Email address").fill("missing-user@example.com")
  await page.getByRole("button", { name: "Request reset" }).click()
  await expect(page.getByRole("status")).toContainText("If an account exists")
})

test("unauthenticated API chat requests are rejected", async ({ request }) => {
  const response = await request.post("/api/chat", {
    data: { prompt: "Create a plate" },
  })

  expect(response.status()).toBe(401)
  expect(await response.json()).toMatchObject({ error: "UNAUTHORIZED" })
})

test("unauthenticated users are redirected from the admin page", async ({ page }) => {
  await page.goto("/admin")

  await expect(page).toHaveURL(/\/signin$/)
  await expect(page.getByRole("heading", { name: "Sign in to continue" })).toBeVisible()
})

test("user data is isolated and admins can change roles", async ({ browser, page }) => {
  test.setTimeout(90_000)
  const firstEmail = `first-${Date.now()}@example.com`
  const secondEmail = `second-${Date.now()}@example.com`
  const signup = async (request: typeof page.request, email: string) => {
    const response = await request.post("/api/auth/signup", {
      multipart: {
        firstName: "Test",
        lastName: "User",
        dateOfBirth: "1990-01-01",
        email,
        password: "StrongPass!123",
        confirmPassword: "StrongPass!123",
        declaration: "on",
        profilePicture: {
          name: "profile.png",
          mimeType: "image/png",
          buffer: Buffer.from([0x89, 0x50, 0x4e, 0x47, 0x0d, 0x0a, 0x1a, 0x0a]),
        },
      },
    })
    expect(response.status()).toBe(201)
    return (await response.json()).user as { id: string }
  }

  const firstUser = await signup(page.request, firstEmail)
  const firstModelResponse = await page.request.post("/api/user/models", {
    data: { name: "Private test model" },
  })
  expect(firstModelResponse.status()).toBe(201)

  const roleUpdate = spawnSync(
    process.execPath,
    ["--experimental-strip-types", "scripts/set-role.mjs", firstEmail, "admin"],
    {
      cwd: process.cwd(),
      env: { ...process.env, CAD_DATA_ROOT: path.join(os.tmpdir(), "gencad-playwright-data") },
      encoding: "utf8",
    },
  )
  expect(roleUpdate.status, roleUpdate.stderr).toBe(0)

  await page.goto("/viewer")
  await expect(page.getByText("rotary-drive-actuator.glb", { exact: true })).toBeVisible()
  await page.getByRole("navigation", { name: "Viewer dock" }).getByRole("button", { name: /Export panel/ }).click()
  const downloadPromise = page.waitForEvent("download")
  await page.locator("#viewer-dock-export").getByText("STL", { exact: true }).click()
  const download = await downloadPromise
  expect(download.suggestedFilename()).toBe("rotary-drive-actuator.stl")

  const secondContext = await browser.newContext({ baseURL: "http://127.0.0.1:3310" })
  try {
    const secondPage = await secondContext.newPage()
    const secondUser = await signup(secondPage.request, secondEmail)
    const secondDataResponse = await secondPage.request.get("/api/user/data")
    expect(secondDataResponse.status()).toBe(200)
    const secondData = await secondDataResponse.json()
    expect(secondData.data.models).toEqual([])
    await secondPage.goto("/viewer")
    await expect(secondPage.getByText("No model loaded").first()).toBeVisible()

    const changedRoleResponse = await page.request.patch(`/api/admin/users/${secondUser.id}/role`, {
      data: { role: "admin" },
    })
    expect(changedRoleResponse.status()).toBe(200)
    expect(await changedRoleResponse.json()).toMatchObject({
      success: true,
      id: secondUser.id,
      role: "admin",
    })
  } finally {
    await secondContext.close()
  }
})