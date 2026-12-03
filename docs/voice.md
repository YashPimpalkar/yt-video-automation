# Voice

`stage_voice`: one TTS call per scene with the job's pinned `provider:model:voice`, saved per scene so a resume skips
finished scenes. Scene audio is concatenated with a 0.2 s pad (`media/runner.py`). Default list: Gemini TTS → Groq
Orpheus → Piper. Quota hit mid-video → the job waits for the same voice (never mixes voices).
