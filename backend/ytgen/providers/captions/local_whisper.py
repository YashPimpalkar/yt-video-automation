"""Local faster-whisper on CPU (optional extra `local-whisper`)."""

from __future__ import annotations

import importlib.util
from dataclasses import dataclass
from pathlib import Path

from ytgen.core.config import Settings
from ytgen.core.models import Pin, Word
from ytgen.providers.registry import register


@dataclass
class LocalWhisper:
    model: str

    def transcribe(self, audio: Path) -> list[Word]:
        from faster_whisper import WhisperModel

        segments, _ = WhisperModel(self.model, device="cpu", compute_type="int8").transcribe(
            str(audio), word_timestamps=True
        )
        return [
            Word(text=w.word.strip(), start=w.start, end=w.end)
            for seg in segments
            for w in (seg.words or [])
            if w.word.strip()
        ]


@register("captions", "local", configured=lambda s: importlib.util.find_spec("faster_whisper") is not None)
def _factory(settings: Settings, pin: Pin) -> LocalWhisper:
    return LocalWhisper(pin.model or "base")
