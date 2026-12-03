"""Google Drive fallback: MP4, thumbnail and metadata.json in <root>/<date>-<slug>/.

Root is DRIVE_FOLDER_ID (the user's folder; needs scope `drive`) or else the app's own `YTGen` folder
(scope `drive.file`, which can't see folders the app didn't create)."""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from ytgen.core.config import Settings
from ytgen.core.errors import ProviderError, UploadFailed
from ytgen.core.models import Pin, Script, UploadResult
from ytgen.providers.http import client, raise_for_api
from ytgen.providers.registry import register
from ytgen.providers.upload.google_oauth import access_token, has_scope

API = "https://www.googleapis.com/drive/v3/files"
UPLOAD = "https://www.googleapis.com/upload/drive/v3/files"
FOLDER = "application/vnd.google-apps.folder"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "video"


@dataclass
class Drive:
    settings: Settings

    def _h(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {access_token(self.settings)}"}

    def _folder(self, name: str, parent: str | None) -> str:
        q = f"name = '{name}' and mimeType = '{FOLDER}' and trashed = false"
        if parent:
            q += f" and '{parent}' in parents"
        found = client().get(API, params={"q": q, "fields": "files(id)"}, headers=self._h())
        raise_for_api("drive", found)
        if files := found.json().get("files"):
            return str(files[0]["id"])
        meta = {"name": name, "mimeType": FOLDER} | ({"parents": [parent]} if parent else {})
        created = client().post(API, json=meta, headers=self._h())
        raise_for_api("drive", created)
        return str(created.json()["id"])

    def _put(self, path: Path, name: str, parent: str, mime: str) -> None:
        init = client().post(
            UPLOAD,
            params={"uploadType": "resumable"},
            json={"name": name, "parents": [parent]},
            headers=self._h() | {"X-Upload-Content-Type": mime},
        )
        raise_for_api("drive", init)
        with path.open("rb") as fh:
            resp = client().put(init.headers["location"], content=fh, headers={"Content-Type": mime})
        raise_for_api("drive", resp)

    def upload(
        self, video: Path, thumbnail: Path | None, script: Script, privacy: str, publish_at: datetime | None
    ) -> UploadResult:
        try:
            root = self.settings.drive_folder_id or self._folder("YTGen", None)
            folder = self._folder(f"{datetime.now(UTC):%Y-%m-%d}-{slug(script.title)}", root)
            meta = video.with_name("metadata.json")
            meta.write_text(json.dumps(script.model_dump(), indent=2, ensure_ascii=False), encoding="utf-8")
            self._put(video, "video.mp4", folder, "video/mp4")
            self._put(meta, "metadata.json", folder, "application/json")
            if thumbnail is not None:
                self._put(thumbnail, "thumbnail.jpg", folder, "image/jpeg")
        except ProviderError as e:
            raise UploadFailed("drive", str(e)) from e
        return UploadResult(
            target="drive", ref=folder, url=f"https://drive.google.com/drive/folders/{folder}"
        )


def drive_configured(s: Settings) -> bool:
    if s.drive_folder_id:
        return has_scope(s, "/auth/drive")
    return has_scope(s, "drive.file") or has_scope(s, "/auth/drive")


@register("upload", "drive", configured=drive_configured)
def _factory(settings: Settings, pin: Pin) -> Drive:
    return Drive(settings)
