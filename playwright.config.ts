import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "./tests",
  testMatch: "**/*.spec.ts",
  workers: 2,
  timeout: 45000,
  use: { baseURL: "http://127.0.0.1:3200", channel: "chrome", viewport: { width: 1440, height: 1024 }, trace: "retain-on-failure" },
});
