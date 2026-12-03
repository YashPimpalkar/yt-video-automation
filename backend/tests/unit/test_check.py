from ytgen.core.config import Settings
from ytgen.services.check import configured_summary


def test_configured_summary_lists_missing_keys() -> None:
    s = Settings(database_url="sqlite://", gemini_api_key="x")
    summary = configured_summary(s)
    assert summary["gemini"] is True
    assert summary["groq"] is False
    assert summary["pexels"] is False
    assert summary["youtube"] is False
