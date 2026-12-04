"""Pexels video search (needs PEXELS_API_KEY; Pexels paused new keys in 2026-12)."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ytgen.core.config import Settings
from ytgen.core.errors import ProviderError
from ytgen.core.models import ClipChoice, Pin
from ytgen.providers.footage.common import (
    FALLBACK_QUERY,
    Candidate,
    best_clip,
    clip_keywords,
    download,
    query_variants,
)
from ytgen.providers.http import client, raise_for_api, with_retries
from ytgen.providers.registry import register

SEARCH = "https://api.pexels.com/videos/search"


def candidates(videos: list[dict[str, Any]]) -> list[Candidate]:
    return [
        Candidate(
            str(v.get("id")),
            f.get("link") or "",
            f.get("width") or 0,
            f.get("height") or 0,
            float(v.get("duration") or 0),
            tags=str(v.get("url") or "").rstrip("/").rsplit("/", 1)[-1].replace("-", " "),  # page slug
        )
        for v in videos
        for f in v.get("video_files", [])
        if f.get("file_type", "video/mp4") == "video/mp4"
    ]


def pick_clip(
    videos: list[dict[str, Any]],
    orientation: str,
    min_seconds: float,
    exclude: set[str],
    keywords: set[str] | None = None,
    subject: set[str] | None = None,
) -> ClipChoice | None:
    return best_clip(candidates(videos), orientation, min_seconds, exclude, keywords, subject)


@dataclass
class Pexels:
    api_key: str

    def _search(self, query: str, orientation: str) -> list[dict[str, Any]]:
        def call() -> list[dict[str, Any]]:
            resp = client().get(
                SEARCH,
                params={"query": query, "orientation": orientation, "per_page": 15},
                headers={"Authorization": self.api_key},
            )
            raise_for_api("pexels", resp)
            return list(resp.json().get("videos", []))

        return with_retries(call)

    def find_clip(
        self, query: str, orientation: str, min_seconds: float, exclude: set[str], topic: str = ""
    ) -> ClipChoice:
        for q in query_variants(query, topic):
            keywords = None if q == FALLBACK_QUERY else clip_keywords(query, topic)
            subject = None if q == FALLBACK_QUERY else clip_keywords(topic)
            if choice := pick_clip(
                self._search(q, orientation), orientation, min_seconds, exclude, keywords, subject
            ):
                return choice.model_copy(update={"generic": keywords is None})
        raise ProviderError("pexels", f"no clip for '{query}'")

    def download(self, choice: ClipChoice, out: Path) -> None:
        download("pexels", choice.url, out)


@register("footage", "pexels", configured=lambda s: bool(s.pexels_api_key))
def _factory(settings: Settings, pin: Pin) -> Pexels:
    assert settings.pexels_api_key
    return Pexels(settings.pexels_api_key)
