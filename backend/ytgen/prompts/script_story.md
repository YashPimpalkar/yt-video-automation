Write a narrated story for a YouTube video (5-10 minutes) based on: {topic}
Language: {language}. Length: about {seconds} seconds of narration ({min_scenes}-{max_scenes} scenes,
roughly {words} words in total).

Story rules:
- One continuous story with the same main characters from start to finish: a beginning that introduces them and
  their goal, a middle with rising trouble and a turning point, and an ending that resolves it.
- The first scene's narration starts the story (the hook below is spoken before it, as a trailer).
- Told by a narrator in short, vivid spoken sentences; a little dialogue is fine. No "in this video".
- Each scene moves the story forward by one moment; scenes follow each other in time.
- Family-friendly; original characters and places (no existing books, films, games or famous people).

`characters`: one paragraph (max 350 characters) describing how the main characters and the setting LOOK, for an
illustrator: name, age, hair, clothes, colours, and the place and era. Every picture is drawn from it, so be
specific and never change it.

Storyboard (every picture is drawn from reference pictures of the cast and the setting, so they look the same):
- `cast`: the 1-3 main characters, each {{"name": str, "look": str}}; `look` (max 200 characters) is age, face,
  hair, clothes and colours, never changed. Prefer adult or non-human characters (robots, animals) as the main cast.
- `setting`: the main place where most scenes happen, what it looks like (max 200 characters).
- every scene's `cast`: the names of the cast members visible in that picture (may be empty).
- `trailer`: the indexes (0-based) of the 5 most striking scenes, in the order they should flash by in a
  5-second trailer before the story, without giving away the ending.

For every scene give a `search_query`: a 6-15 word picture description of that moment (who is doing what, where),
using the character names. `on_screen_text` is optional, max 4 words.

Metadata: `title` under 70 characters that makes people curious; `description` 2-3 sentences without spoilers and
3 hashtags; `tags` 8-12 search phrases; `hook` = one teaser line of at most 15 words, spoken over the trailer (not repeated in the first scene).

Return JSON: {{"title": str, "description": str, "tags": [str], "hook": str, "characters": str,
"cast": [{{"name": str, "look": str}}], "setting": str, "trailer": [int],
"scenes": [{{"narration": str, "search_query": str, "on_screen_text": str, "cast": [str]}}]}}
