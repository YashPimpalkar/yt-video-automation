from typing import Any

from ytgen.providers.footage.pixabay import candidates


def _hit(vid: int, duration: int, sizes: dict[str, tuple[int, int]]) -> dict[str, Any]:
    return {
        "id": vid,
        "duration": duration,
        "videos": {
            name: {"url": f"https://cdn/{vid}/{name}.mp4" if w else "", "width": w, "height": h}
            for name, (w, h) in sizes.items()
        },
    }


def test_candidates_flatten_renditions_and_drop_empty_ones() -> None:
    hits = [_hit(9, 14, {"large": (0, 0), "medium": (1920, 1080), "small": (1280, 720)})]
    out = candidates(hits)
    assert [(c.id, c.url, c.width, c.height, c.duration) for c in out] == [
        ("9", "https://cdn/9/medium.mp4", 1920, 1080, 14.0),
        ("9", "https://cdn/9/small.mp4", 1280, 720, 14.0),
    ]


def test_candidates_tolerate_missing_fields() -> None:
    assert candidates([{"id": 1}, {"id": 2, "videos": {"tiny": None}}]) == []
