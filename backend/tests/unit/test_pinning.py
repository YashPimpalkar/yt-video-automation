import pytest

from ytgen.core.config import parse_provider_list
from ytgen.core.errors import NoProviderAvailable
from ytgen.core.models import Pin
from ytgen.services.pinning import choose

REFS = parse_provider_list("gemini:gemini-3.8-flash-tts:Kore,groq:canopylabs/orpheus-v1-english:troy,piper")


def _all(_: str) -> bool:
    return True


def test_existing_pin_is_always_used_even_if_blocked() -> None:
    pinned = {"tts": {"provider": "gemini", "model": "gemini-3.8-flash-tts", "voice": "Kore"}}
    pin = choose("tts", REFS, pinned, blocked={"gemini:gemini-3.8-flash-tts"}, configured=_all)
    assert pin == Pin(provider="gemini", model="gemini-3.8-flash-tts", voice="Kore")


def test_first_available_provider_is_pinned() -> None:
    pinned: dict[str, dict[str, str | None]] = {}
    pin = choose("tts", REFS, pinned, blocked={"gemini:gemini-3.8-flash-tts"}, configured=_all)
    assert pin.provider == "groq"
    assert pinned["tts"]["provider"] == "groq"


def test_unconfigured_providers_are_skipped() -> None:
    pin = choose("tts", REFS, {}, blocked=set(), configured=lambda p: p == "piper")
    assert pin.provider == "piper"


def test_no_provider_available() -> None:
    with pytest.raises(NoProviderAvailable):
        choose(
            "tts",
            REFS,
            {},
            blocked={"gemini:gemini-3.8-flash-tts", "groq:canopylabs/orpheus-v1-english", "piper"},
            configured=_all,
        )


def test_quota_key() -> None:
    from ytgen.services.pinning import quota_key

    assert quota_key("gemini", "gemini-3.5-flash") == "gemini:gemini-3.5-flash"
    assert quota_key("piper", "") == "piper"


def test_first_success_falls_back_only_before_anything_was_produced() -> None:
    from ytgen.core.errors import ProviderError, QuotaExhausted
    from ytgen.services.pinning import first_success

    refs = parse_provider_list("gemini:gemini-3.5-flash,groq:openai/gpt-oss-120b")
    tried: list[str] = []

    def attempt(pin: Pin) -> str:
        tried.append(pin.provider)
        if pin.provider == "gemini":
            raise ProviderError("gemini", "503 high demand", retryable=True)
        return f"ok from {pin.provider}"

    pinned: dict[str, dict[str, str | None]] = {}
    result, quota_hits = first_success("llm", refs, pinned, set(), _all, attempt)
    assert result == "ok from groq" and tried == ["gemini", "groq"]
    assert pinned["llm"]["provider"] == "groq" and quota_hits == []

    # Already pinned: no fallback, the error propagates (the job waits for its own model).
    def always_fail(pin: Pin) -> str:
        raise QuotaExhausted(pin.provider)

    with pytest.raises(QuotaExhausted):
        first_success(
            "llm",
            refs,
            {"llm": {"provider": "gemini", "model": "gemini-3.5-flash", "voice": None}},
            set(),
            _all,
            always_fail,
        )


def test_first_success_reports_quota_hits_for_blocking() -> None:
    from ytgen.core.errors import QuotaExhausted
    from ytgen.services.pinning import first_success

    refs = parse_provider_list("gemini:gemini-3.5-flash,groq:openai/gpt-oss-120b")

    def attempt(pin: Pin) -> str:
        if pin.provider == "gemini":
            raise QuotaExhausted("gemini", retry_after=60)
        return "ok"

    _, quota_hits = first_success("llm", refs, {}, set(), _all, attempt)
    assert [(k, e.retry_after) for k, e in quota_hits] == [("gemini:gemini-3.5-flash", 60)]
