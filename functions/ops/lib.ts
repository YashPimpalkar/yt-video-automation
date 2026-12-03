/** Pure helpers for the `ops` Neon Function (unit-tested in lib.test.ts). */

export type Access = { role: string; permissions: string[] };

export function canViewAll(user: Access): boolean {
  return user.role === "admin" || user.permissions.includes("jobs.view_all");
}

/** Live query for the dashboard's job list: light columns only, own jobs unless the user may view all. */
export function jobsQuery(userId: string, viewAll: boolean): { sql: string; params: string[] } {
  const columns =
    "id, topic, format, status, stage, progress, created_by, waiting_api, resume_at, error, youtube_id, " +
    "drive_url, created_at, updated_at";
  const where = viewAll ? "" : " WHERE created_by = $1";
  return {
    sql: `SELECT ${columns} FROM jobs${where} ORDER BY created_at DESC LIMIT 100`,
    params: viewAll ? [] : [userId],
  };
}

export type DispatchEnv = { repo: string; token: string; workflow: string };

export function dispatchRequest(env: DispatchEnv, reason: string): { url: string; init: RequestInit } | null {
  if (!env.repo || !env.token) return null;
  return {
    url: `https://api.github.com/repos/${env.repo}/actions/workflows/${env.workflow}/dispatches`,
    init: {
      method: "POST",
      headers: {
        Authorization: `Bearer ${env.token}`,
        Accept: "application/vnd.github+json",
        "Content-Type": "application/json",
        "User-Agent": "ytgen-ops",
      },
      body: JSON.stringify({ ref: "main", inputs: { reason } }),
    },
  };
}

export function allowedOrigin(origin: string, configured: string): string {
  const list = configured.split(",").map((o) => o.trim()).filter(Boolean);
  return list.includes(origin) ? origin : "";
}
