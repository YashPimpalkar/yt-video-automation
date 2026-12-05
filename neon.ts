import { defineConfig } from "@neon/config/v1";

export default defineConfig({
  preview: {
    realtime: true,
  },
  auth: true,
  // AI Gateway needs prepaid Neon credits; the app calls Gemini/Groq directly and lists "neon" as an optional LLM.
  aiGateway: true,
  functions: {
    ops: {
      name: "ytgen ops (realtime + tick)",
      source: "./functions/ops/index.ts",
      env: {
        CORS_ORIGINS: { value: process.env.CORS_ORIGINS, required: true },
        REALTIME_SECRET: { value: process.env.NEON_REALTIME_SECRET, required: true },
        GITHUB_REPO: { value: process.env.GITHUB_REPO, required: false },
        GITHUB_DISPATCH_TOKEN: { value: process.env.GITHUB_DISPATCH_TOKEN, required: false },
      },
    },
  },
  triggers: {
    "hourly-tick": { type: "schedule", function: "ops", cron: "*/15 * * * *", functionPath: "/tick" },
  },
  buckets: {
    // Finished videos, thumbnails and per-scene work files (private; the API hands out presigned URLs).
    videos: { access: "private" },
  },
  branch: (branch) => {
    if (branch.isDefault) return {};
    if (!branch.exists) return { ttl: "7d" };
    return {};
  },
});
