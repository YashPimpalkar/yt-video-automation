from __future__ import annotations

import base64
import re
from dataclasses import dataclass
from pathlib import Path

from ytgen.core.config import Settings
from ytgen.core.errors import ProviderError
from ytgen.core.models import Pin
from ytgen.media.audio import pcm_to_wav, wav_duration
from ytgen.providers.http import client, raise_for_api, with_retries
from ytgen.providers.llm.gemini import BASE
from ytgen.providers.registry import register


@dataclass
class GeminiTTS:
    api_key: str
    model: str
    voice: str

    def synthesize(self, text: str, out: Path) -> float:
        payload = {
            "contents": [{"parts": [{"text": text}]}],
            "generationConfig": {
                "responseModalities": ["AUDIO"],
                "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": self.voice}}},
            },
        }

        def call() -> float:
            resp = client().post(
                f"{BASE}/models/{self.model}:generateContent",
                json=payload,
                headers={"x-goog-api-key": self.api_key},
            )
            raise_for_api("gemini", resp)
            try:
                part = resp.json()["candidates"][0]["content"]["parts"][0]["inlineData"]
            except (KeyError, IndexError) as e:
                raise ProviderError("gemini", "no audio in response", retryable=True) from e
            data = base64.b64decode(part["data"])
            mime = str(part.get("mimeType", ""))
            if "wav" in mime:
                out.write_bytes(data)
                return wav_duration(out)
            found = re.search(r"rate=(\d+)", mime)  # e.g. "audio/L16;codec=pcm;rate=24000; channels=1"
            rate = int(found.group(1)) if found else 24000
            return pcm_to_wav(data, out, rate)

        return with_retries(call)


@register("tts", "gemini", configured=lambda s: bool(s.gemini_api_key))
def _factory(settings: Settings, pin: Pin) -> GeminiTTS:
    assert settings.gemini_api_key
    return GeminiTTS(settings.gemini_api_key, pin.model or "gemini-3.8-flash-tts", pin.voice or "Kore")
