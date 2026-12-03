# yt-video-automation

Free, automated YouTube videos: **topic ideas → script → voice → stock footage → captions → render → YouTube upload**
(Google Drive as fallback), Shorts and long-form. When a free quota runs out the job pauses and resumes by itself on
the same model. A dashboard with sign-in and per-user permissions controls it.

| Piece | Tech | Hosted on (free) |
|---|---|---|
| Pipeline | Python 3.12, FFmpeg, Docker | GitHub Actions |
| API | FastAPI | Vercel |
| Dashboard | Vite + React + TypeScript + Tailwind | Vercel |
| DB, auth, files, realtime, cron | Neon (Postgres, Auth, Object Storage, Realtime, Functions) | Neon free plan |
| AI | Gemini (script, voice), Groq (fallback script, Whisper captions), Pixabay (footage) | free tiers |

## Quick start

```bash
cp backend/.env.example .env.local            # fill keys (docs/setup.md); neon deploy --env .env.local fills Neon
cp frontend/.env.example frontend/.env.local
npm install
docker compose --profile tools run --rm migrate
docker compose --profile tools run --rm cli users seed
docker compose --profile web up -d web        # API on :8010, dashboard on http://localhost:5173
docker compose --profile tools run --rm cli run "How octopuses change colour" --format short --no-upload
```

## Docs

Start with [AGENTS.md](AGENTS.md) (rules, layout, change log) and [docs/architecture.md](docs/architecture.md).
Every feature has its own page in [docs/](docs/).

## Limits of the free setup

- YouTube API uploads stay **private** until the Google Cloud project passes Google's audit; review mode + Approve
  works meanwhile. About 6 uploads/day (10 000 quota units).
- Gemini/Groq free tiers have daily and per-minute limits; jobs wait and resume (docs/quota-resume.md).
- Neon AI Gateway needs prepaid credits, so LLM calls go straight to Gemini/Groq.

See [NOTICE.md](NOTICE.md) for credits.
