# Captions

`stage_captions`: one Whisper call over the full narration (Groq `whisper-large-v3-turbo`, audio sent as mp3) returns
word timestamps; `media/ass.py` groups them (3 words for Shorts, 6 for long) into ASS word-pop subtitles burned in at
render. `local` (faster-whisper) is the offline fallback.
