"""Quota overview for the dashboard: what is blocked now, today's YouTube uploads, storage used.

Free APIs don't say how much is left, so this shows what the app knows: active quota blocks (set when a
provider answers "quota exhausted"), uploads since YouTube's daily reset, and bytes in object storage.
"""

from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.orm import Session

from ytgen.db.tables import Job, QuotaBlock, as_utc
from ytgen.services.storage import Storage

YOUTUBE_DAILY_UNITS = 10_000
YOUTUBE_UPLOAD_UNITS = 1_600  # cost of one videos.insert
_PACIFIC = ZoneInfo("America/Los_Angeles")  # YouTube's daily quota resets at midnight Pacific


def pacific_day(now: datetime) -> tuple[datetime, datetime]:
    """Start of the current YouTube quota day and the next reset, both in UTC."""
    start = now.astimezone(_PACIFIC).replace(hour=0, minute=0, second=0, microsecond=0)
    return start.astimezone(UTC), (start + timedelta(days=1)).astimezone(UTC)


def _safe(read: Callable[[], int | None]) -> int | None:
    try:
        return read()
    except Exception:  # the panel shows "unknown" instead of failing
        return None


def summary(s: Session, storage: Storage, now: datetime, limit_bytes: int | None) -> dict[str, Any]:
    start, reset = pacific_day(now)
    rows = s.execute(select(QuotaBlock.key, QuotaBlock.until)).all()
    active = sorted((as_utc(u), k) for k, u in rows if as_utc(u) > now)
    uploaded = s.scalars(select(Job.updated_at).where(Job.youtube_id.is_not(None)))
    return {
        "blocks": [{"key": k, "until": u} for u, k in active],
        "youtube": {
            "uploads_today": sum(1 for t in uploaded if as_utc(t) >= start),
            "upload_limit": YOUTUBE_DAILY_UNITS // YOUTUBE_UPLOAD_UNITS,
            "resets_at": reset,
        },
        "storage": {
            "used_bytes": _safe(storage.usage_bytes),
            "limit_bytes": limit_bytes or _safe(storage.limit_bytes),
        },
    }
