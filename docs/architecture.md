# Architecture

## System

```mermaid
flowchart LR
  subgraph Vercel
    FE[Dashboard<br/>Vite + React] -->|/api/* rewrite| API[FastAPI<br/>backend/app]
  end
  subgraph Neon
    PG[(Postgres)]
    AUTH[Managed Better Auth<br/>JWT + JWKS]
    S3[(Object Storage<br/>bucket videos)]
    FN[Function ops<br/>realtime seal + tick]
    RT[Realtime]
  end
  subgraph GitHub Actions
    W[ytgen tick<br/>Docker image]
  end
  FE -->|sign in| AUTH
  FE -->|live jobs| RT
  FE -->|sealed query| FN
  API -->|verify JWT| AUTH
  API --> PG
  API -->|workflow_dispatch| W
  FN -->|cron every 15 min → dispatch| W
  W --> PG
  W --> S3
  W --> LLM[Gemini / Groq / NVIDIA<br/>script LLMs]
  W --> TTS[Gemini TTS<br/>Kokoro backup]
  W --> PX[Pixabay / Pexels]
  W --> IMG[NVIDIA FLUX<br/>AI images]
  W --> YT[YouTube]
  W --> GD[Google Drive]
```

## Pipeline

```mermaid
flowchart LR
  T[topic] --> SC[script<br/>LLM] --> V[voice<br/>TTS per scene] --> F[footage<br/>Pixabay or AI image] --> C[captions<br/>Whisper] --> R[render<br/>one FFmpeg pass] --> TH[thumbnail] --> U[upload<br/>Drive → YouTube]
```

Each stage is a function in `backend/ytgen/stages/work.py`, picked from `STAGES` in `services/pipeline.py`. A job keeps
its current `stage`, so a resumed job starts where it stopped; per-scene results (audio, clips) are saved as they finish.

## Job states

```mermaid
stateDiagram-v2
  [*] --> scripted: POST /api/scripts
  [*] --> queued: auto mode picks a topic
  scripted --> queued: render
  queued --> running
  running --> waiting_quota: QuotaExhausted
  waiting_quota --> running: resume_at passed (tick)
  running --> rendered: render done (upload needs a request)
  rendered --> upload_queued: upload
  upload_queued --> running
  note right of running: one run per job (atomic claim); taken over only after 2 h idle
  running --> awaiting_approval: review mode, uploaded private
  awaiting_approval --> published: approve
  running --> published: auto mode
  running --> in_drive: YouTube not set / failed → Drive
  running --> upload_failed
  running --> failed
  failed --> queued: retry
```

## Layers

| Layer | Folder | May import |
|---|---|---|
| API | `backend/app` | `ytgen.core`, `ytgen.db`, `ytgen.services.{pinning,quota,context}`, LLM providers |
| Orchestration | `ytgen/services` | stages, db, core |
| Stages | `ytgen/stages` | providers (via registry), media, db |
| Providers | `ytgen/providers/<role>/` | core, `providers/http.py` — one external API each |
| Media | `ytgen/media` | nothing above it (pure command builders + runner) |

## Design decisions

- **One model per video** — the first working model for a role is pinned on the job; see [quota-resume.md](quota-resume.md).
- **Pipeline on GitHub Actions** — FFmpeg and long renders don't fit Vercel's limits; Actions is free for public repos.
- **Neon Auth for identity, our tables for permissions** — passwords never touch our code; `app_users` holds role and
  permissions; see [auth.md](auth.md).
- **Direct Gemini/Groq calls** — the Neon AI Gateway needs prepaid credits; it stays available as provider `neon`.
- **One-pass render** — scale, crop, trim, concat, captions, music and loudness in one FFmpeg command.
