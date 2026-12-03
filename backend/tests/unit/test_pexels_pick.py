from typing import Any

from ytgen.providers.footage.pexels import pick_clip


def _video(vid: int, duration: int, files: list[tuple[int, int]]) -> dict[str, Any]:
    return {
        "id": vid,
        "duration": duration,
        "video_files": [
            {"link": f"https://v/{vid}/{w}x{h}.mp4", "width": w, "height": h, "file_type": "video/mp4"}
            for w, h in files
        ],
    }


def test_prefers_matching_orientation_long_enough_and_near_1080() -> None:
    videos = [
        _video(1, 3, [(1080, 1920)]),  # too short
        _video(2, 10, [(1920, 1080)]),  # wrong orientation
        _video(3, 12, [(2160, 3840), (1080, 1920), (540, 960)]),
    ]
    choice = pick_clip(videos, orientation="portrait", min_seconds=5, exclude=set())
    assert choice is not None
    assert (choice.id, choice.width, choice.height) == ("3", 1080, 1920)


def test_excluded_ids_are_skipped_and_fallback_to_short_clip() -> None:
    videos = [_video(3, 12, [(1080, 1920)]), _video(4, 3, [(1080, 1920)])]
    choice = pick_clip(videos, orientation="portrait", min_seconds=5, exclude={"3"})
    assert choice is not None and choice.id == "4"


def test_none_when_nothing_usable() -> None:
    assert pick_clip([], orientation="landscape", min_seconds=5, exclude=set()) is None
