from datetime import UTC, datetime, timedelta

from ytgen.services.quota import next_reset

NOW = datetime(2026, 12, 3, 12, 0, tzinfo=UTC)  # 04:00 in Los Angeles (PST, UTC-8)


def test_retry_after_wins() -> None:
    assert next_reset("gemini", NOW, retry_after=90) == NOW + timedelta(seconds=90)


def test_google_apis_reset_at_pacific_midnight() -> None:
    expected = datetime(2026, 12, 4, 8, 0, tzinfo=UTC)  # next midnight PST
    assert next_reset("gemini", NOW) == expected
    assert next_reset("youtube", NOW) == expected


def test_hourly_apis() -> None:
    assert next_reset("pexels", NOW) == NOW + timedelta(hours=1)
    assert next_reset("groq", NOW) == NOW + timedelta(hours=1)
