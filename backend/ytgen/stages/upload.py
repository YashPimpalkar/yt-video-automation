"""Where a finished video goes: YouTube (private for review, public for auto), Google Drive as fallback."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Literal


@dataclass(frozen=True)
class UploadPlan:
    youtube_privacy: Literal["private", "public", "unlisted"] | None
    drive_copy: bool


def plan_upload(youtube: bool, drive: bool, mode: str, drive_backup: str) -> UploadPlan:
    if not youtube:
        return UploadPlan(youtube_privacy=None, drive_copy=drive)
    privacy: Literal["private", "public"] = "public" if mode == "auto" else "private"
    return UploadPlan(youtube_privacy=privacy, drive_copy=drive and drive_backup == "always")
