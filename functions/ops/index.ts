/**
 * `ops` Neon Function:
 *   POST /live/jobs  -> sealed Realtime live query of the caller's jobs (Neon Auth JWT required)
 *   POST /tick       -> hourly Function Trigger: starts the GitHub pipeline workflow
 *   GET  /           -> health
 */
import { Hono } from "hono";
import { cors } from "hono/cors";
import { createRemoteJWKSet, jwtVerify } from "jose";
import { Pool } from "pg";
import { attachDatabasePool } from "@neon/functions";
import { parseTriggerDelivery } from "@neon/functions/triggers";
import { createRealtime, rawSql } from "@neon/realtime/server";
import { allowedOrigin, canViewAll, dispatchRequest, jobsQuery, type Access } from "./lib";

const env = process.env;
const pool = new Pool({ connectionString: env.DATABASE_URL, max: 3 });
attachDatabasePool(pool);
const jwks = createRemoteJWKSet(new URL(env.NEON_AUTH_JWKS_URL!));
const issuer = new URL(env.NEON_AUTH_BASE_URL!).origin;
// Neon does not inject the Realtime secret into Functions; neon.ts passes it as REALTIME_SECRET.
let realtime: ReturnType<typeof createRealtime> | undefined;
const getRealtime = () =>
  (realtime ??= createRealtime({ secret: env.REALTIME_SECRET ?? env.NEON_REALTIME_SECRET ?? "", db: "neondb" }));

type JobRow = Record<string, unknown>;

async function access(authorization: string | undefined): Promise<(Access & { id: string }) | null> {
  if (!authorization?.startsWith("Bearer ")) return null;
  try {
    const { payload } = await jwtVerify(authorization.slice(7), jwks, { issuer });
    const { rows } = await pool.query<{ role: string; permissions: string[]; disabled: boolean }>(
      "SELECT role, permissions, disabled FROM app_users WHERE id = $1",
      [payload.sub],
    );
    const row = rows[0];
    if (!row || row.disabled) return null;
    return { id: String(payload.sub), role: row.role, permissions: row.permissions ?? [] };
  } catch {
    return null;
  }
}

const app = new Hono();
app.use("/live/*", cors({ origin: (o) => allowedOrigin(o, env.CORS_ORIGINS ?? ""), allowHeaders: ["Authorization"] }));

app.get("/", (c) => c.json({ ok: true }));

app.post("/live/jobs", async (c) => {
  const user = await access(c.req.header("authorization"));
  if (!user) return c.json({ error: "unauthorized" }, 401);
  const q = jobsQuery(user.id, canViewAll(user));
  return c.json(await getRealtime().seal({ query: rawSql<JobRow>(q.sql, q.params) }));
});

app.post("/tick", async (c) => {
  const parsed = await parseTriggerDelivery(c.req.raw);
  if (!parsed.ok) return c.text(parsed.error, parsed.error === "invalid_body" ? 400 : 401);
  const req = dispatchRequest(
    { repo: env.GITHUB_REPO ?? "", token: env.GITHUB_DISPATCH_TOKEN ?? "", workflow: env.GITHUB_WORKFLOW ?? "pipeline.yml" },
    "hourly tick",
  );
  if (!req) return c.json({ dispatched: false, reason: "GITHUB_REPO / GITHUB_DISPATCH_TOKEN not set" });
  const resp = await fetch(req.url, req.init);
  return c.json({ dispatched: resp.status === 204, status: resp.status });
});

export default app;
