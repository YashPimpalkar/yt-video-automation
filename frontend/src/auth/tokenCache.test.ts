import { describe, expect, it, vi } from "vitest";
import { createTokenCache, jwtExpiry } from "./tokenCache";

const jwt = (exp: number) => `h.${btoa(JSON.stringify({ exp })).replaceAll("=", "")}.s`;

describe("jwtExpiry", () => {
  it("reads exp in ms", () => {
    expect(jwtExpiry(jwt(1000))).toBe(1_000_000);
  });
  it("returns 0 for garbage", () => {
    expect(jwtExpiry("nope")).toBe(0);
  });
});

describe("createTokenCache", () => {
  it("reuses a token until 30 s before it expires", async () => {
    let now = 0;
    const fetchToken = vi.fn(async () => jwt(120));
    const cache = createTokenCache(fetchToken, () => now);
    await cache.get();
    now = 80_000;
    await cache.get();
    expect(fetchToken).toHaveBeenCalledTimes(1);
    now = 95_000;
    await cache.get();
    expect(fetchToken).toHaveBeenCalledTimes(2);
  });
  it("shares one in-flight request and forgets on clear", async () => {
    const fetchToken = vi.fn(async () => jwt(9_999_999_999));
    const cache = createTokenCache(fetchToken, () => 0);
    await Promise.all([cache.get(), cache.get()]);
    expect(fetchToken).toHaveBeenCalledTimes(1);
    cache.clear();
    await cache.get();
    expect(fetchToken).toHaveBeenCalledTimes(2);
  });
  it("returns null when signed out", async () => {
    const cache = createTokenCache(async () => null, () => 0);
    await expect(cache.get()).resolves.toBeNull();
  });
});
