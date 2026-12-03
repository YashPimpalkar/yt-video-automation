---
name: yt-topics
description: Suggest, list and queue video topics for the YouTube pipeline. Use when the user wants topic ideas for a niche, wants to see suggested topics, or wants to queue topics for the next videos.
---

- Ideas: `docker compose --profile tools run --rm cli suggest --niche "<niche>" --count 10` (LLM suggestions, deduplicated against existing topics).
- List: `docker compose --profile tools run --rm cli topics list --status suggested` (or `queued`, `rejected`, empty for all).
- Queue: `docker compose --profile tools run --rm cli topics accept <id> [<id> ...]` — queued topics become videos in auto mode (`VIDEOS_PER_DAY`).
- Show topics as a short table (title, formats, score, id). Ask before queueing anything the user didn't pick.
- Same actions exist on the dashboard Topics page (permissions `topics.suggest`, `topics.manage`).
