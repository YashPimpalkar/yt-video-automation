# API (FastAPI)

`backend/app/main.py::create_app`; Vercel entry `backend/api/index.py`; OpenAPI at `/docs`. All routes need
`Authorization: Bearer <Neon Auth JWT>` except `/api/health`. Errors: 401 bad token, 403 missing permission,
429 quota, 502 provider error (`{"detail": ...}`), 503 nothing configured.

| Method | Path | Permission |
|---|---|---|
| GET | `/api/health` | — |
| GET | `/api/me` | signed in |
| GET | `/api/status` | signed in |
| GET/POST | `/api/topics` | `topics.view` / `topics.suggest` |
| POST | `/api/topics/suggest` | `topics.suggest` |
| POST | `/api/topics/{id}/accept`, `/reject` | `topics.manage` |
| POST | `/api/scripts` | `script.generate` |
| GET | `/api/jobs`, `/api/jobs/{id}` | own jobs; all with `jobs.view_all` |
| PUT | `/api/jobs/{id}/script` | `script.edit` |
| POST | `/api/jobs/{id}/render`, `/retry` | `video.render` |
| POST | `/api/jobs/{id}/upload` | `video.upload` |
| POST | `/api/jobs/{id}/approve` | `video.approve` |
| GET | `/api/jobs/{id}/video-url` | job visible to the user |
| GET/PUT | `/api/settings` | `settings.manage` |
| POST | `/api/run` | `run.trigger` |
| GET/POST | `/api/users`, PATCH `/api/users/{id}` | `users.manage` |

`/render`, `/upload`, `/run` queue the job and call `app/dispatch.py` (GitHub `workflow_dispatch`, or a local
`ytgen tick` in compose). Local: `docker compose up -d api` → http://localhost:8010.

## Vercel

New project, Root Directory `backend/` (Python runtime picks up `api/index.py`; `vercel.json` rewrites every path to
it; `requirements.txt` holds only the API deps; `.vercelignore` drops tests and pipeline files). Env vars:
`DATABASE_URL`, `NEON_AUTH_BASE_URL`, `NEON_AUTH_JWKS_URL`, `ADMIN_EMAIL`, AWS/`STORAGE_BUCKET` (presigned video
links), `GEMINI_API_KEY`, `GROQ_API_KEY` (scripts and topic ideas), `DISPATCH_MODE=github`, `GITHUB_REPO`,
`GITHUB_DISPATCH_TOKEN`, `CORS_ORIGINS` (only needed if the dashboard calls it cross-origin).
