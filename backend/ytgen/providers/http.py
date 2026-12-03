"""Shared HTTP behaviour: one client, error mapping (quota vs retryable vs fatal) and small retries."""

from __future__ import annotations

import time
from collections.abc import Callable
from typing import Any, NamedTuple

import httpx

from ytgen.core.errors import ProviderError, QuotaExhausted

_QUOTA_REASONS = {
    "quotaExceeded",
    "uploadLimitExceeded",
    "rateLimitExceeded",
    "userRateLimitExceeded",
    "dailyLimitExceeded",
}

# Per-minute limits are waited out in place (same model, same run); longer waits pause the job (quota_blocks).
SHORT_QUOTA_WAIT = 90.0

_client: httpx.Client | None = None


def client() -> httpx.Client:
    global _client
    if _client is None:
        _client = httpx.Client(timeout=httpx.Timeout(120, connect=15), follow_redirects=True)
    return _client


class _ErrorInfo(NamedTuple):
    message: str
    reasons: set[str]
    status: str
    retry_delay: float | None  # Google APIs: google.rpc.RetryInfo.retryDelay ("37s")


def _retry_delay(err: dict[str, Any]) -> float | None:
    for d in err.get("details", []):
        if isinstance(d, dict) and str(d.get("@type", "")).endswith("google.rpc.RetryInfo"):
            try:
                return float(str(d.get("retryDelay", "")).rstrip("s"))
            except ValueError:
                return None
    return None


def _error_info(resp: httpx.Response) -> _ErrorInfo:
    try:
        body: Any = resp.json()
    except ValueError:
        return _ErrorInfo(resp.text[:300], set(), "", None)
    err = body.get("error", body) if isinstance(body, dict) else {}
    if not isinstance(err, dict):
        return _ErrorInfo(str(err)[:300], set(), "", None)
    reasons = {str(e.get("reason")) for e in err.get("errors", []) if isinstance(e, dict)}
    return _ErrorInfo(
        str(err.get("message", ""))[:300], reasons, str(err.get("status", "")), _retry_delay(err)
    )


def _header_delay(resp: httpx.Response) -> float | None:
    value = resp.headers.get("retry-after")
    return float(value) if value and value.replace(".", "", 1).isdigit() else None


def raise_for_api(api: str, resp: httpx.Response) -> None:
    if resp.is_success:
        return
    info = _error_info(resp)
    if resp.status_code == 429 or info.status == "RESOURCE_EXHAUSTED" or info.reasons & _QUOTA_REASONS:
        delay = _header_delay(resp)
        raise QuotaExhausted(
            api, retry_after=delay if delay is not None else info.retry_delay, message=info.message
        )
    retryable = resp.status_code >= 500 or resp.status_code == 408
    raise ProviderError(api, f"HTTP {resp.status_code}: {info.message}", retryable=retryable)


def with_retries[T](fn: Callable[[], T], attempts: int = 4, base_delay: float = 2.0) -> T:
    for attempt in range(1, attempts + 1):
        try:
            return fn()
        except QuotaExhausted as e:
            short = e.retry_after is not None and e.retry_after <= SHORT_QUOTA_WAIT
            if not short or attempt == attempts:
                raise
            time.sleep((e.retry_after or 0) + 1)
            continue
        except ProviderError as e:
            if not e.retryable or attempt == attempts:
                raise
        except httpx.TransportError as e:
            if attempt == attempts:
                raise ProviderError("network", str(e), retryable=True) from e
        time.sleep(base_delay * 2 ** (attempt - 1))
    raise AssertionError("unreachable")
