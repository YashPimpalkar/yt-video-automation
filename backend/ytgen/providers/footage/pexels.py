from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

from ytgen.core.config import Settings
from ytgen.core.errors import ProviderError
from ytgen.core.models import ClipChoice, Pin
from ytgen.providers.http import client, raise_for_api, with_retries
from ytgen.providers.registry import register

SEARCH = "https://api.pexels.com/videos/search"
TARGET_SHORT_SIDE = 1080


def pick_clip(
    videos: list[dict[str, Any]], orientation: str, min_seconds: float, exclude: set[str]
) -> ClipChoice | None:
    """Best file in one pass: long enough > right orientation > short side closest to 1080 px."""
    best: tuple[tuple[bool, bool, int], ClipChoice] | None = None
    for video in videos:
        vid = str(video.get("id"))
        if vid in exclude:
            continue
        duration = float(video.get("duration") or 0)
        for f in video.get("video_files", []):
            w, h = f.get("width") or 0, f.get("height") or 0
            if not w or not h or f.get("file_type", "video/mp4") != "video/mp4":
                continue
            portrait = h > w
            score = (
                duration >= min_seconds,
                portrait == (orientation == "portrait"),
                -abs(min(w, h) - TARGET_SHORT_SIDE),
            )
            if best is None or score > best[0]:
                best = (score, ClipChoice(id=vid, url=f["link"], width=w, height=h, duration=duration))
    return best[1] if best else None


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

    def find_clip(self, query: str, orientation: str, min_seconds: float, exclude: set[str]) -> ClipChoice:
        words = query.split()
        for q in dict.fromkeys(
            [query, " ".join(words[:2]), words[0] if words else "", "abstract background"]
        ):
            if q and (choice := pick_clip(self._search(q, orientation), orientation, min_seconds, exclude)):
                return choice
        raise ProviderError("pexels", f"no clip for '{query}'")

    def download(self, choice: ClipChoice, out: Path) -> None:
        with client().stream("GET", choice.url) as resp:
            raise_for_api("pexels", resp)
            with out.open("wb") as fh:
                for chunk in resp.iter_bytes(1 << 20):
                    fh.write(chunk)


@register("footage", "pexels", configured=lambda s: bool(s.pexels_api_key))
def _factory(settings: Settings, pin: Pin) -> Pexels:
    assert settings.pexels_api_key
    return Pexels(settings.pexels_api_key)
