from __future__ import annotations

from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy.orm import Session, sessionmaker

from tests.conftest import NOW
from tests.integration.fakes import (
    SCRIPT,
    Calls,
    FakeCaptions,
    FakeFootage,
    FakeImage,
    FakeLLM,
    FakeMedia,
    FakeTTS,
    FakeUploader,
    MemoryStorage,
)
from ytgen.core.config import Settings
from ytgen.core.errors import UploadFailed
from ytgen.core.models import JobStatus, Stage
from ytgen.db.repositories import jobs as jobs_repo
from ytgen.db.repositories import quota as quota_repo
from ytgen.services.pipeline import Context, Providers, run_job


class Clock:
    def __init__(self) -> None:
        self.now = NOW

    def __call__(self) -> Any:
        return self.now


def make_ctx(
    settings: Settings,
    sf: sessionmaker[Session],
    tmp_path: Path,
    calls: Calls,
    *,
    tts: dict[str, FakeTTS] | None = None,
    youtube: FakeUploader | None = None,
    drive: FakeUploader | None = None,
    clock: Clock | None = None,
) -> Context:
    tts = tts or {"gemini": FakeTTS("gemini", calls), "groq": FakeTTS("groq", calls)}
    uploaders = {}
    if youtube is not None:
        uploaders["youtube"] = youtube
    if drive is not None:
        uploaders["drive"] = drive
    providers = Providers(
        llm={"gemini": FakeLLM("gemini", calls), "groq": FakeLLM("groq", calls)},
        tts=tts,
        captions={"groq": FakeCaptions(calls)},
        footage=FakeFootage(calls),
        uploaders=uploaders,
    )
    return Context(
        settings=settings,
        sessions=sf,
        storage=MemoryStorage(tmp_path / "store"),
        providers=providers,
        media=FakeMedia(),
        clock=clock or Clock(),
    )


def new_job(sf: sessionmaker[Session], fmt: str = "short") -> str:
    with sf() as s:
        job = jobs_repo.create(s, topic="Moon facts", fmt=fmt, created_by="u1", status=JobStatus.QUEUED)
        s.commit()
        return job.id


def get(sf: sessionmaker[Session], job_id: str) -> Any:
    with sf() as s:
        return jobs_repo.get(s, job_id)


def test_full_run_review_mode_uploads_private(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    calls = Calls()
    ctx = make_ctx(
        settings,
        session_factory,
        tmp_path,
        calls,
        youtube=FakeUploader("youtube", calls),
        drive=FakeUploader("drive", calls),
    )
    job_id = new_job(session_factory)
    run_job(job_id, ctx)
    job = get(session_factory, job_id)
    assert job.status == JobStatus.AWAITING_APPROVAL
    assert job.stage == Stage.DONE
    assert job.youtube_id == "youtube-id"
    assert ("upload", "youtube:private") in calls.log
    assert ("upload", "drive:private") in calls.log  # DRIVE_BACKUP=always (default): Drive copy too
    assert job.pinned["llm"]["provider"] == "gemini"
    assert job.pinned["tts"]["provider"] == "gemini"
    assert ctx.storage.exists(f"jobs/{job_id}/final.mp4")


def test_long_tts_quota_revoices_the_whole_video_with_the_next_model(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    # A daily quota left videos "waiting for gemini" for ~12 h. Now the job drops its partial voice and
    # re-voices every scene with the next free model, so the video still has one voice throughout.
    calls = Calls()
    clock = Clock()
    gemini = FakeTTS("gemini", calls, fail_on_call=2)
    ctx = make_ctx(
        settings,
        session_factory,
        tmp_path,
        calls,
        tts={"gemini": gemini, "piper": FakeTTS("piper", calls)},
        youtube=FakeUploader("youtube", calls),
        clock=clock,
    )
    job_id = new_job(session_factory)

    run_job(job_id, ctx)
    job = get(session_factory, job_id)
    assert job.status == JobStatus.QUEUED and job.stage == Stage.VOICE
    assert "tts" not in job.pinned and not job.artifacts.get("voice")
    with session_factory() as s:
        assert quota_repo.blocked_keys(s, clock.now) == {"gemini:gemini-3.8-flash-tts"}

    before = sum(1 for c in calls.log if c[0] == "tts")
    run_job(job_id, ctx)
    job = get(session_factory, job_id)
    assert job.status == JobStatus.AWAITING_APPROVAL
    assert job.pinned["tts"]["model"] == "gemini-3.8-flash-lite-tts"
    assert sum(1 for c in calls.log if c[0] == "tts") - before == 3  # all scenes, one voice


def test_short_tts_quota_waits_for_the_same_model(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    calls = Calls()
    clock = Clock()
    gemini = FakeTTS("gemini", calls, fail_on_call=2, retry_after=600)
    ctx = make_ctx(settings, session_factory, tmp_path, calls, tts={"gemini": gemini}, clock=clock)
    job_id = new_job(session_factory)
    run_job(job_id, ctx)
    job = get(session_factory, job_id)
    assert job.status == JobStatus.WAITING_QUOTA and job.pinned["tts"]["model"] == "gemini-3.8-flash-tts"
    clock.now = job.resume_at + timedelta(seconds=1)
    run_job(job_id, ctx)
    job = get(session_factory, job_id)
    assert job.pinned["tts"]["model"] == "gemini-3.8-flash-tts" and len(job.artifacts["voice"]) == 3


def test_youtube_quota_copies_to_drive_and_waits(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    from ytgen.core.errors import QuotaExhausted

    calls = Calls()
    yt = FakeUploader("youtube", calls, error=QuotaExhausted("youtube", retry_after=None))
    ctx = make_ctx(settings, session_factory, tmp_path, calls, youtube=yt, drive=FakeUploader("drive", calls))
    job_id = new_job(session_factory)
    run_job(job_id, ctx)
    job = get(session_factory, job_id)
    assert job.status == JobStatus.WAITING_QUOTA
    assert job.stage == Stage.UPLOAD
    assert job.drive_url == "https://drive/x"


def test_youtube_error_falls_back_to_drive(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    calls = Calls()
    yt = FakeUploader("youtube", calls, error=UploadFailed("youtube", "invalid_grant"))
    ctx = make_ctx(settings, session_factory, tmp_path, calls, youtube=yt, drive=FakeUploader("drive", calls))
    job_id = new_job(session_factory)
    run_job(job_id, ctx)
    job = get(session_factory, job_id)
    assert job.status == JobStatus.UPLOAD_FAILED
    assert job.drive_url == "https://drive/x"
    assert "invalid_grant" in (job.error or "")


def test_no_youtube_configured_ends_in_drive(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    calls = Calls()
    ctx = make_ctx(settings, session_factory, tmp_path, calls, drive=FakeUploader("drive", calls))
    job_id = new_job(session_factory)
    run_job(job_id, ctx)
    assert get(session_factory, job_id).status == JobStatus.IN_DRIVE


def test_review_mode_stops_after_render_until_upload_requested(
    session_factory: sessionmaker[Session], tmp_path: Path, settings: Settings
) -> None:
    settings = settings.model_copy(update={"require_upload_request": True})
    calls = Calls()
    ctx = make_ctx(settings, session_factory, tmp_path, calls, youtube=FakeUploader("youtube", calls))
    job_id = new_job(session_factory)
    run_job(job_id, ctx)
    assert get(session_factory, job_id).status == JobStatus.RENDERED
    with session_factory() as s:
        jobs_repo.set_status(s, job_id, JobStatus.UPLOAD_QUEUED)
        s.commit()
    run_job(job_id, ctx)
    assert get(session_factory, job_id).status == JobStatus.AWAITING_APPROVAL


@pytest.mark.parametrize("fmt", ["short", "long"])
def test_both_formats_render(
    fmt: str, settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    calls = Calls()
    ctx = make_ctx(settings, session_factory, tmp_path, calls, youtube=FakeUploader("youtube", calls))
    job_id = new_job(session_factory, fmt)
    run_job(job_id, ctx)
    assert get(session_factory, job_id).status == JobStatus.AWAITING_APPROVAL


def test_script_stage_falls_back_when_first_llm_is_down(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    from tests.integration.test_api import DownLLM

    calls = Calls()
    ctx = make_ctx(settings, session_factory, tmp_path, calls, youtube=FakeUploader("youtube", calls))
    ctx.providers.llm = {"gemini": DownLLM(), "groq": FakeLLM("groq", calls)}
    job_id = new_job(session_factory)
    run_job(job_id, ctx)
    job = get(session_factory, job_id)
    assert job.status == JobStatus.AWAITING_APPROVAL
    assert job.pinned["llm"]["provider"] == "groq"


def test_run_overrides_win_over_dashboard_settings(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    """`ytgen run --no-upload` must never upload, even when an admin saved upload targets on the dashboard."""
    from dataclasses import replace

    from ytgen.db.repositories import settings_store

    with session_factory() as s:
        settings_store.save(s, {"upload_targets": "youtube,drive"})
        s.commit()
    calls = Calls()
    ctx = make_ctx(
        settings,
        session_factory,
        tmp_path,
        calls,
        youtube=FakeUploader("youtube", calls),
        drive=FakeUploader("drive", calls),
    )
    job_id = new_job(session_factory)
    run_job(job_id, replace(ctx, overrides={"upload_targets": ""}))
    assert not [c for c in calls.log if c[0] == "upload"]
    assert ctx.storage.exists(f"jobs/{job_id}/final.mp4")


def _set(session_factory: sessionmaker[Session], job_id: str, **values: Any) -> None:
    with session_factory() as s:
        job = jobs_repo.get(s, job_id)
        for k, v in values.items():
            setattr(job, k, v)
        s.commit()


def test_running_job_is_not_started_twice(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    # Two runs of one job wrote final.mp4 at the same time and the video came out unplayable.
    calls = Calls()
    ctx = make_ctx(settings, session_factory, tmp_path, calls)
    job_id = new_job(session_factory)
    _set(session_factory, job_id, status=JobStatus.RUNNING, updated_at=NOW - timedelta(minutes=30))
    assert run_job(job_id, ctx) is None
    assert get(session_factory, job_id).stage == Stage.SCRIPT and not calls.log


def test_stale_running_job_is_recovered(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    calls = Calls()
    ctx = make_ctx(settings, session_factory, tmp_path, calls)
    job_id = new_job(session_factory)
    _set(session_factory, job_id, status=JobStatus.RUNNING, updated_at=NOW - timedelta(hours=3))
    assert run_job(job_id, ctx) is not None
    assert get(session_factory, job_id).stage != Stage.SCRIPT


def test_claim_fails_when_another_run_claimed_first(session_factory: sessionmaker[Session]) -> None:
    job_id = new_job(session_factory)
    with session_factory() as a:
        job = jobs_repo.get(a, job_id)
        assert job is not None
        _set(session_factory, job_id, status=JobStatus.RUNNING)  # the other run wins the race
        assert jobs_repo.claim(a, job, NOW) is False
    with session_factory() as b:
        job = jobs_repo.get(b, job_id)
        assert job is not None
        assert jobs_repo.claim(b, job, NOW) is False  # running and fresh: not claimable either


def test_failed_render_leaves_no_partial_final_mp4(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    class Crashing(FakeMedia):
        def render(self, **kwargs: Any) -> None:
            Path(kwargs["out"]).write_bytes(b"half")
            raise RuntimeError("ffmpeg killed")

    ctx = replace(make_ctx(settings, session_factory, tmp_path, Calls()), media=Crashing())
    job_id = new_job(session_factory)
    run_job(job_id, ctx)
    assert get(session_factory, job_id).stage == Stage.RENDER
    assert not (settings.work_dir / job_id / "final.mp4").exists()


def test_renders_run_before_queued_uploads(session_factory: sessionmaker[Session]) -> None:
    upload = new_job(session_factory)
    _set(session_factory, upload, status=JobStatus.UPLOAD_QUEUED)
    render = new_job(session_factory)  # newer, but must not wait behind the upload
    with session_factory() as s:
        assert [j.id for j in jobs_repo.due(s, NOW)] == [render, upload]


def test_unlisted_upload_request_uploads_unlisted_and_waits_for_approval(
    session_factory: sessionmaker[Session], tmp_path: Path, settings: Settings
) -> None:
    settings = settings.model_copy(update={"require_upload_request": True})
    calls = Calls()
    ctx = make_ctx(settings, session_factory, tmp_path, calls, youtube=FakeUploader("youtube", calls))
    job_id = new_job(session_factory)
    run_job(job_id, ctx)
    _set(
        session_factory,
        job_id,
        status=JobStatus.UPLOAD_QUEUED,
        artifacts={**get(session_factory, job_id).artifacts, "flags": {"privacy": "unlisted"}},
    )
    run_job(job_id, ctx)
    assert ("upload", "youtube:unlisted") in calls.log
    assert get(session_factory, job_id).status == JobStatus.AWAITING_APPROVAL


def _footage_ctx(
    settings: Settings,
    session_factory: sessionmaker[Session],
    tmp_path: Path,
    calls: Calls,
    footage: FakeFootage,
    image: FakeImage | None,
) -> Context:
    ctx = make_ctx(settings, session_factory, tmp_path, calls)
    return replace(ctx, providers=replace(ctx.providers, footage=footage, image=image))


def test_scenes_without_a_matching_clip_get_an_ai_image(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    # Off-topic stock clips (generic fallback or none at all) are replaced by a generated image as a clip.
    calls = Calls()
    footage = FakeFootage(calls, generic_for={"moon surface"}, missing_for={"moon orbit"})
    ctx = _footage_ctx(settings, session_factory, tmp_path, calls, footage, FakeImage(calls))
    job_id = new_job(session_factory)
    run_job(job_id, ctx)
    job = get(session_factory, job_id)
    assert job.stage != Stage.FOOTAGE and job.status != JobStatus.FAILED, job.error
    ids = {k: v["id"] for k, v in job.artifacts["footage"].items()}
    assert ids["0"] == "moon night-0" and ids["1"] == "ai-1" and ids["2"] == "ai-2"
    prompts = [p for role, p in calls.log if role == "image"]
    assert len(prompts) == 2 and "moon surface" in prompts[0]
    # Long prompt built around the video title, with the topic and what the narrator says in that scene.
    assert all("Three facts about the Moon" in p and "Moon facts" in p for p in prompts)
    assert "It has moonquakes." in prompts[0] and len(prompts[0]) > 200
    assert ctx.storage.get(f"jobs/{job_id}/clip_1.mp4", tmp_path / "c1.mp4")
    assert (tmp_path / "c1.mp4").read_bytes() == b"clip-from-jpg"


def test_without_an_image_provider_generic_clips_are_kept(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    calls = Calls()
    footage = FakeFootage(calls, generic_for={"moon surface"})
    ctx = _footage_ctx(settings, session_factory, tmp_path, calls, footage, None)
    job_id = new_job(session_factory)
    run_job(job_id, ctx)
    assert get(session_factory, job_id).artifacts["footage"]["1"]["id"] == "moon surface-1"


def test_drive_copy_is_made_before_youtube_upload(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    calls = Calls()
    drive, yt = FakeUploader("drive", calls), FakeUploader("youtube", calls)
    ctx = make_ctx(settings, session_factory, tmp_path, calls, youtube=yt, drive=drive)
    job_id = new_job(session_factory)
    run_job(job_id, ctx)
    uploads = [t for kind, t in calls.log if kind == "upload"]
    assert uploads == ["drive:private", "youtube:private"]
    job = get(session_factory, job_id)
    assert job.drive_url == "https://drive/x" and job.youtube_id == "youtube-id"


STORY = {
    **SCRIPT,
    "characters": "Mira, a ten-year-old girl with curly red hair and a yellow raincoat; robot dog Bolt.",
}


def test_story_videos_draw_every_scene_with_the_same_characters(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    calls = Calls()
    ctx = _footage_ctx(settings, session_factory, tmp_path, calls, FakeFootage(calls), FakeImage(calls))
    story_llm = {"gemini": FakeLLM("gemini", calls, payload=STORY)}
    ctx = replace(ctx, providers=replace(ctx.providers, llm=story_llm))
    job_id = new_job(session_factory, fmt="story")
    run_job(job_id, ctx)
    job = get(session_factory, job_id)
    assert job.stage != Stage.FOOTAGE and job.status != JobStatus.FAILED, job.error
    assert {v["id"] for v in job.artifacts["footage"].values()} == {"ai-0", "ai-1", "ai-2"}
    assert not any(role == "footage" for role, _ in calls.log)  # no stock search for stories
    prompts = [p for role, p in calls.log if role == "image"]
    assert len(prompts) == 3
    assert all(p.startswith("Mira, a ten-year-old girl with curly red hair") for p in prompts)
    assert "It has moonquakes." in prompts[1]


class DeadImage(FakeImage):
    def generate(self, prompt: str, orientation: str, out: Path) -> None:
        from ytgen.core.errors import ProviderError

        self.calls.log.append(("image", prompt))
        raise ProviderError("image", "all image services down")


def test_story_scene_falls_back_to_a_stock_clip_when_no_image_service_works(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    calls = Calls()
    ctx = _footage_ctx(settings, session_factory, tmp_path, calls, FakeFootage(calls), DeadImage(calls))
    story_llm = {"gemini": FakeLLM("gemini", calls, payload=STORY)}
    ctx = replace(ctx, providers=replace(ctx.providers, llm=story_llm))
    job_id = new_job(session_factory, fmt="story")
    run_job(job_id, ctx)
    job = get(session_factory, job_id)
    assert job.stage != Stage.FOOTAGE and job.status != JobStatus.FAILED, job.error
    ids = [v["id"] for v in job.artifacts["footage"].values()]
    assert len(ids) == 3 and not any(i.startswith("ai-") for i in ids)  # Pixabay clips instead
