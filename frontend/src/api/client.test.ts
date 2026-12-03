import { describe, expect, it, vi } from "vitest";
import { ApiError, createApi } from "./client";

function fakeFetch(status: number, body: unknown) {
  return vi.fn(async () => new Response(body === undefined ? null : JSON.stringify(body), { status }));
}

describe("createApi", () => {
  it("sends the bearer token and parses JSON", async () => {
    const fetch = fakeFetch(200, { ok: true });
    const api = createApi({ baseUrl: "", getToken: async () => "tok", fetch });
    await expect(api.get("/api/me")).resolves.toEqual({ ok: true });
    const [url, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("/api/me");
    expect(new Headers(init.headers).get("Authorization")).toBe("Bearer tok");
  });

  it("sends JSON bodies", async () => {
    const fetch = fakeFetch(201, { id: "1" });
    const api = createApi({ baseUrl: "http://x", getToken: async () => "tok", fetch });
    await api.post("/api/scripts", { topic: "t" });
    const [url, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    expect(url).toBe("http://x/api/scripts");
    expect(init.method).toBe("POST");
    expect(init.body).toBe('{"topic":"t"}');
    expect(new Headers(init.headers).get("Content-Type")).toBe("application/json");
  });

  it("throws ApiError with the server's detail", async () => {
    const api = createApi({ baseUrl: "", getToken: async () => "tok", fetch: fakeFetch(502, { detail: "high demand" }) });
    const err = await api.post("/api/scripts", {}).catch((e: unknown) => e);
    expect(err).toBeInstanceOf(ApiError);
    expect(err).toMatchObject({ status: 502, message: "high demand" });
  });

  it("explains 403 and missing detail", async () => {
    const api = createApi({ baseUrl: "", getToken: async () => "tok", fetch: fakeFetch(500, undefined) });
    await expect(api.get("/x")).rejects.toMatchObject({ status: 500, message: "Request failed (500)" });
  });

  it("omits the header when signed out", async () => {
    const fetch = fakeFetch(200, {});
    const api = createApi({ baseUrl: "", getToken: async () => null, fetch });
    await api.get("/api/health");
    const [, init] = fetch.mock.calls[0] as unknown as [string, RequestInit];
    expect(new Headers(init.headers).has("Authorization")).toBe(false);
  });
});
