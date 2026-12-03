from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from ytgen.db.tables import Topic
from ytgen.stages.topics import normalize_title


def add(
    s: Session,
    *,
    title: str,
    angle: str,
    formats: list[str],
    score: int,
    source: str,
    created_by: str | None,
    status: str = "suggested",
) -> Topic:
    topic = Topic(
        title=title,
        norm_title=normalize_title(title),
        angle=angle,
        formats=formats,
        score=score,
        source=source,
        created_by=created_by,
        status=status,
    )
    s.add(topic)
    s.flush()
    return topic


def norm_titles(s: Session) -> set[str]:
    return set(s.scalars(select(Topic.norm_title)))


def list_all(s: Session, status: str | None = None) -> Sequence[Topic]:
    q = select(Topic).order_by(Topic.score.desc(), Topic.created_at)
    if status:
        q = q.where(Topic.status == status)
    return s.scalars(q).all()


def get(s: Session, topic_id: str) -> Topic | None:
    return s.get(Topic, topic_id)
