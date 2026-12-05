# Render and thumbnail

`media/ffmpeg.py::build_render_cmd` builds one FFmpeg command: scale + crop each clip to 1080×1920 (short) or
1920×1080 (long), trim to its scene length, concat, burn the ASS captions, mix narration with music from
`backend/assets/music/` at `MUSIC_VOLUME`, loudnorm, H.264 + AAC. Story videos open with a trailer: the script's
`trailer` scenes as quick cuts lasting exactly as long as the voiced `hook` (voiced first, so it starts the
narration and the captions), then the story (`_trailer_cuts`). `stage_thumbnail` grabs a frame and draws the title
with Pillow. Tested with real FFmpeg in `tests/integration/test_media_ffmpeg.py`.

FFmpeg writes `final.part.mp4` and it is renamed to `final.mp4` only when the render finishes, so a crash never leaves
a half-written `final.mp4` for the thumbnail/upload stages to reuse. One run per job: `jobs_repo.claim` marks the job
`running` with a conditional UPDATE, and a `running` job is only taken over after 2 h without changes
(`STALE_RUNNING`, crash recovery).
