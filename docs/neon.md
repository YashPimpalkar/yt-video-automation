# Neon services

Declared in `neon.ts`, applied with `neon deploy --env .env.local` (writes the env vars).

| Service | Used for | Code |
|---|---|---|
| Postgres | app DB | [database.md](database.md) |
| Auth | sign-in, JWT | [auth.md](auth.md) |
| Object Storage | bucket `videos` (private) | `ytgen/services/storage.py` |
| Functions | `ops`: `POST /live/jobs` seals the realtime jobs query; `POST /tick` (cron `7 * * * *`) dispatches the GitHub pipeline | `functions/ops/` |
| Realtime | live job list on the dashboard | sealed by `ops`, subscribed in the frontend |
| AI Gateway | optional LLM provider `neon` | needs prepaid credits (403 on free plan) |

Functions don't get `NEON_REALTIME_SECRET` injected, so `neon.ts` passes it as `REALTIME_SECRET`. The tick needs
`GITHUB_REPO` and `GITHUB_DISPATCH_TOKEN` (fine-grained, Actions: write) in the function env.
Live check: `docker compose run --rm --entrypoint python cli scripts/e2e_live.py`.
