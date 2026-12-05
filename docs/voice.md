# Voice

`stage_voice`: one TTS call per scene with the job's pinned `provider:model:voice`, saved per scene so a resume skips
finished scenes. Scene audio is concatenated with a 0.2 s pad (`media/runner.py`). Default list: **Kokoro → Piper**
(since 2026-12-05: Gemini's free voice quota ran out before a single scene of a 47-scene story, so voices come only
from Kokoro, which has no quota). Groq Orpheus is not used: its Canopy Labs terms are personal/non-commercial use —
AGENTS.md rule 10. Quota hit mid-video → the job waits for the same voice (never mixes voices).

Gemini voices can be put back in front on the Settings page, e.g. `gemini:gemini-3.8-flash-tts:Kore,
gemini:gemini-3.8-flash-lite-tts:Kore,gemini:gemini-3.1-flash-tts-preview:Kore,gemini:gemini-2.5-flash-preview-tts:Kore,
kokoro:kokoro-82m:af_heart,piper` (each Gemini model has its own small free daily quota).

**Kokoro-82M** (`kokoro`): local and unlimited, the default voice; voice `af_heart` (others: `af_bella`,
`am_michael`, `bf_emma`, …). Model files live in `KOKORO_DIR` (`/opt/kokoro` in the image).

A voice quota that resets in more than 1 h makes the video re-voice with the next model instead of waiting.
