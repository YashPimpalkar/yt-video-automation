"""Pydantic models shared by the pipeline, the DB layer and the API."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import Literal

from pydantic import BaseModel, Field, field_validator

Format = Literal["short", "long", "story"]
Orientation = Literal["portrait", "landscape"]


class JobStatus(StrEnum):
    SCRIPTED = "scripted"  # script ready, waiting for a render request (review flow)
    QUEUED = "queued"  # pipeline will run it on the next tick
    RUNNING = "running"
    WAITING_QUOTA = "waiting_quota"
    RENDERED = "rendered"  # video ready, waiting for an upload request
    UPLOAD_QUEUED = "upload_queued"
    AWAITING_APPROVAL = "awaiting_approval"  # on YouTube as private
    PUBLISHED = "published"
    IN_DRIVE = "in_drive"  # no YouTube configured; files are in Drive
    UPLOAD_FAILED = "upload_failed"
    FAILED = "failed"
    REJECTED = "rejected"  # reviewer said no; a private YouTube upload is deleted


RUNNABLE = {JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.UPLOAD_QUEUED}


class Stage(StrEnum):
    SCRIPT = "script"
    VOICE = "voice"
    FOOTAGE = "footage"
    CAPTIONS = "captions"
    RENDER = "render"
    THUMBNAIL = "thumbnail"
    UPLOAD = "upload"
    DONE = "done"


_ORDER = list(Stage)


def next_stage(stage: Stage) -> Stage:
    i = _ORDER.index(stage)
    return _ORDER[min(i + 1, len(_ORDER) - 1)]


@dataclass(frozen=True)
class FormatSpec:
    width: int
    height: int
    target_seconds: int
    min_scenes: int
    max_scenes: int
    caption_words: int

    @property
    def orientation(self) -> Orientation:
        return "portrait" if self.height > self.width else "landscape"


FORMAT_SPECS: dict[str, FormatSpec] = {
    "short": FormatSpec(1080, 1920, 45, 6, 8, 3),
    "long": FormatSpec(1920, 1080, 420, 30, 50, 6),
    "story": FormatSpec(1920, 1080, 450, 40, 70, 6),  # 5-10 min story, every scene an AI image
}


class Scene(BaseModel):
    narration: str
    search_query: str
    on_screen_text: str = ""

    @field_validator("narration", "search_query")
    @classmethod
    def _not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("must not be blank")
        return v


class Script(BaseModel):
    title: str
    description: str
    tags: list[str] = Field(default_factory=list)
    hook: str
    scenes: list[Scene] = Field(min_length=3)
    # Story mode: what the characters and the world look like, repeated in every image prompt so they match.
    characters: str = ""

    @field_validator("title")
    @classmethod
    def _title(cls, v: str) -> str:
        return v.strip()[:100]  # YouTube title limit

    @field_validator("tags")
    @classmethod
    def _tags(cls, v: list[str]) -> list[str]:
        return [t.strip() for t in v if t.strip()][:15]


class TopicIdea(BaseModel):
    title: str
    angle: str = ""
    formats: list[Format] = Field(default_factory=lambda: ["short"])  # type: ignore[arg-type]
    score: int = Field(default=5, ge=1, le=10)
    reason: str = ""


class TopicIdeas(BaseModel):
    ideas: list[TopicIdea]


class Pin(BaseModel):
    provider: str
    model: str = ""
    voice: str | None = None


class Word(BaseModel):
    text: str
    start: float
    end: float


class ClipChoice(BaseModel):
    id: str
    url: str
    width: int
    height: int
    duration: float
    generic: bool = False  # came from the last-resort "abstract background" search (off topic)


class UploadResult(BaseModel):
    target: str
    ref: str
    url: str
