from __future__ import annotations

from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ytgen.db.tables import QuotaBlock, as_utc


def block(s: Session, key: str, until: datetime) -> None:
    row = s.get(QuotaBlock, key)
    if row is None:
        s.add(QuotaBlock(key=key, until=until))
    else:
        row.until = max(as_utc(row.until), until)


def blocked_keys(s: Session, now: datetime) -> set[str]:
    return {k for k, until in s.execute(select(QuotaBlock.key, QuotaBlock.until)) if as_utc(until) > now}


def block_times(s: Session, keys: set[str]) -> list[datetime]:
    return [as_utc(t) for t in s.scalars(select(QuotaBlock.until).where(QuotaBlock.key.in_(keys)))]
