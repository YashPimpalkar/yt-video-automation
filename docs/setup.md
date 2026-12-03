# Setup

Everything here is free. Keys go in `.env.local` at the repo root (gitignored) for local runs, in GitHub Secrets for
Actions, and in Vercel env vars for the API.

## Local

```bash
npm install                                    # repo root: functions + frontend
cd backend && uv venv -p 3.12 && uv pip install -e '.[api,pipeline,dev]'
docker compose --profile tools run --rm migrate   # alembic upgrade head on Neon
docker compose --profile tools run --rm cli users seed
docker compose up -d api                       # http://localhost:8010
npm run dev -w frontend                        # http://localhost:5173
```

Docker is used for anything that reaches Neon because some ISP resolvers refuse new `*.neon.tech` names; the compose
file sets public DNS. See [troubleshooting.md](troubleshooting.md).

## Keys

| Key | Where to get it | Needed for |
|---|---|---|
| `GEMINI_API_KEY` | aistudio.google.com → Get API key | script, voice |
| `GROQ_API_KEY` | console.groq.com → API keys | fallback script, captions |
| `NVIDIA_API_KEY` | build.nvidia.com → any model → Get API Key (`nvapi-…`) | 3rd/4th script fallback (Nemotron 3.5 Super, Nemotron 3.5 Lightning) |
| `PIXABAY_API_KEY` | log in at pixabay.com, key shown on pixabay.com/api/docs | footage |
| `PEXELS_API_KEY` | pexels.com/api (new keys paused 2026-12) | footage, optional |
| `YT_CLIENT_SECRET_JSON`, `YT_TOKEN_JSON` | Google Cloud OAuth desktop client, then `ytgen auth` | YouTube + Drive |
| Neon vars | `neon deploy --env .env.local` writes them | DB, auth, storage, realtime |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD`, `USER_EMAIL`, `USER_PASSWORD` | you choose | `ytgen users seed` |

## Google (YouTube + Drive)

1. Google Cloud console → new project → enable **YouTube Data API v3** and **Google Drive API**.
2. OAuth consent screen: External, publish it (**In production**) so the refresh token does not expire after 7 days.
3. Credentials → OAuth client ID → Desktop app → download JSON → put its content in `YT_CLIENT_SECRET_JSON`.
4. `docker compose --profile tools run --rm cli auth` (or `--drive-only`) → paste the printed token JSON into `YT_TOKEN_JSON`.

Uploads from unaudited API projects stay private until Google's audit; review mode works without it.

## Groq Orpheus voice (not used)

Not in the voice list: Canopy Labs' terms for it are personal use only, and the channel may be monetized
(AGENTS.md rule 10). Don't accept its terms for this project; Gemini TTS falls back to Piper.

## Hosting

See [github-actions.md](github-actions.md) (pipeline) and [api.md](api.md) / [dashboard.md](dashboard.md) (Vercel).

**Google OAuth in production.** Testing-mode tokens expire after 7 days. Google Auth Platform → Branding: home page
`https://<dashboard>.vercel.app`, privacy policy `…/privacy.html`, terms `…/terms.html`, authorised domain
`<dashboard>.vercel.app`; then Audience → Publish app, and run `ytgen auth` again.
