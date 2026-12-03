"""Local Piper TTS (free, offline, CPU). Install with `pip install ytgen[piper]` and download a voice."""

from __future__ import annotations

import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

from ytgen.core.config import Settings
from ytgen.core.errors import ProviderError
from ytgen.core.models import Pin
from ytgen.media.audio import wav_duration
from ytgen.providers.registry import register


@dataclass
class PiperTTS:
    voice: str

    def synthesize(self, text: str, out: Path) -> float:
        proc = subprocess.run(
            ["piper", "--model", self.voice, "--output_file", str(out)],
            input=text,
            capture_output=True,
            text=True,
            check=False,
            timeout=600,
        )
        if proc.returncode != 0:
            raise ProviderError("piper", proc.stderr.strip()[-300:])
        return wav_duration(out)


@register("tts", "piper", configured=lambda s: shutil.which("piper") is not None)
def _factory(settings: Settings, pin: Pin) -> PiperTTS:
    return PiperTTS(pin.voice or pin.model or "en_US-lessac-medium")
