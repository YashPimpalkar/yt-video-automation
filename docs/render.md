# Render and thumbnail

`media/ffmpeg.py::build_render_cmd` builds one FFmpeg command: scale + crop each clip to 1080×1920 (short) or
1920×1080 (long), trim to its scene length, concat, burn the ASS captions, mix narration with music from
`backend/assets/music/` at `MUSIC_VOLUME`, loudnorm, H.264 + AAC. `stage_thumbnail` grabs a frame and draws the title
with Pillow. Tested with real FFmpeg in `tests/integration/test_media_ffmpeg.py`.
