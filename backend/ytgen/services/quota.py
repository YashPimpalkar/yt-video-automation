"""When a used-up free quota comes back."""

from __future__ import annotations

from datetime import datetime, time, timedelta
from zoneinfo import ZoneInfo

PACIFIC = ZoneInfo("America/Los_Angeles")
# Google's daily quotas (Gemini free tier, YouTube Data API, Drive) reset at midnight Pacific time.
DAILY_PACIFIC = {"gemini", "youtube", "drive"}


def next_reset(api: str, now: datetime, retry_after: float | None = None) -> datetime:
    if retry_after is not None:
        return now + timedelta(seconds=retry_after)
    if api in DAILY_PACIFIC:
        local = now.astimezone(PACIFIC)
        midnight = datetime.combine(local.date() + timedelta(days=1), time(0), tzinfo=PACIFIC)
        return midnight.astimezone(now.tzinfo)
    return now + timedelta(hours=1)
