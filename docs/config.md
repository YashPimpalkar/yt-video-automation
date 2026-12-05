# Configuration

Read by `backend/ytgen/core/config.py` (`Settings`) from env, then `.env.local`, `.env`, `backend/.env`
(`YTGEN_ENV_FILES` overrides the list). Fields marked ✎ can also be changed by an admin on the dashboard Settings page
(`PUT /api/settings`, stored in the `settings` table; DB values win over env).

| Env var | Default | Meaning |
|---|---|---|
| `DATABASE_URL` | sqlite file | Postgres pooled URL (API, worker) |
| `DATABASE_URL_UNPOOLED` | — | direct URL for Alembic |
| `STORAGE` | `drive` | where work files and videos live: `drive` (Google Drive `<root>/ytgen-work/`, when Drive is configured) or `bucket`; with `drive`, older files are still read from the bucket |
| `STORAGE_BUCKET`, `AWS_ENDPOINT_URL_S3` (+ AWS keys) | `videos` | Neon Object Storage; unset → local `WORK_DIR` |
| `LLM_PROVIDERS` ✎ | `gemini:gemini-3.5-flash,groq:openai/gpt-oss-120b,nvidia:nvidia/nemotron-3.5-super-vl-120b-a12b,nvidia:nvidia/nemotron-3.5-lightning-30b-a3b` | priority list `provider:model`; one provider may appear with several models |
| `TTS_PROVIDERS` ✎ | `kokoro:kokoro-82m:af_heart,piper` | `provider:model:voice`; Gemini voices can be listed first again (see voice.md) |
| `KOKORO_DIR` | `/opt/kokoro` | Kokoro model + voices folder |
| `IMAGE_PROVIDER` | `cloudflare:@cf/black-forest-labs/flux-1-schnell,nvidia:black-forest-labs/flux.1-schnell` | AI image services tried in order (then a stock clip); empty = off |
| `REF_IMAGE_PROVIDER` | `cloudflare:@cf/black-forest-labs/flux-2-klein-4b` | story scenes drawn from reference pictures of the setting and cast; empty = off |
| `CLOUDFLARE_ACCOUNT_ID`, `CLOUDFLARE_API_TOKEN` | — | Cloudflare Workers AI (free 10k neurons/day); token needs Workers AI read/edit |
| `CAPTIONS_PROVIDERS` ✎ | `groq:whisper-large-v3-turbo,local:base` | word timestamps |
| `FOOTAGE_PROVIDER` ✎ | `pixabay` | `pixabay`, `pexels` or `veo` (paid) |
| `PIXABAY_API_KEY` / `PEXELS_API_KEY` | — | footage keys |
| `VEO_MODEL` | — | only for `veo` |
| `UPLOAD_TARGETS` ✎ | `youtube,drive` | tried in order; read per job, so a dashboard change applies to the next upload. `ytgen run --no-upload` overrides it (`Context.overrides`) |
| `FORMATS` ✎ | `short,long` | formats auto mode makes (`short`, `long`, `story`) |
| `PUBLISH_MODE` ✎ | `review` | `review` = private + approve; `auto` = public |
| `REQUIRE_UPLOAD_REQUEST` ✎ | `false` | stop at `rendered` until someone clicks Upload |
| `STORAGE_LIMIT_GB` | `0` | storage limit for the Quotas bar; `0` = the Drive account's own limit (bucket: size only) |
| `DRIVE_BACKUP` ✎ | `always` | `always`: every video to Drive first, then YouTube; `fallback`: Drive only if YouTube fails |
| `STORAGE_PUBLIC_BASE` | — | `/neon-storage` (Vercel API + local): preview/download links become same-origin; the dashboard rewrites them to Neon storage |
| `DRIVE_FOLDER_ID` | — | Drive folder for copies (ID or share link); needs full `drive` scope; unset → app-made `YTGen/` |
| `VIDEOS_PER_DAY` ✎ | `2` | auto mode cap |
| `NICHE` ✎ | empty | when set, auto mode tops up topics with LLM suggestions |
| `LANGUAGE` ✎ | `en` | script + voice language |
| `SYNTHETIC_MEDIA` ✎ | `false` | YouTube "altered or synthetic" flag |
| `MUSIC_VOLUME` ✎ | `0.12` | background music from `backend/assets/music/` |
| `DOWNLOAD_CONCURRENCY` | `4` | parallel footage downloads |
| `TICK_BUDGET_MINUTES` | `300` | stop starting jobs after this in one tick |
| `NEON_AUTH_BASE_URL`, `NEON_AUTH_JWKS_URL` | — | JWT verification |
| `ADMIN_EMAIL` | — | this email is always admin |
| `CORS_ORIGINS` | `http://localhost:5173` | comma list |
| `DISPATCH_MODE` | `none` | `github` (Vercel), `local` (compose), `none` |
| `GITHUB_REPO`, `GITHUB_DISPATCH_TOKEN`, `GITHUB_WORKFLOW` | —, —, `pipeline.yml` | workflow_dispatch target |
