"""Synchronous LLM use from the API (topic suggestions, script generation) with the same pinning rules."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from ytgen.core.config import Settings
from ytgen.core.errors import NoProviderAvailable, QuotaExhausted
from ytgen.core.models import Pin
from ytgen.db.repositories import quota as quota_repo
from ytgen.services.context import utcnow
from ytgen.services.pinning import first_success
from ytgen.services.quota import next_reset


def call_llm[T](
    s: Session, settings: Settings, pool: Any, pinned: dict[str, Any], fn: Callable[[Any], T]
) -> T:
    """Call the first LLM that works (falls back while nothing is pinned) and block models that ran out."""
    hits: list[tuple[str, QuotaExhausted]] = []

    def attempt(pin: Pin) -> T:
        return fn(pool[pin.provider])

    try:
        result, hits = first_success(
            "llm",
            settings.llm_refs,
            pinned,
            quota_repo.blocked_keys(s, utcnow()),
            lambda n: n in pool,
            attempt,
        )
    except NoProviderAvailable as e:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "no script model has quota right now") from e
    except QuotaExhausted as e:
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, f"{e.api} quota used up; try again later"
        ) from e
    finally:
        for key, err in hits:
            quota_repo.block(s, key, next_reset(err.api, utcnow(), err.retry_after))
        s.commit()
    return result
