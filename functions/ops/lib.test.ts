import { describe, expect, it } from "vitest";
import { canViewAll, dispatchRequest, jobsQuery, allowedOrigin } from "./lib";

describe("canViewAll", () => {
  it("admins and jobs.view_all see every job", () => {
    expect(canViewAll({ role: "admin", permissions: [] })).toBe(true);
    expect(canViewAll({ role: "user", permissions: ["jobs.view_all"] })).toBe(true);
    expect(canViewAll({ role: "user", permissions: ["topics.view"] })).toBe(false);
  });
});

describe("jobsQuery", () => {
  it("filters by owner unless the user can view all", () => {
    const own = jobsQuery("u1", false);
    expect(own.sql).toContain("WHERE created_by = $1");
    expect(own.params).toEqual(["u1"]);
    const all = jobsQuery("a1", true);
    expect(all.sql).not.toContain("WHERE");
    expect(all.params).toEqual([]);
  });
  it("is one SELECT without heavy columns or semicolons", () => {
    const { sql } = jobsQuery("u1", false);
    expect(sql.trim().startsWith("SELECT")).toBe(true);
    expect(sql).not.toContain(";");
    expect(sql).not.toContain("script");
    expect(sql).not.toContain("artifacts");
  });
});

describe("dispatchRequest", () => {
  it("is null without a token or repo", () => {
    expect(dispatchRequest({ repo: "", token: "t", workflow: "pipeline.yml" }, "tick")).toBeNull();
    expect(dispatchRequest({ repo: "o/r", token: "", workflow: "pipeline.yml" }, "tick")).toBeNull();
  });
  it("builds a workflow_dispatch call", () => {
    const req = dispatchRequest({ repo: "o/r", token: "t", workflow: "pipeline.yml" }, "hourly tick");
    expect(req?.url).toBe("https://api.github.com/repos/o/r/actions/workflows/pipeline.yml/dispatches");
    expect(JSON.parse(String(req?.init.body))).toEqual({ ref: "main", inputs: { reason: "hourly tick" } });
    expect((req?.init.headers as Record<string, string>).Authorization).toBe("Bearer t");
  });
});

describe("allowedOrigin", () => {
  it("echoes only configured origins", () => {
    expect(allowedOrigin("https://a.app", "https://a.app,http://localhost:5173")).toBe("https://a.app");
    expect(allowedOrigin("https://evil", "https://a.app")).toBe("");
  });
});
