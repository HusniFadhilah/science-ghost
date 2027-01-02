import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";

const at = (p: string) => fileURLToPath(new URL(p, import.meta.url));
export default defineConfig({
  resolve: { alias: { "@": at("./src"), "@shared": at("../shared") } },
  server: { fs: { allow: [at("..")] } },
  test: { include: ["tests/**/*.test.ts"], environment: "node" },
});
