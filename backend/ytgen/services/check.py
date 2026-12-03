"""`ytgen check`: is every external service configured and reachable? The result feeds the dashboard."""

from __future__ import annotations

from collections.abc import Callable
from typing import Any

from sqlalchemy import text

from ytgen.core.config import Settings
from ytgen.providers.http import client
from ytgen.providers.upload.drive import drive_configured
from ytgen.providers.upload.google_oauth import access_token, has_scope

_FOOTAGE_KEYS = {"pixabay": "pixabay_api_key", "pexels": "pexels_api_key", "veo": "gemini_api_key"}


def _footage_configured(s: Settings) -> bool:
    key = _FOOTAGE_KEYS.get(s.footage_provider)
    return bool(key and getattr(s, key))


def configured_summary(s: Settings) -> dict[str, bool]:
    return {
        "gemini": bool(s.gemini_api_key),
        "groq": bool(s.groq_api_key),
        "nvidia": bool(s.nvidia_api_key),
        "footage": _footage_configured(s),
        "youtube": has_scope(s, "youtube.upload"),
        "drive": drive_configured(s),
        "storage": bool(s.aws_endpoint_url_s3),
        "auth": bool(s.neon_auth_jwks_url),
    }


def _get(url: str, headers: dict[str, str], params: dict[str, Any] | None = None) -> str:
    resp = client().get(url, headers=headers, params=params, timeout=20)
    return "ok" if resp.is_success else f"HTTP {resp.status_code}: {resp.text[:120]}"


def _checks(s: Settings) -> dict[str, Callable[[], str]]:
    checks: dict[str, Callable[[], str]] = {}
    if s.gemini_api_key:
        key = s.gemini_api_key
        checks["gemini"] = lambda: _get(
            "https://generativelanguage.googleapis.com/v1beta/models",
            {"x-goog-api-key": key},
            {"pageSize": 1},
        )
    if s.groq_api_key:
        gk = s.groq_api_key
        checks["groq"] = lambda: _get(
            "https://api.groq.com/openai/v1/models", {"Authorization": f"Bearer {gk}"}
        )
    if s.nvidia_api_key:
        nk = s.nvidia_api_key
        checks["nvidia"] = lambda: _get(
            "https://integrate.api.nvidia.com/v1/models", {"Authorization": f"Bearer {nk}"}
        )
    if s.pexels_api_key and s.footage_provider == "pexels":
        pk = s.pexels_api_key
        checks["pexels"] = lambda: _get(
            "https://api.pexels.com/videos/search", {"Authorization": pk}, {"query": "sky", "per_page": 1}
        )
    if s.pixabay_api_key and s.footage_provider == "pixabay":
        xk = s.pixabay_api_key
        checks["pixabay"] = lambda: _get(
            "https://pixabay.com/api/videos/", {}, {"key": xk, "q": "sky", "per_page": 3}
        )
    if has_scope(s, "youtube.upload") or drive_configured(s):
        checks["google"] = lambda: "ok" if access_token(s) else "no token"
    return checks


def run_checks(s: Settings, db: Callable[[], Any] | None = None) -> dict[str, dict[str, Any]]:
    results: dict[str, dict[str, Any]] = {
        name: {"ok": False, "detail": "not configured"}
        for name, on in configured_summary(s).items()
        if not on
    }
    checks = _checks(s)
    if db is not None:
        checks["database"] = lambda: "ok" if db().execute(text("select 1")).scalar() == 1 else "bad"
    for name, fn in checks.items():
        try:
            detail = fn()
        except Exception as e:
            detail = f"{type(e).__name__}: {e}"[:200]
        results[name] = {"ok": detail == "ok", "detail": detail}
    return results
