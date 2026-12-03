import type { ProxyOptions } from "vite";

/**
 * Some networks' DNS refuses *.neon.tech, so the browser reaches Neon through the dashboard's own origin:
 * - NEON_DEV_PROXY=1 (docker compose `web`): the Vite dev server proxies auth, ops and realtime.
 * - NEON_PROXY=1 (Vercel build): `frontend/vercel.json` rewrites /neon-ops to Neon and /neon-auth to the API's
 *   proxy route (Neon Auth rejects the X-Forwarded-Host that Vercel rewrites add). Rewrites can't carry
 *   WebSockets, so Realtime stays direct (on blocked networks the dashboard falls back to polling).
 * The client URLs become `location.origin + prefix + path`, so they work on any domain.
 */
const ROUTES = [
  { prefix: "/neon-auth", key: "VITE_NEON_AUTH_URL", ws: false },
  { prefix: "/neon-ops", key: "VITE_OPS_URL", ws: false },
  { prefix: "/neon-realtime", key: "VITE_NEON_REALTIME_URL", ws: true },
  // Preview links from the API are `/neon-storage/...` when STORAGE_PUBLIC_BASE is set (see backend storage.py).
  { prefix: "/neon-storage", key: "VITE_STORAGE_URL", ws: false },
];

function sameOrigin(prefix: string, path: string, ws: boolean): string {
  const origin = ws ? 'globalThis.location.origin.replace(/^http/, "ws")' : "globalThis.location.origin";
  return `${origin} + ${JSON.stringify(prefix + path)}`;
}

export function neonProxy(env: Record<string, string | undefined>): {
  proxy: Record<string, ProxyOptions>;
  define: Record<string, string>;
} {
  const dev = Boolean(env.NEON_DEV_PROXY);
  const proxy: Record<string, ProxyOptions> = {};
  const define: Record<string, string> = {};
  if (!dev && !env.NEON_PROXY) return { proxy, define };
  for (const { prefix, key, ws } of ROUTES) {
    const value = env[key];
    if (!value || (ws && !dev)) continue;
    const real = new URL(value);
    if (dev) {
      proxy[prefix] = {
        target: `https://${real.host}`,
        changeOrigin: true,
        ws,
        cookieDomainRewrite: "",
        rewrite: (p) => p.slice(prefix.length) || "/",
      };
    }
    define[`import.meta.env.${key}`] = sameOrigin(prefix, real.pathname.replace(/\/$/, ""), ws);
  }
  return { proxy, define };
}
