import path from "node:path";
import { fileURLToPath } from "node:url";

const root = path.join(path.dirname(fileURLToPath(import.meta.url)), "..");

/** Static export: the built site needs no server. The root includes ../shared (rule files used by both Python and TypeScript). */
export default {
  output: "export",
  trailingSlash: true,
  images: { unoptimized: true },
  turbopack: { root },
  outputFileTracingRoot: root,
  basePath: process.env.NEXT_PUBLIC_BASE_PATH || "",
};
