from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from app.deps import (
    CurrentUser,
    current_user,
    get_dispatcher,
    get_llm_pool,
    get_session,
    get_settings_dep,
    require,
)
from app.llm import call_llm
from app.schemas.out import JobOut
from app.schemas.requests import ScriptRequest
from ytgen.core.config import Settings
from ytgen.core.models import JobStatus, Script, Stage
from ytgen.db.repositories import jobs as jobs_repo
from ytgen.db.repositories import settings_store
from ytgen.db.repositories import topics as topics_repo
from ytgen.db.tables import Job
from ytgen.prompts import script_prompt

router = APIRouter(prefix="/api", tags=["jobs"])


def _owned(s: Session, job_id: str, user: CurrentUser) -> Job:
    job = jobs_repo.get(s, job_id)
    if job is None or (job.created_by != user.id and not user.can("jobs.view_all")):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "job not found")
    return job


@router.get("/jobs", response_model=list[JobOut])
def list_jobs(user: CurrentUser = Depends(current_user), s: Session = Depends(get_session)) -> Any:
    return jobs_repo.list_for(s, None if user.can("jobs.view_all") else user.id)


@router.get("/jobs/{job_id}", response_model=JobOut)
def get_job(job_id: str, user: CurrentUser = Depends(current_user), s: Session = Depends(get_session)) -> Any:
    return _owned(s, job_id, user)


@router.post("/scripts", response_model=JobOut, status_code=status.HTTP_201_CREATED)
def generate_script(
    body: ScriptRequest,
    user: CurrentUser = Depends(require("script.generate")),
    s: Session = Depends(get_session),
    base: Settings = Depends(get_settings_dep),
    pool: Any = Depends(get_llm_pool),
) -> Any:
    topic = body.topic
    if body.topic_id:
        row = topics_repo.get(s, body.topic_id)
        if row is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "topic not found")
        topic = row.title
    if not topic:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "topic or topic_id is required")
    settings = settings_store.effective(base, s)
    pinned: dict[str, Any] = {}
    prompt = script_prompt(topic, body.format, settings.language)
    script = call_llm(s, settings, pool, pinned, lambda llm: llm.generate_json(prompt, Script))
    job = jobs_repo.create(
        s, topic=topic, fmt=body.format, created_by=user.id, status=JobStatus.SCRIPTED, topic_id=body.topic_id
    )
    job.script, job.pinned, job.stage = script.model_dump(), pinned, Stage.VOICE
    s.commit()
    return job


@router.put("/jobs/{job_id}/script", response_model=JobOut)
def edit_script(
    job_id: str,
    body: Script,
    user: CurrentUser = Depends(require("script.edit")),
    s: Session = Depends(get_session),
) -> Any:
    job = _owned(s, job_id, user)
    if job.status != JobStatus.SCRIPTED:
        raise HTTPException(status.HTTP_409_CONFLICT, "the script can only change before rendering")
    job.script = body.model_dump()
    s.commit()
    return job


def _transition(
    s: Session, job: Job, allowed: set[JobStatus], new: JobStatus, dispatcher: Any, why: str
) -> Job:
    if job.status not in allowed:
        raise HTTPException(status.HTTP_409_CONFLICT, f"job is {job.status}")
    job.status, job.error = new, None
    s.commit()
    dispatcher.dispatch(f"{why} {job.id}")
    return job


@router.post("/jobs/{job_id}/render", response_model=JobOut)
def render(
    job_id: str,
    user: CurrentUser = Depends(require("video.render")),
    s: Session = Depends(get_session),
    dispatcher: Any = Depends(get_dispatcher),
) -> Any:
    return _transition(
        s, _owned(s, job_id, user), {JobStatus.SCRIPTED}, JobStatus.QUEUED, dispatcher, "render"
    )


@router.post("/jobs/{job_id}/upload", response_model=JobOut)
def upload(
    job_id: str,
    user: CurrentUser = Depends(require("video.upload")),
    s: Session = Depends(get_session),
    dispatcher: Any = Depends(get_dispatcher),
) -> Any:
    return _queue_upload(s, _owned(s, job_id, user), None, dispatcher)


@router.post("/jobs/{job_id}/unlisted", response_model=JobOut)
def upload_unlisted(
    job_id: str,
    user: CurrentUser = Depends(require("video.upload")),
    s: Session = Depends(get_session),
    dispatcher: Any = Depends(get_dispatcher),
) -> Any:
    """Upload as Unlisted (YouTube's API has no drafts): only people with the link see it until approved."""
    return _queue_upload(s, _owned(s, job_id, user), "unlisted", dispatcher)


def _queue_upload(s: Session, job: Job, privacy: str | None, dispatcher: Any) -> Job:
    flags = {k: v for k, v in (job.artifacts or {}).get("flags", {}).items() if k != "privacy"}
    if privacy:
        flags["privacy"] = privacy
    if job.status in (JobStatus.RENDERED, JobStatus.UPLOAD_FAILED):
        job.artifacts = dict(job.artifacts or {}) | {"flags": flags}
    allowed = {JobStatus.RENDERED, JobStatus.UPLOAD_FAILED}
    return _transition(s, job, allowed, JobStatus.UPLOAD_QUEUED, dispatcher, "upload")


@router.post("/jobs/{job_id}/retry", response_model=JobOut)
def retry(
    job_id: str,
    user: CurrentUser = Depends(require("video.render")),
    s: Session = Depends(get_session),
    dispatcher: Any = Depends(get_dispatcher),
) -> Any:
    allowed = {JobStatus.FAILED, JobStatus.UPLOAD_FAILED, JobStatus.WAITING_QUOTA}
    return _transition(s, _owned(s, job_id, user), allowed, JobStatus.QUEUED, dispatcher, "retry")


@router.post("/jobs/{job_id}/approve", response_model=JobOut)
def approve(
    job_id: str,
    user: CurrentUser = Depends(require("video.approve")),
    s: Session = Depends(get_session),
    base: Settings = Depends(get_settings_dep),
) -> Any:
    job = _owned(s, job_id, user)
    if job.status != JobStatus.AWAITING_APPROVAL or not job.youtube_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "only private YouTube uploads can be approved")
    from ytgen.providers.upload.youtube import YouTube

    try:
        YouTube(base).set_public(job.youtube_id)
    except Exception as e:  # surface provider errors to the dashboard
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"YouTube: {e}") from e
    job.status = JobStatus.PUBLISHED
    s.commit()
    return job


@router.post("/jobs/{job_id}/reject", response_model=JobOut)
def reject(
    job_id: str,
    user: CurrentUser = Depends(require("video.approve")),
    s: Session = Depends(get_session),
    base: Settings = Depends(get_settings_dep),
) -> Any:
    """Reviewer says no: delete the private YouTube upload (if any) and mark the job rejected."""
    job = _owned(s, job_id, user)
    if job.status not in (JobStatus.AWAITING_APPROVAL, JobStatus.RENDERED):
        raise HTTPException(status.HTTP_409_CONFLICT, "only rendered or private videos can be rejected")
    if job.youtube_id:
        from ytgen.providers.upload.youtube import YouTube

        try:
            YouTube(base).delete(job.youtube_id)
        except Exception as e:  # surface provider errors to the dashboard
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"YouTube: {e}") from e
        job.youtube_id = None
    job.status = JobStatus.REJECTED
    s.commit()
    return job


@router.get("/jobs/{job_id}/video-url")
def video_url(
    job_id: str,
    user: CurrentUser = Depends(current_user),
    s: Session = Depends(get_session),
    base: Settings = Depends(get_settings_dep),
) -> dict[str, str]:
    job = _owned(s, job_id, user)
    key = (job.artifacts or {}).get("files", {}).get("video")
    if not key:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "no video yet")
    from ytgen.services.storage import make_storage

    return {"url": make_storage(base).presign(key, 3600)}
