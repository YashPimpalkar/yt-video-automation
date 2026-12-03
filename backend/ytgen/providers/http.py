"""Shared HTTP behaviour: one client, error mapping (quota vs retryable vs fatal) and small retries."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any

import httpx

from ytgen.core.errors import ProviderError, QuotaExhausted

_QUOTA_REASONS = {
    "quotaExceeded",
    "uploadLimitExceeded",
    "rateLimitExceeded",
    "userRateLimitExceeded",
    "dailyLimitExceeded",
}

_client: httpx.Client | None = None


def client() -> httpx.Client:
    global _client
    if _client is None:
        _client = httpx.Client(timeout=httpx.Timeout(120, connect=15), follow_redirects=True)
    return _client


def _error_info(resp: httpx.Response) -> tuple[str, set[str], str]:
    try:
        body: Any = resp.json()
    except ValueError:
        return resp.text[:300], set(), ""
    err = body.get("error", body) if isinstance(body, dict) else {}
    if not isinstance(err, dict):
        return str(err)[:300], set(), ""
    reasons = {str(e.get("reason")) for e in err.get("errors", []) if isinstance(e, dict)}
    return str(err.get("message", ""))[:300], reasons, str(err.get("status", ""))


def raise_for_api(api: str, resp: httpx.Response) -> None:
    if resp.is_success:
        return
    message, reasons, status = _error_info(resp)
    retry_after = resp.headers.get("retry-after")
    if resp.status_code == 429 or status == "RESOURCE_EXHAUSTED" or reasons & _QUOTA_REASONS:
        delay = float(retry_after) if retry_after and retry_after.replace(".", "", 1).isdigit() else None
        raise QuotaExhausted(api, retry_after=delay, message=message)
    retryable = resp.status_code >= 500 or resp.status_code == 408
    raise ProviderError(api, f"HTTP {resp.status_code}: {message}", retryable=retryable)


def with_retries[T](fn: Callable[[], T], attempts: int = 4, base_delay: float = 2.0) -> T:
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except ProviderError as e:
            if not e.retryable or attempt == attempts:
                raise
        except httpx.TransportError as e:
            if attempt == attempts:
                raise ProviderError("network", str(e), retryable=True) from e
        time.sleep(base_delay * 2 ** (attempt - 1))
    raise AssertionError("unreachable")
