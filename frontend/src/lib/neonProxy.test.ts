import { describe, expect, it } from "vitest";
import { neonProxy } from "./neonProxy";

const env = {
  VITE_NEON_AUTH_URL: "https://ep-x.neonauth.example.neon.tech/neondb/auth",
  VITE_OPS_URL: "https://br-x-ops.compute.example.neon.tech/",
  VITE_NEON_REALTIME_URL: "wss://rt.example.neon.tech/v1",
};

describe("neonProxy", () => {
  it("does nothing without a proxy flag (direct Neon URLs)", () => {
    expect(neonProxy(env)).toEqual({ proxy: {}, define: {} });
  });

  it("dev: proxies auth, ops and realtime through the dev server, same-origin paths", () => {
    const { proxy, define } = neonProxy({ ...env, NEON_DEV_PROXY: "1" });
    expect(Object.keys(proxy)).toEqual(["/neon-auth", "/neon-ops", "/neon-realtime"]);
    expect(proxy["/neon-auth"]?.target).toBe("https://ep-x.neonauth.example.neon.tech");
    expect(proxy["/neon-realtime"]?.ws).toBe(true);
    expect(define["import.meta.env.VITE_NEON_AUTH_URL"]).toBe(
      'globalThis.location.origin + "/neon-auth/neondb/auth"',
    );
    expect(define["import.meta.env.VITE_NEON_REALTIME_URL"]).toBe(
      'globalThis.location.origin.replace(/^http/, "ws") + "/neon-realtime/v1"',
    );
  });

  it("vercel (NEON_PROXY): same-origin auth and ops via vercel.json rewrites; realtime stays direct", () => {
    const { proxy, define } = neonProxy({ ...env, NEON_PROXY: "1" });
    expect(proxy).toEqual({});
    expect(define["import.meta.env.VITE_NEON_AUTH_URL"]).toBe(
      'globalThis.location.origin + "/neon-auth/neondb/auth"',
    );
    expect(define["import.meta.env.VITE_OPS_URL"]).toBe('globalThis.location.origin + "/neon-ops"');
    expect(define).not.toHaveProperty("import.meta.env.VITE_NEON_REALTIME_URL");
  });

  it("dev: proxies object storage too when VITE_STORAGE_URL is set (same-origin preview links)", () => {
    const { proxy } = neonProxy({ ...env, VITE_STORAGE_URL: "https://br-x.storage.example.neon.tech", NEON_DEV_PROXY: "1" });
    expect(proxy["/neon-storage"]?.target).toBe("https://br-x.storage.example.neon.tech");
    expect(proxy["/neon-storage"]?.rewrite?.("/neon-storage/videos/a.mp4")).toBe("/videos/a.mp4");
  });

  it("skips services whose URL is not set", () => {
    const { define } = neonProxy({ VITE_NEON_AUTH_URL: env.VITE_NEON_AUTH_URL, NEON_PROXY: "1" });
    expect(Object.keys(define)).toEqual(["import.meta.env.VITE_NEON_AUTH_URL"]);
  });
});
