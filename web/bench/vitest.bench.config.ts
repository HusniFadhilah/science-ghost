import { fileURLToPath } from "node:url";
import { defineConfig } from "vitest/config";
import base from "../vitest.config";

export default defineConfig({ ...base, root: fileURLToPath(new URL("..", import.meta.url)), test: { include: ["bench/**/*.bench.test.ts"], environment: "node" } });
