from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from ytgen.core.config import Settings
from ytgen.core.errors import ProviderError, QuotaExhausted, UploadFailed
from ytgen.core.models import Pin, Script, UploadResult
from ytgen.providers.http import client, raise_for_api
from ytgen.providers.registry import register
from ytgen.providers.upload.google_oauth import access_token, has_scope

UPLOAD = "https://www.googleapis.com/upload/youtube/v3"
API = "https://www.googleapis.com/youtube/v3"


def video_body(script: Script, privacy: str, publish_at: datetime | None, synthetic: bool) -> dict[str, Any]:
    status: dict[str, Any] = {
        "privacyStatus": privacy,
        "selfDeclaredMadeForKids": False,
        "containsSyntheticMedia": synthetic,
    }
    if publish_at is not None:
        status |= {"privacyStatus": "private", "publishAt": publish_at.isoformat().replace("+00:00", "Z")}
    return {
        "snippet": {
            "title": script.title,
            "description": script.description,
            "tags": script.tags,
            "categoryId": "27",
        },  # Education
        "status": status,
    }


@dataclass
class YouTube:
    settings: Settings

    def _headers(self) -> dict[str, str]:
        return {"Authorization": f"Bearer {access_token(self.settings)}"}

    def upload(
        self, video: Path, thumbnail: Path | None, script: Script, privacy: str, publish_at: datetime | None
    ) -> UploadResult:
        try:
            video_id = self._upload_video(
                video, video_body(script, privacy, publish_at, self.settings.synthetic_media)
            )
        except ProviderError as e:
            raise UploadFailed("youtube", str(e)) from e
        if thumbnail is not None:
            try:  # custom thumbnails need a verified channel; a failure here must not fail the upload
                with thumbnail.open("rb") as fh:
                    resp = client().post(
                        f"{UPLOAD}/thumbnails/set",
                        params={"videoId": video_id},
                        content=fh.read(),
                        headers=self._headers() | {"Content-Type": "image/jpeg"},
                    )
                raise_for_api("youtube", resp)
            except (ProviderError, QuotaExhausted):
                pass
        return UploadResult(target="youtube", ref=video_id, url=f"https://youtu.be/{video_id}")

    def _upload_video(self, video: Path, body: dict[str, Any]) -> str:
        size = video.stat().st_size
        init = client().post(
            f"{UPLOAD}/videos",
            params={"uploadType": "resumable", "part": "snippet,status"},
            json=body,
            headers=self._headers()
            | {"X-Upload-Content-Type": "video/mp4", "X-Upload-Content-Length": str(size)},
        )
        raise_for_api("youtube", init)
        with video.open("rb") as fh:  # streamed: the file is never loaded into memory
            resp = client().put(
                init.headers["location"],
                content=fh,
                headers={"Content-Type": "video/mp4", "Content-Length": str(size)},
            )
        raise_for_api("youtube", resp)
        return str(resp.json()["id"])

    def set_public(self, video_id: str) -> None:
        resp = client().put(
            f"{API}/videos",
            params={"part": "status"},
            headers=self._headers(),
            json={"id": video_id, "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False}},
        )
        raise_for_api("youtube", resp)

    def delete(self, video_id: str) -> None:
        resp = client().delete(f"{API}/videos", params={"id": video_id}, headers=self._headers())
        if resp.status_code != 404:  # already gone is fine
            raise_for_api("youtube", resp)


@register("upload", "youtube", configured=lambda s: has_scope(s, "youtube.upload"))
def _factory(settings: Settings, pin: Pin) -> YouTube:
    return YouTube(settings)
