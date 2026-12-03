"""Google OAuth access tokens from a stored refresh token (one login covers YouTube + Drive)."""

from __future__ import annotations

import json
import time
from typing import Any

from ytgen.core.config import Settings
from ytgen.core.errors import NotConfigured, UploadFailed
from ytgen.providers.http import client

TOKEN_URL = "https://oauth2.googleapis.com/token"  # noqa: S105 - a URL, not a secret
DRIVE_FILE = "https://www.googleapis.com/auth/drive.file"  # only files/folders this app created
DRIVE_FULL = "https://www.googleapis.com/auth/drive"  # needed to write into a user's own folder
SCOPES = [
    "https://www.googleapis.com/auth/youtube.upload",
    "https://www.googleapis.com/auth/youtube",
    DRIVE_FILE,
]


def scopes_for(settings: Settings) -> list[str]:
    """OAuth scopes to request: full Drive only when DRIVE_FOLDER_ID points at the user's own folder."""
    return [*SCOPES[:-1], DRIVE_FULL if settings.drive_folder_id else DRIVE_FILE]


_cache: dict[str, tuple[str, float]] = {}


def client_info(settings: Settings) -> dict[str, Any]:
    if not settings.yt_client_secret_json:
        raise NotConfigured("YT_CLIENT_SECRET_JSON")
    data: dict[str, Any] = json.loads(settings.yt_client_secret_json)
    return dict(data.get("installed") or data.get("web") or data)


def token_info(settings: Settings) -> dict[str, Any]:
    if not settings.yt_token_json:
        raise NotConfigured("YT_TOKEN_JSON")
    return dict(json.loads(settings.yt_token_json))


def has_scope(settings: Settings, scope_suffix: str) -> bool:
    try:
        info = token_info(settings)
        client_info(settings)
    except (NotConfigured, ValueError):
        return False
    scopes = info.get("scopes") or str(info.get("scope", "")).split()
    return not scopes or any(str(s).endswith(scope_suffix) for s in scopes)


def access_token(settings: Settings) -> str:
    refresh = str(token_info(settings)["refresh_token"])
    cached = _cache.get(refresh)
    if cached and cached[1] > time.time() + 60:
        return cached[0]
    info = client_info(settings)
    resp = client().post(
        TOKEN_URL,
        data={
            "client_id": info["client_id"],
            "client_secret": info["client_secret"],
            "refresh_token": refresh,
            "grant_type": "refresh_token",
        },
    )
    if not resp.is_success:
        raise UploadFailed("google", f"token refresh failed: {resp.text[:200]}")
    body = resp.json()
    _cache[refresh] = (body["access_token"], time.time() + float(body.get("expires_in", 3600)))
    return str(body["access_token"])
