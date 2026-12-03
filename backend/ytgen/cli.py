"""`ytgen` command line: the pipeline worker entry point and admin helpers."""

from __future__ import annotations

import json
import logging
from dataclasses import replace
from typing import Any

import typer
from sqlalchemy.orm import Session, sessionmaker

from ytgen.core.config import Settings, get_settings
from ytgen.core.models import JobStatus
from ytgen.db.engine import make_engine
from ytgen.db.repositories import jobs as jobs_repo
from ytgen.db.repositories import settings_store
from ytgen.db.repositories import topics as topics_repo
from ytgen.db.repositories import users as users_repo
from ytgen.services.context import Context

app = typer.Typer(help="Free, automated YouTube video generator.", no_args_is_help=True)
topics_app = typer.Typer(help="Topic queue.")
users_app = typer.Typer(help="Dashboard users.")
app.add_typer(topics_app, name="topics")
app.add_typer(users_app, name="users")


def _sessions(settings: Settings) -> sessionmaker[Session]:
    return sessionmaker(make_engine(settings.database_url), expire_on_commit=False)


def build_context(settings: Settings) -> Context:
    from ytgen.media.runner import FFmpegMedia
    from ytgen.services.context import RegistryProviders
    from ytgen.services.storage import make_storage

    return Context(
        settings=settings,
        sessions=_sessions(settings),
        storage=make_storage(settings),
        providers=RegistryProviders(settings),
        media=FFmpegMedia(),
    )


def _echo(data: Any) -> None:
    typer.echo(json.dumps(data, indent=2, default=str))


def setup_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO, format="%(levelname)s %(name)s: %(message)s"
    )
    # httpx logs every request URL at INFO; Pixabay takes its key in the URL and Actions logs are public.
    for name in ("httpx", "httpcore"):
        logging.getLogger(name).setLevel(logging.WARNING)


@app.callback()
def _main(verbose: bool = typer.Option(False, "--verbose", "-v")) -> None:
    setup_logging(verbose)


@app.command()
def migrate() -> None:
    """Apply database migrations (uses DATABASE_URL_UNPOOLED)."""
    from alembic.config import Config

    from alembic import command
    from ytgen.core.config import BACKEND_DIR

    command.upgrade(Config(str(BACKEND_DIR / "alembic.ini")), "head")


@app.command()
def check(save: bool = True) -> None:
    """Check every API and save the result for the dashboard."""
    from ytgen.services.check import run_checks

    settings = get_settings()
    sf = _sessions(settings)
    with sf() as s:
        results = run_checks(settings, db=lambda: s)
        if save:
            settings_store.put_value(s, "health", results)
            s.commit()
    _echo(results)


@app.command()
def tick() -> None:
    """One scheduler pass: resume paused jobs, create new ones (auto mode), run them."""
    from ytgen.services.scheduler import tick as run_tick

    check(save=True)
    _echo(run_tick(build_context(get_settings())).__dict__)


@app.command()
def run(topic: str, fmt: str = typer.Option("short", "--format"), no_upload: bool = False) -> None:
    """Make one video now (foreground)."""
    from ytgen.services.pipeline import run_job

    ctx = build_context(get_settings())
    if no_upload:
        ctx = replace(ctx, overrides={"upload_targets": ""})
    with ctx.sessions() as s:
        job = jobs_repo.create(s, topic=topic, fmt=fmt, created_by=None, status=JobStatus.QUEUED)
        s.commit()
        job_id = job.id
    status = run_job(job_id, ctx)
    with ctx.sessions() as s:
        done = jobs_repo.get(s, job_id)
        assert done is not None
        _echo(
            {
                "id": job_id,
                "status": status,
                "error": done.error,
                "files": (done.artifacts or {}).get("files"),
                "pinned": done.pinned,
            }
        )


@app.command("list")
def list_jobs(limit: int = 20) -> None:
    settings = get_settings()
    with _sessions(settings)() as s:
        _echo(
            [
                {
                    "id": j.id,
                    "topic": j.topic,
                    "format": j.format,
                    "status": j.status,
                    "stage": j.stage,
                    "error": j.error,
                }
                for j in jobs_repo.list_for(s, None, limit)
            ]
        )


@app.command()
def suggest(niche: str = "", count: int = 10) -> None:
    """Ask the LLM for topic ideas and save them as suggestions."""
    from ytgen.services.pinning import choose
    from ytgen.stages.topics import suggest as suggest_ideas

    settings = get_settings()
    ctx = build_context(settings)
    with ctx.sessions() as s:
        pin = choose("llm", settings.llm_refs, {}, set(), lambda n: ctx.providers.configured("llm", n))
        ideas = suggest_ideas(
            ctx.providers.get("llm", pin),
            niche or settings.niche,
            count,
            topics_repo.norm_titles(s),
            settings.language,
        )
        for i in ideas:
            topics_repo.add(
                s,
                title=i.title,
                angle=i.angle,
                formats=list(i.formats),
                score=i.score,
                source=pin.provider,
                created_by=None,
            )
        s.commit()
    _echo([i.model_dump() for i in ideas])


@topics_app.command("list")
def topics_list(status: str = "") -> None:
    with _sessions(get_settings())() as s:
        _echo(
            [
                {"id": t.id, "title": t.title, "score": t.score, "status": t.status}
                for t in topics_repo.list_all(s, status or None)
            ]
        )


@topics_app.command("accept")
def topics_accept(ids: list[str]) -> None:
    with _sessions(get_settings())() as s:
        for topic_id in ids:
            if (t := topics_repo.get(s, topic_id)) is not None:
                t.status = "queued"
        s.commit()


@app.command()
def approve(job_id: str) -> None:
    """Make a private YouTube upload public."""
    from ytgen.providers.upload.youtube import YouTube

    settings = get_settings()
    with _sessions(settings)() as s:
        job = jobs_repo.get(s, job_id)
        if job is None or not job.youtube_id:
            raise typer.BadParameter("job has no YouTube video")
        YouTube(settings).set_public(job.youtube_id)
        job.status = JobStatus.PUBLISHED
        s.commit()


@app.command()
def retry(job_id: str) -> None:
    with _sessions(get_settings())() as s:
        jobs_repo.set_status(s, job_id, JobStatus.QUEUED)
        s.commit()


@app.command()
def auth(drive_only: bool = False) -> None:
    """One-time Google login in a browser; prints the token JSON for the YT_TOKEN_JSON secret."""
    from google_auth_oauthlib.flow import InstalledAppFlow

    from ytgen.providers.upload.google_oauth import client_info, scopes_for

    scopes = scopes_for(get_settings())
    scopes = scopes[-1:] if drive_only else scopes
    flow = InstalledAppFlow.from_client_config({"installed": client_info(get_settings())}, scopes)
    creds = flow.run_local_server(port=0, prompt="consent", access_type="offline")
    typer.echo(json.dumps({"refresh_token": creds.refresh_token, "scopes": scopes}))


def seed_users(s: Session, auth_admin: Any, people: list[tuple[str, str, str]]) -> dict[str, str]:
    """Create users in Neon Auth and give them roles here. Safe to run again."""
    from app.auth.permissions import DEFAULT_USER_PERMISSIONS
    from app.auth_admin import AuthAdminError

    result: dict[str, str] = {}
    for email, password, role in people:
        try:
            user_id = auth_admin.create_user(email, password, email.split("@")[0])
        except AuthAdminError:
            result[email] = (
                "exists in Neon Auth (will be admin on first sign-in)"
                if role == "admin"
                else "exists in Neon Auth (grant permissions in the dashboard)"
            )
            continue
        perms = [] if role == "admin" else list(DEFAULT_USER_PERMISSIONS)
        users_repo.upsert(s, user_id=user_id, email=email, role=role, permissions=perms)
        result[email] = "created"
    return result


@users_app.command("seed")
def users_seed(origin: str = "http://localhost:5173") -> None:
    """Create the admin (ADMIN_EMAIL/ADMIN_PASSWORD) and one user (USER_EMAIL/USER_PASSWORD) from env."""
    import os

    from app.auth_admin import NeonAuthAdmin

    settings = get_settings()
    if not settings.neon_auth_base_url:
        raise typer.BadParameter("NEON_AUTH_BASE_URL is not set")
    people = [
        (os.environ.get(f"{p}_EMAIL", ""), os.environ.get(f"{p}_PASSWORD", ""), role)
        for p, role in (("ADMIN", "admin"), ("USER", "user"))
    ]
    people = [p for p in people if p[0] and p[1]]
    with _sessions(settings)() as s:
        _echo(seed_users(s, NeonAuthAdmin(settings.neon_auth_base_url, origin), people))
        s.commit()


if __name__ == "__main__":
    app()
