import { defineConfig, devices } from "@playwright/test";

const live = process.env.LIVE_URL;

export default defineConfig({
  testDir: "./tests/e2e",
  outputDir: "../results/tmp/playwright",
  fullyParallel: true,
  workers: 4,
  timeout: 90_000,
  reporter: [["list"]],
  use: { baseURL: live ?? "http://localhost:4173/the-case-for-flight/" },
  webServer: live ? undefined : { command: "npm run preview", url: "http://localhost:4173/the-case-for-flight/", reuseExistingServer: true },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
    { name: "webkit", use: { ...devices["Desktop Safari"] } },
    { name: "firefox", use: { ...devices["Desktop Firefox"] } },
  ],
});
