from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, EmailStr, Field


class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    name: str = Field(default="", max_length=200)
    role: Literal["admin", "user"] = "user"
    permissions: list[str] = Field(default_factory=list)


class UserPatch(BaseModel):
    role: Literal["admin", "user"] | None = None
    permissions: list[str] | None = None
    disabled: bool | None = None


class TopicCreate(BaseModel):
    title: str = Field(min_length=3, max_length=300)
    angle: str = ""
    formats: list[Literal["short", "long", "story"]] = Field(default_factory=lambda: ["short"])  # type: ignore[arg-type]


class SuggestRequest(BaseModel):
    niche: str = Field(default="", max_length=200)
    count: int = Field(default=10, ge=1, le=30)


class ScriptRequest(BaseModel):
    topic: str | None = Field(default=None, max_length=300)
    topic_id: str | None = None
    format: Literal["short", "long", "story"] = "short"


class SettingsPatch(BaseModel):
    llm_providers: str | None = None
    tts_providers: str | None = None
    captions_providers: str | None = None
    footage_provider: str | None = None
    upload_targets: str | None = None
    formats: str | None = None
    publish_mode: Literal["review", "auto"] | None = None
    require_upload_request: bool | None = None
    drive_backup: Literal["fallback", "always"] | None = None
    videos_per_day: int | None = Field(default=None, ge=0, le=20)
    niche: str | None = None
    language: str | None = None
    synthetic_media: bool | None = None
    music_volume: float | None = Field(default=None, ge=0, le=1)
