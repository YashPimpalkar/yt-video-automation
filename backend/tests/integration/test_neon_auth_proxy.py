"""/neon-auth/* forwards to Neon Auth without X-Forwarded-* headers (Neon answers INVALID_HOSTNAME to those,
and Vercel rewrites always add them), so the dashboard can sign in where DNS refuses *.neon.tech."""

from __future__ import annotations

import httpx
import respx
from fastapi.testclient import TestClient

from app.deps import get_settings_dep
from app.main import create_app
from ytgen.core.config import Settings

AUTH = "https://ep-x.neonauth.example.neon.tech/neondb/auth"
ORIGIN = "https://dash.example.app"


def client(settings: Settings) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_settings_dep] = lambda: settings.model_copy(
        update={"neon_auth_base_url": AUTH}
    )
    return TestClient(app)


@respx.mock
def test_forwards_body_origin_and_cookies_but_not_forwarded_headers(settings: Settings) -> None:
    route = respx.post("https://ep-x.neonauth.example.neon.tech/neondb/auth/sign-in/email").mock(
        return_value=httpx.Response(
            200,
            json={"ok": True},
            headers=[
                ("set-cookie", "a=1; Domain=neon.tech; Path=/; Secure; HttpOnly"),
                ("set-cookie", "b=2; Path=/"),
                ("set-auth-jwt", "jwt-value"),
            ],
        )
    )
    r = client(settings).post(
        "/neon-auth/neondb/auth/sign-in/email",
        json={"email": "a@example.com", "password": "x"},
        headers={"Origin": ORIGIN, "X-Forwarded-Host": "dash.example.app", "X-Forwarded-For": "1.2.3.4"},
    )
    assert r.status_code == 200 and r.json() == {"ok": True}
    sent = route.calls.last.request
    assert sent.headers["origin"] == ORIGIN
    assert sent.headers["host"] == "ep-x.neonauth.example.neon.tech"
    assert "x-forwarded-host" not in sent.headers and "x-forwarded-for" not in sent.headers
    assert b'"email"' in sent.content
    cookies = r.headers.get_list("set-cookie")
    # Domain stripped: the cookie stays on the dashboard's host.
    assert cookies == ["a=1; Path=/; Secure; HttpOnly", "b=2; Path=/"]
    assert r.headers["set-auth-jwt"] == "jwt-value"


@respx.mock
def test_passes_query_string_and_error_status(settings: Settings) -> None:
    respx.get("https://ep-x.neonauth.example.neon.tech/neondb/auth/get-session?x=1").mock(
        return_value=httpx.Response(401, json={"code": "UNAUTHORIZED"})
    )
    r = client(settings).get("/neon-auth/neondb/auth/get-session?x=1", headers={"Origin": ORIGIN})
    assert r.status_code == 401 and r.json() == {"code": "UNAUTHORIZED"}


def test_only_proxies_the_configured_auth_path(settings: Settings) -> None:
    assert client(settings).get("/neon-auth/other/path").status_code == 404


def test_503_when_auth_not_configured(settings: Settings) -> None:
    app = create_app()
    no_auth = settings.model_copy(update={"neon_auth_base_url": None})
    app.dependency_overrides[get_settings_dep] = lambda: no_auth
    assert TestClient(app).get("/neon-auth/neondb/auth/get-session").status_code == 503
