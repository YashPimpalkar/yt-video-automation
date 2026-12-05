# Footage

`stage_footage` uses `FOOTAGE_PROVIDER` (default `pixabay`; `pexels` if you already have a key; `veo` paid,
untested). One search per scene `search_query`; if nothing fits, shorter versions of the query and finally
"abstract background" (`footage/common.py::query_variants`). The best file is picked in one pass
(`common.py::best_clip`): long enough for the scene > right orientation > file ≤ 40 MB (`MAX_CLIP_BYTES`; Pixabay
reports sizes, Pexels doesn't) > short side closest to 1080 px.
Providers only turn their API response into `Candidate`s, so a new source is one small file.
Picks are sequential (cheap); downloads run with `DOWNLOAD_CONCURRENCY`.

| Provider | Key | Notes |
|---|---|---|
| `pixabay` | `PIXABAY_API_KEY` — log in at pixabay.com, the key is shown on pixabay.com/api/docs | no orientation filter (scored instead); 100 requests/60 s → 429 pauses the job; key travels in the URL, so `ytgen` never logs request URLs |
| `pexels` | `PEXELS_API_KEY` | Pexels paused new API keys (2026-12) |

Tests: `tests/unit/test_footage_common.py`, `test_pixabay_pick.py`, `test_pexels_pick.py`,
`tests/integration/test_providers_http.py`.

Search order per scene: the scene's `search_query`, its first two words, the video topic, then "abstract background".
No single-word search (it returned off-topic clips).
Each search result is ranked first by how many of its tags match words of the scene query or video topic; a
clip with no matching tag is skipped (except for "abstract background"). The thumbnail is a frame of the video, so it
follows the footage.

**AI images.** When no stock clip matches a scene (or only "abstract background" does), the scene gets a generated
image (`IMAGE_PROVIDER`, default NVIDIA FLUX.1-schnell) shown with a slow zoom for the scene length.
Clips must also share a tag with the video topic (its subject); AI image prompts use the title, topic and the
scene narration.

**Story mode.** `story` videos skip stock footage: every scene is an AI image. The prompt starts with the script's
`characters` sheet (kept first so the 900-character limit never cuts it), then the scene's picture description and
narration, and asks for the same characters and art style every time (`stages/work.py::_image_prompt`). Characters
look similar from scene to scene, not identical (FLUX has no character lock). With no image provider configured,
story scenes fall back to stock clips.

