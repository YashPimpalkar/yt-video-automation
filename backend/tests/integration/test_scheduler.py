from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session, sessionmaker

from tests.integration.fakes import Calls, FakeUploader
from tests.integration.test_pipeline import make_ctx
from ytgen.core.config import Settings
from ytgen.core.models import JobStatus
from ytgen.db.repositories import jobs as jobs_repo
from ytgen.db.repositories import topics as topics_repo
from ytgen.services.scheduler import tick


def _topic(sf: sessionmaker[Session], title: str, score: int, formats: list[str]) -> None:
    with sf() as s:
        topics_repo.add(
            s,
            title=title,
            angle="",
            formats=formats,
            score=score,
            source="user",
            created_by=None,
            status="queued",
        )
        s.commit()


def test_auto_mode_creates_jobs_from_best_queued_topics_up_to_daily_limit(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    settings = settings.model_copy(
        update={"publish_mode": "auto", "videos_per_day": 2, "formats": "short,long"}
    )
    calls = Calls()
    ctx = make_ctx(settings, session_factory, tmp_path, calls, youtube=FakeUploader("youtube", calls))
    _topic(session_factory, "Low score", 2, ["short"])
    _topic(session_factory, "Best topic", 9, ["short", "long"])
    report = tick(ctx)
    with session_factory() as s:
        jobs = jobs_repo.list_for(s, None)
        assert sorted(j.format for j in jobs) == ["long", "short"]
        assert {j.topic for j in jobs} == {"Best topic"}
        assert all(j.status == JobStatus.PUBLISHED for j in jobs)
        assert topics_repo.list_all(s, "used")[0].title == "Best topic"
    assert report.created == 2 and report.ran == 2
    # Daily limit reached: a second tick creates nothing.
    assert tick(ctx).created == 0


def test_review_mode_only_runs_requested_jobs(
    settings: Settings, session_factory: sessionmaker[Session], tmp_path: Path
) -> None:
    calls = Calls()
    ctx = make_ctx(settings, session_factory, tmp_path, calls, youtube=FakeUploader("youtube", calls))
    _topic(session_factory, "Queued topic", 9, ["short"])
    with session_factory() as s:
        jobs_repo.create(s, topic="Requested", fmt="short", created_by="u1", status=JobStatus.QUEUED)
        jobs_repo.create(s, topic="Not yet", fmt="short", created_by="u1", status=JobStatus.SCRIPTED)
        s.commit()
    report = tick(ctx)
    assert report.created == 0 and report.ran == 1


def test_uploads_run_alongside_renders(
    session_factory: sessionmaker[Session], tmp_path: Path, settings: Settings
) -> None:
    # A render must not wait for a (slow) upload to finish, and vice versa.
    import threading
    from dataclasses import replace

    from tests.integration.fakes import FakeMedia

    upload_started = threading.Event()

    class WaitingUploader(FakeUploader):
        def upload(self, *args: object, **kwargs: object) -> object:
            upload_started.set()
            return super().upload(*args, **kwargs)  # type: ignore[arg-type]

    class Media(FakeMedia):
        def render(self, **kwargs: object) -> None:
            assert upload_started.wait(5), "render waited for the upload"
            super().render(**kwargs)

    settings = settings.model_copy(update={"require_upload_request": True})
    calls = Calls()
    ctx = make_ctx(settings, session_factory, tmp_path, calls, youtube=WaitingUploader("youtube", calls))
    with session_factory() as s:
        up = jobs_repo.create(s, topic="up", fmt="short", created_by="u1", status=JobStatus.QUEUED)
        s.commit()
    tick(replace(ctx, media=FakeMedia()))  # renders "up"; stops at RENDERED
    with session_factory() as s:
        jobs_repo.set_status(s, up.id, JobStatus.UPLOAD_QUEUED)
        render = jobs_repo.create(s, topic="render", fmt="short", created_by="u1", status=JobStatus.QUEUED)
        s.commit()
    report = tick(replace(ctx, media=Media()))
    assert report.statuses == {render.id: "rendered", up.id: "awaiting_approval"}
