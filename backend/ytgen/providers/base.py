"""One Protocol per provider role. Stages depend on these, never on a concrete provider."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Protocol, TypeVar

from pydantic import BaseModel

from ytgen.core.models import ClipChoice, Script, UploadResult, Word

T = TypeVar("T", bound=BaseModel)


class LLM(Protocol):
    def generate_json(self, prompt: str, schema: type[T]) -> T: ...


class TTS(Protocol):
    def synthesize(self, text: str, out: Path) -> float:
        """Write speech to `out` (any audio format FFmpeg reads) and return its duration in seconds."""
        ...


class Footage(Protocol):
    def find_clip(
        self, query: str, orientation: str, min_seconds: float, exclude: set[str], topic: str = ""
    ) -> ClipChoice: ...

    def download(self, choice: ClipChoice, out: Path) -> None: ...


class Captions(Protocol):
    def transcribe(self, audio: Path) -> list[Word]: ...


class Uploader(Protocol):
    def upload(
        self, video: Path, thumbnail: Path | None, script: Script, privacy: str, publish_at: datetime | None
    ) -> UploadResult: ...
