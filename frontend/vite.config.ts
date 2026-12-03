/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv } from "vite";
import { neonProxy } from "./src/lib/neonProxy";

export default defineConfig(({ mode }) => {
  const env = { ...loadEnv(mode, process.cwd(), ""), ...process.env } as Record<string, string>;
  const neon = neonProxy(env);
  return {
    plugins: [react(), tailwindcss()],
    define: neon.define,
    server: {
      port: 5173,
      proxy: { "/api": { target: env.API_PROXY ?? "http://localhost:8010", changeOrigin: true }, ...neon.proxy },
    },
    build: { chunkSizeWarningLimit: 600 }, // auth + realtime SDKs are needed before login
    test: { environment: "jsdom", setupFiles: ["./src/test/setup.ts"], css: false },
  };
});
