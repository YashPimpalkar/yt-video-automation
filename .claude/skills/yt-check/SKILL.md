---
name: yt-check
description: Check that every service the YouTube video pipeline needs (Gemini, Groq, Pixabay footage, YouTube, Drive, database) is configured and reachable, and explain what to fix. Use when asked "is everything working", before a run, or when jobs fail.
---

1. From the repo root run `docker compose --profile tools run --rm cli check`. It prints one line per service (ok / not configured / error) and saves
   the result for the dashboard's Services panel.
2. For anything not ok, look it up in `docs/troubleshooting.md` and `docs/setup.md` and tell the user the exact
   key or step that is missing. Never print key values.
3. Also run `docker compose --profile tools run --rm cli list` and point out jobs in `waiting_quota` (with their resume time) or `failed` (with the error).
