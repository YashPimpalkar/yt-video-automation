from __future__ import annotations

import tempfile
from dataclasses import dataclass
from pathlib import Path

from ytgen.core.config import Settings
from ytgen.core.models import Pin, Word
from ytgen.media.runner import run
from ytgen.providers.http import client, raise_for_api, with_retries
from ytgen.providers.llm.openai_compat import GROQ_BASE
from ytgen.providers.registry import register


@dataclass
class GroqWhisper:
    api_key: str
    model: str

    def transcribe(self, audio: Path) -> list[Word]:
        with tempfile.TemporaryDirectory() as tmp:
            small = Path(tmp) / "voice.mp3"  # keeps long narrations under the free-tier upload limit
            run(
                [
                    "ffmpeg",
                    "-y",
                    "-loglevel",
                    "error",
                    "-i",
                    str(audio),
                    "-ac",
                    "1",
                    "-ar",
                    "16000",
                    "-b:a",
                    "48k",
                    str(small),
                ]
            )
            data = small.read_bytes()

        def call() -> list[Word]:
            resp = client().post(
                f"{GROQ_BASE}/audio/transcriptions",
                headers={"Authorization": f"Bearer {self.api_key}"},
                data={
                    "model": self.model,
                    "response_format": "verbose_json",
                    "timestamp_granularities[]": "word",
                },
                files={"file": ("voice.mp3", data, "audio/mpeg")},
            )
            raise_for_api("groq", resp)
            return [
                Word(text=w["word"].strip(), start=w["start"], end=w["end"])
                for w in resp.json().get("words", [])
                if w.get("word", "").strip()
            ]

        return with_retries(call)


@register("captions", "groq", configured=lambda s: bool(s.groq_api_key))
def _factory(settings: Settings, pin: Pin) -> GroqWhisper:
    assert settings.groq_api_key
    return GroqWhisper(settings.groq_api_key, pin.model or "whisper-large-v3-turbo")
