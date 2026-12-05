"""In-memory providers and storage used by integration tests (no network, no FFmpeg)."""

from __future__ import annotations

import shutil
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, TypeVar

from pydantic import BaseModel

from ytgen.core.errors import ProviderError, QuotaExhausted, UploadFailed
from ytgen.core.models import ClipChoice, Script, UploadResult, Word

T = TypeVar("T", bound=BaseModel)

SCRIPT = {
    "title": "Three facts about the Moon",
    "description": "Short facts.",
    "tags": ["moon", "space"],
    "hook": "The Moon is leaving us.",
    "scenes": [
        {"narration": "The Moon drifts away every year.", "search_query": "moon night", "on_screen_text": ""},
        {"narration": "It has moonquakes.", "search_query": "moon surface", "on_screen_text": ""},
        {"narration": "Its far side is not dark.", "search_query": "moon orbit", "on_screen_text": ""},
    ],
}


@dataclass
class Calls:
    log: list[tuple[str, str]] = field(default_factory=list)  # (role, provider)


@dataclass
class FakeLLM:
    name: str
    calls: Calls
    payload: dict[str, Any] = field(default_factory=lambda: SCRIPT)

    def generate_json(self, prompt: str, schema: type[T]) -> T:
        self.calls.log.append(("llm", self.name))
        return schema.model_validate(self.payload)


@dataclass
class FakeTTS:
    name: str
    calls: Calls
    fail_on_call: int | None = None  # 1-based call index that raises QuotaExhausted once
    retry_after: float | None = None  # seconds the quota error says to wait (None = daily reset)
    _n: int = 0

    def synthesize(self, text: str, out: Path) -> float:
        self._n += 1
        if self.fail_on_call is not None and self._n == self.fail_on_call:
            self.fail_on_call = None
            raise QuotaExhausted(self.name, retry_after=self.retry_after)
        self.calls.log.append(("tts", self.name))
        out.write_bytes(b"wav:" + text.encode())
        return 1.5


@dataclass
class FakeFootage:
    calls: Calls
    generic_for: set[str] = field(default_factory=set)  # queries that only find "abstract background"
    missing_for: set[str] = field(default_factory=set)  # queries that find nothing at all

    def find_clip(
        self, query: str, orientation: str, min_seconds: float, exclude: set[str], topic: str = ""
    ) -> ClipChoice:
        self.calls.log.append(("footage", "fake"))
        if query in self.missing_for:
            raise ProviderError("fake", f"no clip for '{query}'")
        cid = f"{query}-{len(exclude)}"
        return ClipChoice(
            id=cid,
            url=f"https://v/{cid}.mp4",
            width=1080,
            height=1920,
            duration=10,
            generic=query in self.generic_for,
        )

    def download(self, choice: ClipChoice, out: Path) -> None:
        out.write_bytes(b"clip")


@dataclass
class FakeCaptions:
    calls: Calls

    def transcribe(self, audio: Path) -> list[Word]:
        self.calls.log.append(("captions", "fake"))
        return [Word(text="hi", start=0, end=0.5)]


@dataclass
class FakeUploader:
    target: str
    calls: Calls
    error: Exception | None = None

    def upload(
        self, video: Path, thumbnail: Path | None, script: Script, privacy: str, publish_at: datetime | None
    ) -> UploadResult:
        if self.error is not None:
            raise self.error
        self.calls.log.append(("upload", f"{self.target}:{privacy}"))
        return UploadResult(target=self.target, ref=f"{self.target}-id", url=f"https://{self.target}/x")


@dataclass
class FakeImage:
    calls: Calls

    def generate(self, prompt: str, orientation: str, out: Path) -> None:
        self.calls.log.append(("image", prompt))
        out.write_bytes(b"jpg")


class FakeMedia:
    """Stands in for FFmpeg/Pillow: writes placeholder files."""

    def concat_audio(self, parts: list[Path], out: Path) -> float:
        out.write_bytes(b"".join(p.read_bytes() for p in parts))
        return 1.5 * len(parts)

    def render(self, **kwargs: Any) -> None:
        Path(kwargs["out"]).write_bytes(b"mp4")

    def image_clip(
        self, image: Path, out: Path, seconds: float, width: int, height: int, *, crop: bool = False
    ) -> None:
        out.write_bytes(b"clip-from-" + image.read_bytes())

    def thumbnail(self, video: Path, title: str, out: Path) -> None:
        out.write_bytes(b"jpg")


class MemoryStorage:
    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir(parents=True, exist_ok=True)

    def put(self, key: str, path: Path) -> None:
        dst = self.root / key
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(path, dst)

    def get(self, key: str, path: Path) -> bool:
        src = self.root / key
        if not src.exists():
            return False
        path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, path)
        return True

    def exists(self, key: str) -> bool:
        return (self.root / key).exists()

    def presign(self, key: str, seconds: int = 3600) -> str:
        return f"memory://{key}"


__all__ = [
    "Calls",
    "FakeCaptions",
    "FakeFootage",
    "FakeLLM",
    "FakeMedia",
    "FakeTTS",
    "FakeUploader",
    "MemoryStorage",
    "UploadFailed",
]
