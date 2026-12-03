"""One model per video: the first available provider is pinned on the job and never switched."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from ytgen.core.config import ProviderRef
from ytgen.core.errors import NoProviderAvailable, ProviderError, QuotaExhausted
from ytgen.core.models import Pin


def quota_key(provider: str, model: str) -> str:
    return f"{provider}:{model}" if model else provider


def choose(
    role: str,
    refs: list[ProviderRef],
    pinned: dict[str, Any],
    blocked: set[str],
    configured: Callable[[str], bool],
) -> Pin:
    """Return the job's pin for `role`, pinning the first usable provider if there is none yet.

    An existing pin is returned even when its quota is blocked: the caller then waits for that same model.
    """
    if role in pinned:
        return Pin.model_validate(pinned[role])
    for ref in refs:
        if configured(ref.provider) and quota_key(ref.provider, ref.model) not in blocked:
            pin = Pin(provider=ref.provider, model=ref.model, voice=ref.voice)
            pinned[role] = pin.model_dump()
            return pin
    raise NoProviderAvailable(role)


def first_success[T](
    role: str,
    refs: list[ProviderRef],
    pinned: dict[str, Any],
    blocked: set[str],
    configured: Callable[[str], bool],
    attempt: Callable[[Pin], T],
) -> tuple[T, list[tuple[str, QuotaExhausted]]]:
    """Run `attempt` with the job's model for `role`.

    If the role was not pinned yet and a model fails before producing anything (down after retries, or out of
    quota), try the next one; nothing was made with the failed model, so one-model-per-video still holds.
    Once pinned, errors propagate and the job waits for its own model. Returns the result and the quota hits
    (quota key, error) so the caller can block those models.
    """
    was_pinned = role in pinned
    skip = set(blocked)
    hits: list[tuple[str, QuotaExhausted]] = []
    while True:
        pin = choose(role, refs, pinned, skip, configured)
        try:
            return attempt(pin), hits
        except (QuotaExhausted, ProviderError) as e:
            if was_pinned or (isinstance(e, ProviderError) and not e.retryable):
                raise
            key = quota_key(pin.provider, pin.model)
            if isinstance(e, QuotaExhausted):
                hits.append((key, e))
            skip.add(key)
            del pinned[role]
            if not any(configured(r.provider) and quota_key(r.provider, r.model) not in skip for r in refs):
                raise
