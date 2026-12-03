import httpx
import pytest

from ytgen.core.errors import ProviderError, QuotaExhausted
from ytgen.providers.http import raise_for_api, with_retries


def _resp(status: int, json: object | None = None, headers: dict[str, str] | None = None) -> httpx.Response:
    return httpx.Response(status, json=json, headers=headers, request=httpx.Request("GET", "https://x"))


def test_429_is_quota_with_retry_after() -> None:
    with pytest.raises(QuotaExhausted) as e:
        raise_for_api("groq", _resp(429, {"error": {"message": "rate"}}, {"retry-after": "30"}))
    assert e.value.api == "groq" and e.value.retry_after == 30


def test_youtube_quota_exceeded_403() -> None:
    body = {"error": {"code": 403, "errors": [{"reason": "quotaExceeded"}], "message": "quota"}}
    with pytest.raises(QuotaExhausted):
        raise_for_api("youtube", _resp(403, body))


def test_5xx_is_retryable_provider_error() -> None:
    with pytest.raises(ProviderError) as e:
        raise_for_api("gemini", _resp(503, {"error": {"message": "busy"}}))
    assert e.value.retryable


def test_ok_passes() -> None:
    raise_for_api("gemini", _resp(200, {}))


def test_with_retries_retries_only_retryable() -> None:
    calls = {"n": 0}

    def flaky() -> str:
        calls["n"] += 1
        if calls["n"] < 3:
            raise ProviderError("gemini", "busy", retryable=True)
        return "ok"

    assert with_retries(flaky, attempts=3, base_delay=0) == "ok"
    assert calls["n"] == 3

    def fatal() -> str:
        raise ProviderError("gemini", "bad request", retryable=False)

    with pytest.raises(ProviderError):
        with_retries(fatal, attempts=3, base_delay=0)


def _gemini_429(delay: str, quota_id: str) -> dict[str, object]:
    return {
        "error": {
            "code": 429,
            "status": "RESOURCE_EXHAUSTED",
            "message": "You exceeded your current quota",
            "details": [
                {
                    "@type": "type.googleapis.com/google.rpc.QuotaFailure",
                    "violations": [{"quotaId": quota_id}],
                },
                {"@type": "type.googleapis.com/google.rpc.RetryInfo", "retryDelay": delay},
            ],
        }
    }


def test_gemini_retry_info_in_body_gives_retry_after() -> None:
    with pytest.raises(QuotaExhausted) as e:
        raise_for_api(
            "gemini", _resp(429, _gemini_429("37s", "GenerateRequestsPerMinutePerProjectPerModel-FreeTier"))
        )
    assert e.value.retry_after == 37
    with pytest.raises(QuotaExhausted) as e:
        raise_for_api(
            "gemini", _resp(429, _gemini_429("58346.5s", "GenerateRequestsPerDayPerProjectPerModel-FreeTier"))
        )
    assert e.value.retry_after == 58346.5


def test_retry_after_header_wins_over_body() -> None:
    with pytest.raises(QuotaExhausted) as e:
        raise_for_api("gemini", _resp(429, _gemini_429("37s", "x"), {"retry-after": "5"}))
    assert e.value.retry_after == 5


def test_with_retries_waits_out_short_rate_limits_on_the_same_model(monkeypatch: pytest.MonkeyPatch) -> None:
    slept: list[float] = []
    monkeypatch.setattr("ytgen.providers.http.time.sleep", slept.append)
    calls = {"n": 0}

    def limited() -> str:
        calls["n"] += 1
        if calls["n"] < 3:
            raise QuotaExhausted("gemini", retry_after=20)
        return "ok"

    assert with_retries(limited, attempts=4, base_delay=0) == "ok"
    assert slept == [21, 21]  # retry_after + 1 s margin


def test_with_retries_raises_long_or_unknown_quota_waits_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ytgen.providers.http.time.sleep", lambda _s: None)
    for retry_after in (58346.0, None):
        calls: list[float | None] = []

        def daily(ra: float | None = retry_after, seen: list[float | None] = calls) -> str:
            seen.append(ra)
            raise QuotaExhausted("gemini", retry_after=ra)

        with pytest.raises(QuotaExhausted):
            with_retries(daily, attempts=4, base_delay=0)
        assert len(calls) == 1


def test_with_retries_gives_up_after_attempts_on_short_limits(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("ytgen.providers.http.time.sleep", lambda _s: None)

    def always() -> str:
        raise QuotaExhausted("gemini", retry_after=10)

    with pytest.raises(QuotaExhausted):
        with_retries(always, attempts=3, base_delay=0)
