# Script

`stage_script` (pipeline) and `POST /api/scripts` (dashboard) ask the LLM for a `Script` (`core/models.py`): title
(≤ 100 chars), description, tags (≤ 15), hook, scenes (narration, search_query, on_screen_text). Prompts:
`prompts/script_short.md` (≈ 45 s, 6–8 scenes), `script_long.md` (≈ 7 min, 30–50 scenes) and `script_story.md`
(story mode: one continuing 5–10 min story, 40–70 scenes, landscape, plus a `characters` sheet describing how the
characters and setting look). Story scripts also carry a storyboard: `cast` (1-3 characters with a `look`),
`setting`, each scene's `cast` (who is in the picture), `trailer` (5 scene indexes, cleaned to valid unique ones) and
a `hook` teaser line spoken over the trailer.

Model choice: first model in `LLM_PROVIDERS` that is configured and not blocked. If it is down (5xx after retries) or
out of quota **before anything was produced**, the next one is tried (`services/pinning.py::first_success`); the one
that works is pinned. Errors after that: quota → 429 (API) or `waiting_quota` (pipeline); other provider errors →
502 JSON. Users with `script.edit` can change the script before render (`PUT /api/jobs/{id}/script`).
