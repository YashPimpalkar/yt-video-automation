# API (FastAPI)

`backend/app/main.py::create_app`; Vercel entry `backend/api/index.py`; OpenAPI at `/docs`. All routes need
`Authorization: Bearer <Neon Auth JWT>` except `/api/health`. Errors: 401 bad token, 403 missing permission,
429 quota, 502 provider error (`{"detail": ...}`), 503 nothing configured.

| Method | Path | Permission |
|---|---|---|
| GET | `/api/health` | — |
| GET | `/api/me` | signed in |
| GET | `/api/status` | signed in |
| GET | `/api/quotas` | signed in | blocked services, YouTube uploads today, storage used (see quota-resume.md) |
| GET/POST | `/api/topics` | `topics.view` / `topics.suggest` |
| POST | `/api/topics/suggest` | `topics.suggest` |
| POST | `/api/topics/{id}/accept`, `/reject` | `topics.manage` |
| POST | `/api/scripts` | `script.generate` |
| GET | `/api/jobs`, `/api/jobs/{id}` | own jobs; all with `jobs.view_all`. Each job has `counts` (scenes voiced/drawn, 1 per finished file) for the step tracker |
| PUT | `/api/jobs/{id}/script` | `script.edit` |
| POST | `/api/jobs/{id}/render`, `/retry` | `video.render` |
| POST | `/api/jobs/{id}/upload` | `video.upload` |
| POST | `/api/jobs/{id}/unlisted` | `video.upload` (uploads Unlisted, then waits for approval) |
| POST | `/api/jobs/{id}/approve` | `video.approve` |
| POST | `/api/jobs/{id}/reject` | `video.approve` (rendered or awaiting approval; deletes the private upload) |
| GET | `/api/jobs/{id}/video-url` | job visible to the user |
| GET/PUT | `/api/settings` | `settings.manage` |
| POST | `/api/run` | `run.trigger` |
| GET/POST | `/api/users`, PATCH `/api/users/{id}` | `users.manage` |

`/render`, `/upload`, `/run` queue the job and call `app/dispatch.py` (GitHub `workflow_dispatch`, or a local
`ytgen tick` in compose). Local: `docker compose up -d api` → http://localhost:8010.

`/neon-auth/{path}` (no auth, any method) forwards to `NEON_AUTH_BASE_URL` — only that host and path prefix —
without `X-Forwarded-*` headers and with cookie `Domain` stripped, so the hosted dashboard can sign in on networks
whose DNS refuses `*.neon.tech` (Neon Auth rejects forwarded-host requests, so a plain Vercel rewrite can't do it).

## Vercel

Project `yt-video-automation-api` (`https://yt-video-automation-api.vercel.app`), Root Directory `backend/`,
framework preset FastAPI (it serves `app/main.py` and routes by itself, so `vercel.json` has no rewrites — a
catch-all rewrite made every request arrive as `/api/index` → 404; `api/index.py` stays as an alternative entry). Vercel installs `pyproject.toml` `[project.dependencies]` only (not extras, not `requirements.txt`), so the
API deps (FastAPI, PyJWT, boto3) live there; `requirements.txt` mirrors them (`tests/test_vercel_deps.py`).
`.vercelignore` drops tests and pipeline files. Env vars (template: gitignored `backend/.env.vercel`):
`DATABASE_URL`, `NEON_AUTH_BASE_URL`, `NEON_AUTH_JWKS_URL`, `ADMIN_EMAIL`, AWS/`STORAGE_BUCKET` (presigned video
links), `GEMINI_API_KEY`, `GROQ_API_KEY`, `NVIDIA_API_KEY` (scripts and topic ideas), `DISPATCH_MODE=github`, `GITHUB_REPO`,
`GITHUB_DISPATCH_TOKEN`, `CORS_ORIGINS` (only needed if the dashboard calls it cross-origin).
