"""Shared stock-footage logic: providers only turn their API response into `Candidate`s."""

from __future__ import annotations

from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

from ytgen.core.models import ClipChoice
from ytgen.providers.http import client, raise_for_api

TARGET_SHORT_SIDE = 1080
# Bigger files slow downloads and uploads for no gain once scaled to 1080 p; a lighter rendition wins.
MAX_CLIP_BYTES = 40_000_000
FALLBACK_QUERY = "abstract background"


class Candidate(NamedTuple):
    id: str
    url: str
    width: int
    height: int
    duration: float
    size: int = 0  # bytes; 0 = unknown (Pexels doesn't say)


def best_clip(
    candidates: Iterable[Candidate], orientation: str, min_seconds: float, exclude: set[str]
) -> ClipChoice | None:
    """Best file in one pass: long enough > orientation > under the size cap > short side nearest 1080 px."""
    best: tuple[tuple[bool, bool, bool, int], Candidate] | None = None
    for c in candidates:
        if c.id in exclude or not c.url or not c.width or not c.height:
            continue
        score = (
            c.duration >= min_seconds,
            (c.height > c.width) == (orientation == "portrait"),
            c.size <= MAX_CLIP_BYTES,
            -abs(min(c.width, c.height) - TARGET_SHORT_SIDE),
        )
        if best is None or score > best[0]:
            best = (score, c)
    if best is None:
        return None
    c = best[1]
    return ClipChoice(id=c.id, url=c.url, width=c.width, height=c.height, duration=c.duration)


def query_variants(query: str, topic: str = "") -> list[str]:
    """The scene's query, its first two words, the video topic, then a generic fallback (no duplicates).
    No single-word query: one word alone ("ancient", "light") found off-topic clips."""
    words = query.split()
    return [q for q in dict.fromkeys([query, " ".join(words[:2]), topic.strip(), FALLBACK_QUERY]) if q]


def download(api: str, url: str, out: Path) -> None:
    with client().stream("GET", url) as resp:
        raise_for_api(api, resp)
        with out.open("wb") as fh:
            for chunk in resp.iter_bytes(1 << 20):
                fh.write(chunk)
