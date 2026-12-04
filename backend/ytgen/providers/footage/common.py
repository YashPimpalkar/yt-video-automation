"""Shared stock-footage logic: providers only turn their API response into `Candidate`s."""

from __future__ import annotations

import re
from collections.abc import Iterable
from pathlib import Path
from typing import NamedTuple

from ytgen.core.models import ClipChoice
from ytgen.providers.http import client, raise_for_api

TARGET_SHORT_SIDE = 1080
# Bigger files slow downloads and uploads for no gain once scaled to 1080 p; a lighter rendition wins.
MAX_CLIP_BYTES = 40_000_000
FALLBACK_QUERY = "abstract background"
_STOP = frozenset(
    {
        "the",
        "and",
        "for",
        "with",
        "from",
        "that",
        "this",
        "what",
        "why",
        "how",
        "are",
        "was",
        "its",
        "into",
        "over",
        "under",
        "about",
        "your",
        "you",
        "our",
        "they",
        "them",
        "their",
        "than",
        "then",
        "when",
        "where",
        "which",
        "who",
        "will",
        "can",
        "does",
        "did",
        "has",
        "have",
        "had",
        "not",
        "but",
        "all",
        "any",
        "one",
        "two",
        "very",
    }
)


def _norm(word: str) -> str:
    return word[:-1] if len(word) > 3 and word.endswith("s") and not word.endswith("ss") else word


def clip_keywords(*texts: str) -> set[str]:
    """Words a clip's tags should share with the scene query or video topic (no small words, no plurals)."""
    return {
        _norm(w) for t in texts for w in re.findall(r"[a-z]+", t.lower()) if len(w) >= 3 and w not in _STOP
    }


class Candidate(NamedTuple):
    id: str
    url: str
    width: int
    height: int
    duration: float
    size: int = 0  # bytes; 0 = unknown (Pexels doesn't say)
    tags: str = ""  # words describing the clip (Pixabay tags, Pexels page slug)


def best_clip(
    candidates: Iterable[Candidate],
    orientation: str,
    min_seconds: float,
    exclude: set[str],
    keywords: set[str] | None = None,
    subject: set[str] | None = None,
) -> ClipChoice | None:
    """Best file in one pass: most tags matching `keywords` > long enough > orientation > under the size cap >
    short side nearest 1080 px. With keywords, a clip matching none of them is never picked; with subject (the
    video topic's words), a clip must also share one of those, so a scene word alone ("skin") can't pick a
    spa clip."""
    best: tuple[tuple[int, bool, bool, bool, int], Candidate] | None = None
    for c in candidates:
        if c.id in exclude or not c.url or not c.width or not c.height:
            continue
        tags = clip_keywords(c.tags)
        relevance = len(keywords & tags) if keywords else 0
        if (keywords and not relevance) or (subject and not subject & tags):
            continue  # off topic: shares no word with the scene, or doesn't show the video's subject
        score = (
            relevance,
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
