"""Story consistency: Cloudflare FLUX.2 [klein] 4B draws each scene from reference images (the setting and up
to 3 characters), the script carries a cast, a setting, each scene's cast and the trailer scenes."""

from __future__ import annotations

import base64
from pathlib import Path

import httpx
import pytest
import respx

from ytgen.core.config import Settings
from ytgen.core.errors import ContentFlagged, ProviderError
from ytgen.core.models import Pin, Script
from ytgen.media.ffmpeg import build_image_clip_cmd
from ytgen.prompts import script_prompt
from ytgen.providers import registry
from ytgen.services.image_chain import ImageChain

ACCOUNT = "acc123"
KLEIN = "@cf/black-forest-labs/flux-2-klein-4b"
URL = f"https://api.cloudflare.com/client/v4/accounts/{ACCOUNT}/ai/run/{KLEIN}"


def _klein() -> object:
    registry.load_all()
    s = Settings(database_url="sqlite://", cloudflare_account_id=ACCOUNT, cloudflare_api_token="cf-test")
    return registry.create("ref_image", Pin(provider="cloudflare", model=KLEIN), s)


@respx.mock
def test_klein_sends_reference_images_size_and_seed_as_multipart(tmp_path: Path) -> None:
    route = respx.post(URL).mock(
        return_value=httpx.Response(200, json={"result": {"image": base64.b64encode(b"png").decode()}})
    )
    refs = [tmp_path / "shop.png", tmp_path / "maya.png"]
    for p in refs:
        p.write_bytes(b"ref")
    out = tmp_path / "scene.png"
    _klein().generate("Maya at the counter", refs, out, width=1024, height=512, seed=7)  # type: ignore[attr-defined]
    assert out.read_bytes() == b"png"
    body = route.calls.last.request.content
    for part in (b'name="input_image_0"', b'name="input_image_1"', b'name="width"', b'name="seed"'):
        assert part in body
    assert b'name="input_image_2"' not in body and b"Maya at the counter" in body


@respx.mock
def test_a_flagged_output_raises_content_flagged(tmp_path: Path) -> None:
    respx.post(URL).mock(
        return_value=httpx.Response(
            400, json={"errors": [{"message": "AiError: Your output has been flagged.", "code": 3030}]}
        )
    )
    with pytest.raises(ContentFlagged):
        _klein().generate("x", [], tmp_path / "o.png", width=512, height=512)  # type: ignore[attr-defined]


def test_chain_keeps_a_service_after_a_flag_but_drops_it_after_an_error(tmp_path: Path) -> None:
    class Svc:
        def __init__(self, err: Exception | None) -> None:
            self.err, self.n = err, 0

        def generate(self, *args: object, **kwargs: object) -> None:
            self.n += 1
            if self.err:
                raise self.err

    flagged = Svc(ContentFlagged("cloudflare-image", "flagged"))
    chain = ImageChain([flagged])
    for _ in range(2):
        with pytest.raises(ContentFlagged):
            chain.generate("p", [], tmp_path / "o.png", width=512, height=512)
    assert flagged.n == 2  # a flag is about one picture, not the service
    broken = Svc(ProviderError("cloudflare-image", "500"))
    chain = ImageChain([broken])
    for _ in range(2):
        with pytest.raises(ProviderError):
            chain.generate("p", "landscape", tmp_path / "o.png")
    assert broken.n == 1


def test_script_has_cast_setting_scene_cast_and_valid_trailer_scenes() -> None:
    base = {
        "title": "t",
        "description": "d",
        "hook": "h",
        "scenes": [{"narration": "n", "search_query": "q"}] * 6,
    }
    s = Script.model_validate(base)
    assert s.cast == [] and s.setting == "" and s.trailer == [] and s.scenes[0].cast == []
    s = Script.model_validate(
        base
        | {
            "cast": [{"name": f"C{i}", "look": "x"} for i in range(5)],
            "setting": "an old shop",
            "trailer": [5, 9, 1, 1, -1, 2, 3, 4, 0],
        }
    )
    assert [c.name for c in s.cast] == ["C0", "C1", "C2"]  # klein takes 4 images: setting + 3 characters
    assert s.trailer == [5, 1, 2, 3, 4]  # in range, no repeats, at most 5


def test_story_prompt_asks_for_cast_setting_and_trailer() -> None:
    p = script_prompt("A robot saves a shop", "story", "en")
    assert '"cast"' in p and '"setting"' in p and '"trailer"' in p


def test_reference_images_default_to_klein() -> None:
    assert Settings(database_url="sqlite://").ref_image_provider == f"cloudflare:{KLEIN}"


def test_crop_mode_fills_the_frame_without_a_blurred_background(tmp_path: Path) -> None:
    cmd = " ".join(build_image_clip_cmd(tmp_path / "a.png", tmp_path / "o.mp4", 3, 1920, 1080, crop=True))
    assert "boxblur" not in cmd and "crop=" in cmd
