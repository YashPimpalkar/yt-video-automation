Write a long-form YouTube video script (6-8 minutes) about: {topic}
Language: {language}. Length: about {seconds} seconds of narration ({min_scenes}-{max_scenes} scenes,
roughly {words} words in total).

Retention rules:
- The first scene's narration opens with the hook: a surprising claim or question in the first 2 seconds.
- One idea per scene, short spoken sentences, no filler, no "in this video".
- Build curiosity scene to scene; use a clear structure (intro, 3-5 sections, recap) and end with a question that invites comments.
- Facts must be accurate; do not invent numbers.

For every scene give a `search_query` of 2-4 concrete visual words for stock footage (e.g. "astronaut moon
surface") that show this video's subject itself, never abstract ideas or generic scenery. `on_screen_text` is optional, max 4 words.

Metadata: `title` under 70 characters with the main keyword first; `description` 2-3 sentences with keywords and
3 hashtags and a short chapter list; `tags` 8-12 search phrases; `hook` = the first spoken line.

Return JSON: {{"title": str, "description": str, "tags": [str], "hook": str,
"scenes": [{{"narration": str, "search_query": str, "on_screen_text": str}}]}}
