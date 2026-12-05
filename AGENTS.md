# Working in this repo

**Read this before editing. Every change, by any agent or person, updates this file in the same change:**
add a dated entry to the [Change log](#change-log) (what, why, files, docs touched), fix any line here the change made
wrong, and update the matching `docs/*.md` file. README.md has the quick start; `docs/` has the reference.

yt-video-automation makes YouTube videos with no paid services: topic suggestions → script → voice → stock footage →
captions → render → YouTube upload (Google Drive as fallback). It pauses when a free quota runs out and resumes by
itself. A dashboard with login and per-user permissions controls it.

## Rules

1. **Tests first.** For every feature or fix: write or update the test that describes the behaviour, run it and see it
   fail, then write the code until it passes. No code change is finished with a red or skipped test. Bug fixes start
   with a test that reproduces the bug.
2. **One job per module.** `providers/` talk to exactly one external API each; `stages/` use providers through the
   registry plus `media/`; `services/` orchestrate; `app/` (FastAPI) only does auth, DB and dispatch, plus the LLM
   provider for synchronous script/topic generation. `app/` never imports `stages/`, `media/` or heavy deps.
3. **Swappable providers.** A new provider is one file with `@register(role, name)` plus a docs/modules.md entry. No
   `if provider == ...` anywhere else.
4. **One model per video.** A job pins provider + model (+ voice) per role on first use and never switches mid-video.
   Quota hit → the job waits for that same model, except a voice quota that resets in more than 1 h: then the partial
   voice is dropped and the whole video is re-voiced with the next model (still one voice). See docs/quota-resume.md.
5. **Secrets only in env.** `.env*` files are gitignored. Never put keys, tokens or passwords in code, docs, tests or
   commits. Before pushing, scan for `AIza`, `AQ.`, `gsk_`, `ghp_`, private keys.
6. **Low complexity.** Every stage is O(scenes); use dict/set lookups and indexed queries; no nested scans; one-pass
   FFmpeg render; bounded concurrency for network calls. Ruff complexity (C901) ≤ 10 per function.
7. **Quality gates** (CI runs all of them): backend `ruff check`, `ruff format --check`, `mypy`, `pytest`;
   frontend `lint`, `typecheck`, `test`, `build`; Docker image builds.
8. **Migrations are append-only** (Alembic, run with `DATABASE_URL_UNPOOLED`). Never edit a shipped migration.
9. **UI is responsive** (mobile, tablet, desktop). Tailwind utility classes inline; no other CSS files.
10. **Only commercially usable providers by default.** The channel may be monetized, so a provider whose terms
    forbid commercial use is never in a default list. **Groq Orpheus (Canopy Labs) is not used**: its terms say
    personal use only (decided 2026-12-03). The module `tts/groq_orpheus.py` stays for swappability, but don't add
    it back to `TTS_PROVIDERS`. Check a new provider's terms before adding it.

## Layout

- `backend/` — Python 3.12. `ytgen/` pipeline package + CLI, `app/` FastAPI, `api/index.py` Vercel entry, `tests/`.
- `frontend/` — Vite + React + TS + Tailwind v4 dashboard (Vercel).
- `functions/` — Neon Functions (TypeScript): realtime query sealing and the hourly tick trigger.
- `neon.ts` — Neon infrastructure as code (Postgres, Auth, Object Storage, Functions, AI Gateway, Realtime).
- `.github/workflows/` — CI, Docker image, pipeline runs.
- `docs/` — one file per feature (see index).

## Commands

```bash
cd backend && .venv/bin/pytest                 # tests
cd backend && .venv/bin/ruff check . && .venv/bin/mypy ytgen app
cd backend && .venv/bin/ytgen check            # are all APIs reachable
npm run build                                  # frontend + functions typecheck (repo root)
neon deploy --env .env.local                   # apply neon.ts
```

## Docs index

- [architecture.md](docs/architecture.md) — system, pipeline and job-state diagrams, layers, design decisions
- [setup.md](docs/setup.md) — local run, keys, Google OAuth, hosting pointers
- [config.md](docs/config.md) — every env var / dashboard setting
- [modules.md](docs/modules.md) — provider registry and the list of swappable providers
- [auth.md](docs/auth.md) — Neon Auth JWT, roles, permissions, seeding
- [neon.md](docs/neon.md) — Neon services in `neon.ts`, ops function, live check
- [database.md](docs/database.md) — tables, indexes, migrations, object storage
- [api.md](docs/api.md) — routes, permissions, error codes
- [topics.md](docs/topics.md) · [script.md](docs/script.md) · [voice.md](docs/voice.md) · [footage.md](docs/footage.md) ·
  [captions.md](docs/captions.md) · [render.md](docs/render.md) — pipeline stages
- [upload-youtube.md](docs/upload-youtube.md) · [drive-fallback.md](docs/drive-fallback.md) — publishing
- [quota-resume.md](docs/quota-resume.md) — model pinning, fallback, quota blocks, resume
- [dashboard.md](docs/dashboard.md) — frontend structure, local run with the Neon dev proxy, Vercel
- [github-actions.md](docs/github-actions.md) — CI, image, pipeline workflows and their secrets
- [skills.md](docs/skills.md) — project Claude skills in `.claude/skills/`
- [troubleshooting.md](docs/troubleshooting.md) — known failures and fixes

## Change log

- **2026-12-03** — Project created. Neon project linked (`withered-paper-45569284`, branch `production`) and deployed
  with Postgres, Auth, Object Storage, Functions, AI Gateway, Realtime; env pulled to `.env.local` (gitignored).
  AI Gateway needs prepaid Neon credits (not free), so LLM calls go direct to Gemini/Groq and the gateway is an
  optional provider. Rule 1 (tests first) added at the user's request. Files: `AGENTS.md`, `package.json`,
  `neon.ts`, `.gitignore`, `backend/pyproject.toml`.
- **2026-12-03** — Backend pipeline, API and Neon wiring. FastAPI (`backend/app`) verifies Neon Auth JWTs and checks
  per-route permissions from `app_users`; pipeline package `backend/ytgen` (providers, stages, services, media, CLI);
  Alembic `0001_initial_schema` applied; ops function (`functions/ops`) seals realtime queries and runs the hourly
  tick; `backend/scripts/e2e_live.py` checks every Neon service live. Docs: all of `docs/` above.
- **2026-12-03** — LLM fallback before pinning: when the first model for a role fails before producing anything
  (5xx after retries, or quota), the next model is tried and the working one is pinned (`services/pinning.py::
  first_success`, used by `stage_script`, `app/llm.py::call_llm` for `/api/scripts` and `/api/topics/suggest`).
  Provider errors now return 502 JSON, `NotConfigured` 503 (`app/main.py`). Why: Gemini 503 "high demand" made
  script generation return 500. Tests first: `test_pinning.py`, `test_api.py`, `test_pipeline.py`. Docs:
  `script.md`, `quota-resume.md`, `api.md`.
- **2026-12-03** — Dashboard (`frontend/`): Neon Auth sign-in, JWT cache, permission-filtered nav and pages
  (Overview, Topics, Scripts editor, Videos, Users, Settings), live job updates via Realtime, lazy-loaded pages,
  responsive. Tests first (Vitest, 36 tests). Root TypeScript pinned to 5.9 (typescript-eslint supports < 6.1).
  `docker compose --profile web up web` runs it with a Vite proxy to Neon (`NEON_DEV_PROXY`) because some ISP DNS
  refuses `*.neon.tech`. Vercel configs (`backend/vercel.json`, `requirements.txt`, `.vercelignore`,
  `frontend/vercel.json`) and workflows (`ci.yml`, `image.yml`, `pipeline.yml`). Docs: `dashboard.md`,
  `github-actions.md`, `api.md`.
- **2026-12-03** — Project Claude skills `yt-check`, `yt-topics`, `yt-run`, `yt-approve`; README, NOTICE (credits for
  referenced GitHub projects), `backend/.env.example`. Docs: `skills.md`.
- **2026-12-03** — Footage default switched to **Pixabay** (`providers/footage/pixabay.py`) because Pexels paused new
  API keys. Shared clip scoring, query broadening and download moved to `providers/footage/common.py` (Pexels uses it
  too). `ytgen` no longer logs request URLs (`cli.setup_logging` sets httpx/httpcore to WARNING) because Pixabay
  takes the key in the URL and Actions logs are public. Health check reports `footage` for the selected provider.
  New secret `PIXABAY_API_KEY` (pipeline.yml). Tests first: `test_footage_common.py`, `test_pixabay_pick.py`,
  `test_providers_http.py`, `test_check.py`, `test_cli.py`. Docs: `footage.md`, `modules.md`, `config.md`,
  `setup.md`, `github-actions.md`, `architecture.md`, `troubleshooting.md`, NOTICE, README.
- **2026-12-03** — Quota fixes found by the first real render: Gemini's 429 carries the wait in
  `google.rpc.RetryInfo.retryDelay` (body, no header), which was ignored, so a per-minute TTS limit blocked the voice
  until midnight Pacific. Now parsed in `providers/http.py`; waits ≤ 90 s (`SHORT_QUOTA_WAIT`) are slept out in
  `with_retries` on the same model; longer ones still pause the job. Also: upload targets are read from the job's
  effective settings (`stages/work.py::_uploaders`) — dashboard changes to `UPLOAD_TARGETS` were ignored, and
  `ytgen run --no-upload` could have uploaded once targets were saved on the dashboard (`Context.overrides`, applied
  after DB settings). Tests first: `test_http_errors.py`, `test_pipeline.py`; conftest stubs real sleeps.
  Docs: `quota-resume.md`, `config.md`.
- **2026-12-03** — Second real-render fix: a 143 MB Pixabay clip broke the multipart upload to Neon storage. Clips now
  carry `size` and `best_clip` prefers files ≤ 40 MB (`MAX_CLIP_BYTES`); `S3Storage` uses 16 MB parts, 4 in parallel,
  and botocore standard retries (6). Tests first: `test_footage_common.py`, `test_pixabay_pick.py`. Docs:
  `footage.md`, `database.md`, `troubleshooting.md` (also the Neon Auth `EMAIL_NOT_VERIFIED` sign-in error).
- **2026-12-03** — Hosted dashboard at `https://yt-video-automation-three.vercel.app` (Vercel project root
  `frontend/`): added to Neon Auth trusted domains (`neon neon-auth domain add …`) and to the `ops` function's
  `CORS_ORIGINS` (`neon deploy`). Backend Vercel env template written to gitignored `backend/.env.vercel`
  (generated from `.env.local`). Still to do: backend Vercel project, then its URL in `frontend/vercel.json`.
- **2026-12-03** — Backend on Vercel (`yt-video-automation-api`, root `backend/`, FastAPI preset) crashed with
  `No module named 'fastapi'`: Vercel installs `pyproject.toml` core dependencies, and FastAPI/PyJWT/boto3 were only in
  the `[api]` extra. Moved them to core (`[api]` keeps uvicorn + alembic); `requirements.txt` mirrors core. The dashboard
  rewrite now points at `https://yt-video-automation-api.vercel.app`. Tests first: `test_vercel_deps.py`.
  Files: `backend/pyproject.toml`, `backend/requirements.txt`, `frontend/vercel.json`. Docs: `api.md`, `dashboard.md`.
- **2026-12-03** — Backend on Vercel then answered 404 for every route: the catch-all rewrite in `backend/vercel.json`
  (→ `/api/index`) reached FastAPI as that path. Removed the rewrite (the FastAPI preset routes by itself). Test
  first: `test_vercel_deps.py::test_backend_vercel_json_does_not_rewrite_paths`. Docs: `api.md`.
- **2026-12-03** — Hosted dashboard sign-in failed with `Failed to fetch` on networks whose DNS refuses `*.neon.tech`.
  The Vercel build (`buildCommand: NEON_PROXY=1 npm run build`) now calls Neon Auth and the ops function same-origin
  through `vercel.json` rewrites (`/neon-auth/*`, `/neon-ops/*`); Realtime (WebSocket) stays direct and falls back to
  polling. Proxy logic moved from `vite.config.ts` to `src/lib/neonProxy.ts` (URLs are now `location.origin`-based, so
  `DEV_ORIGIN` is gone). Tests first: `neonProxy.test.ts`. Frontend tests need Node 24 (the `web` container); Node 20
  fails to start Vitest workers. Docs: `dashboard.md`, `troubleshooting.md`.
- **2026-12-03** — That rewrite got `HTTP 400 INVALID_HOSTNAME`: Neon Auth rejects requests with `X-Forwarded-Host`,
  which every Vercel rewrite adds. New API route `/neon-auth/{path}` (`app/routes/neon_auth_proxy.py`) forwards only
  to `NEON_AUTH_BASE_URL`, drops `X-Forwarded-*`, strips cookie `Domain`; `frontend/vercel.json` sends `/neon-auth/*`
  there (`/neon-ops/*` still goes straight to Neon, which accepts it). Tests first: `test_neon_auth_proxy.py`.
  Docs: `api.md`, `dashboard.md`, `troubleshooting.md`.
- **2026-12-03** — NVIDIA (build.nvidia.com free endpoints) as LLM fallbacks after Groq:
  `nvidia:mistralai/mistral-large-4-1t-a52b`, then `nvidia:nvidia/nemotron-3.5-lightning-30b-a3b` (IDs from the model
  pages). `llm/openai_compat.py` registers `nvidia` (sends `max_tokens`) and now extracts the JSON object from replies
  wrapped in `<think>` text or code fences. Fix found on the way: the API's LLM pool built a provider's *first*
  model whatever the pin said, so two models of one provider were one fallback; `get_llm(pin)` now builds the pinned
  model. New secret `NVIDIA_API_KEY` (env, pipeline.yml, Vercel API env, health check). No free NVIDIA TTS/ASR
  endpoint, so voice and captions are unchanged. Tests first: `test_providers_http.py`, `test_llm_pool.py`,
  `test_config.py`, `test_check.py`. Docs: `config.md`, `modules.md`, `setup.md`, `api.md`, `github-actions.md`.
- **2026-12-03** — Groq Orpheus voice dropped from the default `TTS_PROVIDERS` (now `gemini…:Kore,piper`): its Canopy
  Labs terms allow personal use only, and the channel may be monetized. New rule 10 (only commercially usable
  providers by default). Saved dashboard settings had no TTS override, so nothing else to change. Tests first:
  `test_config.py`; `test_pipeline.py` pinning test now falls back to Piper. Docs: `voice.md`, `setup.md`,
  `config.md`, `modules.md`.
- **2026-12-03** — NVIDIA fixed after the first live test with a real key: Nemotron returned empty content (all tokens
  went to hidden reasoning) and Mistral Large 4 timed out (also at 240 s with `reasoning_effort=low`). The `nvidia`
  factory now sends `chat_template_kwargs.enable_thinking=false` (`ChatLLM.extra`); defaults are
  `nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b` then `nvidia:nvidia/nemotron-3.5-lightning-30b-a3b` (both returned
  a valid script in ~5 s). Tests first: `test_providers_http.py`, `test_config.py`. Docs: `modules.md`, `config.md`,
  `setup.md`.
- **2026-12-03** — `DRIVE_FOLDER_ID`: Drive copies go into the user's own folder (ID or share link; the ID is taken
  from the link). `drive.file` can't write into folders the app didn't create, so with a folder set `ytgen auth`
  asks for the full `drive` scope (`google_oauth.scopes_for`) and Drive counts as configured only with that scope;
  without it the app keeps its own `YTGen/`. Folder ID and the Pixabay key added to the gitignored `.env.local` /
  `backend/.env.vercel`; `pipeline.yml` reads `vars.DRIVE_FOLDER_ID`. Tests first: `test_drive_folder.py`.
  Docs: `drive-fallback.md`, `config.md`, `github-actions.md`.
- **2026-12-03** — Video preview failed with `DNS_PROBE_FINISHED_NXDOMAIN` (presigned link pointed at
  `*.storage….neon.tech`). `S3Storage.presign` now returns same-origin `/neon-storage/...` links when
  `STORAGE_PUBLIC_BASE` is set, and sets `ResponseContentType` (`video/mp4`, …) so the browser plays instead of
  downloading; `frontend/vercel.json` rewrites `/neon-storage/*` to storage (Neon storage accepts Vercel's forwarded
  headers — tested); the dev proxy has the same route (`VITE_STORAGE_URL`). `e2e_live.py` keeps direct links.
  Data fix: 3 queued jobs pinned to Groq Orpheus with no voiced scene had the TTS pin cleared (rule 10); they pin a
  working voice when they reach the voice stage. Tests first: `test_storage_presign.py`, `neonProxy.test.ts`.
  Docs: `config.md`, `dashboard.md`, `troubleshooting.md`.
- **2026-12-03** — Preview played black ("not getting play"): the stored `final.mp4` was corrupt (`Invalid NAL unit
  size`, broken AAC) while the clips and a manual re-render with the same command were clean, and a storage
  upload/download round trip was byte-identical. Cause: `RUNNING` counts as runnable and `run_job` set it without a
  lock, so a second tick/dispatch ran the same job and both FFmpegs wrote one `final.mp4`. Fix: `jobs_repo.claim`
  (conditional UPDATE on status + `updated_at`; a `running` job is taken over only after `STALE_RUNNING` = 2 h idle),
  and `stage_render` writes `final.part.mp4` then renames it. Data fix: job `cf1ca371…` re-rendered and re-uploaded
  (plays in the browser). Tests first: `test_pipeline.py` (claim, no double start, stale recovery, no partial
  render). Docs: `render.md`, `architecture.md`, `troubleshooting.md`.
- **2026-12-04** — A queued upload held up new renders, and footage was off topic. `jobs_repo.due` now runs renders
  before `upload_queued` jobs. `query_variants(query, topic)` tries the scene query, its first two words, then the
  video topic before "abstract background"; the single-word query (source of off-topic clips) is gone. `find_clip`
  takes `topic` (stage passes `job.topic`); script prompts ask for queries that show the subject. Tests first:
  `test_footage_common.py`, `test_pipeline.py`. Docs: `footage.md`, `quota-resume.md`.
- **2026-12-04** — Health check said "drive: not configured" with a valid token: `configured_summary` looked only for
  the `drive.file` scope, but a `DRIVE_FOLDER_ID` needs the full `drive` scope. It now uses
  `drive.drive_configured`. Google OAuth client + token added to the gitignored `.env.local` / `backend/.env.vercel`
  (consent screen must be "In production", else sign-in is blocked and tokens expire in 7 days). Test first:
  `test_check.py`. Docs: `troubleshooting.md`.
- **2026-12-04** — Reject button. `POST /api/jobs/{id}/reject` (permission `video.approve`) works on `rendered` and
  `awaiting_approval` jobs: deletes the private YouTube upload (`YouTube.delete`, 404 = already gone) and sets the
  new status `rejected` (shown under Failed on the Videos page). The dashboard asks for confirmation first. Tests
  first: `test_api.py`, `test_youtube_delete.py`, `status.test.ts`, `JobCard.test.tsx`. Docs: `api.md`,
  `upload-youtube.md`, `dashboard.md`.
- **2026-12-04** — "Upload unlisted" (YouTube's API has no drafts). `POST /api/jobs/{id}/unlisted` (`video.upload`,
  on `rendered`/`upload_failed`) queues the upload with `flags.privacy=unlisted`; `stage_upload` uploads Unlisted and
  the job waits in `awaiting_approval` (Approve → public, Reject → deleted). Plain Upload clears the flag. Fix on the
  way: `run_job` replaced the whole `flags` dict when setting `upload_requested`; it now merges. Tests first:
  `test_api.py`, `test_pipeline.py`, `status.test.ts`. Docs: `api.md`, `upload-youtube.md`, `dashboard.md`.
- **2026-12-04** — Renders no longer wait for uploads. `scheduler.tick` runs `upload_queued` jobs in a separate thread
  alongside the render jobs; `pipeline.yml` dropped `concurrency: pipeline`, so a dispatch starts a new run at once
  instead of queuing behind a long one (the atomic job claim keeps two runs off the same job; in auto mode two
  overlapping runs could create slightly more than the daily job limit). Test first:
  `test_scheduler.py::test_uploads_run_alongside_renders`. Docs: `quota-resume.md`, `github-actions.md`.
- **2026-12-04** — `frontend/public/privacy.html` and `terms.html` (served at `/privacy.html`, `/terms.html`): Google
  only lets the OAuth app go "In production" (tokens that don't expire after 7 days) once Branding has a home page,
  privacy policy link and authorised domain. Docs: `setup.md`.
- **2026-12-04** — Voice fallbacks: every Gemini TTS model has its own free daily quota, so the default
  `TTS_PROVIDERS` is now `gemini-3.8-flash-tts` → `gemini-3.8-flash-lite-tts` → `gemini-3.1-flash-tts-preview` →
  `gemini-2.5-flash-preview-tts` (all voice Kore, all answered live) → piper. Why: one exhausted model left every new
  video "waiting for tts" (Piper isn't in the image). `docker-compose.yml` worker now ticks every 10 min (was 1 h).
  Data fix: 4 jobs waiting for any TTS set to resume now. Tests first: `test_config.py`; `test_pipeline.py` pinning
  test now expects the next Gemini model. Docs: `voice.md`, `config.md`.
- **2026-12-04** — Footage (and so thumbnails, which are a frame of the video) was still off topic: `best_clip`
  chose by length/orientation/size and never looked at what a clip shows. Clips now carry `tags` (Pixabay tags,
  Pexels page slug) and `best_clip(…, keywords)` ranks by how many words they share with the scene query + video
  topic (`clip_keywords`: no small words, plurals folded) before anything else; a clip sharing none is skipped, except
  for the last-resort "abstract background" search. Tests first: `test_footage_common.py`;
  `test_providers_http.py` mock hit now has tags like real ones. Docs: `footage.md`.
- **2026-12-04** — Kokoro-82M backup voice (`providers/tts/kokoro.py`, `kokoro-onnx`; weights Apache-2.0, so rule 10
  is met): runs on CPU in the container, no API, no quota. Default `TTS_PROVIDERS` is now the four Gemini models →
  `kokoro:kokoro-82m:af_heart` → piper. The Docker image installs `ytgen[kokoro]` and downloads the int8 model +
  voices (~115 MB) from the kokoro-onnx `model-files-v1.0` release into `/opt/kokoro` (`KOKORO_DIR`). Live check: 4.5 s
  of speech in 5.7 s. Tests first: `test_kokoro.py`, `test_config.py`. Docs: `voice.md`, `modules.md`, `config.md`,
  NOTICE.
- **2026-12-04** — AI images for scenes with no on-topic stock clip: new provider role `image` with
  `providers/image/nvidia_flux.py` (NVIDIA-hosted FLUX.1-schnell, Apache-2.0 weights; `IMAGE_PROVIDER`, default
  `nvidia:black-forest-labs/flux.1-schnell`, "" = off). `stage_footage` uses it when `find_clip` finds nothing or only
  the generic "abstract background" clip (`ClipChoice.generic`); `media.image_clip` / `build_image_clip_cmd` turn the
  image into a slow-zoom clip of the scene's length. Live check: on-topic 768×1344 image in ~3 s. Tests first:
  `test_image_nvidia.py`, `test_pipeline.py`. Docs: `footage.md`, `modules.md`, `config.md`.
- **2026-12-04** — No more 12 h "waiting for gemini" on voice: a TTS quota that resets in more than 1 h
  (`REVOICE_AFTER`) now drops the job's partial voice and TTS pin and re-queues it, so the next free voice model voices
  every scene (rule 4 updated). Short waits still wait on the same model. Data fix: 2 waiting jobs re-queued. Tests
  first: `test_pipeline.py` (long quota re-voices, short quota waits). Docs: `quota-resume.md`, `voice.md`.
- **2026-12-04** — Queue stalled twice: (1) after a PC reboot the local worker stayed stopped — `docker-compose.yml`
  worker now has `restart: unless-stopped`; (2) `gemini-3.1-flash-tts-preview` answers `audio/L16;codec=pcm;rate=24000;
  channels=1`, and the rate parse crashed (`int('24000; channels=1')`) on every voice call. `tts/gemini.py` now reads
  the rate with a regex. Test first: `test_providers_http.py::test_gemini_tts_writes_wav_from_pcm` (both mime forms).
  Docs: `troubleshooting.md`.
- **2026-12-04** — Run in the cloud, not on the PC: `pipeline.yml` cron now every 15 min (was every 6 h; runs with
  nothing due exit at once). The gitignored `backend/.env.github` holds the pipeline's 12 secrets for
  `gh secret set -f backend/.env.github`; `backend/.env.vercel` (import into the Vercel API project) already has
  `DISPATCH_MODE=github`, `GITHUB_REPO` and the dispatch token. Docs: `github-actions.md`.
- **2026-12-04** — Off-topic footage, round 3 (user's octopus video: spa, fashion and clock clips under science
  narration): a scene word alone ("skin", "background") matched unrelated clips. `best_clip(…, subject)` now also
  requires a tag from the video topic; otherwise the scene gets an AI image. AI image prompts are now long and built
  around the video title, topic and the scene's narration (`stages/work.py::_image_prompt`). Tests first:
  `test_footage_common.py`, `test_pipeline.py`. Open issue: NVIDIA's image endpoint timed out in two live tries
  today; an image failure still fails the footage stage (follow-up: fall back to the best stock clip). Docs:
  `footage.md`.
- **2026-12-04** — Local worker now checks for work every 60 s (was 10 min): queued videos sat idle for up to 10
  minutes with nothing running. File: `docker-compose.yml`.
- **2026-12-05** — Why the cloud didn't take over: GitHub runs scheduled workflows only when it has capacity (the
  `*/15` cron ran 4 times in a day), and the Neon `hourly-tick` trigger that dispatches the pipeline had no
  `GITHUB_DISPATCH_TOKEN` (and the one in `backend/.env.vercel` answers 401). Neon trigger now every 15 min
  (`neon.ts`); `.env.local` has `GITHUB_REPO` and an empty `GITHUB_DISPATCH_TOKEN=` for a new fine-grained token
  (Actions: read and write), then `neon deploy --env .env.local` and the same token in Vercel. Docs: `github-actions.md`.
- **2026-12-05** — Cloud takeover done: fine-grained token (this repo only, Actions read and write) saved in the
  gitignored `.env.local` / `backend/.env.vercel`; `neon deploy --env .env.local` applied the 15-min `hourly-tick`
  trigger; a test dispatch (204) ran green on GitHub. The local docker worker is stopped (`docker compose --profile
  worker stop worker`; it stays stopped after reboot). The same token must be in the Vercel API env for the dashboard's
  Run buttons. Architecture diagram updated (15-min trigger, NVIDIA, Kokoro, AI images). Docs: `architecture.md`.
- **2026-12-05** — Upload order is now Drive first, then YouTube (user's request). `DRIVE_BACKUP` default is `always`
  (was `fallback`), and `stage_upload` makes the Drive copy before the YouTube upload, so a safe copy exists even if
  YouTube fails; a Drive error doesn't stop the YouTube upload. `fallback` on the dashboard still means Drive only when
  YouTube fails. Tests first: `test_pipeline.py::test_drive_copy_is_made_before_youtube_upload`, `test_config.py`
  (the full-run test now expects the Drive copy). Docs: `drive-fallback.md`, `config.md`, `architecture.md`.
- **2026-12-05** — Quotas panel on the Overview page: services blocked now (with time to reset), YouTube uploads today
  out of 6 (resets midnight Pacific) and object-storage size. New `GET /api/quotas` (`services/quotas.py`),
  `Storage.usage_bytes` (S3 lists the bucket), `STORAGE_LIMIT_GB` (0 = size only; Neon doesn't publish a free
  object-storage limit, and the bucket already holds ~1.3 GB). The Neon Auth proxy route is hidden from the OpenAPI
  schema (its six methods shared one operation ID and broke the generated `frontend/src/api/schema.ts`, now
  regenerated). Tests first: `test_quotas.py`, `test_api.py`, `test_storage_presign.py`, `Quotas.test.tsx`.
  Docs: `quota-resume.md`, `api.md`, `config.md`, `dashboard.md`.
- **2026-12-05** — Story mode and Drive storage (user's request). New format `story`: one continuing 5–10 min story
  (`prompts/script_story.md`, `FormatSpec` 1920×1080, 450 s, 40–70 scenes) with a `characters` sheet on `Script`;
  every scene is an AI image whose prompt starts with that sheet so the characters stay alike (`stage_footage`,
  `_image_prompt`). Offered on the Scripts page (`frontend/src/lib/videoFormats.ts`) and in `FORMATS`. Storage:
  new `STORAGE` setting (default `drive`); `services/drive_storage.py` keeps files in
  `<root>/ytgen-work/jobs/<id>/` through new `Drive.folder/find/put_file/download/quota`
  (`providers/upload/drive.py`); `FallbackStorage` still reads older files from the Neon bucket. Dashboard
  "open video" links become private Drive links; Quotas shows the Drive account's use and limit. Tests first:
  `test_drive_storage.py`, `test_drive_folder.py`, `test_story_format.py`, `test_pipeline.py`, `test_api.py`,
  `videoFormats.test.ts`. Docs: `config.md`, `script.md`, `footage.md`, `database.md`.
- **2026-12-05** — Voice is Kokoro only (user's request): default `TTS_PROVIDERS` is now `kokoro:kokoro-82m:af_heart,
  piper`, and the live dashboard setting was set to the same value so running jobs use it at once. Why: the first story
  video (47 scenes) found two Gemini voice models already out of daily quota, each costing a pipeline run. Pipeline
  tests keep fake Gemini voices through `GEMINI_TTS` in `tests/conftest.py` (quota and re-voice logic stays tested).
  Tests first: `test_config.py`. Docs: `voice.md`, `config.md`.
- **2026-12-06** — Image fallback order: Cloudflare Workers AI FLUX → NVIDIA FLUX → stock clip. NVIDIA FLUX was
  hanging (120 s timeout × retries per scene), stalling story videos at the footage stage. New
  `providers/image/cloudflare.py`, `services/image_chain.py` (dead-service skip), 45 s timeout + 1 retry in
  `nvidia_flux.py`, `stages/work.py` `_scene_clip` falls back to a stock clip, `media/ffmpeg.py` blurred-fill image
  clip (no crop of square images). Cloudflare secrets added to `pipeline.yml` and GitHub. Docs: `footage.md`,
  `config.md`, `modules.md`.
- **2026-12-06** — Step tracker on job cards (user's request): horizontal checkpoints 1–7 (Script → Upload) replace
  the progress bar, and **Show steps** expands a table with each step's status and detail. `JobOut` gets a computed
  `counts` (scenes voiced/drawn, 1 per finished file; raw `artifacts` stay out of the API) and
  `frontend/src/api/schema.ts` was regenerated. Files: `backend/app/schemas/out.py`, `frontend/src/lib/steps.ts`,
  `frontend/src/components/jobs/StepTracker.tsx`, `JobCard.tsx`. Tests first: `test_job_out.py`, `steps.test.ts`,
  `JobCard.test.tsx`. Docs: `dashboard.md`, `api.md`.
- **2026-12-06** — Story videos keep the same characters and open with a trailer (user's request). The story script
  now has a storyboard (`cast` up to 3 with a `look`, `setting`, per-scene `cast`, `trailer` scene indexes, a short
  `hook`). Footage draws 512x512 reference pictures of the setting and cast once (Cloudflare FLUX.2 [klein] 4B, new
  `ref_image` role, `REF_IMAGE_PROVIDER`), then each scene at 1024x512 from those references and crops it to 16:9.
  Live test: faces, clothes and the shop stayed the same across scenes; klein's safety filter flagged about half of
  the scenes with a 14-year-old character (none with only the adult), so a flag (`ContentFlagged`, which does not
  drop the service) gets one retry with a seed, then the text-only image, then a stock clip, and the prompt prefers
  adult or non-human main characters. The hook is voiced before scene 1 and the render opens with the trailer scenes
  as quick cuts for exactly the hook's length. `JobOut.counts` counts scenes only. Files: `core/models.py`,
  `core/errors.py`, `core/config.py`, `prompts/script_story.md`, `providers/image/cloudflare.py`,
  `services/image_chain.py`, `services/context.py`, `stages/work.py`, `media/ffmpeg.py`, `media/runner.py`,
  `app/schemas/out.py`. Tests first: `test_story_refs.py`, `test_pipeline.py`, `test_job_out.py`. Docs:
  `footage.md`, `script.md`, `render.md`, `config.md`, `modules.md`.
