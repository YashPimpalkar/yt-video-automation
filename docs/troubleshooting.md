# Troubleshooting

| Symptom | Cause | Fix |
|---|---|---|
| `could not translate host name ... neon.tech` locally | ISP DNS refuses new Neon hosts | run via `docker compose` (public DNS set) |
| Dashboard sign-in shows `Failed to fetch` | browser can't resolve `*.neon.tech` | Vercel build proxies auth via `/neon-auth` (`NEON_PROXY=1`); locally use `docker compose --profile web up web` |
| Preview opens `…storage….neon.tech` → `DNS_PROBE_FINISHED_NXDOMAIN` | link points at storage directly | set `STORAGE_PUBLIC_BASE=/neon-storage` on the API (Vercel env) and redeploy |
| Sign-in `HTTP 400` `INVALID_HOSTNAME` | request to Neon Auth carried `X-Forwarded-Host` (a Vercel rewrite) | route `/neon-auth` through the API proxy, not straight to Neon |
| Port 8000 in use | another service | API maps to 8010 |
| `POST /api/scripts` → 502 "high demand" | every LLM in the list is down | retry later or add another provider |
| 429 "quota used up" | free daily limit | waits for reset; see [quota-resume.md](quota-resume.md) |
| Job stuck `waiting_quota` | pinned model blocked | check `quota_blocks`; it resumes on the next tick after `resume_at` |
| Groq Orpheus 400 "terms" | model terms not accepted | accept in Groq console |
| AI Gateway 403 | no prepaid Neon credits | keep direct Gemini/Groq |
| Uploads stay private | Google API audit not done | review mode + approve, or request the audit |
| Ops function "Invalid Realtime secret" | secret not in function env | `REALTIME_SECRET` in `neon.ts`, redeploy |
| `alembic` can't find `script_location` | wrong working dir | image sets `YTGEN_HOME=/app` |
| Pexels "new API key issuance is paused" | Pexels stopped issuing keys | use Pixabay (default); see [footage.md](footage.md) |
| Pixabay 429 | 100 requests/min limit | job pauses and resumes automatically |
| Sign-in says "Email verification required" (`EMAIL_NOT_VERIFIED`) | Neon Auth "Verify email at signup" is on | turn it off in Neon Console → Auth → Settings, or verify the address |
| Footage stage: "Connection was closed" from the storage endpoint | very large clip (> 100 MB) | clips ≤ 40 MB are preferred now; `ytgen retry <job>` |
| Preview shows the length but stays black; ffprobe: `Invalid NAL unit size` | two runs of one job rendered `final.mp4` at once (fixed 2026-12-03: jobs are claimed atomically) | `ytgen retry <job>` from the render stage, or re-render and re-upload `final.mp4` |
| Google sign-in: "Access blocked … has not completed the Google verification process" (403 access_denied) | OAuth consent screen is in Testing | Google Auth Platform → Audience → Publish app, then sign in again (Advanced → continue) |
| Dashboard: drive "not configured" with a token that has the full `drive` scope | check looked only for `drive.file` (fixed 2026-12-04) | update; `ytgen check` |
| Videos stay "Queued" after the PC restarted | local worker container was stopped | fixed: worker has `restart: unless-stopped`; or `docker compose --profile worker up -d worker` |
