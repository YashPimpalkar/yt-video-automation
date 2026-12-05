"""Quota overview on the dashboard: blocked services, today's YouTube uploads, storage used."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path

from sqlalchemy.orm import Session, sessionmaker

from ytgen.db.repositories import quota as quota_repo
from ytgen.db.tables import Job
from ytgen.services.quotas import pacific_day, summary
from ytgen.services.storage import LocalStorage

# 2026-12-05 07:30 UTC is 2026-12-04 23:30 in California, where YouTube's daily quota resets.
NOW = datetime(2026, 12, 5, 7, 30, tzinfo=UTC)


def test_youtube_day_runs_midnight_to_midnight_pacific() -> None:
    start, reset = pacific_day(NOW)
    assert start == datetime(2026, 12, 4, 8, 0, tzinfo=UTC)
    assert reset == datetime(2026, 12, 5, 8, 0, tzinfo=UTC)


def test_summary_lists_active_blocks_uploads_today_and_storage(
    session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    with session_factory() as s:
        quota_repo.block(s, "gemini:tts-b", NOW + timedelta(hours=3))
        quota_repo.block(s, "gemini:tts-a", NOW + timedelta(hours=1))
        quota_repo.block(s, "groq:old", NOW - timedelta(hours=1))
        s.add(Job(topic="t", format="short", status="published", youtube_id="y1", updated_at=NOW))
        s.add(
            Job(
                topic="t",
                format="short",
                status="published",
                youtube_id="y0",
                updated_at=NOW - timedelta(days=1),
            )
        )
        s.add(Job(topic="t", format="short", status="rendered", updated_at=NOW))
        s.commit()
        (tmp_path / "store" / "jobs" / "j1").mkdir(parents=True)
        (tmp_path / "store" / "jobs" / "j1" / "final.mp4").write_bytes(b"x" * 10)
        out = summary(s, LocalStorage(tmp_path / "store"), NOW, limit_bytes=512 * 1024**2)
    assert [b["key"] for b in out["blocks"]] == ["gemini:tts-a", "gemini:tts-b"]
    assert out["youtube"] == {
        "uploads_today": 1,
        "upload_limit": 6,
        "resets_at": datetime(2026, 12, 5, 8, tzinfo=UTC),
    }
    assert out["storage"]["used_bytes"] == 10 and out["storage"]["limit_bytes"] == 512 * 1024**2


def test_summary_survives_a_storage_error(session_factory: sessionmaker[Session]) -> None:
    class Broken(LocalStorage):
        def usage_bytes(self) -> int:
            raise OSError("down")

    with session_factory() as s:
        out = summary(s, Broken(Path("/nonexistent")), NOW, limit_bytes=None)
    assert out["storage"] == {"used_bytes": None, "limit_bytes": None}
