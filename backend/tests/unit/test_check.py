from ytgen.core.config import Settings
from ytgen.services.check import configured_summary


def test_configured_summary_lists_missing_keys() -> None:
    s = Settings(database_url="sqlite://", gemini_api_key="x")
    summary = configured_summary(s)
    assert summary["gemini"] is True
    assert summary["groq"] is False
    assert summary["nvidia"] is False
    assert summary["footage"] is False  # default provider pixabay, no key
    assert summary["youtube"] is False


def test_footage_is_configured_for_the_selected_provider_only() -> None:
    assert configured_summary(Settings(database_url="sqlite://", pixabay_api_key="k"))["footage"] is True
    pexels = Settings(database_url="sqlite://", footage_provider="pexels", pixabay_api_key="k")
    assert configured_summary(pexels)["footage"] is False
    pexels_key = Settings(database_url="sqlite://", footage_provider="pexels", pexels_api_key="k")
    assert configured_summary(pexels_key)["footage"] is True
