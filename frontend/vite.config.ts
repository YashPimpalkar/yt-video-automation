/// <reference types="vitest/config" />
import tailwindcss from "@tailwindcss/vite";
import react from "@vitejs/plugin-react";
import { defineConfig, loadEnv, type ProxyOptions } from "vite";

/**
 * NEON_DEV_PROXY=1 (docker compose `web`): browsers on networks whose DNS refuses *.neon.tech reach Neon Auth,
 * the ops function and Realtime through this dev server instead. Production builds never use it.
 */
function neonProxy(env: Record<string, string>): { proxy: Record<string, ProxyOptions>; define: Record<string, string> } {
  if (!env.NEON_DEV_PROXY) return { proxy: {}, define: {} };
  const routes: [string, string, string, boolean][] = [
    ["/neon-auth", "VITE_NEON_AUTH_URL", "http", false],
    ["/neon-ops", "VITE_OPS_URL", "http", false],
    ["/neon-realtime", "VITE_NEON_REALTIME_URL", "ws", true],
  ];
  const proxy: Record<string, ProxyOptions> = {};
  const define: Record<string, string> = {};
  const origin = env.DEV_ORIGIN ?? "localhost:5173";
  for (const [prefix, key, scheme, ws] of routes) {
    const real = new URL(env[key] ?? "");
    proxy[prefix] = {
      target: `https://${real.host}`,
      changeOrigin: true,
      ws,
      cookieDomainRewrite: "",
      rewrite: (p) => p.slice(prefix.length) || "/",
    };
    const path = real.pathname.replace(/\/$/, "");
    define[`import.meta.env.${key}`] = JSON.stringify(`${scheme}://${origin}${prefix}${path}`);
  }
  return { proxy, define };
}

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
