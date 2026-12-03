from ytgen.providers.footage.common import Candidate, best_clip, query_variants


def test_best_clip_prefers_long_enough_then_orientation_then_near_1080() -> None:
    cands = [
        Candidate("1", "u1", 1080, 1920, 3),  # too short
        Candidate("2", "u2", 1920, 1080, 10),  # wrong orientation
        Candidate("3", "u3", 2160, 3840, 12),
        Candidate("3", "u3b", 1080, 1920, 12),
    ]
    choice = best_clip(cands, orientation="portrait", min_seconds=5, exclude=set())
    assert choice is not None
    assert (choice.id, choice.url) == ("3", "u3b")


def test_best_clip_skips_excluded_and_unusable() -> None:
    cands = [
        Candidate("3", "u3", 1080, 1920, 12),
        Candidate("4", "", 1080, 1920, 12),
        Candidate("5", "u5", 0, 0, 9),
    ]
    assert best_clip(cands, orientation="portrait", min_seconds=5, exclude={"3"}) is None


def test_query_variants_broaden_and_dedupe() -> None:
    assert query_variants("astronaut moon surface") == [
        "astronaut moon surface",
        "astronaut moon",
        "abstract background",
    ]
    assert query_variants("sky") == ["sky", "abstract background"]
    assert query_variants("") == ["abstract background"]


def test_best_clip_prefers_files_under_the_size_cap() -> None:
    cands = [
        Candidate("1", "big-1080", 1920, 1080, 30, size=143_000_000),
        Candidate("1", "ok-720", 1280, 720, 30, size=30_000_000),
    ]
    choice = best_clip(cands, orientation="landscape", min_seconds=5, exclude=set())
    assert choice is not None and choice.url == "ok-720"


def test_unknown_size_counts_as_fine() -> None:
    cands = [
        Candidate("1", "unknown-1080", 1920, 1080, 30),
        Candidate("1", "small-720", 1280, 720, 30, size=5),
    ]
    choice = best_clip(cands, orientation="landscape", min_seconds=5, exclude=set())
    assert choice is not None and choice.url == "unknown-1080"


def test_query_variants_use_the_video_topic_before_generic_fallbacks() -> None:
    # Single words and "abstract background" gave off-topic clips; the topic keeps footage on subject.
    assert query_variants("roman aqueduct arches", topic="Roman engineering") == [
        "roman aqueduct arches",
        "roman aqueduct",
        "Roman engineering",
        "abstract background",
    ]
