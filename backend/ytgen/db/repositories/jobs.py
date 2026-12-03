from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime

from sqlalchemy import select
from sqlalchemy.orm import Session

from ytgen.core.models import RUNNABLE, JobStatus
from ytgen.db.tables import Job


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
    return sorted(rows, key=lambda j: j.created_at)


def count_created_since(s: Session, since: datetime) -> int:
    return len(s.scalars(select(Job.id).where(Job.created_at >= since)).all())
