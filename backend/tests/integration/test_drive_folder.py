"""DRIVE_FOLDER_ID: Drive copies go into the user's own folder (needs the full `drive` OAuth scope, because
`drive.file` only reaches folders the app created). Without it, the app keeps its own `YTGen` folder."""

from __future__ import annotations

import json
from pathlib import Path

import httpx
import respx

from tests.integration.fakes import SCRIPT
from ytgen.core.config import Settings
from ytgen.core.models import Script
from ytgen.providers.upload import google_oauth
from ytgen.providers.upload.drive import ABOUT, API, UPLOAD, Drive

FOLDER = "1AbCdEfGhIjKlMnOpQrStUvWxYz012345"  # fake ID
CLIENT = json.dumps({"installed": {"client_id": "id", "client_secret": "secret"}})


def settings(folder: str | None, scopes: list[str]) -> Settings:
    token = json.dumps({"refresh_token": "r-folder-test", "scopes": scopes})
    return Settings(
        database_url="sqlite://", yt_client_secret_json=CLIENT, yt_token_json=token, drive_folder_id=folder
    )


def test_folder_link_is_reduced_to_its_id() -> None:
    url = f"https://drive.google.com/drive/folders/{FOLDER}?usp=sharing"
    assert settings(url, []).drive_folder_id == FOLDER
    assert settings(FOLDER, []).drive_folder_id == FOLDER
    assert settings("", []).drive_folder_id is None


def test_scopes_ask_full_drive_only_for_a_user_folder() -> None:
    assert google_oauth.scopes_for(settings(None, []))[-1].endswith("/drive.file")
    assert google_oauth.scopes_for(settings(FOLDER, []))[-1].endswith("/auth/drive")


def test_drive_counts_as_configured_with_either_scope() -> None:
    from ytgen.providers.upload.drive import drive_configured

    assert drive_configured(settings(None, ["https://www.googleapis.com/auth/drive.file"]))
    assert drive_configured(settings(FOLDER, ["https://www.googleapis.com/auth/drive"]))
    # A user folder with only drive.file would 404 on upload: report it as not configured.
    assert not drive_configured(settings(FOLDER, ["https://www.googleapis.com/auth/drive.file"]))
    assert not drive_configured(settings(None, ["https://www.googleapis.com/auth/youtube.upload"]))


@respx.mock
def test_upload_goes_into_the_configured_folder(tmp_path: Path) -> None:
    google_oauth._cache.clear()
    respx.post(google_oauth.TOKEN_URL).mock(
        return_value=httpx.Response(200, json={"access_token": "at", "expires_in": 3600})
    )
    search = respx.get(API).mock(return_value=httpx.Response(200, json={"files": []}))
    create = respx.post(API).mock(return_value=httpx.Response(200, json={"id": "video-folder"}))
    respx.post(UPLOAD).mock(
        return_value=httpx.Response(200, headers={"location": "https://upload.example/s"})
    )
    respx.put("https://upload.example/s").mock(return_value=httpx.Response(200, json={}))
    video = tmp_path / "final.mp4"
    video.write_bytes(b"mp4")

    s = settings(FOLDER, ["https://www.googleapis.com/auth/drive"])
    result = Drive(s).upload(video, None, Script.model_validate(SCRIPT), "private", None)

    assert result.ref == "video-folder"
    assert search.call_count == 1  # only the per-video folder; no "YTGen" root lookup
    assert f"'{FOLDER}' in parents" in search.calls.last.request.url.params["q"]
    assert json.loads(create.calls.last.request.content)["parents"] == [FOLDER]


@respx.mock
def test_storage_calls_find_update_download_and_quota(tmp_path: Path) -> None:
    google_oauth._cache.clear()
    respx.post(google_oauth.TOKEN_URL).mock(
        return_value=httpx.Response(200, json={"access_token": "at", "expires_in": 3600})
    )
    drive = Drive(settings(FOLDER, ["https://www.googleapis.com/auth/drive"]))

    respx.get(API).mock(return_value=httpx.Response(200, json={"files": [{"id": "file-1"}]}))
    assert drive.find("final.mp4", "parent-1") == "file-1"
    assert drive.folder("jobs", "parent-1", create=False) == "file-1"

    update = respx.patch(f"{UPLOAD}/file-1").mock(
        return_value=httpx.Response(200, headers={"location": "https://upload.example/u"})
    )
    respx.put("https://upload.example/u").mock(return_value=httpx.Response(200, json={"id": "file-1"}))
    src = tmp_path / "a.mp4"
    src.write_bytes(b"new")
    assert drive.put_file(src, "final.mp4", "parent-1", "video/mp4", "file-1") == "file-1"
    assert update.call_count == 1

    respx.get(f"{API}/file-1", params={"alt": "media"}).mock(
        return_value=httpx.Response(200, content=b"bytes")
    )
    out = tmp_path / "out.mp4"
    drive.download("file-1", out)
    assert out.read_bytes() == b"bytes"

    respx.get(ABOUT).mock(
        return_value=httpx.Response(200, json={"storageQuota": {"usage": "500", "limit": "16106127360"}})
    )
    assert drive.quota() == (500, 16106127360)


@respx.mock
def test_folder_lookup_without_create_returns_none() -> None:
    google_oauth._cache.clear()
    respx.post(google_oauth.TOKEN_URL).mock(
        return_value=httpx.Response(200, json={"access_token": "at", "expires_in": 3600})
    )
    respx.get(API).mock(return_value=httpx.Response(200, json={"files": []}))
    create = respx.post(API).mock(return_value=httpx.Response(200, json={"id": "x"}))
    drive = Drive(settings(FOLDER, ["https://www.googleapis.com/auth/drive"]))
    assert drive.folder("jobs", "p", create=False) is None and create.call_count == 0
