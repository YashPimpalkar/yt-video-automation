"""The hourly tick: resume due jobs, create new ones (auto mode), run them within a time budget."""

from __future__ import annotations

import logging
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta

from sqlalchemy.orm import Session

from ytgen.core.config import Settings
from ytgen.core.errors import NoProviderAvailable, YtgenError
from ytgen.core.models import JobStatus
from ytgen.db.repositories import jobs as jobs_repo
from ytgen.db.repositories import quota as quota_repo
from ytgen.db.repositories import settings_store
from ytgen.db.repositories import topics as topics_repo
from ytgen.services.context import Context
from ytgen.services.pinning import choose
from ytgen.services.pipeline import run_job
from ytgen.stages.topics import pick_top, suggest

log = logging.getLogger("ytgen.scheduler")


@dataclass
class TickReport:
    created: int = 0
    ran: int = 0
    statuses: dict[str, str] = field(default_factory=dict)


def _day_start(now: datetime) -> datetime:
    return datetime.combine(now.date(), time(0), tzinfo=now.tzinfo)


def _refill_topics(ctx: Context, s: Session, settings: Settings, wanted: int) -> None:
    """Auto mode with an empty queue: ask the LLM for ideas about NICHE and queue the best ones."""
    if not settings.niche:
        return
    try:
        pin = choose(
            "llm",
            settings.llm_refs,
            {},
            quota_repo.blocked_keys(s, ctx.clock()),
            lambda n: ctx.providers.configured("llm", n),
        )
        ideas = suggest(
            ctx.providers.get("llm", pin),
            settings.niche,
            max(10, wanted * 3),
            topics_repo.norm_titles(s),
            settings.language,
        )
    except (NoProviderAvailable, YtgenError) as e:
        log.warning("topic refill skipped: %s", e)
        return
    best = {id(i) for i in pick_top(ideas, wanted)}
    for idea in ideas:
        topics_repo.add(
            s,
            title=idea.title,
            angle=idea.angle,
            formats=list(idea.formats),
            score=idea.score,
            source="gemini",
            created_by=None,
            status="queued" if id(idea) in best else "suggested",
        )
    s.commit()


def _create_jobs(ctx: Context, s: Session, settings: Settings) -> int:
    room = settings.videos_per_day - jobs_repo.count_created_since(s, _day_start(ctx.clock()))
    if room <= 0:
        return 0
    if not topics_repo.list_all(s, "queued"):
        _refill_topics(ctx, s, settings, room)
    created = 0
    for topic in topics_repo.list_all(s, "queued"):
        formats = [f for f in topic.formats if f in settings.format_list] or settings.format_list[:1]
        for fmt in formats[: room - created]:
            jobs_repo.create(
                s,
                topic=topic.title,
                fmt=fmt,
                created_by=topic.created_by,
                status=JobStatus.QUEUED,
                topic_id=topic.id,
            )
            created += 1
        topic.status = "used"
        if created >= room:
            break
    s.commit()
    return created


def tick(ctx: Context) -> TickReport:
    report = TickReport()
    deadline = ctx.clock() + timedelta(minutes=ctx.settings.tick_budget_minutes)
    with ctx.sessions() as s:
        settings = settings_store.effective(ctx.settings, s)
        if settings.publish_mode == "auto":
            report.created = _create_jobs(ctx, s, settings)
        due = jobs_repo.due(s, ctx.clock())
        uploads = [j.id for j in due if j.status == JobStatus.UPLOAD_QUEUED]
        renders = [j.id for j in due if j.status != JobStatus.UPLOAD_QUEUED]
    # Uploads run in their own thread so a slow upload never holds up new renders (and vice versa).
    with ThreadPoolExecutor(max_workers=1) as pool:
        uploading = pool.submit(_run_all, uploads, ctx, deadline)
        done = _run_all(renders, ctx, deadline) | uploading.result()
    report.ran, report.statuses = len(done), done
    return report


def _run_all(job_ids: list[str], ctx: Context, deadline: datetime) -> dict[str, str]:
    done: dict[str, str] = {}
    for i, job_id in enumerate(job_ids):
        if ctx.clock() >= deadline:
            log.info("time budget used; %d jobs left for the next tick", len(job_ids) - i)
            break
        status = run_job(job_id, ctx)
        if status is not None:
            done[job_id] = status.value
    return done
