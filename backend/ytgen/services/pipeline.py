"""Runs a job's stages in order, resuming where it stopped. All error handling for a run lives here."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import timedelta

from ytgen.core.errors import NoProviderAvailable, QuotaExhausted
from ytgen.core.models import RUNNABLE, JobStatus, Stage, next_stage
from ytgen.db.repositories import jobs as jobs_repo
from ytgen.db.repositories import quota as quota_repo
from ytgen.db.repositories import settings_store
from ytgen.db.tables import Job, as_utc
from ytgen.services.context import Context, Providers
from ytgen.services.pinning import quota_key
from ytgen.stages import work
from ytgen.stages.work import Halt, Run

__all__ = ["Context", "Providers", "run_job"]

log = logging.getLogger("ytgen.pipeline")

# A voice quota that resets later than this makes the job re-voice with the next model instead of waiting.
REVOICE_AFTER = timedelta(hours=1)

STAGES: dict[Stage, Callable[[Run], JobStatus | None]] = {
    Stage.SCRIPT: work.stage_script,
    Stage.VOICE: work.stage_voice,
    Stage.FOOTAGE: work.stage_footage,
    Stage.CAPTIONS: work.stage_captions,
    Stage.RENDER: work.stage_render,
    Stage.THUMBNAIL: work.stage_thumbnail,
    Stage.UPLOAD: work.stage_upload,
}
STAGE_ROLE = {Stage.SCRIPT: "llm", Stage.VOICE: "tts", Stage.CAPTIONS: "captions"}
PROGRESS = {stage: round(100 * i / len(STAGES)) for i, stage in enumerate(STAGES)}


def _startable(job: Job, ctx: Context) -> bool:
    if job.status in RUNNABLE:
        return True
    return (
        job.status == JobStatus.WAITING_QUOTA
        and job.resume_at is not None
        and as_utc(job.resume_at) <= ctx.clock()
    )


def run_job(job_id: str, ctx: Context) -> JobStatus | None:
    with ctx.sessions() as s:
        job = s.get(Job, job_id)
        if job is None or not _startable(job, ctx):
            return None
        upload_requested = job.status == JobStatus.UPLOAD_QUEUED
        if not jobs_repo.claim(s, job, ctx.clock()):
            return None  # another run is working on it
        settings = settings_store.effective(ctx.settings, s).model_copy(update=ctx.overrides)
        if upload_requested:
            flags = dict((job.artifacts or {}).get("flags", {})) | {"upload_requested": True}
            job.artifacts = dict(job.artifacts or {}) | {"flags": flags}
            s.commit()
        workdir = settings.work_dir / job.id
        workdir.mkdir(parents=True, exist_ok=True)
        run = Run(job, ctx, settings, s, workdir)
        try:
            final = _run_stages(run)
        except Halt as h:
            job.status, job.error = h.status, h.error or job.error
        except QuotaExhausted as e:
            _pause(run, e)
        except NoProviderAvailable as e:
            _wait_for_any(run, e.role)
        except Exception as e:
            log.exception("job %s failed at %s", job.id, job.stage)
            job.status, job.error = JobStatus.FAILED, f"{job.stage}: {e}"[:2000]
        else:
            job.status = final
        s.commit()
        return JobStatus(job.status)


def _run_stages(run: Run) -> JobStatus:
    final = JobStatus.RENDERED
    while (stage := Stage(run.job.stage)) is not Stage.DONE:
        run.job.progress = PROGRESS[stage]
        result = STAGES[stage](run)
        if result is not None:
            final = result
        run.job.stage = next_stage(stage)
        run.session.commit()
    run.job.progress = 100
    return final


def _pause(run: Run, e: QuotaExhausted) -> None:
    """Block the exact provider+model that ran out and park the job until it resets."""
    from ytgen.services.quota import next_reset

    now = run.ctx.clock()
    role = STAGE_ROLE.get(Stage(run.job.stage))
    pinned = (run.job.pinned or {}).get(role or "")
    key = quota_key(pinned["provider"], pinned.get("model", "")) if pinned else e.api
    resume = next_reset(e.api, now, e.retry_after)
    quota_repo.block(run.session, key, resume)
    if role == "tts" and resume - now > REVOICE_AFTER:
        # Long wait (daily quota): drop the partial voice and re-voice every scene with the next free model on
        # the next tick, so the video still has one voice throughout instead of waiting until the reset.
        run.job.pinned = {k: v for k, v in (run.job.pinned or {}).items() if k != "tts"}
        run.job.artifacts = {k: v for k, v in (run.job.artifacts or {}).items() if k != "voice"}
        run.job.status, run.job.resume_at, run.job.waiting_api = JobStatus.QUEUED, None, None
        return
    run.job.status, run.job.resume_at, run.job.waiting_api = JobStatus.WAITING_QUOTA, resume, e.api


def _wait_for_any(run: Run, role: str) -> None:
    now = run.ctx.clock()
    refs = {
        "llm": run.settings.llm_refs,
        "tts": run.settings.tts_refs,
        "captions": run.settings.captions_refs,
    }
    keys = {quota_key(r.provider, r.model) for r in refs.get(role, [])}
    blocks = quota_repo.block_times(run.session, keys)
    run.job.status, run.job.waiting_api = JobStatus.WAITING_QUOTA, role
    run.job.resume_at = min(blocks) if blocks else now + timedelta(hours=1)
    run.job.error = f"no {role} provider available"
