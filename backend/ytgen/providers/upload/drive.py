"""Google Drive: the upload target (MP4, thumbnail and metadata.json in <root>/<date>-<slug>/) and the file
calls `services/drive_storage.py` uses to keep work files in Drive.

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
ABOUT = "https://www.googleapis.com/drive/v3/about"
FOLDER = "application/vnd.google-apps.folder"


def slug(text: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")[:60] or "video"


@dataclass
class Drive:
    settings: Settings

    def _h(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {access_token(self.settings)}"}

    def _search(self, q: str) -> str | None:
        found = client().get(API, params={"q": q, "fields": "files(id)"}, headers=self._h())
        raise_for_api("drive", found)
        files = found.json().get("files")
        return str(files[0]["id"]) if files else None

    def folder(self, name: str, parent: str | None, create: bool = True) -> str | None:
        q = f"name = '{name}' and mimeType = '{FOLDER}' and trashed = false"
        if parent:
            q += f" and '{parent}' in parents"
        if (found := self._search(q)) or not create:
            return found
        meta = {"name": name, "mimeType": FOLDER} | ({"parents": [parent]} if parent else {})
        created = client().post(API, json=meta, headers=self._h())
        raise_for_api("drive", created)
        return str(created.json()["id"])

    def find(self, name: str, parent: str) -> str | None:
        return self._search(f"name = '{name}' and '{parent}' in parents and trashed = false")

    def put_file(self, path: Path, name: str, parent: str, mime: str, file_id: str | None = None) -> str:
        """Upload a new file, or new content for `file_id` (so a re-saved work file isn't duplicated)."""
        headers = self._h() | {"X-Upload-Content-Type": mime}
        if file_id:
            init = client().patch(
                f"{UPLOAD}/{file_id}", params={"uploadType": "resumable"}, json={}, headers=headers
            )
        else:
            meta = {"name": name, "parents": [parent]}
            init = client().post(UPLOAD, params={"uploadType": "resumable"}, json=meta, headers=headers)
        raise_for_api("drive", init)
        with path.open("rb") as fh:
            resp = client().put(init.headers["location"], content=fh, headers={"Content-Type": mime})
        raise_for_api("drive", resp)
        return str(resp.json().get("id") or file_id or "")

    def download(self, file_id: str, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with client().stream("GET", f"{API}/{file_id}", params={"alt": "media"}, headers=self._h()) as resp:
            if resp.status_code >= 400:
                resp.read()
                raise_for_api("drive", resp)
            with path.open("wb") as fh:
                for chunk in resp.iter_bytes():
                    fh.write(chunk)

    def quota(self) -> tuple[int, int | None]:
        """Bytes used by the whole Google account and its limit (None = unlimited)."""
        resp = client().get(ABOUT, params={"fields": "storageQuota"}, headers=self._h())
        raise_for_api("drive", resp)
        q = resp.json()["storageQuota"]
        return int(q.get("usage", 0)), int(q["limit"]) if q.get("limit") else None

    def root(self) -> str:
        return self.settings.drive_folder_id or str(self.folder("YTGen", None))

    def upload(
        self, video: Path, thumbnail: Path | None, script: Script, privacy: str, publish_at: datetime | None
    ) -> UploadResult:
        try:
            folder = str(self.folder(f"{datetime.now(UTC):%Y-%m-%d}-{slug(script.title)}", self.root()))
            meta = video.with_name("metadata.json")
            meta.write_text(json.dumps(script.model_dump(), indent=2, ensure_ascii=False), encoding="utf-8")
            self.put_file(video, "video.mp4", folder, "video/mp4")
            self.put_file(meta, "metadata.json", folder, "application/json")
            if thumbnail is not None:
                self.put_file(thumbnail, "thumbnail.jpg", folder, "image/jpeg")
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
