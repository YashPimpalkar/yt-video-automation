---
name: yt-approve
description: Review and publish videos waiting for approval (review mode), or retry failed jobs. Use when the user asks what is waiting, wants to approve or publish a video, or retry a failed one.
---

1. `docker compose --profile tools run --rm cli list` → show jobs in `awaiting_approval` (private on YouTube) with title and YouTube link
   (https://youtu.be/<youtube_id>), and `failed` / `upload_failed` with their error.
2. Publishing is public and visible to the channel's audience: approve only the job ids the user names,
   with `docker compose --profile tools run --rm cli approve <job id>`.
3. Retry a failed job (from its last stage, same models): `docker compose --profile tools run --rm cli retry <job id>`.
