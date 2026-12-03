"""Admin-editable overrides applied on top of env Settings."""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from ytgen.core.config import Settings
from ytgen.db.tables import SettingRow

KEY = "overrides"
EDITABLE = {
    "llm_providers",
    "tts_providers",
    "captions_providers",
    "footage_provider",
    "upload_targets",
    "formats",
    "publish_mode",
    "require_upload_request",
    "drive_backup",
    "videos_per_day",
    "niche",
    "language",
    "synthetic_media",
    "music_volume",
}


def load(s: Session) -> dict[str, Any]:
    row = s.get(SettingRow, KEY)
    return dict(row.value) if row else {}


def save(s: Session, changes: dict[str, Any]) -> dict[str, Any]:
    current = load(s) | {k: v for k, v in changes.items() if k in EDITABLE}
    row = s.get(SettingRow, KEY)
    if row is None:
        s.add(SettingRow(key=KEY, value=current))
    else:
        row.value = current
    s.flush()
    return current


def effective(base: Settings, s: Session) -> Settings:
    return base.model_validate(base.model_dump() | load(s))


def put_value(s: Session, key: str, value: dict[str, Any]) -> None:
    row = s.get(SettingRow, key)
    if row is None:
        s.add(SettingRow(key=key, value=value))
    else:
        row.value = value


def get_value(s: Session, key: str) -> dict[str, Any] | None:
    row = s.get(SettingRow, key)
    return dict(row.value) if row else None
