# Topics

- Add by hand: `POST /api/topics` (dashboard). Ask the LLM: `POST /api/topics/suggest` or `ytgen suggest`.
- Suggestions (`stages/topics.py::suggest`, prompt `prompts/topics.md`) return title, angle, formats, score; duplicates
  are dropped by normalized title (set lookup, unique `norm_title` column).
- States: `suggested` → `queued` (accept) or `rejected`. Auto mode (`services/scheduler.py`) turns top-scored queued
  topics into jobs up to `VIDEOS_PER_DAY` and, when `NICHE` is set, refills suggestions when the queue runs low.
