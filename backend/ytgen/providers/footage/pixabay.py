"""Pixabay video search (free key: pixabay.com/api/docs, shown when logged in).

The API takes the key as a query parameter, so request URLs must never be logged (see cli.setup_logging).
No orientation filter exists for videos; `best_clip` prefers the right orientation from the results instead.
Limit: 100 requests / 60 s per key → 429 is handled as a quota pause.
"""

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

SEARCH = "https://pixabay.com/api/videos/"
RENDITIONS = ("large", "medium", "small", "tiny")


def candidates(hits: list[dict[str, Any]]) -> list[Candidate]:
    out: list[Candidate] = []
    for hit in hits:
        videos = hit.get("videos") or {}
        for name in RENDITIONS:
            f = videos.get(name) or {}
            if f.get("url") and f.get("width") and f.get("height"):
                out.append(
                    Candidate(
                        str(hit.get("id")),
                        f["url"],
                        f["width"],
                        f["height"],
                        float(hit.get("duration") or 0),
                        int(f.get("size") or 0),
                        str(hit.get("tags") or ""),
                    )
                )
    return out


@dataclass
class Pixabay:
    api_key: str

    def _search(self, query: str) -> list[dict[str, Any]]:
        def call() -> list[dict[str, Any]]:
            resp = client().get(
                SEARCH,
                params={"key": self.api_key, "q": query[:100], "per_page": 20, "safesearch": "true"},
            )
            raise_for_api("pixabay", resp)
            return list(resp.json().get("hits", []))

        return with_retries(call)

    def find_clip(
        self, query: str, orientation: str, min_seconds: float, exclude: set[str], topic: str = ""
    ) -> ClipChoice:
        for q in query_variants(query, topic):
            keywords = None if q == FALLBACK_QUERY else clip_keywords(query, topic)
            subject = None if q == FALLBACK_QUERY else clip_keywords(topic)
            found = candidates(self._search(q))
            if choice := best_clip(found, orientation, min_seconds, exclude, keywords, subject):
                return choice.model_copy(update={"generic": keywords is None})
        raise ProviderError("pixabay", f"no clip for '{query}'")

    def download(self, choice: ClipChoice, out: Path) -> None:
        download("pixabay", choice.url, out)


@register("footage", "pixabay", configured=lambda s: bool(s.pixabay_api_key))
def _factory(settings: Settings, pin: Pin) -> Pixabay:
    assert settings.pixabay_api_key
    return Pixabay(settings.pixabay_api_key)
