# Dashboard (frontend/)

Vite + React 19 + TypeScript (strict) + Tailwind v4 (utility classes inline; `src/index.css` only imports Tailwind),
React Router, TanStack Query. Responsive: sidebar on desktop (`md:`), top bar + menu on mobile; grids collapse to one
column (`grid-cols-1`, i.e. `minmax(0,1fr)`, so long titles truncate instead of widening the page).

| Folder | What |
|---|---|
| `src/api/` | `client.ts` (fetch + bearer token + `ApiError`), `index.ts` (singleton), `hooks.ts` (queries/mutations), `schema.ts` (generated: `npm run gen:api -w frontend` with the API on :8010), `types.ts` |
| `src/auth/` | `authClient.ts` (Neon Auth), `tokenCache.ts` (JWT in memory, refreshed 30 s before expiry), `AuthGate` (session → `/api/me` → `MeContext`), `Can`, `RequirePerm` |
| `src/realtime/LiveJobs.tsx` | subscribes to the sealed jobs query from the `ops` function; any change refetches `/api/jobs` (polling 10 s without Realtime, 60 s with) |
| `src/lib/` | `permissions.ts` (mirrors backend list, `navFor`), `status.ts` (labels, tones, `actionsFor`), `format.ts`, `forms.ts` |
| `src/components/overview/` | `Quotas.tsx`: Overview's Quotas card (blocked services, YouTube uploads, storage) |
| `src/pages/` | Overview, Topics, Scripts (+ `ScriptEditor`), Videos, Users (admin), Settings (admin), `LoginForm` — lazy-loaded |
| `src/components/` | `layout/Shell`, `jobs/JobCard` + `JobList` + `StepTracker`, `ui/` primitives |

Permissions only hide UI; the API enforces them. Pages: Topics (`topics.view`), Scripts (`script.generate`), Videos
(everyone, own jobs unless `jobs.view_all`), Users (`users.manage`), Settings (`settings.manage`).

## Run locally

```bash
docker compose --profile web up web     # http://localhost:5173, proxies /api → api, and Neon Auth/ops/Realtime
```

`web` sets `NEON_DEV_PROXY=1`: the browser talks only to localhost and Vite forwards `/neon-auth`, `/neon-ops`,
`/neon-realtime` (WebSocket) to Neon with public DNS. Without the DNS problem, `npm run dev -w frontend` works too.
The logic lives in `src/lib/neonProxy.ts` (tested): client URLs become `location.origin + prefix + path`.
Env: `frontend/.env.local` from `frontend/.env.example` (`VITE_NEON_AUTH_URL`, `VITE_NEON_REALTIME_URL`, `VITE_OPS_URL`).

## Vercel

Project `yt-video-automation` (`https://yt-video-automation-three.vercel.app`), Root Directory `frontend/`,
framework Vite, env vars as above. `frontend/vercel.json` rewrites `/api/*` to `https://yt-video-automation-api.vercel.app`
(same-origin `/api`, so no CORS). The build runs with `NEON_PROXY=1` (`buildCommand` in `vercel.json`), so Neon Auth and
the ops function are also called same-origin and the dashboard works
on networks whose DNS refuses `*.neon.tech`. Realtime is a WebSocket, which Vercel rewrites can't carry, so it stays
direct; where it is blocked the dashboard polls instead. `/neon-ops/*` is rewritten straight to the ops function;
`/neon-storage/*` is rewritten to Neon object storage, so video previews work too (the API returns
`/neon-storage/...` links when `STORAGE_PUBLIC_BASE=/neon-storage`; the presigned signature only covers `host`, which
the rewrite sets back to the storage host). `/neon-auth/*` goes to the API's proxy route (`backend/app/routes/neon_auth_proxy.py`), because Neon Auth answers
`INVALID_HOSTNAME` to the `X-Forwarded-Host` header that every Vercel rewrite adds. If the Neon branch changes,
update the ops rewrite host.
Add the dashboard's domain
to Neon Auth trusted domains and to `CORS_ORIGINS` of the `ops` function (`neon deploy`).

Tests: `npm test -w frontend` (Vitest + Testing Library): permissions, status actions, API client, token cache,
`<Can>`, `<Shell>` nav, `<LoginForm>`, `<JobCard>`, form helpers.

Job cards show a **step tracker**: 7 horizontal checkpoints (Script, Voice, Pictures, Captions, Render, Thumbnail,
Upload) coloured done / running / waiting for quota / failed / not started, with "Step x of 7" under them. **Show
steps** opens a table with each step's status and detail (scenes voiced or drawn out of the total, file ready, Drive /
YouTube). The states come from the job's `stage` and `status`, the details from `JobOut.counts` (`src/lib/steps.ts`).
Dot labels show only when the card is wide enough (container query), so narrow cards keep just the dots.

Job cards show **Reject** on rendered and awaiting-approval videos (needs `video.approve`, asks to confirm); rejected
jobs are listed under **Failed**.
Rendered videos also have **Upload unlisted** (link-only on YouTube, then Approve or Reject).
