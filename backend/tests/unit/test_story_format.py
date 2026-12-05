"""Story mode: one continuing 5-10 minute story, landscape, every scene an AI image of the same characters."""

from __future__ import annotations

from ytgen.core.config import Settings
from ytgen.core.models import FORMAT_SPECS, Script
from ytgen.prompts import script_prompt


def test_story_is_a_landscape_five_to_ten_minute_format() -> None:
    spec = FORMAT_SPECS["story"]
    assert spec.orientation == "landscape" and (spec.width, spec.height) == (1920, 1080)
    assert 300 <= spec.target_seconds <= 600 and spec.min_scenes >= 30


def test_story_prompt_asks_for_one_story_and_a_character_sheet() -> None:
    p = script_prompt("A lighthouse keeper finds a lost whale", "story", "en")
    assert "A lighthouse keeper finds a lost whale" in p
    assert "5-10 minutes" in p and '"characters"' in p
    assert "beginning" in p.lower() and "ending" in p.lower()


def test_script_keeps_the_character_sheet_and_defaults_to_empty() -> None:
    base = {
        "title": "t",
        "description": "d",
        "hook": "h",
        "scenes": [{"narration": "n", "search_query": "q"}] * 3,
    }
    assert Script.model_validate(base).characters == ""
    assert Script.model_validate(base | {"characters": "Mira"}).characters == "Mira"


def test_storage_defaults_to_drive() -> None:
    assert Settings(database_url="sqlite://").storage == "drive"
