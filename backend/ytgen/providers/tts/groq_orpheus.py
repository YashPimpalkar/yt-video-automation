"""Groq Orpheus TTS (English). The Groq org admin must accept the model's terms once in the Groq console."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from ytgen.core.config import Settings
from ytgen.core.models import Pin
from ytgen.media.runner import probe_duration
from ytgen.providers.http import client, raise_for_api, with_retries
from ytgen.providers.llm.openai_compat import GROQ_BASE
from ytgen.providers.registry import register


@dataclass
class GroqTTS:
    api_key: str
    model: str
    voice: str

    def synthesize(self, text: str, out: Path) -> float:
        def call() -> float:
            resp = client().post(
                f"{GROQ_BASE}/audio/speech",
                json={"model": self.model, "voice": self.voice, "input": text, "response_format": "wav"},
                headers={"Authorization": f"Bearer {self.api_key}"},
            )
            raise_for_api("groq", resp)
            out.write_bytes(resp.content)
            return probe_duration(out)  # streamed WAV headers may carry no length

        return with_retries(call)


@register("tts", "groq", configured=lambda s: bool(s.groq_api_key))
def _factory(settings: Settings, pin: Pin) -> GroqTTS:
    assert settings.groq_api_key
    return GroqTTS(settings.groq_api_key, pin.model or "canopylabs/orpheus-v1-english", pin.voice or "troy")
