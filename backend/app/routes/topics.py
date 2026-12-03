from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.deps import CurrentUser, get_llm_pool, get_session, get_settings_dep, require
from app.llm import call_llm
from app.schemas.out import TopicOut
from app.schemas.requests import SuggestRequest, TopicCreate
from ytgen.core.config import Settings
from ytgen.db.repositories import settings_store
from ytgen.db.repositories import topics as topics_repo
from ytgen.stages.topics import suggest

router = APIRouter(prefix="/api/topics", tags=["topics"])


@router.get("", response_model=list[TopicOut])
def list_topics(
    status_filter: str | None = None,
    _: CurrentUser = Depends(require("topics.view")),
    s: Session = Depends(get_session),
) -> Any:
    return topics_repo.list_all(s, status_filter)


@router.post("", response_model=TopicOut, status_code=status.HTTP_201_CREATED)
def add_topic(
    body: TopicCreate,
    user: CurrentUser = Depends(require("topics.suggest")),
    s: Session = Depends(get_session),
) -> Any:
    try:
        topic = topics_repo.add(
            s,
            title=body.title,
            angle=body.angle,
            formats=list(body.formats),
            score=5,
            source="user",
            created_by=user.id,
        )
        s.commit()
    except IntegrityError as e:
        raise HTTPException(status.HTTP_409_CONFLICT, "this topic already exists") from e
    return topic


@router.post("/suggest", response_model=list[TopicOut])
def suggest_topics(
    body: SuggestRequest,
    user: CurrentUser = Depends(require("topics.suggest")),
    s: Session = Depends(get_session),
    base: Settings = Depends(get_settings_dep),
    pool: Any = Depends(get_llm_pool),
) -> Any:
    settings = settings_store.effective(base, s)
    existing = topics_repo.norm_titles(s)
    niche = body.niche or settings.niche
    ideas = call_llm(
        s, settings, pool, {}, lambda llm: suggest(llm, niche, body.count, existing, settings.language)
    )
    added = [
        topics_repo.add(
            s,
            title=i.title,
            angle=i.angle,
            formats=list(i.formats),
            score=i.score,
            source="gemini",
            created_by=user.id,
        )
        for i in ideas
    ]
    s.commit()
    return added


def _set_status(topic_id: str, new_status: str, s: Session) -> Any:
    topic = topics_repo.get(s, topic_id)
    if topic is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "topic not found")
    topic.status = new_status
    s.commit()
    return topic


@router.post("/{topic_id}/accept", response_model=TopicOut)
def accept(
    topic_id: str, _: CurrentUser = Depends(require("topics.manage")), s: Session = Depends(get_session)
) -> Any:
    return _set_status(topic_id, "queued", s)


@router.post("/{topic_id}/reject", response_model=TopicOut)
def reject(
    topic_id: str, _: CurrentUser = Depends(require("topics.manage")), s: Session = Depends(get_session)
) -> Any:
    return _set_status(topic_id, "rejected", s)
