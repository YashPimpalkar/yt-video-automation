---
name: yt-run
description: Make a YouTube video end to end (script, voice, footage, captions, render, upload) for a topic, or run one pipeline tick. Use when the user asks to make, render or test a video, or to resume paused jobs.
---

- One video, no upload (safe test): `docker compose --profile tools run --rm cli run "<topic>" --format short --no-upload` (or `--format long`).
  The MP4 lands in object storage / `backend/work/<job id>/`; check it with
  `ffprobe` (resolution 1080x1920 for short, 1920x1080 for long, an audio stream, duration).
- One tick like GitHub Actions does: `docker compose --profile tools run --rm cli tick` (resumes due `waiting_quota` jobs first).
- Hosted: dashboard **Run pipeline now**, or `gh workflow run pipeline.yml -f reason=manual` — ask before starting
  a hosted run or any upload, since uploads publish to the user's channel.
- A job keeps the model it started with (docs/quota-resume.md); never edit `pinned` to switch models mid-video.
