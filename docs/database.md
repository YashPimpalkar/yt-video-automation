# Database

Neon Postgres (project `withered-paper-45569284`, branch `production`). SQLAlchemy 2 + psycopg 3 with `NullPool` and
`prepare_threshold=None` (PgBouncer-safe) on the pooled `DATABASE_URL`; Alembic migrations on `DATABASE_URL_UNPOOLED`
(`backend/alembic/versions/`, append-only). Tests use SQLite.

| Table | Purpose |
|---|---|
| `app_users` | Neon Auth user id → email, role, permissions, disabled |
| `topics` | title, `norm_title` (unique), angle, formats, score, status, created_by |
| `jobs` | topic, format, status, stage, pinned models, script, artifacts, resume_at, waiting_api, youtube_id, drive_url, created_by |
| `quota_blocks` | `provider:model` → blocked until |
| `settings` | dashboard-editable settings (one JSON row) |
| `alembic_version` | migration state |

Indexes: jobs by status, (status, resume_at), created_by, created_at; topics by status. Object Storage (bucket `videos`, private; uploads use 16 MB parts × 4 in parallel and 6 standard retries) holds
renders, thumbnails and per-scene audio; the API hands out presigned URLs (`GET /api/jobs/{id}/video-url`).
