from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass, field

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

from app.auth.jwt import Claims, TokenError
from app.deps import (
    get_auth_admin,
    get_dispatcher,
    get_llm_pool,
    get_sessions,
    get_settings_dep,
    get_verifier,
)
from app.main import create_app
from tests.integration.fakes import Calls, FakeLLM
from ytgen.core.config import Settings
from ytgen.core.models import JobStatus, Pin
from ytgen.db.repositories import jobs as jobs_repo
from ytgen.db.repositories import topics as topics_repo

ADMIN = "admin@example.com"
LLM_POOL: dict[str, object] = {}
TOKENS = {
    "admin": Claims(sub="a1", email=ADMIN),
    "user": Claims(sub="u1", email="user@example.com"),
    "other": Claims(sub="u2", email="other@example.com"),
}


class DictPool(dict[str, object]):
    """Fake LLM pool: provider name -> fake LLM (the real pool builds the pinned model)."""

    def get_llm(self, pin: Pin) -> object:
        return self[pin.provider]


def verifier(token: str) -> Claims:
    if token not in TOKENS:
        raise TokenError("bad token")
    return TOKENS[token]


@dataclass
class Dispatcher:
    runs: list[str] = field(default_factory=list)

    def dispatch(self, reason: str) -> bool:
        self.runs.append(reason)
        return True


@dataclass
class AuthAdmin:
    created: list[str] = field(default_factory=list)

    def create_user(self, email: str, password: str, name: str) -> str:
        self.created.append(email)
        return f"id-{email}"


@pytest.fixture
def ctx(
    settings: Settings, session_factory: sessionmaker[Session]
) -> Iterator[tuple[TestClient, Dispatcher]]:
    settings = settings.model_copy(update={"admin_email": ADMIN})
    app = create_app()
    dispatcher, calls = Dispatcher(), Calls()
    app.dependency_overrides[get_settings_dep] = lambda: settings
    app.dependency_overrides[get_sessions] = lambda: session_factory
    app.dependency_overrides[get_verifier] = lambda: verifier
    app.dependency_overrides[get_dispatcher] = lambda: dispatcher
    app.dependency_overrides[get_auth_admin] = lambda: AuthAdmin()
    app.dependency_overrides[get_llm_pool] = lambda: DictPool(
        LLM_POOL.get("pool") or {"gemini": FakeLLM("gemini", calls)}
    )
    with TestClient(app) as client:
        yield client, dispatcher
    LLM_POOL.clear()


def h(who: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {who}"}


def grant(client: TestClient, user_id: str, perms: list[str]) -> None:
    r = client.patch(f"/api/users/{user_id}", json={"permissions": perms}, headers=h("admin"))
    assert r.status_code == 200, r.text


def test_requires_token(ctx: tuple[TestClient, Dispatcher]) -> None:
    client, _ = ctx
    assert client.get("/api/me").status_code == 401
    assert client.get("/api/me", headers=h("forged")).status_code == 401


def test_health_is_public(ctx: tuple[TestClient, Dispatcher]) -> None:
    assert ctx[0].get("/api/health").json()["ok"] is True


def test_admin_email_becomes_admin_with_all_permissions(ctx: tuple[TestClient, Dispatcher]) -> None:
    me = ctx[0].get("/api/me", headers=h("admin")).json()
    assert me["role"] == "admin" and "users.manage" in me["permissions"]


def test_new_user_starts_without_permissions(ctx: tuple[TestClient, Dispatcher]) -> None:
    client, _ = ctx
    me = client.get("/api/me", headers=h("user")).json()
    assert me["role"] == "user" and me["permissions"] == []
    assert client.get("/api/topics", headers=h("user")).status_code == 403


def test_admin_grants_permissions(ctx: tuple[TestClient, Dispatcher]) -> None:
    client, _ = ctx
    client.get("/api/me", headers=h("user"))
    grant(client, "u1", ["topics.view"])
    assert client.get("/api/topics", headers=h("user")).status_code == 200
    assert (
        client.patch("/api/users/u1", json={"permissions": ["users.manage"]}, headers=h("user")).status_code
        == 403
    )


def test_disabled_user_is_blocked(ctx: tuple[TestClient, Dispatcher]) -> None:
    client, _ = ctx
    client.get("/api/me", headers=h("user"))
    client.patch("/api/users/u1", json={"disabled": True}, headers=h("admin"))
    assert client.get("/api/me", headers=h("user")).status_code == 403


def test_admin_creates_user(ctx: tuple[TestClient, Dispatcher]) -> None:
    client, _ = ctx
    r = client.post(
        "/api/users",
        json={
            "email": "new@example.com",
            "password": "Str0ng-pass!",
            "name": "New",
            "permissions": ["topics.view"],
        },
        headers=h("admin"),
    )
    assert r.status_code == 201, r.text
    users = client.get("/api/users", headers=h("admin")).json()
    assert any(u["email"] == "new@example.com" and u["permissions"] == ["topics.view"] for u in users)


def test_users_see_only_their_jobs_admin_sees_all(
    ctx: tuple[TestClient, Dispatcher], session_factory: sessionmaker[Session]
) -> None:
    client, _ = ctx
    for who in ("user", "other"):
        client.get("/api/me", headers=h(who))
    with session_factory() as s:
        jobs_repo.create(s, topic="mine", fmt="short", created_by="u1", status=JobStatus.QUEUED)
        jobs_repo.create(s, topic="theirs", fmt="short", created_by="u2", status=JobStatus.QUEUED)
        s.commit()
    grant(client, "u1", ["topics.view"])
    mine = client.get("/api/jobs", headers=h("user")).json()
    assert [j["topic"] for j in mine] == ["mine"]
    assert len(client.get("/api/jobs", headers=h("admin")).json()) == 2


def test_script_generate_render_and_dispatch(ctx: tuple[TestClient, Dispatcher]) -> None:
    client, dispatcher = ctx
    client.get("/api/me", headers=h("user"))
    grant(client, "u1", ["script.generate"])
    r = client.post("/api/scripts", json={"topic": "Moon facts", "format": "short"}, headers=h("user"))
    assert r.status_code == 201, r.text
    job = r.json()
    assert job["status"] == "scripted" and job["script"]["title"]
    assert job["pinned"]["llm"]["provider"] == "gemini"

    assert client.post(f"/api/jobs/{job['id']}/render", headers=h("user")).status_code == 403
    grant(client, "u1", ["script.generate", "video.render"])
    r = client.post(f"/api/jobs/{job['id']}/render", headers=h("user"))
    assert r.status_code == 200 and r.json()["status"] == "queued"
    assert dispatcher.runs == [f"render {job['id']}"]


def test_cannot_act_on_someone_elses_job(
    ctx: tuple[TestClient, Dispatcher], session_factory: sessionmaker[Session]
) -> None:
    client, _ = ctx
    client.get("/api/me", headers=h("user"))
    with session_factory() as s:
        other = jobs_repo.create(s, topic="x", fmt="short", created_by="u2", status=JobStatus.SCRIPTED)
        s.commit()
    grant(client, "u1", ["video.render"])
    assert client.post(f"/api/jobs/{other.id}/render", headers=h("user")).status_code == 404


def test_topic_accept_needs_manage(
    ctx: tuple[TestClient, Dispatcher], session_factory: sessionmaker[Session]
) -> None:
    client, _ = ctx
    client.get("/api/me", headers=h("user"))
    with session_factory() as s:
        t = topics_repo.add(
            s, title="Black holes", angle="", formats=["short"], score=7, source="user", created_by="u1"
        )
        s.commit()
    grant(client, "u1", ["topics.view"])
    assert client.post(f"/api/topics/{t.id}/accept", headers=h("user")).status_code == 403
    r = client.post(f"/api/topics/{t.id}/accept", headers=h("admin"))
    assert r.status_code == 200 and r.json()["status"] == "queued"


def test_settings_admin_only(ctx: tuple[TestClient, Dispatcher]) -> None:
    client, _ = ctx
    assert client.put("/api/settings", json={"publish_mode": "auto"}, headers=h("user")).status_code == 403
    r = client.put("/api/settings", json={"publish_mode": "auto", "videos_per_day": 3}, headers=h("admin"))
    assert r.status_code == 200 and r.json()["publish_mode"] == "auto"


class DownLLM:
    def generate_json(self, prompt: str, schema: type) -> object:
        from ytgen.core.errors import ProviderError

        raise ProviderError("gemini", "HTTP 503: high demand", retryable=True)


def test_script_falls_back_to_next_model_when_first_is_down(ctx: tuple[TestClient, Dispatcher]) -> None:
    client, _ = ctx
    LLM_POOL["pool"] = {"gemini": DownLLM(), "groq": FakeLLM("groq", Calls())}
    r = client.post("/api/scripts", json={"topic": "Moon facts", "format": "short"}, headers=h("admin"))
    assert r.status_code == 201, r.text
    assert r.json()["pinned"]["llm"]["provider"] == "groq"


def test_provider_errors_are_502_json(ctx: tuple[TestClient, Dispatcher]) -> None:
    client, _ = ctx
    LLM_POOL["pool"] = {"gemini": DownLLM()}
    r = client.post("/api/scripts", json={"topic": "Moon facts", "format": "short"}, headers=h("admin"))
    assert r.status_code == 502
    assert "high demand" in r.json()["detail"]


def _job(session_factory: sessionmaker[Session], status: JobStatus, youtube_id: str | None = None) -> str:
    with session_factory() as s:
        job = jobs_repo.create(s, topic="x", fmt="short", created_by="u1", status=status)
        job.youtube_id = youtube_id
        s.commit()
        return job.id


def test_reject_deletes_the_private_upload(
    ctx: tuple[TestClient, Dispatcher],
    session_factory: sessionmaker[Session],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    from ytgen.providers.upload.youtube import YouTube

    deleted: list[str] = []
    monkeypatch.setattr(YouTube, "delete", lambda self, vid: deleted.append(vid))
    client, _ = ctx
    client.get("/api/me", headers=h("user"))
    job_id = _job(session_factory, JobStatus.AWAITING_APPROVAL, "vid1")
    assert client.post(f"/api/jobs/{job_id}/reject", headers=h("user")).status_code == 403
    grant(client, "u1", ["video.approve"])
    r = client.post(f"/api/jobs/{job_id}/reject", headers=h("user"))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "rejected" and r.json()["youtube_id"] is None
    assert deleted == ["vid1"]


def test_reject_rendered_video_needs_no_youtube_call(
    ctx: tuple[TestClient, Dispatcher], session_factory: sessionmaker[Session]
) -> None:
    client, _ = ctx
    job_id = _job(session_factory, JobStatus.RENDERED)
    r = client.post(f"/api/jobs/{job_id}/reject", headers=h("admin"))
    assert r.status_code == 200 and r.json()["status"] == "rejected"


def test_published_video_cannot_be_rejected(
    ctx: tuple[TestClient, Dispatcher], session_factory: sessionmaker[Session]
) -> None:
    client, _ = ctx
    job_id = _job(session_factory, JobStatus.PUBLISHED, "vid1")
    assert client.post(f"/api/jobs/{job_id}/reject", headers=h("admin")).status_code == 409


def _flags(session_factory: sessionmaker[Session], job_id: str) -> dict[str, object]:
    with session_factory() as s:
        job = jobs_repo.get(s, job_id)
        assert job is not None
        return dict((job.artifacts or {}).get("flags", {}))


def test_unlisted_queues_an_unlisted_upload_and_plain_upload_clears_it(
    ctx: tuple[TestClient, Dispatcher], session_factory: sessionmaker[Session]
) -> None:
    client, dispatcher = ctx
    job_id = _job(session_factory, JobStatus.RENDERED)
    r = client.post(f"/api/jobs/{job_id}/unlisted", headers=h("admin"))
    assert r.status_code == 200 and r.json()["status"] == "upload_queued"
    assert _flags(session_factory, job_id)["privacy"] == "unlisted"
    assert dispatcher.runs[-1] == f"upload {job_id}"
    with session_factory() as s:
        jobs_repo.set_status(s, job_id, JobStatus.UPLOAD_FAILED)
        s.commit()
    r = client.post(f"/api/jobs/{job_id}/upload", headers=h("admin"))
    assert r.status_code == 200 and "privacy" not in _flags(session_factory, job_id)


def test_quotas_for_any_signed_in_user(ctx: tuple[TestClient, Dispatcher]) -> None:
    client, _ = ctx
    assert client.get("/api/quotas").status_code == 401
    r = client.get("/api/quotas", headers=h("user"))
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["blocks"] == [] and body["youtube"]["upload_limit"] == 6
    assert body["storage"] == {"used_bytes": 0, "limit_bytes": None}  # STORAGE_LIMIT_GB unset: size only


def test_openapi_hides_the_auth_proxy(ctx: tuple[TestClient, Dispatcher]) -> None:
    # One route with six methods gave six identical operation IDs, which broke the generated frontend types.
    paths = ctx[0].get("/openapi.json").json()["paths"]
    assert not any(p.startswith("/neon-auth") for p in paths) and "/api/quotas" in paths


def test_story_scripts_can_be_generated(ctx: tuple[TestClient, Dispatcher]) -> None:
    client, _ = ctx
    r = client.post("/api/scripts", json={"topic": "A lost whale", "format": "story"}, headers=h("admin"))
    assert r.status_code == 201, r.text
    assert r.json()["format"] == "story"
