Write a YouTube Shorts script about: {topic}
Language: {language}. Length: about {seconds} seconds of narration ({min_scenes}-{max_scenes} scenes,
roughly {words} words in total).

Retention rules:
- The first scene's narration opens with the hook: a surprising claim or question in the first 2 seconds.
- One idea per scene, short spoken sentences, no filler, no "in this video".
- Build curiosity scene to scene; end with a payoff and a one-line reason to follow the channel.
- Facts must be accurate; do not invent numbers.

For every scene give a `search_query` of 2-4 concrete visual words for stock footage (e.g. "astronaut moon
surface") that show this video's subject itself, never abstract ideas or generic scenery. `on_screen_text` is optional, max 4 words.

Metadata: `title` under 70 characters with the main keyword first; `description` 2-3 sentences with keywords and
3 hashtags including #shorts; `tags` 8-12 search phrases; `hook` = the first spoken line.

Return JSON: {{"title": str, "description": str, "tags": [str], "hook": str,
"scenes": [{{"narration": str, "search_query": str, "on_screen_text": str}}]}}
