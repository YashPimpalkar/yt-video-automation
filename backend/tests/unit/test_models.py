import pytest
from pydantic import ValidationError

from ytgen.core.models import FORMAT_SPECS, Scene, Script, Stage, next_stage


def _scene(i: int) -> dict[str, str]:
    return {"narration": f"Line {i}.", "search_query": "city night", "on_screen_text": ""}


def test_script_trims_title_and_tags() -> None:
    s = Script.model_validate(
        {
            "title": "x" * 150,
            "description": "d",
            "tags": [f"t{i}" for i in range(30)],
            "hook": "h",
            "scenes": [_scene(i) for i in range(3)],
        }
    )
    assert len(s.title) == 100
    assert len(s.tags) == 15


def test_script_needs_three_scenes() -> None:
    with pytest.raises(ValidationError):
        Script.model_validate(
            {"title": "t", "description": "d", "tags": [], "hook": "h", "scenes": [_scene(0)]}
        )


def test_scene_rejects_empty_narration() -> None:
    with pytest.raises(ValidationError):
        Scene(narration="  ", search_query="q")


def test_stage_order() -> None:
    assert next_stage(Stage.SCRIPT) is Stage.VOICE
    assert next_stage(Stage.UPLOAD) is Stage.DONE
    assert next_stage(Stage.DONE) is Stage.DONE


def test_format_specs() -> None:
    assert (FORMAT_SPECS["short"].width, FORMAT_SPECS["short"].height) == (1080, 1920)
    assert FORMAT_SPECS["long"].orientation == "landscape"
