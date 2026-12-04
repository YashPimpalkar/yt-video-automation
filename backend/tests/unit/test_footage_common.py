from ytgen.providers.footage.common import Candidate, best_clip, clip_keywords, query_variants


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


def test_best_clip_prefers_clips_whose_tags_match_the_query() -> None:
    # Clips were picked on length/size only, so a well-shot off-topic clip beat an on-topic one.
    off = Candidate("1", "u1", 1080, 1920, 20, 1, tags="city, traffic, night")
    on = Candidate("2", "u2", 1920, 1080, 4, 1, tags="octopus, sea, underwater")
    keywords = clip_keywords("octopus changing colour", "Octopus Color Change")
    choice = best_clip([off, on], orientation="portrait", min_seconds=8, exclude=set(), keywords=keywords)
    assert choice is not None and choice.id == "2"


def test_best_clip_skips_untagged_matches_when_keywords_given() -> None:
    off = Candidate("1", "u1", 1080, 1920, 20, 1, tags="city, traffic")
    assert best_clip([off], "portrait", 5, set(), keywords=clip_keywords("moon orbit", "")) is None


def test_clip_keywords_ignore_small_words_and_plurals() -> None:
    assert clip_keywords("the moons of earth", "Why Earth") == {"moon", "earth"}


def test_clip_must_show_the_video_subject_not_just_a_scene_word() -> None:
    # "skin cells" for an octopus video matched a spa clip tagged "skin": a clip must share a topic word too.
    spa = Candidate("1", "u1", 1080, 1920, 20, 1, tags="woman, skin, spa, bathrobe")
    octo = Candidate("2", "u2", 1080, 1920, 20, 1, tags="octopus, skin, reef")
    kw = clip_keywords("octopus skin cells")
    subject = clip_keywords("Octopus")
    assert best_clip([spa], "portrait", 5, set(), keywords=kw, subject=subject) is None
    choice = best_clip([spa, octo], "portrait", 5, set(), keywords=kw, subject=subject)
    assert choice is not None and choice.id == "2"
