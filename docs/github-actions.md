# GitHub Actions

| Workflow | When | What |
|---|---|---|
| `ci.yml` | push to main, PRs | backend ruff + format + mypy + pytest (with FFmpeg); frontend lint + tests + build (+ functions typecheck); Docker build |
| `image.yml` | push touching `backend/` | builds `backend/Dockerfile`, pushes `ghcr.io/<owner>/yt-video-automation:latest` and `:<sha>` |
| `pipeline.yml` | `workflow_dispatch` (dashboard **Run now**, render/upload buttons, hourly Neon trigger) and every 6 h as backup | pulls the image, `ytgen migrate`, `ytgen tick` (check → resume due jobs → start new ones, ≤ 300 min) |

`pipeline.yml` runs can overlap: an Upload or Render click starts a run at once instead of waiting for a running one. Each job is claimed atomically, so two runs never work on the same job.
Free for public repos (Actions minutes and GHCR).

## Secrets (repo → Settings → Secrets and variables → Actions)

`DATABASE_URL`, `DATABASE_URL_UNPOOLED`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `AWS_ENDPOINT_URL_S3`,
`AWS_REGION`, `GEMINI_API_KEY`, `GROQ_API_KEY`, `NVIDIA_API_KEY`, `PIXABAY_API_KEY` (or `PEXELS_API_KEY`), `YT_CLIENT_SECRET_JSON`, `YT_TOKEN_JSON`.
Variables (optional): `STORAGE_BUCKET`, `DRIVE_FOLDER_ID`. Other settings live in the DB (dashboard Settings page).

## Who can start a run

Fine-grained token with **Actions: Read and write** on this repo only, stored as `GITHUB_DISPATCH_TOKEN`:
- Vercel API env (+ `DISPATCH_MODE=github`, `GITHUB_REPO=<owner>/yt-video-automation`);
- Neon `ops` function env (`GITHUB_REPO`, `GITHUB_DISPATCH_TOKEN` in `.env.local`, then `neon deploy`), used by the
  hourly `hourly-tick` trigger (`neon.ts`).

**Secrets in one step.** `gh secret set -f backend/.env.github` (gitignored file with the 12 pipeline secrets), then
`gh variable set DRIVE_FOLDER_ID --body <folder id>`. The pipeline runs every 15 min and on each dashboard Render/Upload.

**Reliable schedule.** GitHub delays or skips `schedule` runs under load, so the Neon `hourly-tick` trigger
(every 15 min) dispatches `pipeline.yml` too. It needs `GITHUB_DISPATCH_TOKEN` (fine-grained, this repo, Actions:
read and write) in `.env.local` before `neon deploy`, and in the Vercel API env for the dashboard buttons.
