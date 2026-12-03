# Voice

`stage_voice`: one TTS call per scene with the job's pinned `provider:model:voice`, saved per scene so a resume skips
finished scenes. Scene audio is concatenated with a 0.2 s pad (`media/runner.py`). Default list: Gemini TTS → Piper
(Groq Orpheus is not used: its Canopy Labs terms are personal/non-commercial use — AGENTS.md rule 10). Quota hit mid-video → the job waits for the same voice (never mixes voices).

Default fallbacks (each has its own free daily quota): `gemini-3.8-flash-tts` → `gemini-3.8-flash-lite-tts` →
`gemini-3.1-flash-tts-preview` → `gemini-2.5-flash-preview-tts` → piper. All use voice Kore.

**Kokoro-82M** (`kokoro`): local, unlimited backup after the Gemini models; voice `af_heart` (others: `af_bella`,
`am_michael`, `bf_emma`, …). Model files live in `KOKORO_DIR` (`/opt/kokoro` in the image).

A voice quota that resets in more than 1 h makes the video re-voice with the next model instead of waiting.
