"""Local Kokoro-82M voice (Apache-2.0 weights, via `kokoro-onnx`): no API, no quota, CPU only.

The Docker image ships the int8 model and voices in /opt/kokoro (KOKORO_DIR). It is the unlimited backup voice
after the Gemini TTS models (each of which has a daily free quota)."""

from __future__ import annotations

import wave
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
from typing import Any

from ytgen.core.config import Settings
from ytgen.core.errors import ProviderError
from ytgen.core.models import Pin
from ytgen.providers.registry import register

MODEL_FILE = "kokoro-v1.0.int8.onnx"
VOICES_FILE = "voices-v1.0.bin"
DEFAULT_VOICE = "af_heart"


@lru_cache(maxsize=2)
def _engine(model: str, voices: str) -> Any:
    from kokoro_onnx import Kokoro  # type: ignore[import-not-found]  # heavy: only when used

    return Kokoro(model, voices)


@dataclass
class KokoroTTS:
    model_dir: Path
    voice: str

    def synthesize(self, text: str, out: Path) -> float:
        engine = _engine(str(self.model_dir / MODEL_FILE), str(self.model_dir / VOICES_FILE))
        try:
            samples, rate = engine.create(text, voice=self.voice, speed=1.0, lang="en-us")
        except Exception as e:  # bad voice name, phonemizer failure, ...
            raise ProviderError("kokoro", str(e)[:300]) from e
        pcm = b"".join(
            int(max(-1.0, min(1.0, float(x))) * 32767).to_bytes(2, "little", signed=True) for x in samples
        )
        with wave.open(str(out), "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(int(rate))
            w.writeframes(pcm)
        return len(pcm) / 2 / int(rate)


def _configured(s: Settings) -> bool:
    return (s.kokoro_dir / MODEL_FILE).exists() and (s.kokoro_dir / VOICES_FILE).exists()


@register("tts", "kokoro", configured=_configured)
def _factory(settings: Settings, pin: Pin) -> KokoroTTS:
    return KokoroTTS(settings.kokoro_dir, pin.voice or DEFAULT_VOICE)
