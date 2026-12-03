from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta
from typing import Any, cast

from sqlalchemy import CursorResult, select, update
from sqlalchemy.orm import Session

from ytgen.core.models import RUNNABLE, JobStatus
from ytgen.db.tables import Job, as_utc

# A RUNNING job whose row hasn't changed for this long is treated as crashed and may be claimed again.
STALE_RUNNING = timedelta(hours=2)


def create(
    s: Session,
    *,
    topic: str,
    fmt: str,
    created_by: str | None,
    status: JobStatus,
    topic_id: str | None = None,
) -> Job:
    job = Job(topic=topic, format=fmt, created_by=created_by, status=status, topic_id=topic_id)
    s.add(job)
    s.flush()
    return job


def get(s: Session, job_id: str) -> Job | None:
    return s.get(Job, job_id)


def set_status(s: Session, job_id: str, status: JobStatus) -> None:
    job = s.get(Job, job_id)
    if job is not None:
        job.status = status


def list_for(s: Session, owner: str | None, limit: int = 200) -> Sequence[Job]:
    q = select(Job).order_by(Job.created_at.desc()).limit(limit)
    if owner is not None:
        q = q.where(Job.created_by == owner)
    return s.scalars(q).all()


def due(s: Session, now: datetime) -> Sequence[Job]:
    """Jobs to run this tick: runnable ones plus paused ones whose quota reset has passed, oldest first."""
    runnable = select(Job).where(Job.status.in_([st.value for st in RUNNABLE]))
    resumable = select(Job).where(Job.status == JobStatus.WAITING_QUOTA, Job.resume_at <= now)
    rows = list(s.scalars(runnable)) + list(s.scalars(resumable))
    # Renders first: a queued upload (often slow or failing) must not hold up new videos.
    return sorted(rows, key=lambda j: (j.status == JobStatus.UPLOAD_QUEUED, j.created_at))


def count_created_since(s: Session, since: datetime) -> int:
    return len(s.scalars(select(Job.id).where(Job.created_at >= since)).all())


def claim(s: Session, job: Job, now: datetime) -> bool:
    """Atomically mark `job` RUNNING for this run. False when another run holds it or claimed it first, so two
    runs never work on one job at once (they would write the same files, e.g. a corrupt final.mp4)."""
    if job.status == JobStatus.RUNNING and as_utc(job.updated_at) > now - STALE_RUNNING:
        return False
    result = cast(
        "CursorResult[Any]",
        s.execute(
            update(Job)
            .where(Job.id == job.id, Job.status == job.status, Job.updated_at == job.updated_at)
            .values(status=JobStatus.RUNNING, resume_at=None, waiting_api=None, error=None, updated_at=now)
            .execution_options(synchronize_session=False)
        ),
    )
    s.commit()
    if result.rowcount != 1:
        return False
    s.refresh(job)
    return True
