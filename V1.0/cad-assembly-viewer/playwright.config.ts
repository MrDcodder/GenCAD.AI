import os from "node:os"
import path from "node:path"
import { defineConfig, devices } from "@playwright/test"

const port = 3310
const testDataRoot = path.join(os.tmpdir(), "gencad-playwright-data")
process.env.CAD_DATA_ROOT = testDataRoot

export default defineConfig({
  testDir: "./e2e",
  fullyParallel: false,
  workers: 1,
  reporter: "list",
  projects: [
    {
      name: "desktop-chrome",
      use: { ...devices["Desktop Chrome"] },
    },
    {
      name: "mobile-chromium",
      use: { ...devices["Pixel 7"] },
    },
  ],
  use: {
    baseURL: `http://127.0.0.1:${port}`,
    trace: "retain-on-failure",
  },
  webServer: {
    command: `pnpm dev --hostname 127.0.0.1 --port ${port}`,
    url: `http://127.0.0.1:${port}`,
    reuseExistingServer: !process.env.CI,
    timeout: 120_000,
    env: {
      ...process.env,
      CAD_DATA_ROOT: testDataRoot,
      CAD_SERVICE_AUTOSTART: "0",
      GENCAD_AUTH_BACKEND: "local",
      NEXT_TELEMETRY_DISABLED: "1",
    },
  },
})