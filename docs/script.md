# Script

`stage_script` (pipeline) and `POST /api/scripts` (dashboard) ask the LLM for a `Script` (`core/models.py`): title
(≤ 100 chars), description, tags (≤ 15), hook, scenes (narration, search_query, on_screen_text). Prompts:
`prompts/script_short.md` (≈ 45 s, 6–8 scenes) and `script_long.md` (≈ 7 min, 30–50 scenes).

Model choice: first model in `LLM_PROVIDERS` that is configured and not blocked. If it is down (5xx after retries) or
out of quota **before anything was produced**, the next one is tried (`services/pinning.py::first_success`); the one
that works is pinned. Errors after that: quota → 429 (API) or `waiting_quota` (pipeline); other provider errors →
502 JSON. Users with `script.edit` can change the script before render (`PUT /api/jobs/{id}/script`).
