import { defineConfig } from "@playwright/test";
import path from "node:path";

const chromePath = path.join(
  process.env.LOCALAPPDATA ?? "",
  "ms-playwright",
  "chromium-1255",
  "chrome-win64",
  "chrome.exe"
);

export default defineConfig({
  testDir: "./tests",
  timeout: 90_000,
  expect: { timeout: 15_000 },
  fullyParallel: false,
  workers: 1,
  reporter: [["list"]],
  use: {
    baseURL: "http://127.0.0.1:4173",
    headless: true,
    launchOptions: {
      executablePath: chromePath,
    },
    trace: "retain-on-failure",
  },
});
