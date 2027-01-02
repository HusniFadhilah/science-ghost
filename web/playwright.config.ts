import { defineConfig } from "@playwright/test";

export default defineConfig({
  testDir: "e2e",
  timeout: 60_000,
  workers: 2,
  reporter: "list",
  use: {
    baseURL: "http://127.0.0.1:4173",
    // Software WebGL so the graph renders on machines without a GPU.
    launchOptions: { args: ["--use-gl=swiftshader", "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"] },
  },
  // Tests run against the production export: `npm run build` first.
  webServer: { command: "python3 ../scripts/serve.py", url: "http://127.0.0.1:4173", reuseExistingServer: true },
});
