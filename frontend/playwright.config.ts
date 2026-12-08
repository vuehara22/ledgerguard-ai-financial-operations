import { defineConfig, devices } from "@playwright/test";

const runningBaseURL = process.env.PLAYWRIGHT_BASE_URL;
const python = process.env.LEDGERGUARD_PYTHON
  ?? (process.platform === "win32" ? "..\\.venv\\Scripts\\python.exe" : "../.venv/bin/python");

export default defineConfig({
  testDir: "./tests",
  fullyParallel: false,
  workers: 1,
  reporter: "list",
  use: {
    baseURL: runningBaseURL ?? "http://127.0.0.1:3000",
    trace: "retain-on-failure",
    launchOptions: {
      executablePath: process.env.LEDGERGUARD_CHROMIUM,
    },
  },
  projects: [{ name: "chromium", use: { ...devices["Desktop Chrome"] } }],
  webServer: runningBaseURL ? undefined : [
    {
      command: `"${python}" -m uvicorn app.main:app --host 127.0.0.1 --port 8008`,
      cwd: "../backend",
      url: "http://127.0.0.1:8008/health",
      reuseExistingServer: !process.env.CI,
    },
    {
      command: "npm run start",
      url: "http://127.0.0.1:3000",
      reuseExistingServer: !process.env.CI,
      timeout: 120_000,
    },
  ],
});
