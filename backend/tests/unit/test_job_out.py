"""The step tracker needs per-step progress without the raw artifacts (storage keys stay private)."""

from __future__ import annotations

from datetime import UTC, datetime

from app.schemas.out import JobOut
from ytgen.db.tables import Job


def test_job_out_counts_finished_scenes_and_files() -> None:
    now = datetime(2026, 12, 5, tzinfo=UTC)
    job = Job(
        id="j1",
        topic="t",
        format="story",
        status="running",
        stage="footage",
        progress=30,
        pinned={},
        artifacts={
            "voice": {"0": {"key": "jobs/j1/voice_0.wav"}, "1": {"key": "jobs/j1/voice_1.wav"}},
            "footage": {"0": {"id": "ai-0", "key": "jobs/j1/clip_0.mp4"}},
            "files": {"narration": "jobs/j1/narration.wav"},
            "flags": {"upload_requested": True},
        },
        created_at=now,
        updated_at=now,
    )
    out = JobOut.model_validate(job).model_dump()
    assert out["counts"] == {"voice": 2, "footage": 1, "narration": 1}
    assert "artifacts" not in out


def test_job_out_without_artifacts_has_empty_counts() -> None:
    now = datetime(2026, 12, 5, tzinfo=UTC)
    job = Job(
        id="j2",
        topic="t",
        format="short",
        status="queued",
        stage="script",
        progress=0,
        pinned={},
        artifacts=None,
        created_at=now,
        updated_at=now,
    )
    assert JobOut.model_validate(job).model_dump()["counts"] == {}


def test_scene_counts_leave_out_the_trailer_hook() -> None:
    now = datetime(2026, 12, 6, tzinfo=UTC)
    voice = {"hook": {"duration": 4}, "0": {"duration": 3}, "1": {"duration": 3}}
    job = Job(
        id="j3",
        topic="t",
        format="story",
        status="running",
        stage="footage",
        progress=0,
        pinned={},
        artifacts={"voice": voice, "refs": {"setting": "k"}},
        created_at=now,
        updated_at=now,
    )
    assert JobOut.model_validate(job).model_dump()["counts"] == {"voice": 2}
