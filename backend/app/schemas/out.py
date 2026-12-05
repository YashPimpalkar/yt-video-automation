"""API response models (the frontend's types are generated from these via OpenAPI)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field, computed_field


class Me(BaseModel):
    id: str
    email: str
    role: str
    permissions: list[str]
    all_permissions: list[str]


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    name: str
    role: str
    permissions: list[str]
    disabled: bool
    created_at: datetime


class TopicOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    title: str
    angle: str
    formats: list[str]
    score: int
    status: str
    source: str
    created_at: datetime


class JobOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    topic: str
    format: str
    status: str
    stage: str
    progress: int
    created_by: str | None
    pinned: dict[str, Any]
    script: dict[str, Any] | None
    resume_at: datetime | None
    waiting_api: str | None
    error: str | None
    youtube_id: str | None
    drive_url: str | None
    created_at: datetime
    updated_at: datetime
    artifacts: dict[str, Any] | None = Field(default=None, exclude=True)  # storage keys stay server-side

    @computed_field  # type: ignore[prop-decorator]
    @property
    def counts(self) -> dict[str, int]:
        """Per-step progress for the dashboard: scenes voiced/drawn, plus 1 per finished file."""
        arts = self.artifacts or {}
        # scene keys only: a story's voice also has "hook" (the trailer line)
        out = {
            k: sum(1 for i in arts.get(k) or {} if str(i).isdigit())
            for k in ("voice", "footage")
            if arts.get(k)
        }
        return out | {name: 1 for name in arts.get("files") or {}}


class Health(BaseModel):
    ok: bool
    checks: dict[str, Any] | None = None


class QuotaBlockOut(BaseModel):
    key: str
    until: datetime


class YouTubeQuota(BaseModel):
    uploads_today: int
    upload_limit: int
    resets_at: datetime


class StorageQuota(BaseModel):
    used_bytes: int | None
    limit_bytes: int | None


class Quotas(BaseModel):
    blocks: list[QuotaBlockOut]
    youtube: YouTubeQuota
    storage: StorageQuota
