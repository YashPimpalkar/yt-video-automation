# Modules (swappable providers)

Every external service is one file under `backend/ytgen/providers/<role>/` registered with
`@register(role, name, configured=...)` (`providers/registry.py`). Stages ask the registry for the job's pinned
provider; nothing else names a provider. To add one: write the class implementing the role's Protocol
(`providers/base.py`), decorate it, add it to the list below, add it to the role's env list.

| Role | Name | File | Free? | Notes |
|---|---|---|---|---|
| llm | `gemini` | `llm/gemini.py` | yes | JSON schema output |
| llm | `groq` | `llm/openai_compat.py` | yes | OpenAI-compatible; 8k tokens/min |
| llm | `nvidia` | `llm/openai_compat.py` | yes (trial endpoints) | `integrate.api.nvidia.com`; `max_tokens`; thinking off (`chat_template_kwargs.enable_thinking=false`), else Nemotron returns empty content; replies may carry fences (JSON object is extracted); Mistral Large 4 not default (free endpoint timed out at 240 s); inputs are logged by NVIDIA |
| llm | `neon` | `llm/openai_compat.py` | needs Neon credits | Neon AI Gateway |
| tts | `gemini` | `tts/gemini.py` | yes | PCM → WAV |
| tts | `groq` | `tts/groq_orpheus.py` | yes | **not used**: Canopy Labs terms are personal/non-commercial (AGENTS.md rule 10) |
| tts | `piper` | `tts/piper.py` | yes, local | needs `piper` extra + voice model |
| captions | `groq` | `captions/groq_whisper.py` | yes | word timestamps |
| captions | `local` | `captions/local_whisper.py` | yes, local | faster-whisper (`local-whisper` extra) |
| footage | `pixabay` | `footage/pixabay.py` | yes | default; key in URL, 100 req/min |
| footage | `pexels` | `footage/pexels.py` | yes | new keys paused (2026-12) |
| footage | `veo` | `footage/veo.py` | paid | untested, off |
| upload | `youtube` | `upload/youtube.py` | yes | resumable upload |
| upload | `drive` | `upload/drive.py` | yes | `drive.file` scope |

Errors: providers raise `QuotaExhausted` (429/quota), `ProviderError` (other failures; `retryable` for 5xx/timeouts
after `with_retries`), or `NotConfigured`. All HTTP goes through `providers/http.py`.

- `tts/kokoro` — Kokoro-82M via `kokoro-onnx`, local CPU, Apache-2.0 weights; configured when `KOKORO_DIR` has the model files.

- `image/cloudflare` — Cloudflare Workers AI FLUX.1-schnell (`api.cloudflare.com/.../ai/run/`), Apache-2.0 weights, 1024x1024 base64; needs `CLOUDFLARE_ACCOUNT_ID` + `CLOUDFLARE_API_TOKEN`. `services/image_chain.py` tries the image services in order and skips a dead one (not after a safety-filter flag).
- `ref_image/cloudflare` — Cloudflare FLUX.2 [klein] 4B, multipart with `input_image_0..3` (each under 512x512), `width`, `height`, optional `seed`; a 400 "output has been flagged" (code 3030) raises `ContentFlagged`.
- `image/nvidia` — NVIDIA-hosted FLUX.1-schnell (`ai.api.nvidia.com/v1/genai`), Apache-2.0 weights; needs `NVIDIA_API_KEY`.
